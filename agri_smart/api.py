"""Desk endpoints for the forms and the Farm Map, Field Planner and Herd Board pages. Every call checks the
user's role and that they are on the farm's team (see utils/permissions.py)."""

import frappe
from frappe import _
from frappe.utils import flt

from agri_smart.utils import crops, dashboard, livestock, stock, weather
from agri_smart.utils.permissions import require_farm_access, require_role


def _doc(doctype: str, name: str, ptype: str = "write"):
	doc = frappe.get_doc(doctype, name)
	doc.check_permission(ptype)
	return doc


# ---------------------------------------------------------------- pages


@frappe.whitelist()
def farms():
	return dashboard.farms()


@frappe.whitelist()
def farm_map(farm: str):
	return dashboard.farm_map(farm)


@frappe.whitelist()
def planner(farm: str, start: str | None = None, assigned_to: str | None = None):
	return dashboard.planner(farm, start, assigned_to)


@frappe.whitelist()
def task_detail(task: str):
	return dashboard.task_detail(task)


@frappe.whitelist()
def herd_board(farm: str):
	return dashboard.herd_board(farm)


# ---------------------------------------------------------------- weather


@frappe.whitelist()
def fetch_weather(farm: str):
	require_role("Agri Agronomist", "Agri Livestock Officer")
	require_farm_access(farm)
	saved = weather.fetch_farm(farm, raise_errors=True)
	alerts = weather.raise_alerts(farm)
	for cycle in frappe.get_all(
		"Agri Crop Cycle", filters={"farm": farm, "status": ("in", crops.ACTIVE)}, pluck="name"
	):
		crops.refresh_cycle(cycle)
	return {"days": saved, "alerts": len(alerts)}


@frappe.whitelist()
def backfill_weather(farm: str, start: str, end: str | None = None):
	require_role("Agri Agronomist")
	require_farm_access(farm)
	saved = weather.backfill(farm, start, end)
	for cycle in frappe.get_all(
		"Agri Crop Cycle", filters={"farm": farm, "status": ("in", crops.ACTIVE)}, pluck="name"
	):
		crops.refresh_cycle(cycle)
	return {"days": saved}


@frappe.whitelist()
def acknowledge_alert(alert: str):
	doc = _doc("Agri Weather Alert", alert)
	doc.db_set({"status": "Acknowledged", "acknowledged_by": frappe.session.user})
	return True


# ---------------------------------------------------------------- crop cycles and tasks


@frappe.whitelist()
def generate_tasks(cycle: str):
	_doc("Agri Crop Cycle", cycle)
	return crops.generate_tasks(cycle)


@frappe.whitelist()
def refresh_cycle(cycle: str):
	_doc("Agri Crop Cycle", cycle, "read")
	crops.refresh_cycle(cycle)
	return True


@frappe.whitelist()
def close_cycle(cycle: str, status: str, reason: str | None = None):
	require_role("Agri Agronomist")
	return crops.set_cycle_status(cycle, status, reason).status


@frappe.whitelist()
def phi_status(cycle: str, harvest_date: str):
	_doc("Agri Crop Cycle", cycle, "read")
	return crops.phi_blockers(cycle, harvest_date)


@frappe.whitelist()
def complete_task(
	task: str,
	done_on: str | None = None,
	resources: str | list | None = None,
	inputs: str | list | None = None,
	notes: str | None = None,
):
	resources = frappe.parse_json(resources) if isinstance(resources, str) else resources
	inputs = frappe.parse_json(inputs) if isinstance(inputs, str) else inputs
	return crops.complete_task(task, done_on, resources, inputs, notes).status


@frappe.whitelist()
def reschedule_task(task: str, planned_date: str):
	return str(crops.reschedule_task(task, planned_date).planned_date)


@frappe.whitelist()
def set_task_status(task: str, status: str, notes: str | None = None):
	return crops.set_task_status(task, status, notes).status


@frappe.whitelist()
def task_warnings(task: str):
	return crops.task_warnings(_doc("Agri Task", task, "read"))


@frappe.whitelist()
def scouting_task(scouting: str):
	"""A follow-up task for a scouting finding (spray, remove, re-check)."""
	doc = _doc("Agri Scouting", scouting)
	if doc.follow_up_task:
		return doc.follow_up_task
	task = frappe.get_doc(
		{
			"doctype": "Agri Task",
			"title": _("Deal with {0}").format(doc.issue),
			"task_type": "Spraying" if doc.issue_type in ("Pest", "Disease", "Weed") else "Scouting",
			"priority": "High" if doc.severity in ("High", "Critical") else "Medium",
			"farm": doc.farm,
			"plot": doc.plot,
			"crop_cycle": doc.crop_cycle,
			"planned_date": frappe.utils.nowdate(),
			"instructions": doc.recommendation,
		}
	)
	task.insert()
	doc.db_set({"follow_up_task": task.name, "status": "Action Planned"})
	return task.name


@frappe.whitelist()
def fertiliser_options(soil_test: str):
	_doc("Agri Soil Test", soil_test, "read")
	return crops.fertiliser_options(soil_test)


@frappe.whitelist()
def input_balance(farm: str, input: str):
	require_farm_access(farm)
	balance = stock.input_balance(farm, input)
	return {
		"qty": balance.qty,
		"rate": balance.rate,
		"unit": frappe.get_cached_value("Agri Input", input, "unit"),
	}


# ---------------------------------------------------------------- livestock


@frappe.whitelist()
def milking_sheet(herd: str, milk_date: str, session: str):
	herd_doc = _doc("Agri Herd", herd, "read")
	require_farm_access(herd_doc.farm)
	return livestock.milking_sheet(herd, milk_date, session)


@frappe.whitelist()
def save_milking(herd: str, milk_date: str, session: str, rows: str | list):
	herd_doc = _doc("Agri Herd", herd, "read")
	require_farm_access(herd_doc.farm)
	rows = frappe.parse_json(rows) if isinstance(rows, str) else rows
	return livestock.save_milking(herd, milk_date, session, rows)


@frappe.whitelist()
def weigh_animals(weigh_date: str, rows: str | list):
	"""Quick weighing from the Herd Board: one Agri Weight Record per animal."""
	rows = frappe.parse_json(rows) if isinstance(rows, str) else rows
	saved = 0
	for row in rows:
		if flt(row.get("weight")) > 0:
			frappe.get_doc(
				{
					"doctype": "Agri Weight Record",
					"animal": row["animal"],
					"weigh_date": weigh_date,
					"weight": flt(row["weight"]),
				}
			).insert()
			saved += 1
	return saved


# ---------------------------------------------------------------- sample data


@frappe.whitelist()
def load_sample_data():
	require_role()
	from agri_smart.utils import demo

	return demo.load()
