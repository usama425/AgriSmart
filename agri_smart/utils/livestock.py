"""Livestock: herds and flocks, animals, health, breeding, weights, milk and feed.

Animals are kept one by one (tag, parents, weights, milk, breeding) or, for flocks, as a head count. A
treatment with a withdrawal period puts the animal (or the whole herd) under withdrawal: its milk is
recorded as discarded and it should not be sold for meat until the date passes. Breeding events move a
female from open to served to pregnant, give the expected birth date from the species' gestation, and a
birth creates the young as new animals with their dam and sire."""

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, getdate, nowdate

from agri_smart.utils import calculations as calc
from agri_smart.utils import notify, stock
from agri_smart.utils.settings import get_settings, setting


def _farm_of(herd=None, animal=None) -> str | None:
	if animal:
		return frappe.db.get_value("Agri Animal", animal, "farm")
	if herd:
		return frappe.db.get_value("Agri Herd", herd, "farm")
	return None


# ---------------------------------------------------------------- herds and animals


def validate_animal(doc):
	if doc.herd:
		herd = frappe.db.get_value("Agri Herd", doc.herd, ["farm", "species"], as_dict=True)
		if herd.farm != doc.farm:
			frappe.throw(_("Herd {0} is on another farm.").format(doc.herd))
		if herd.species != doc.species:
			frappe.throw(_("Herd {0} keeps {1}.").format(doc.herd, _(herd.species).lower()))
	if doc.dam:
		if doc.dam == doc.name:
			frappe.throw(_("An animal can't be its own dam."))
		dam = frappe.db.get_value("Agri Animal", doc.dam, ["sex", "species"], as_dict=True)
		if dam.sex != "Female" or dam.species != doc.species:
			frappe.throw(_("The dam must be a female {0}.").format(_(doc.species).lower()))
	if doc.date_of_birth and getdate(doc.date_of_birth) > getdate(nowdate()):
		frappe.throw(_("The birth date can't be in the future."))
	if doc.sex == "Male":
		doc.breeding_status = "Open"


def refresh_herd(herd: str | None):
	if not herd or not frappe.db.exists("Agri Herd", herd):
		return
	managed_as = frappe.db.get_value("Agri Herd", herd, "managed_as")
	values = {}
	today = getdate(nowdate())
	if managed_as == "Individuals":
		values["head_count"] = frappe.db.count("Agri Animal", {"herd": herd, "status": "Active"})
		weights = frappe.db.sql(
			"select avg(current_weight) from `tabAgri Animal` where herd = %s and status = 'Active' and current_weight > 0",
			herd,
		)[0][0]
		values["average_weight"] = calc.rnd(weights, 1)
		values["under_withdrawal"] = frappe.db.sql(
			"""select count(*) from `tabAgri Animal` where herd = %s and status = 'Active'
			and (withdrawal_milk_until >= %s or withdrawal_meat_until >= %s)""",
			(herd, today, today),
		)[0][0]
	milk = frappe.db.sql(
		"""select sum(litres) from `tabAgri Milk Record` where herd = %s and discarded = 0
		and milk_date between %s and %s""",
		(herd, add_days(today, -6), today),
	)[0][0]
	values["milk_7d"] = calc.rnd(flt(milk) / 7, 1)
	frappe.db.set_value("Agri Herd", herd, values, update_modified=False)


def refresh_animal_milk(animal: str | None):
	if not animal:
		return
	today = getdate(nowdate())
	milk = frappe.db.sql(
		"""select sum(litres) from `tabAgri Milk Record` where animal = %s and milk_date between %s and %s""",
		(animal, add_days(today, -6), today),
	)[0][0]
	frappe.db.set_value("Agri Animal", animal, "milk_7d", calc.rnd(flt(milk) / 7, 1), update_modified=False)


# ---------------------------------------------------------------- health


def _targets(doc) -> list[str]:
	"""The animals a health event is about: one animal, or every active animal in the herd."""
	if doc.animal:
		return [doc.animal]
	if doc.herd:
		return frappe.get_all("Agri Animal", filters={"herd": doc.herd, "status": "Active"}, pluck="name")
	return []


