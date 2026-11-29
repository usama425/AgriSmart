"""Crops: plots, crop cycles and their tasks, input applications with safety intervals, harvests and lots,
irrigation and soil tests.

A crop cycle is one crop on one plot for one season. Its crop plan turns into dated tasks counted from the
sowing date (moving with it). Completing a task records the work done and the inputs used. Every input
application carries its pre-harvest interval (PHI: no harvest before this date) and re-entry interval (REI:
no one in the field until this time), and a harvest inside a PHI is refused unless a farm manager overrides
it with a reason. Each cycle keeps its figures up to date: stage, degree days from the farm's weather, the
soil water deficit with irrigation advice, yield, costs, sales and profit per area."""

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, get_datetime, getdate, now_datetime, nowdate

from agri_smart.utils import calculations as calc
from agri_smart.utils import notify, stock
from agri_smart.utils.permissions import has_any_role
from agri_smart.utils.settings import area_unit, gdd_limits, get_settings, setting

ACTIVE = ("Planned", "Growing", "Harvesting")
PROTECTION = ("Herbicide", "Insecticide", "Fungicide")


# ---------------------------------------------------------------- plots


def validate_plot(doc):
	if doc.boundary:
		doc.area_from_map = calc.area_in(calc.geojson_area(doc.boundary), area_unit())
		if cint(doc.use_map_area) and flt(doc.area_from_map) > 0:
			doc.area = calc.rnd(doc.area_from_map, 2)
	else:
		doc.area_from_map = 0
	if flt(doc.area) <= 0:
		frappe.throw(_("Enter the plot's area, or draw it on the map."))
	if not flt(doc.water_holding):
		doc.water_holding = calc.SOIL_WATER.get(doc.soil_type or "Loam", 150)


def refresh_plot(plot: str | None):
	if not plot or not frappe.db.exists("Agri Plot", plot):
		return
	active = frappe.get_all(
		"Agri Crop Cycle",
		filters={"plot": plot, "status": ("in", ACTIVE)},
		fields=["name", "crop"],
		order_by="sowing_date desc",
		limit=1,
	)
	land_use = frappe.db.get_value("Agri Plot", plot, "land_use")
	reentry = frappe.db.sql(
		"""select max(rei_until) from `tabAgri Input Application` where plot = %s and docstatus = 1""", plot
	)[0][0]
	frappe.db.set_value(
		"Agri Plot",
		plot,
		{
			"status": "Planted" if active else ("Resting" if land_use == "Fallow" else "Available"),
			"current_cycle": active[0].name if active else None,
			"current_crop": active[0].crop if active else None,
			"reentry_until": reentry if reentry and get_datetime(reentry) > now_datetime() else None,
		},
		update_modified=False,
	)


def refresh_farm_area(farm: str | None):
	if farm:
		total = frappe.db.sql("select sum(area) from `tabAgri Plot` where farm = %s and is_active = 1", farm)[
			0
		][0]
		frappe.db.set_value("Agri Farm", farm, "total_area", calc.rnd(total, 2), update_modified=False)


# ---------------------------------------------------------------- crop cycles


def _days_to_maturity(doc) -> int:
	if doc.variety:
		days = cint(frappe.get_cached_value("Agri Variety", doc.variety, "days_to_maturity"))
		if days:
			return days
	if doc.plan:
		days = cint(frappe.get_cached_value("Agri Crop Plan", doc.plan, "duration_days"))
		if days:
			return days
	return 120


