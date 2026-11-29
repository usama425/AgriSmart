"""Emails to the farm team (templates in templates/emails): the morning briefing, weather alerts, serious
scouting findings, task assignments and low input stock. Nothing is sent without a default outgoing email
account."""

import frappe
from frappe import _
from frappe.utils import add_days, get_url, getdate, nowdate

from agri_smart.utils import notify
from agri_smart.utils.jinja import agri_business


def _send(recipients, subject, template, args, reference=(None, None)):
	return notify.send_email(
		recipients, subject, template, {"business": agri_business(), **args}, reference=reference
	)


def briefing_data(farm: str) -> dict:
	from agri_smart.utils import livestock, weather

	today = getdate(nowdate())
	tasks = frappe.get_all(
		"Agri Task",
		filters={"farm": farm, "status": ("in", ("Open", "In Progress")), "planned_date": ("<=", today)},
		fields=["name", "title", "task_type", "plot", "planned_date", "priority", "assigned_to"],
		order_by="planned_date asc, priority desc",
		limit=40,
	)
	return {
		"farm": farm,
		"today": today,
		"tasks_today": [t for t in tasks if getdate(t.planned_date) == today],
		"overdue": [t for t in tasks if getdate(t.planned_date) < today],
		"weather": weather.logs(farm, today, add_days(today, 1)),
		"alerts": frappe.get_all(
			"Agri Weather Alert",
			filters={"farm": farm, "status": "Active", "alert_date": (">=", today)},
			fields=["alert_type", "alert_date", "message"],
			order_by="alert_date asc",
		),
		"scouting": frappe.get_all(
			"Agri Scouting",
			filters={"farm": farm, "status": "Open", "severity": ("in", ("High", "Critical"))},
			fields=["name", "plot", "issue", "severity", "scouting_date"],
			order_by="scouting_date desc",
			limit=10,
		),
		"due": livestock.due_list(farm, 7),
		"link": get_url("/desk/agri-farm-map?farm=" + farm),
	}


def morning_briefing(farm: str) -> bool:
	recipients = notify.farm_team(farm, ("Manager",))
	if not recipients or not notify.can_send_email():
		return False
	data = briefing_data(farm)
	nothing = not (
		data["tasks_today"]
		or data["overdue"]
		or data["alerts"]
		or data["scouting"]
		or any(data["due"].values())
	)
	if nothing:
		return False
	return _send(
		recipients,
		_("{0}: today on the farm").format(farm),
		"agri_morning_briefing",
		data,
		("Agri Farm", farm),
	)


def weather_alerts(farm: str, alerts: list[str]):
	recipients = notify.farm_team(farm, ("Manager", "Agronomist", "Livestock Officer"))
	rows = frappe.get_all(
		"Agri Weather Alert",
		filters={"name": ("in", alerts)},
		fields=["alert_type", "alert_date", "message"],
		order_by="alert_date asc",
	)
	_send(
		recipients,
		_("Weather alert for {0}: {1}").format(farm, ", ".join(sorted({_(r.alert_type) for r in rows}))),
		"agri_weather_alert",
		{"farm": farm, "alerts": rows, "link": get_url("/desk/agri-farm-map?farm=" + farm)},
		("Agri Farm", farm),
	)


def scouting_alert(doc):
	recipients = notify.farm_team(doc.farm, ("Manager", "Agronomist"))
	_send(
		recipients,
		_("{0} {1} on {2}").format(_(doc.severity), doc.issue, doc.plot),
		"agri_scouting_alert",
		{"doc": doc, "link": get_url(f"/desk/agri-scouting/{doc.name}")},
		("Agri Scouting", doc.name),
	)


def task_assigned(doc):
	if not doc.assigned_to:
		return
	_send(
		[doc.assigned_to],
		_("New task: {0} ({1})").format(doc.title, frappe.format(doc.planned_date, "Date")),
		"agri_task_assigned",
		{"doc": doc, "link": get_url(f"/desk/agri-task/{doc.name}")},
		("Agri Task", doc.name),
	)


def low_stock(rows: list):
	if not rows:
		return
	recipients = notify.users_with_role("Agri Manager", "Agri Accounts")
	_send(
		recipients,
		_("{0} inputs are running low").format(len(rows)),
		"agri_low_stock",
		{"rows": rows, "link": get_url("/desk/agri-input")},
	)
