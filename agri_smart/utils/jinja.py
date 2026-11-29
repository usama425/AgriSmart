"""Helpers for print formats, emails and the traceability page (registered as Jinja methods in hooks.py)."""

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, get_url, getdate, money_in_words, nowdate

from agri_smart.utils import calculations as calc
from agri_smart.utils import qr
from agri_smart.utils.settings import area_label, business_name, currency, get_settings


def agri_business() -> frappe._dict:
	settings = get_settings()
	return frappe._dict(
		name=business_name(),
		logo=settings.logo,
		certifications=settings.certifications,
		area=area_label(),
		currency=currency(),
		trace=cint(settings.public_trace),
	)


def agri_area() -> str:
	return area_label()


def agri_farm(farm: str) -> frappe._dict:
	doc = frappe.get_cached_doc("Agri Farm", farm)
	return frappe._dict(
		name=doc.farm_name,
		code=doc.farm_code,
		region=doc.region,
		country=doc.country,
		certifications=doc.certifications or get_settings().certifications,
		manager=frappe.utils.get_fullname(doc.manager) if doc.manager else None,
		address=doc.address,
	)


def agri_qr(text: str, scale: int = 5) -> str:
	return qr.data_uri(text, scale)


def agri_trace_url(lot_code: str) -> str:
	return get_url(f"/trace?lot={lot_code}")


def agri_money_words(amount, currency_code=None) -> str:
	return money_in_words(flt(amount), currency_code or currency())


def agri_fertiliser_options(soil_test: str) -> list:
	from agri_smart.utils import crops

	return crops.fertiliser_options(soil_test)


def agri_cycle_report(cycle: str) -> frappe._dict:
	"""Everything a crop cycle report shows: stages, inputs, harvests, tasks and weather."""
	doc = frappe.get_doc("Agri Crop Cycle", cycle)
	stages = (
		frappe.get_all(
			"Agri Plan Stage",
			filters={"parent": doc.plan, "parenttype": "Agri Crop Plan"},
			fields=["stage_name", "start_day", "end_day"],
			order_by="idx asc",
		)
		if doc.plan
		else []
	)
	for s in stages:
		s.starts = add_days(doc.sowing_date, cint(s.start_day))
		s.ends = add_days(doc.sowing_date, cint(s.end_day))
	applications = frappe.get_all(
		"Agri Input Application",
		filters={"crop_cycle": cycle, "docstatus": 1},
		fields=[
			"application_time",
			"input",
			"input_type",
			"quantity",
			"unit",
			"rate_per_area",
			"phi_until",
			"cost",
		],
		order_by="application_time asc",
	)
	harvests = frappe.get_all(
		"Agri Harvest",
		filters={"crop_cycle": cycle, "docstatus": 1},
		fields=["harvest_date", "lot_code", "quantity", "unit", "grade", "phi_ok"],
		order_by="harvest_date asc",
	)
	tasks = dict(
		frappe.db.sql(
			"select status, count(*) from `tabAgri Task` where crop_cycle = %s group by status", cycle
		)
	)
	end = getdate(doc.completed_on or nowdate())
	rain = frappe.db.sql(
		"""select sum(precipitation), sum(et0) from `tabAgri Weather Log`
		where farm = %s and is_forecast = 0 and weather_date between %s and %s""",
		(doc.farm, doc.sowing_date, end),
	)[0]
	nutrients = frappe.db.sql(
		"""select sum(n_applied), sum(p_applied), sum(k_applied) from `tabAgri Input Application`
		where crop_cycle = %s and docstatus = 1""",
		cycle,
	)[0]
	return frappe._dict(
		stages=stages,
		applications=applications,
		harvests=harvests,
		tasks_done=cint(tasks.get("Done")),
		tasks_open=cint(tasks.get("Open")) + cint(tasks.get("In Progress")),
		rain=int(calc.rnd(rain[0], 0)),
		et0=int(calc.rnd(rain[1], 0)),
		n=calc.rnd(nutrients[0], 1),
		p=calc.rnd(nutrients[1], 1),
		k=calc.rnd(nutrients[2], 1),
	)


def agri_animal_history(animal: str) -> frappe._dict:
	health = frappe.get_all(
		"Agri Health Event",
		filters={"docstatus": 1, "animal": animal},
		fields=[
			"event_date",
			"event_type",
			"condition",
			"input",
			"dose",
			"withdrawal_milk_until",
			"withdrawal_meat_until",
		],
		order_by="event_date desc",
		limit=20,
	)
	breeding = frappe.get_all(
		"Agri Breeding Event",
		filters={"animal": animal},
		fields=["event_date", "event_type", "sire", "result", "expected_due", "offspring"],
		order_by="event_date desc",
		limit=20,
	)
	weights = frappe.get_all(
		"Agri Weight Record",
		filters={"animal": animal},
		fields=["weigh_date", "weight", "adg", "body_condition"],
		order_by="weigh_date desc",
		limit=12,
	)
	offspring = frappe.get_all(
		"Agri Animal",
		filters={"dam": animal},
		fields=["name", "sex", "date_of_birth", "status"],
		order_by="date_of_birth desc",
	)
	births = [b.event_date for b in breeding if b.event_type == "Birth"]
	return frappe._dict(
		health=health,
		breeding=breeding,
		weights=weights,
		offspring=offspring,
		calving_interval=calc.calving_interval(births),
		age=calc.age_months(frappe.db.get_value("Agri Animal", animal, "date_of_birth"), nowdate()),
	)


def agri_task_card(task: str) -> frappe._dict:
	"""What a job card shows besides the task: the plot, the inputs' safety notes and warnings."""
	from agri_smart.utils import crops, weather

	doc = frappe.get_doc("Agri Task", task)
	plot = (
		frappe.db.get_value(
			"Agri Plot", doc.plot, ["plot_name", "area", "current_crop", "soil_type"], as_dict=True
		)
		if doc.plot
		else None
	)
	inputs = []
	for row in doc.inputs:
		product = frappe.get_cached_doc("Agri Input", row.input)
		inputs.append(
			frappe._dict(
				input=row.input,
				planned_qty=row.planned_qty,
				unit=product.unit,
				phi=cint(product.phi_days),
				rei=cint(product.rei_hours),
				safety=product.safety_notes,
			)
		)
	return frappe._dict(
		plot=plot,
		inputs=inputs,
		warnings=crops.task_warnings(doc),
		weather=weather.day_weather(doc.farm, doc.planned_date),
	)