def validate_cycle(doc):
	plot = frappe.db.get_value("Agri Plot", doc.plot, ["farm", "area", "plot_name"], as_dict=True)
	if not plot or plot.farm != doc.farm:
		frappe.throw(_("Plot {0} is not on farm {1}.").format(doc.plot, doc.farm))
	if doc.variety and frappe.get_cached_value("Agri Variety", doc.variety, "crop") != doc.crop:
		frappe.throw(_("Variety {0} is not a variety of {1}.").format(doc.variety, doc.crop))
	if doc.plan and frappe.get_cached_value("Agri Crop Plan", doc.plan, "crop") != doc.crop:
		frappe.throw(_("Crop plan {0} is for another crop.").format(doc.plan))
	if flt(doc.area) <= 0:
		frappe.throw(_("Enter the area planted."))
	if flt(doc.area) > flt(plot.area) + 0.0001:
		frappe.throw(_("{0} is more than the plot's area ({1}).").format(doc.area, plot.area))
	doc.expected_harvest = (
		doc.expected_harvest
		if doc.gdd and doc.expected_harvest
		else add_days(doc.sowing_date, _days_to_maturity(doc))
	)
	if doc.status in ACTIVE or doc.is_new():
		others = frappe.db.sql(
			"""select coalesce(sum(area), 0) from `tabAgri Crop Cycle`
			where plot = %(plot)s and name != %(name)s and status in ('Planned', 'Growing', 'Harvesting')
				and sowing_date <= %(end)s and coalesce(completed_on, expected_harvest) >= %(start)s""",
			{"plot": doc.plot, "name": doc.name or "", "start": doc.sowing_date, "end": doc.expected_harvest},
		)[0][0]
		if flt(others) + flt(doc.area) > flt(plot.area) + 0.0001:
			frappe.throw(
				_("Plot {0} has {1} planted already in that period: only {2} is free.").format(
					plot.plot_name, calc.rnd(others, 2), calc.rnd(flt(plot.area) - flt(others), 2)
				),
				title=_("Plot Full"),
			)
	doc.gdd_target = (
		flt(frappe.get_cached_value("Agri Variety", doc.variety, "gdd_to_maturity")) if doc.variety else 0
	)
	standard = (
		flt(frappe.get_cached_value("Agri Variety", doc.variety, "standard_yield")) if doc.variety else 0
	) or flt(frappe.get_cached_value("Agri Crop", doc.crop, "standard_yield"))
	doc.expected_yield = calc.rnd(standard * flt(doc.area), 2)
	doc.title = " · ".join(filter(None, [doc.crop, plot.plot_name, doc.season]))
	if doc.status in ("Planned", "Growing") or doc.is_new():
		doc.status = "Planned" if getdate(doc.sowing_date) > getdate(nowdate()) else "Growing"


def cycle_updated(doc):
	before = doc.get_doc_before_save()
	if before and cint(doc.tasks_generated) and getdate(before.sowing_date) != getdate(doc.sowing_date):
		shift_tasks(doc.name, (getdate(doc.sowing_date) - getdate(before.sowing_date)).days)
	refresh_plot(doc.plot)
	if before and before.plot != doc.plot:
		refresh_plot(before.plot)


def generate_tasks(cycle_name: str) -> int:
	"""Dated tasks from the cycle's crop plan. Tasks already generated are not made twice."""
	doc = frappe.get_doc("Agri Crop Cycle", cycle_name)
	if not doc.plan:
		frappe.throw(_("Choose a crop plan for this cycle first."))
	plan = frappe.get_doc("Agri Crop Plan", doc.plan)
	rows = [
		{
			"key": row.name,
			"day": row.day,
			"repeat_every": row.repeat_every,
			"repeat_until": row.repeat_until,
			"hours_per_area": row.hours_per_area,
			"input": row.input,
			"rate": row.rate,
			"task_title": row.task_title,
			"task_type": row.task_type,
			"priority": row.priority,
			"instructions": row.instructions,
		}
		for row in plan.tasks
	]
	existing = set(frappe.get_all("Agri Task", filters={"crop_cycle": doc.name}, pluck="plan_key"))
	created = 0
	repeats = {r["key"] for r in rows if cint(r["repeat_every"]) > 0}
	for t in calc.expand_plan(rows, getdate(doc.sowing_date), flt(doc.area)):
		if t["key"] in existing:
			continue
		title = t["task_title"] + (f" ({t['occurrence']})" if t["key"].split(":")[0] in repeats else "")
		task = frappe.get_doc(
			{
				"doctype": "Agri Task",
				"title": title,
				"task_type": t.get("task_type") or "Other",
				"priority": t.get("priority") or "Medium",
				"farm": doc.farm,
				"plot": doc.plot,
				"crop_cycle": doc.name,
				"planned_date": t["date"],
				"instructions": t.get("instructions"),
				"plan_key": t["key"],
				"resources": [{"resource_type": "Worker", "planned_hours": t["planned_hours"]}]
				if t["planned_hours"]
				else [],
				"inputs": [{"input": t["input"], "planned_qty": t["planned_qty"]}] if t.get("input") else [],
			}
		)
		task.flags.ignore_permissions = True
		task.insert()
		created += 1
	doc.db_set("tasks_generated", 1)
	notify.tasks_changed(doc.farm, cycle=doc.name)
	return created