def validate_health(doc):
	if not doc.animal and not doc.herd:
		frappe.throw(_("Choose the animal or the herd."))
	if doc.animal:
		animal = frappe.db.get_value("Agri Animal", doc.animal, ["farm", "herd", "status"], as_dict=True)
		doc.farm = animal.farm
		doc.herd = doc.herd or animal.herd
		doc.animals = 1
		if animal.status != "Active" and doc.docstatus == 0:
			frappe.throw(_("Animal {0} is {1}.").format(doc.animal, _(animal.status).lower()))
	else:
		doc.farm = frappe.db.get_value("Agri Herd", doc.herd, "farm")
		if cint(doc.animals) < 1:
			doc.animals = len(_targets(doc)) or frappe.db.get_value("Agri Herd", doc.herd, "head_count") or 1
	doc.quantity = calc.rnd(flt(doc.dose) * cint(doc.animals), 3) if doc.input else 0
	if doc.input:
		product = frappe.get_cached_doc("Agri Input", doc.input)
		doc.withdrawal_milk_until = calc.withdrawal_until(doc.event_date, cint(product.withdrawal_milk_days))
		doc.withdrawal_meat_until = calc.withdrawal_until(doc.event_date, cint(product.withdrawal_meat_days))
		if doc.docstatus == 0:
			doc.input_cost = stock.estimated_cost(doc.farm, doc.input, doc.quantity)[1]
	else:
		doc.withdrawal_milk_until = doc.withdrawal_meat_until = None
		doc.input_cost = 0
	if doc.event_type == "Mortality" and doc.next_due:
		doc.next_due = None


def health_submitted(doc):
	if doc.input and flt(doc.quantity) > 0:
		doc.db_set(
			"input_cost",
			stock.issue_input(doc, doc.farm, doc.input, doc.quantity, posting_date=doc.event_date),
		)
	if doc.event_type == "Mortality":
		_record_deaths(doc)
	refresh_health(_targets(doc) if doc.event_type != "Mortality" else [])
	refresh_herd(doc.herd)
	notify.herd_changed(doc.farm, herd=doc.herd)


def _record_deaths(doc):
	if doc.animal:
		frappe.db.set_value(
			"Agri Animal",
			doc.animal,
			{"status": "Dead", "exit_date": doc.event_date, "exit_reason": doc.condition or _("Died")},
		)
	elif doc.herd and frappe.db.get_value("Agri Herd", doc.herd, "managed_as") == "Group":
		count = cint(frappe.db.get_value("Agri Herd", doc.herd, "head_count"))
		frappe.db.set_value(
			"Agri Herd", doc.herd, "head_count", max(0, count - cint(doc.animals)), update_modified=False
		)


def health_cancelled(doc):
	stock.reverse(doc)
	if doc.event_type == "Mortality":
		if doc.animal:
			frappe.db.set_value(
				"Agri Animal", doc.animal, {"status": "Active", "exit_date": None, "exit_reason": None}
			)
		elif doc.herd and frappe.db.get_value("Agri Herd", doc.herd, "managed_as") == "Group":
			count = cint(frappe.db.get_value("Agri Herd", doc.herd, "head_count"))
			frappe.db.set_value(
				"Agri Herd", doc.herd, "head_count", count + cint(doc.animals), update_modified=False
			)
	refresh_health(_targets(doc))
	refresh_herd(doc.herd)


def refresh_health(animals: list[str]):
	"""Withdrawal dates and the next treatment due, from each animal's submitted health events (its own
	and those given to its whole herd)."""
	today = getdate(nowdate())
	for animal in animals:
		herd = frappe.db.get_value("Agri Animal", animal, "herd")
		events = frappe.db.sql(
			"""select max(withdrawal_milk_until), max(withdrawal_meat_until),
				min(case when next_due >= %(today)s then next_due end)
			from `tabAgri Health Event`
			where docstatus = 1 and (animal = %(animal)s or (ifnull(animal, '') = '' and herd = %(herd)s))""",
			{"animal": animal, "herd": herd or "", "today": today},
		)[0]
		frappe.db.set_value(
			"Agri Animal",
			animal,
			{
				"withdrawal_milk_until": events[0],
				"withdrawal_meat_until": events[1],
				"next_treatment_due": events[2],
			},
			update_modified=False,
		)


def withdrawal_on(animal: str, on, kind: str = "milk") -> str | None:
	"""The end of a withdrawal period covering ``on`` for the animal (from its own treatments or its herd's),
	or None. A withdrawal runs from the treatment day to its end date."""
	column = "withdrawal_milk_until" if kind == "milk" else "withdrawal_meat_until"
	herd = frappe.db.get_value("Agri Animal", animal, "herd")
	return frappe.db.sql(
		f"""select max({column}) from `tabAgri Health Event`
		where docstatus = 1 and event_date <= %(on)s and {column} >= %(on)s
			and (animal = %(animal)s or (ifnull(animal, '') = '' and herd = %(herd)s))""",
		{"on": getdate(on), "animal": animal, "herd": herd or ""},
	)[0][0]


