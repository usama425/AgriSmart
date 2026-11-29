"""Data for the desk pages: the Farm Map, the Field Planner and the Herd Board."""

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, getdate, nowdate

from agri_smart.utils import calculations as calc
from agri_smart.utils import crops, livestock, weather
from agri_smart.utils.permissions import require_farm_access, sees_all_farms, team_farms
from agri_smart.utils.settings import area_label

SEVERITY = {"Low": 1, "Medium": 2, "High": 3, "Critical": 4}


def farms() -> list:
	filters = {"is_active": 1}
	if not sees_all_farms():
		filters["name"] = ("in", team_farms() or [""])
	return frappe.get_all(
		"Agri Farm", filters=filters, fields=["name", "farm_code", "region"], order_by="name asc"
	)


def farm_map(farm: str) -> dict:
	require_farm_access(farm)
	doc = frappe.get_doc("Agri Farm", farm)
	today = getdate(nowdate())
	plots = frappe.get_all(
		"Agri Plot",
		filters={"farm": farm, "is_active": 1},
		fields=[
			"name",
			"plot_name",
			"land_use",
			"status",
			"area",
			"boundary",
			"current_cycle",
			"current_crop",
			"reentry_until",
			"irrigation",
			"soil_type",
		],
		order_by="plot_name asc",
	)
	cycles = {
		c.name: c
		for c in frappe.get_all(
			"Agri Crop Cycle",
			filters={"farm": farm, "status": ("in", crops.ACTIVE)},
			fields=[
				"name",
				"crop",
				"variety",
				"status",
				"sowing_date",
				"expected_harvest",
				"current_stage",
				"days_since_sowing",
				"gdd",
				"gdd_target",
				"water_deficit",
				"irrigation_advice",
				"phi_clear_date",
				"area",
			],
		)
	}
	colors = {c.name: c.color for c in frappe.get_all("Agri Crop", fields=["name", "color"])}
	open_tasks = dict(
		frappe.db.sql(
			"""select plot, count(*) from `tabAgri Task` where farm = %s and status in ('Open', 'In Progress')
			and planned_date <= %s group by plot""",
			(farm, add_days(today, 7)),
		)
	)
	issues = {}
	for s in frappe.get_all(
		"Agri Scouting",
		filters={"farm": farm, "status": ("!=", "Resolved")},
		fields=["plot", "issue", "severity"],
	):
		issues.setdefault(s.plot, []).append(s)
	for p in plots:
		p.cycle = cycles.get(p.current_cycle)
		p.color = colors.get(p.current_crop) or ("#a3a3a3" if p.status != "Planted" else "#16a34a")
		p.open_tasks = cint(open_tasks.get(p.name))
		p.issues = issues.get(p.name, [])
		p.worst = max((SEVERITY.get(i.severity, 0) for i in p.issues), default=0)
	animals = frappe.db.count("Agri Animal", {"farm": farm, "status": "Active"})
	group_heads = frappe.db.sql(
		"select sum(head_count) from `tabAgri Herd` where farm = %s and managed_as = 'Group' and is_active = 1",
		farm,
	)[0][0]
	milk = frappe.db.sql("select sum(milk_7d) from `tabAgri Herd` where farm = %s", farm)[0][0]
	tasks_today = frappe.db.count(
		"Agri Task", {"farm": farm, "status": ("in", ("Open", "In Progress")), "planned_date": today}
	)
	overdue = frappe.db.count(
		"Agri Task", {"farm": farm, "status": ("in", ("Open", "In Progress")), "planned_date": ("<", today)}
	)
	point = weather.coordinates(doc)
	return {
		"farm": {
			"name": doc.name,
			"location": doc.location,
			"latitude": point[0] if point else None,
			"longitude": point[1] if point else None,
			"weather_status": doc.weather_status,
			"last_weather_fetch": doc.last_weather_fetch,
			"total_area": flt(doc.total_area),
		},
		"area_label": area_label(),
		"plots": plots,
		"forecast": weather.logs(farm, add_days(today, -3), add_days(today, 6)),
		"alerts": frappe.get_all(
			"Agri Weather Alert",
			filters={"farm": farm, "status": "Active"},
			fields=["name", "alert_type", "alert_date", "message"],
			order_by="alert_date asc",
		),
		"kpis": {
			"planted": calc.rnd(sum(flt(c.area) for c in cycles.values()), 2),
			"cycles": len(cycles),
			"tasks_today": tasks_today,
			"overdue": overdue,
			"animals": animals + cint(group_heads),
			"milk": calc.rnd(milk, 1),
			"issues": sum(len(v) for v in issues.values()),
		},
	}