def shift_tasks(cycle: str, days: int):
	"""The sowing date moved: open tasks move with it. Done and skipped tasks stay where they were."""
	for task in frappe.get_all(
		"Agri Task",
		filters={"crop_cycle": cycle, "status": ("in", ("Open", "In Progress"))},
		fields=["name", "planned_date", "due_date"],
	):
		frappe.db.set_value(
			"Agri Task",
			task.name,
			{
				"planned_date": add_days(task.planned_date, days),
				"due_date": add_days(task.due_date, days) if task.due_date else None,
			},
		)


def overhead_share(cycle) -> float:
	"""The cycle's share of farm overheads, by area and days in the ground during each overhead's period."""
	expenses = frappe.get_all(
		"Agri Farm Expense",
		filters={"farm": cycle.farm, "docstatus": 1, "allocate_to": "Farm Overhead"},
		fields=["amount", "period_from", "period_to", "expense_date"],
	)
	if not expenses:
		return 0.0
	cycles = [
		{
			"name": c.name,
			"area": c.area,
			"start": getdate(c.sowing_date),
			"end": getdate(c.completed_on or c.expected_harvest or nowdate()),
		}
		for c in frappe.get_all(
			"Agri Crop Cycle",
			filters={"farm": cycle.farm},
			fields=["name", "area", "sowing_date", "completed_on", "expected_harvest"],
		)
	]
	share = 0.0
	for e in expenses:
		start = getdate(e.period_from or e.expense_date)
		end = getdate(e.period_to or start)
		weights = calc.overhead_weights(cycles, start, end)
		share += calc.allocate(e.amount, weights).get(cycle.name, 0.0)
	return calc.money(share)