# ---------------------------------------------------------------- breeding


def validate_breeding(doc):
	animal = frappe.db.get_value(
		"Agri Animal", doc.animal, ["sex", "species", "status", "farm"], as_dict=True
	)
	if animal.sex != "Female":
		frappe.throw(_("Breeding events are recorded on females."))
	if animal.status != "Active" and doc.is_new():
		frappe.throw(_("Animal {0} is {1}.").format(doc.animal, _(animal.status).lower()))
	doc.farm = animal.farm
	if doc.event_type in ("Insemination", "Natural Service"):
		doc.expected_due = calc.expected_due(animal.species, doc.event_date)
	elif doc.event_type == "Pregnancy Check":
		if not doc.result:
			frappe.throw(_("Record the result of the pregnancy check."))
		service = last_service(doc.animal, doc.event_date)
		doc.expected_due = (
			calc.expected_due(animal.species, service) if doc.result == "Pregnant" and service else None
		)
	else:
		doc.expected_due = None
	if (
		doc.event_type == "Birth"
		and not doc.is_new()
		and doc.offspring
		and doc.offspring_tags != (doc.get_doc_before_save() or doc).offspring_tags
	):
		frappe.throw(_("The young have already been recorded as animals: edit them there."))


def last_service(animal: str, before) -> str | None:
	return frappe.db.get_value(
		"Agri Breeding Event",
		{
			"animal": animal,
			"event_type": ("in", ("Insemination", "Natural Service")),
			"event_date": ("<=", getdate(before)),
		},
		"event_date",
		order_by="event_date desc",
	)


def breeding_updated(doc):
	"""Move the female's breeding status on, and create the young on a birth."""
	settings = get_settings()
	values = {}
	if doc.event_type in ("Insemination", "Natural Service"):
		values = {
			"breeding_status": "Served",
			"last_service": doc.event_date,
			"pregnancy_check_due": add_days(doc.event_date, cint(settings.pregnancy_check_days) or 35),
			"expected_due": doc.expected_due,
			"dry_off_due": None,
		}
	elif doc.event_type == "Pregnancy Check":
		if doc.result == "Pregnant":
			values = {
				"breeding_status": "Pregnant",
				"pregnancy_check_due": None,
				"expected_due": doc.expected_due,
				"dry_off_due": add_days(doc.expected_due, -cint(settings.dry_off_days or 60))
				if doc.expected_due
				else None,
			}
		else:
			values = {
				"breeding_status": "Open",
				"pregnancy_check_due": None,
				"expected_due": None,
				"dry_off_due": None,
			}
	elif doc.event_type == "Dry Off":
		values = {"breeding_status": "Dry", "dry_off_due": None}
	elif doc.event_type in ("Birth", "Abortion"):
		values = {
			"breeding_status": "Open",
			"pregnancy_check_due": None,
			"expected_due": None,
			"dry_off_due": None,
		}
		if doc.event_type == "Birth":
			values["last_calving"] = doc.event_date
			values["lactation_number"] = (
				cint(frappe.db.get_value("Agri Animal", doc.animal, "lactation_number")) + 1
			)
			if doc.offspring_tags and not doc.offspring:
				created = create_offspring(doc)
				doc.db_set("offspring", "\n".join(created))
	if values:
		frappe.db.set_value("Agri Animal", doc.animal, values, update_modified=False)
	notify.herd_changed(doc.farm, animal=doc.animal)


def create_offspring(doc) -> list[str]:
	dam = frappe.get_doc("Agri Animal", doc.animal)
	created = []
	for tag, sex in calc.parse_offspring(doc.offspring_tags):
		if frappe.db.exists("Agri Animal", tag):
			frappe.throw(_("Tag {0} is already in use.").format(tag))
		calf = frappe.get_doc(
			{
				"doctype": "Agri Animal",
				"tag_number": tag,
				"farm": dam.farm,
				"herd": dam.herd,
				"species": dam.species,
				"breed": dam.breed,
				"sex": sex,
				"date_of_birth": doc.event_date,
				"purpose": dam.purpose,
				"acquired": "Born on the Farm",
				"dam": dam.name,
				"sire": doc.sire or last_sire(dam.name, doc.event_date),
			}
		)
		calf.flags.ignore_permissions = True
		calf.insert()
		created.append(calf.name)
	refresh_herd(dam.herd)
	return created