def planner(farm: str, start=None, assigned_to: str | None = None) -> dict:
	"""One week of a farm's tasks by plot and day, plus overdue ones, with warnings for each."""
	require_farm_access(farm)
	today = getdate(nowdate())
	start = getdate(start) if start else getdate(add_days(today, -today.weekday()))
	end = add_days(start, 6)
	filters = [["farm", "=", farm], ["status", "in", ("Open", "In Progress", "Done", "Skipped")]]
	if assigned_to:
		filters.append(["assigned_to", "=", assigned_to])
	tasks = frappe.get_all(
		"Agri Task",
		filters=[*filters, ["planned_date", "between", (start, end)]],
		fields=[
			"name",
			"title",
			"task_type",
			"status",
			"priority",
			"plot",
			"crop_cycle",
			"herd",
			"planned_date",
			"due_date",
			"assigned_to",
		],
		order_by="planned_date asc, priority desc",
	)
	overdue = frappe.get_all(
		"Agri Task",
		filters=[["farm", "=", farm], ["status", "in", ("Open", "In Progress")], ["planned_date", "<", start]]
		+ ([["assigned_to", "=", assigned_to]] if assigned_to else []),
		fields=[
			"name",
			"title",
			"task_type",
			"status",
			"priority",
			"plot",
			"crop_cycle",
			"herd",
			"planned_date",
			"due_date",
			"assigned_to",
		],
		order_by="planned_date asc",
		limit=50,
	)
	for t in tasks + overdue:
		t.warnings = (
			crops.task_warnings(frappe._dict(t, doctype="Agri Task", farm=farm))
			if t.status in ("Open", "In Progress")
			else []
		)
		t.planned_date = str(t.planned_date)
	plots = frappe.get_all(
		"Agri Plot",
		filters={"farm": farm, "is_active": 1},
		fields=["name", "plot_name", "current_crop", "status"],
		order_by="plot_name asc",
	)
	return {
		"start": str(start),
		"end": str(end),
		"days": [str(add_days(start, i)) for i in range(7)],
		"plots": plots,
		"tasks": tasks,
		"overdue": overdue,
		"forecast": {str(r.weather_date): r for r in weather.logs(farm, start, end)},
		"workers": frappe.get_all(
			"Agri Worker",
			filters={"farm": farm, "is_active": 1},
			fields=["name", "worker_name"],
			order_by="worker_name asc",
		),
		"equipment": frappe.get_all(
			"Agri Equipment",
			filters={"farm": farm, "status": ("!=", "Retired")},
			fields=["name", "equipment_type"],
			order_by="name asc",
		),
	}


def task_detail(task: str) -> dict:
	"""What the completion dialog needs: planned resources and inputs."""
	doc = frappe.get_doc("Agri Task", task)
	doc.check_permission("read")
	return {
		"name": doc.name,
		"title": doc.title,
		"status": doc.status,
		"plot": doc.plot,
		"planned_date": str(doc.planned_date),
		"resources": [
			{
				"resource_type": r.resource_type,
				"worker": r.worker,
				"equipment": r.equipment,
				"hours": r.planned_hours,
			}
			for r in doc.resources
		],
		"inputs": [{"input": r.input, "unit": r.unit, "qty": r.planned_qty} for r in doc.inputs],
		"warnings": crops.task_warnings(doc),
	}


def herd_board(farm: str) -> dict:
	require_farm_access(farm)
	herds = frappe.get_all(
		"Agri Herd",
		filters={"farm": farm, "is_active": 1},
		fields=[
			"name",
			"species",
			"purpose",
			"managed_as",
			"head_count",
			"average_weight",
			"milk_7d",
			"under_withdrawal",
		],
		order_by="name asc",
	)
	recent = frappe.get_all(
		"Agri Health Event",
		filters={"farm": farm, "docstatus": 1},
		fields=["name", "event_date", "event_type", "animal", "herd", "condition"],
		order_by="event_date desc",
		limit=10,
	)
	return {"herds": herds, "due": livestock.due_list(farm), "recent": recent}