def refresh_cycle(name: str | None):
	"""Bring a crop cycle's figures up to date: stage, degree days, water, yield, money, safety."""
	if not name or not frappe.db.exists("Agri Crop Cycle", name):
		return
	from agri_smart.utils import weather

	doc = frappe.get_doc("Agri Crop Cycle", name)
	today = getdate(nowdate())
	sowing = getdate(doc.sowing_date)
	crop = frappe.get_cached_doc("Agri Crop", doc.crop)
	stages = (
		frappe.get_all(
			"Agri Plan Stage",
			filters={"parent": doc.plan, "parenttype": "Agri Crop Plan"},
			fields=["stage_name", "start_day", "end_day", "kc"],
			order_by="idx asc",
		)
		if doc.plan
		else []
	)
	end = min(today, getdate(doc.completed_on)) if doc.completed_on else today
	day = (end - sowing).days
	values = {"days_since_sowing": max(0, day)}
	status = doc.status
	if status == "Planned" and sowing <= today:
		status = "Growing"
	values["status"] = status
	stage = calc.stage_for_day(stages, day) if day >= 0 else None
	values["current_stage"] = stage.get("stage_name") if stage else (_("Not sown yet") if day < 0 else "")

	observed = weather.logs(doc.farm, sowing, end, observed_only=True) if sowing <= end else []
	base, cap = gdd_limits(crop)
	values["gdd"] = calc.cumulative_gdd([dict(r) for r in observed], base, cap)
	expected = getdate(add_days(sowing, _days_to_maturity(doc)))
	if flt(doc.gdd_target) and status in ACTIVE and observed:
		recent = [calc.daily_gdd(r.temp_max, r.temp_min, base, cap) for r in observed]
		expected = calc.project_maturity(values["gdd"], flt(doc.gdd_target), recent, today) or expected
	values["expected_harvest"] = expected

	plot = (
		frappe.db.get_value("Agri Plot", doc.plot, ["water_holding", "soil_type"], as_dict=True)
		or frappe._dict()
	)
	taw = calc.total_available_water(
		flt(plot.water_holding) or calc.SOIL_WATER.get(plot.soil_type or "Loam", 150),
		flt(crop.root_depth) or 0.6,
	)
	irrigation = dict(
		frappe.db.sql(
			"""select irrigation_date, sum(water_mm) from `tabAgri Irrigation`
			where plot = %s and irrigation_date between %s and %s group by irrigation_date""",
			(doc.plot, sowing, end),
		)
	)
	season = max(1, (expected - sowing).days)
	kc = {"initial": crop.kc_initial, "mid": crop.kc_mid, "end": crop.kc_end}
	balance = calc.water_balance(
		[
			{
				"et0": r.et0,
				"rain": r.precipitation,
				"irrigation": irrigation.get(r.weather_date, 0),
				"kc": calc.crop_coefficient((getdate(r.weather_date) - sowing).days, season, kc, stages),
			}
			for r in observed
		],
		taw,
	)
	deficit = balance[-1] if balance else 0.0
	values["water_deficit"] = deficit
	if status not in ACTIVE or not observed:
		values["irrigation_advice"] = ""
	else:
		irrigate, mm = calc.irrigation_advice(deficit, taw)
		values["irrigation_advice"] = (
			_("Irrigate about {0} mm").format(int(mm)) if irrigate else _("No irrigation needed")
		)

	harvested = flt(
		frappe.db.sql(
			"select sum(quantity) from `tabAgri Harvest` where crop_cycle = %s and docstatus = 1", name
		)[0][0]
	)
	values["actual_yield"] = calc.rnd(harvested, 2)
	values["yield_per_area"] = calc.yield_per_area(harvested, doc.area)
	values["input_cost"] = calc.money(
		frappe.db.sql(
			"select sum(cost) from `tabAgri Input Application` where crop_cycle = %s and docstatus = 1", name
		)[0][0]
	)
	work = dict(
		frappe.db.sql(
			"select resource_type, sum(amount) from `tabAgri Work Log` where crop_cycle = %s group by resource_type",
			name,
		)
	)
	values["labour_cost"] = calc.money(work.get("Worker"))
	values["machinery_cost"] = calc.money(work.get("Equipment"))
	direct = flt(
		frappe.db.sql(
			"""select sum(amount) from `tabAgri Farm Expense`
			where crop_cycle = %s and allocate_to = 'Crop Cycle' and docstatus = 1""",
			name,
		)[0][0]
	)
	values["other_cost"] = calc.money(direct + overhead_share(doc))
	total = sum(values[k] for k in ("input_cost", "labour_cost", "machinery_cost", "other_cost"))
	values["total_cost"] = calc.money(total)
	values["cost_per_area"] = calc.per_unit(total, doc.area)
	values["cost_per_unit"] = calc.per_unit(total, harvested)
	values["revenue"] = calc.money(
		frappe.db.sql(
			"select sum(amount) from `tabAgri Produce Sale` where crop_cycle = %s and docstatus = 1", name
		)[0][0]
	)
	values["profit"] = calc.money(values["revenue"] - total)
	values["profit_per_area"] = calc.per_unit(values["profit"], doc.area)
	safety = frappe.db.sql(
		"""select max(phi_until), max(rei_until) from `tabAgri Input Application`
		where crop_cycle = %s and docstatus = 1""",
		name,
	)[0]
	values["phi_clear_date"] = safety[0]
	values["reentry_until"] = safety[1] if safety[1] and get_datetime(safety[1]) > now_datetime() else None
	frappe.db.set_value("Agri Crop Cycle", name, values, update_modified=False)
	if status != doc.status:
		refresh_plot(doc.plot)


def set_cycle_status(name: str, status: str, reason: str | None = None):
	doc = frappe.get_doc("Agri Crop Cycle", name)
	doc.check_permission("write")
	if status not in ("Completed", "Abandoned"):
		frappe.throw(_("A cycle can be completed or abandoned."))
	doc.status = status
	doc.completed_on = doc.completed_on or nowdate()
	if reason:
		doc.notes = ((doc.notes or "") + "\n" + _("{0}: {1}").format(_(status), reason)).strip()
	doc.save()
	for task in frappe.get_all(
		"Agri Task", filters={"crop_cycle": name, "status": ("in", ("Open", "In Progress"))}, pluck="name"
	):
		frappe.db.set_value("Agri Task", task, "status", "Skipped")
	refresh_cycle(name)
	refresh_plot(doc.plot)
	return doc


# ---------------------------------------------------------------- tasks