def last_sire(animal: str, before) -> str | None:
	return frappe.db.get_value(
		"Agri Breeding Event",
		{
			"animal": animal,
			"event_type": ("in", ("Insemination", "Natural Service")),
			"event_date": ("<=", getdate(before)),
		},
		"sire",
		order_by="event_date desc",
	)


# ---------------------------------------------------------------- weights, milk and feed


def validate_weight(doc):
	previous = frappe.db.get_value(
		"Agri Weight Record",
		{"animal": doc.animal, "weigh_date": ("<", doc.weigh_date), "name": ("!=", doc.name or "")},
		["weight", "weigh_date"],
		order_by="weigh_date desc",
		as_dict=True,
	)
	doc.adg = (
		calc.daily_gain(previous.weight, previous.weigh_date, doc.weight, doc.weigh_date)
		if previous
		else None
	)
	if flt(doc.weight) <= 0:
		frappe.throw(_("Enter the weight."))


def weight_updated(doc):
	latest = frappe.db.get_value(
		"Agri Weight Record",
		{"animal": doc.animal},
		["weight", "weigh_date", "adg"],
		order_by="weigh_date desc",
		as_dict=True,
	)
	frappe.db.set_value(
		"Agri Animal",
		doc.animal,
		{"current_weight": latest.weight, "last_weighed": latest.weigh_date, "adg": latest.adg},
		update_modified=False,
	)
	refresh_herd(frappe.db.get_value("Agri Animal", doc.animal, "herd"))


def validate_milk(doc):
	if not doc.animal and not doc.herd:
		frappe.throw(_("Choose the cow (or other animal) or the herd."))
	if doc.animal:
		animal = frappe.db.get_value("Agri Animal", doc.animal, ["herd", "farm", "sex"], as_dict=True)
		if animal.sex != "Female":
			frappe.throw(_("Only females give milk."))
		doc.herd = doc.herd or animal.herd
		doc.farm = animal.farm
		doc.discarded = (
			1
			if cint(setting("discard_withdrawal_milk", 1)) and withdrawal_on(doc.animal, doc.milk_date)
			else 0
		)
	else:
		doc.farm = frappe.db.get_value("Agri Herd", doc.herd, "farm")
	if flt(doc.litres) < 0:
		frappe.throw(_("Litres can't be negative."))
	duplicate = frappe.db.exists(
		"Agri Milk Record",
		{
			"milk_date": doc.milk_date,
			"session": doc.session,
			"animal": doc.animal or ("is", "not set"),
			"herd": doc.herd if not doc.animal else ("is", "set"),
			"name": ("!=", doc.name or ""),
		},
	)
	if duplicate:
		frappe.throw(_("This milking is already recorded ({0}).").format(duplicate))


def milk_updated(doc):
	refresh_animal_milk(doc.animal)
	refresh_herd(doc.herd)


def validate_feed(doc):
	herd = frappe.db.get_value("Agri Herd", doc.herd, ["farm", "head_count"], as_dict=True)
	doc.farm = herd.farm
	doc.head_count = cint(herd.head_count)
	if flt(doc.quantity) <= 0:
		frappe.throw(_("Enter the quantity fed."))
	doc.per_head = calc.rnd(flt(doc.quantity) / doc.head_count, 3) if doc.head_count else 0
	if doc.docstatus == 0:
		doc.cost = stock.estimated_cost(doc.farm, doc.input, doc.quantity)[1]


def feed_submitted(doc):
	doc.db_set("cost", stock.issue_input(doc, doc.farm, doc.input, doc.quantity, posting_date=doc.feed_date))


# ---------------------------------------------------------------- the Herd Board


def milking_sheet(herd: str, milk_date, session: str) -> dict:
	"""The herd's milking females with what is recorded for one milking, for quick entry."""
	animals = frappe.get_all(
		"Agri Animal",
		filters={"herd": herd, "status": "Active", "sex": "Female"},
		fields=["name", "animal_name", "breeding_status", "withdrawal_milk_until", "milk_7d", "last_calving"],
		order_by="name asc",
	)
	recorded = {
		r.animal: r
		for r in frappe.get_all(
			"Agri Milk Record",
			filters={
				"herd": herd,
				"milk_date": getdate(milk_date),
				"session": session,
				"animal": ("is", "set"),
			},
			fields=["name", "animal", "litres", "discarded"],
		)
	}
	for a in animals:
		row = recorded.get(a.name)
		a.record = row.name if row else None
		a.litres = row.litres if row else None
		a.withdrawal = bool(withdrawal_on(a.name, milk_date))
	return {"animals": [a for a in animals if a.breeding_status != "Dry" or a.record], "session": session}