def validate_task(doc):
	if doc.crop_cycle:
		cycle = frappe.db.get_value("Agri Crop Cycle", doc.crop_cycle, ["farm", "plot"], as_dict=True)
		doc.farm, doc.plot = cycle.farm, cycle.plot
	if doc.plot and frappe.db.get_value("Agri Plot", doc.plot, "farm") != doc.farm:
		frappe.throw(_("Plot {0} is not on farm {1}.").format(doc.plot, doc.farm))
	if doc.herd and frappe.db.get_value("Agri Herd", doc.herd, "farm") != doc.farm:
		frappe.throw(_("Herd {0} is not on farm {1}.").format(doc.herd, doc.farm))
	doc.due_date = doc.due_date or doc.planned_date
	if getdate(doc.due_date) < getdate(doc.planned_date):
		frappe.throw(_("A task can't be due before it is planned."))
	for row in doc.resources:
		if row.resource_type == "Worker":
			row.equipment = None
		else:
			row.worker = None


def task_warnings(doc) -> list[str]:
	"""What the person doing a task should know: the field is closed after a spray, or the weather is
	wrong for spraying."""
	from agri_smart.utils import weather

	warnings = []
	if doc.status in ("Done", "Skipped"):
		return warnings
	if doc.plot:
		reentry = frappe.db.get_value("Agri Plot", doc.plot, "reentry_until")
		if reentry and get_datetime(reentry) > get_datetime(f"{doc.planned_date} 06:00:00"):
			warnings.append(
				_("No entry to {0} until {1} (re-entry interval of a spray).").format(
					doc.plot, frappe.format(reentry, "Datetime")
				)
			)
	if doc.task_type in ("Spraying", "Fertilising") and doc.farm:
		warning = weather.spray_warning(doc.farm, doc.planned_date)
		if warning:
			warnings.append(warning)
	if doc.status in ("Open", "In Progress") and getdate(doc.due_date or doc.planned_date) < getdate(
		nowdate()
	):
		warnings.append(
			_("Overdue since {0}.").format(frappe.format(doc.due_date or doc.planned_date, "Date"))
		)
	return warnings


def _activity(task_type: str) -> str:
	return task_type if task_type else "Other"


def complete_task(task_name: str, done_on=None, resources=None, inputs=None, notes: str | None = None):
	"""Mark a task done, logging the hours worked and recording the inputs actually used."""
	doc = frappe.get_doc("Agri Task", task_name)
	doc.check_permission("write")
	if doc.status in ("Done", "Skipped"):
		frappe.throw(_("This task is already {0}.").format(_(doc.status).lower()))
	done_on = getdate(done_on or nowdate())
	resources = [
		frappe._dict(r)
		for r in (resources or [])
		if flt(r.get("hours")) > 0 and (r.get("worker") or r.get("equipment"))
	]
	inputs = [frappe._dict(r) for r in (inputs or []) if flt(r.get("qty")) > 0 and r.get("input")]
	area = flt(frappe.db.get_value("Agri Crop Cycle", doc.crop_cycle, "area")) if doc.crop_cycle else 0
	area = area or (flt(frappe.db.get_value("Agri Plot", doc.plot, "area")) if doc.plot else 0)
	if inputs and not doc.plot:
		frappe.throw(_("Inputs can only be recorded for tasks on a plot."))
	doc.set("resources", [])
	for r in resources:
		kind = "Worker" if r.get("worker") else "Equipment"
		doc.append(
			"resources",
			{
				"resource_type": kind,
				"worker": r.get("worker"),
				"equipment": r.get("equipment"),
				"actual_hours": flt(r.hours),
			},
		)
		log = frappe.get_doc(
			{
				"doctype": "Agri Work Log",
				"work_date": done_on,
				"farm": doc.farm,
				"resource_type": kind,
				"worker": r.get("worker"),
				"equipment": r.get("equipment"),
				"hours": flt(r.hours),
				"activity": _activity(doc.task_type),
				"task": doc.name,
				"crop_cycle": doc.crop_cycle,
				"herd": doc.herd,
			}
		)
		log.flags.ignore_permissions = True
		log.insert()
	operator = next((r.worker for r in resources if r.get("worker")), None)
	machine = next((r.equipment for r in resources if r.get("equipment")), None)
	planned = {row.input: row for row in doc.inputs}
	for r in inputs:
		application = frappe.get_doc(
			{
				"doctype": "Agri Input Application",
				"application_time": get_datetime(f"{done_on} {now_datetime().strftime('%H:%M:%S')}")
				if done_on == getdate(nowdate())
				else get_datetime(f"{done_on} 09:00:00"),
				"farm": doc.farm,
				"plot": doc.plot,
				"crop_cycle": doc.crop_cycle,
				"task": doc.name,
				"input": r.input,
				"quantity": flt(r.qty),
				"area_treated": area,
				"operator": operator,
				"equipment": machine,
				"method": "Foliar Spray" if doc.task_type == "Spraying" else "Broadcast",
			}
		)
		application.flags.ignore_permissions = True
		application.insert()
		application.submit()
		row = planned.get(r.input) or doc.append("inputs", {"input": r.input})
		row.actual_qty = flt(r.qty)
		row.application = application.name
	doc.status = "Done"
	doc.completed_on = done_on
	if notes:
		doc.completion_notes = notes
	doc.save()
	refresh_cycle(doc.crop_cycle)
	notify.tasks_changed(doc.farm, task=doc.name)
	return doc