def save_milking(herd: str, milk_date, session: str, rows: list[dict]) -> int:
	"""Save a milking sheet: one record per animal (new ones created, changed ones updated)."""
	saved = 0
	for row in rows:
		litres = row.get("litres")
		if litres in (None, ""):
			continue
		name = frappe.db.get_value(
			"Agri Milk Record",
			{"animal": row["animal"], "milk_date": getdate(milk_date), "session": session},
			"name",
		)
		doc = frappe.get_doc("Agri Milk Record", name) if name else frappe.new_doc("Agri Milk Record")
		doc.update(
			{
				"animal": row["animal"],
				"herd": herd,
				"milk_date": getdate(milk_date),
				"session": session,
				"litres": flt(litres),
			}
		)
		doc.save() if name else doc.insert()
		saved += 1
	notify.herd_changed(frappe.db.get_value("Agri Herd", herd, "farm"), herd=herd)
	return saved


def due_list(farm: str | None = None, days_ahead: int = 14) -> dict:
	"""What needs doing with the animals soon: treatments, pregnancy checks, births, dry-offs, weighings,
	and who is under withdrawal."""
	today = getdate(nowdate())
	horizon = add_days(today, days_ahead)
	base = {"status": "Active"}
	if farm:
		base["farm"] = farm
	fields = ["name", "animal_name", "herd", "species"]

	def find(**filters):
		return frappe.get_all(
			"Agri Animal", filters={**base, **filters}, fields=[*fields, *filters.keys()], order_by="name asc"
		)

	weigh_before = add_days(today, -cint(setting("weighing_interval_days", 30)))
	return {
		"treatments": find(next_treatment_due=("between", (today, horizon))),
		"pregnancy_checks": find(pregnancy_check_due=("<=", horizon)),
		"births": find(expected_due=("between", (add_days(today, -7), add_days(today, 30)))),
		"dry_offs": find(dry_off_due=("<=", horizon)),
		"withdrawal": frappe.db.sql(
			f"""select name, animal_name, herd, withdrawal_milk_until, withdrawal_meat_until from `tabAgri Animal`
			where status = 'Active' {"and farm = %(farm)s" if farm else ""}
			and (withdrawal_milk_until >= %(today)s or withdrawal_meat_until >= %(today)s) order by name""",
			{"farm": farm, "today": today},
			as_dict=True,
		),
		"weighings": frappe.db.sql(
			f"""select name, animal_name, herd, last_weighed from `tabAgri Animal`
			where status = 'Active' {"and farm = %(farm)s" if farm else ""}
			and (last_weighed is null or last_weighed < %(before)s) and species in ('Cattle', 'Goats', 'Sheep', 'Pigs')
			order by last_weighed asc limit 50""",
			{"farm": farm, "before": weigh_before},
			as_dict=True,
		),
	}


# ---------------------------------------------------------------- selling animals


def animals_sold(sale):
	for row in sale.animals:
		animal = frappe.db.get_value("Agri Animal", row.animal, ["status", "herd"], as_dict=True)
		if animal.status != "Active":
			frappe.throw(_("Animal {0} is {1}.").format(row.animal, _(animal.status).lower()))
		until = withdrawal_on(row.animal, sale.sale_date, "meat")
		if until:
			frappe.throw(
				_("Animal {0} is under meat withdrawal until {1} and can't be sold.").format(
					row.animal, frappe.format(until, "Date")
				),
				title=_("Under Withdrawal"),
			)
		frappe.db.set_value(
			"Agri Animal",
			row.animal,
			{
				"status": "Sold",
				"exit_date": sale.sale_date,
				"exit_reason": _("Sold to {0} ({1})").format(sale.buyer, sale.name),
			},
		)
		refresh_herd(animal.herd)


def animals_unsold(sale):
	for row in sale.animals:
		frappe.db.set_value(
			"Agri Animal", row.animal, {"status": "Active", "exit_date": None, "exit_reason": None}
		)
		refresh_herd(frappe.db.get_value("Agri Animal", row.animal, "herd"))