def reschedule_task(task_name: str, planned_date):
	doc = frappe.get_doc("Agri Task", task_name)
	doc.check_permission("write")
	if doc.status in ("Done", "Skipped"):
		frappe.throw(_("Done and skipped tasks can't be moved."))
	shift = (getdate(planned_date) - getdate(doc.planned_date)).days
	doc.planned_date = getdate(planned_date)
	doc.due_date = add_days(doc.due_date, shift) if doc.due_date else doc.planned_date
	doc.save()
	notify.tasks_changed(doc.farm, task=doc.name)
	return doc


def set_task_status(task_name: str, status: str, notes: str | None = None):
	doc = frappe.get_doc("Agri Task", task_name)
	doc.check_permission("write")
	if status not in ("Open", "In Progress", "Skipped"):
		frappe.throw(_("Use Complete to mark a task done."))
	if doc.status == "Done":
		frappe.throw(_("This task is done."))
	doc.status = status
	if notes:
		doc.completion_notes = notes
	doc.save()
	notify.tasks_changed(doc.farm, task=doc.name)
	return doc


# ---------------------------------------------------------------- input applications


def validate_application(doc):
	product = frappe.get_cached_doc("Agri Input", doc.input)
	if doc.crop_cycle:
		cycle = frappe.db.get_value(
			"Agri Crop Cycle", doc.crop_cycle, ["farm", "plot", "area", "status"], as_dict=True
		)
		doc.farm, doc.plot = cycle.farm, cycle.plot
		if not flt(doc.area_treated):
			doc.area_treated = cycle.area
	if frappe.db.get_value("Agri Plot", doc.plot, "farm") != doc.farm:
		frappe.throw(_("Plot {0} is not on farm {1}.").format(doc.plot, doc.farm))
	if not flt(doc.area_treated):
		doc.area_treated = frappe.db.get_value("Agri Plot", doc.plot, "area")
	if flt(doc.quantity) <= 0 or flt(doc.area_treated) <= 0:
		frappe.throw(_("Enter the quantity and the area treated."))
	doc.rate_per_area = calc.per_area(doc.quantity, doc.area_treated)
	applied = get_datetime(doc.application_time)
	if doc.wind_speed in (None, "") or doc.temperature in (None, ""):
		from agri_smart.utils import weather

		day = weather.day_weather(doc.farm, applied.date())
		if day:
			if doc.wind_speed in (None, ""):
				doc.wind_speed = day.wind_max
			if doc.temperature in (None, ""):
				doc.temperature = day.temp_max
	doc.phi_until = calc.phi_until(applied, cint(product.phi_days))
	doc.rei_until = calc.rei_until(applied, cint(product.rei_hours))
	if product.input_type == "Fertiliser" and product.unit in ("kg", "g"):
		rate_kg = flt(doc.rate_per_area) / (1000 if product.unit == "g" else 1)
		doc.n_applied, doc.p_applied, doc.k_applied = calc.nutrients(
			rate_kg, product.n_percent, product.p_percent, product.k_percent
		)
	else:
		doc.n_applied = doc.p_applied = doc.k_applied = 0
	if doc.docstatus == 0:
		doc.valuation_rate, doc.cost = stock.estimated_cost(doc.farm, doc.input, doc.quantity)


def application_submitted(doc):
	cost = stock.issue_input(
		doc, doc.farm, doc.input, doc.quantity, posting_date=getdate(doc.application_time)
	)
	doc.db_set(
		{"cost": cost, "valuation_rate": calc.money(cost / flt(doc.quantity)) if flt(doc.quantity) else 0}
	)
	product_type = frappe.get_cached_value("Agri Input", doc.input, "input_type")
	limit = flt(setting("wind_limit", 20))
	if product_type in PROTECTION and flt(doc.wind_speed) > limit:
		frappe.msgprint(
			_("Recorded with wind at {0} km/h, above the spraying limit of {1} km/h.").format(
				doc.wind_speed, limit
			),
			indicator="orange",
			alert=True,
		)
	refresh_plot(doc.plot)
	refresh_cycle(doc.crop_cycle)
	check_low_stock(doc.input)


def application_cancelled(doc):
	stock.reverse(doc)
	refresh_plot(doc.plot)
	refresh_cycle(doc.crop_cycle)


def check_low_stock(input_name: str):
	if not cint(setting("low_stock_alerts", 1)):
		return
	product = frappe.db.get_value(
		"Agri Input", input_name, ["stock_qty", "reorder_level", "unit"], as_dict=True
	)
	if flt(product.reorder_level) and flt(product.stock_qty) < flt(product.reorder_level):
		notify.notify_managers(
			_("{0} is low: {1} {2} left (reorder below {3})").format(
				input_name, calc.rnd(product.stock_qty, 2), product.unit, product.reorder_level
			),
			doctype="Agri Input",
			name=input_name,
		)


# ---------------------------------------------------------------- harvests


def phi_blockers(cycle: str, harvest_date) -> list:
	"""Applications made on the cycle up to ``harvest_date`` whose pre-harvest interval has not run out by
	then. (Sprays made after a harvest don't count against it: harvests can be entered late.)"""
	return frappe.get_all(
		"Agri Input Application",
		filters={
			"crop_cycle": cycle,
			"docstatus": 1,
			"phi_until": (">", getdate(harvest_date)),
			"application_time": ("<=", f"{getdate(harvest_date)} 23:59:59"),
		},
		fields=["name", "input", "application_time", "phi_until"],
		order_by="phi_until desc",
	)


def next_lot_code(farm: str, harvest_date) -> str:
	code = frappe.db.get_value("Agri Farm", farm, "farm_code") or farm
	sequence = 1
	while True:
		candidate = calc.lot_code(code, getdate(harvest_date), sequence)
		if not frappe.db.exists("Agri Harvest", {"lot_code": candidate}):
			return candidate
		sequence += 1


def validate_harvest(doc):
	cycle = frappe.db.get_value(
		"Agri Crop Cycle",
		doc.crop_cycle,
		["farm", "plot", "crop", "variety", "sowing_date", "status"],
		as_dict=True,
	)
	if cycle.status in ("Abandoned", "Completed") and doc.docstatus == 0 and not doc.amended_from:
		frappe.throw(_("Crop cycle {0} is {1}.").format(doc.crop_cycle, _(cycle.status).lower()))
	doc.farm, doc.plot, doc.crop, doc.variety = cycle.farm, cycle.plot, cycle.crop, cycle.variety
	if getdate(doc.harvest_date) < getdate(cycle.sowing_date):
		frappe.throw(_("A crop can't be harvested before it was sown."))
	if flt(doc.quantity) <= 0:
		frappe.throw(_("Enter the quantity harvested."))
	blockers = phi_blockers(doc.crop_cycle, doc.harvest_date)
	doc.phi_ok = 0 if blockers else 1
	if blockers and cint(get_settings().block_harvest_during_phi):
		first = blockers[0]
		if not (doc.phi_override or "").strip() or not has_any_role("System Manager", "Agri Manager"):
			frappe.throw(
				_(
					"{0} was applied on {1}: no harvest before {2} (pre-harvest interval). A farm manager can override this with a reason."
				).format(
					frappe.bold(first.input),
					frappe.format(first.application_time, "Datetime"),
					frappe.format(first.phi_until, "Date"),
				),
				title=_("Inside a Pre-Harvest Interval"),
			)
	if not doc.lot_code:
		doc.lot_code = next_lot_code(doc.farm, doc.harvest_date)


def harvest_submitted(doc):
	stock.receive_produce(doc, doc.farm, doc.crop, doc.grade, doc.quantity, posting_date=doc.harvest_date)
	values = (
		{"status": "Completed", "completed_on": doc.harvest_date}
		if cint(doc.final_harvest)
		else {"status": "Harvesting"}
	)
	frappe.db.set_value("Agri Crop Cycle", doc.crop_cycle, values)
	refresh_cycle(doc.crop_cycle)
	refresh_plot(doc.plot)


def harvest_cancelled(doc):
	stock.reverse(doc)
	left = frappe.db.count(
		"Agri Harvest", {"crop_cycle": doc.crop_cycle, "docstatus": 1, "name": ("!=", doc.name)}
	)
	status = frappe.db.get_value("Agri Crop Cycle", doc.crop_cycle, "status")
	if status in ("Harvesting", "Completed"):
		frappe.db.set_value(
			"Agri Crop Cycle",
			doc.crop_cycle,
			{"status": "Harvesting" if left else "Growing", "completed_on": None},
		)
	refresh_cycle(doc.crop_cycle)
	refresh_plot(doc.plot)


# ---------------------------------------------------------------- irrigation and soil


def validate_irrigation(doc):
	if doc.crop_cycle:
		cycle = frappe.db.get_value("Agri Crop Cycle", doc.crop_cycle, ["farm", "plot"], as_dict=True)
		doc.farm, doc.plot = cycle.farm, cycle.plot
	area = flt(frappe.db.get_value("Agri Plot", doc.plot, "area"))
	if frappe.db.get_value("Agri Plot", doc.plot, "farm") != doc.farm:
		frappe.throw(_("Plot {0} is not on farm {1}.").format(doc.plot, doc.farm))
	if flt(doc.water_mm) <= 0:
		frappe.throw(_("Enter the depth of water applied."))
	doc.volume_m3 = calc.rnd(
		flt(doc.water_mm) / 1000 * area * calc.SQUARE_METRES.get(area_unit(), 10000.0), 1
	)


def validate_soil_test(doc):
	if frappe.db.get_value("Agri Plot", doc.plot, "farm") != doc.farm:
		frappe.throw(_("Plot {0} is not on farm {1}.").format(doc.plot, doc.farm))
	if doc.target_crop:
		crop = frappe.get_cached_doc("Agri Crop", doc.target_crop)
		target, standard = flt(doc.target_yield), flt(crop.standard_yield)
		doc.n_needed = calc.nutrient_need(crop.n_requirement, doc.n_available, target, standard)
		doc.p_needed = calc.nutrient_need(crop.p_requirement, doc.p_available, target, standard)
		doc.k_needed = calc.nutrient_need(crop.k_requirement, doc.k_available, target, standard)
	else:
		doc.n_needed = doc.p_needed = doc.k_needed = 0
	advice = calc.lime_advice(doc.ph)
	doc.lime_advice = {
		"lime": _("Acid soil: lime before planting"),
		"consider_lime": _("Slightly acid: consider lime for sensitive crops"),
		"alkaline": _("Alkaline soil: avoid lime; watch for trace element shortages"),
	}.get(advice, "")


def fertiliser_options(soil_test: str) -> list:
	"""How much of each fertiliser in the catalogue would cover the soil test's nutrient needs."""
	doc = frappe.get_doc("Agri Soil Test", soil_test)
	out = []
	for product in frappe.get_all(
		"Agri Input",
		filters={"input_type": "Fertiliser", "is_active": 1},
		fields=["name", "n_percent", "p_percent", "k_percent", "unit", "valuation_rate"],
	):
		for nutrient, need, pct in (
			("N", doc.n_needed, product.n_percent),
			("P2O5", doc.p_needed, product.p_percent),
			("K2O", doc.k_needed, product.k_percent),
		):
			if flt(need) > 0 and flt(pct) > 0:
				amount = calc.product_amount(need, pct)
				out.append(
					{
						"input": product.name,
						"nutrient": nutrient,
						"per_area": amount,
						"cost_per_area": calc.money(amount * flt(product.valuation_rate)),
					}
				)
	return sorted(out, key=lambda r: (r["nutrient"], r["per_area"]))
