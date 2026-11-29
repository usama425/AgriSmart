# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

"""Field work by kind: tasks planned and done, on time or late, skipped or overdue, and the hours they took."""

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, getdate, nowdate

from agri_smart.utils.permissions import farm_condition


def execute(filters=None):
	filters = frappe._dict(filters or {})
	filters.from_date = getdate(filters.from_date or add_days(nowdate(), -90))
	filters.to_date = getdate(filters.to_date or nowdate())
	farm = "and t.farm = %(farm)s" if filters.farm else ""
	rows = frappe.db.sql(
		f"""select t.task_type,
			count(*) as planned,
			sum(case when t.status = 'Done' then 1 else 0 end) as done,
			sum(case when t.status = 'Done' and t.completed_on <= coalesce(t.due_date, t.planned_date) then 1 else 0 end) as on_time,
			sum(case when t.status = 'Skipped' then 1 else 0 end) as skipped,
			sum(case when t.status in ('Open', 'In Progress') and coalesce(t.due_date, t.planned_date) < %(today)s then 1 else 0 end) as overdue
		from `tabAgri Task` t
		where t.planned_date between %(from_date)s and %(to_date)s {farm}{farm_condition("t.farm")}
		group by t.task_type order by planned desc""",
		{**filters, "today": getdate(nowdate())},
		as_dict=True,
	)
	hours = dict(
		frappe.db.sql(
			f"""select w.activity, sum(w.hours) from `tabAgri Work Log` w
			where w.work_date between %(from_date)s and %(to_date)s and w.resource_type = 'Worker'
			{"and w.farm = %(farm)s" if filters.farm else ""}{farm_condition("w.farm")}
			group by w.activity""",
			filters,
		)
	)
	for row in rows:
		row.late = cint(row.done) - cint(row.on_time)
		row.on_time_pct = round(100 * cint(row.on_time) / cint(row.done), 1) if cint(row.done) else None
		row.hours = flt(hours.get(row.task_type))
	columns = [
		{"label": _("Kind of Work"), "fieldname": "task_type", "fieldtype": "Data", "width": 150},
		{"label": _("Planned"), "fieldname": "planned", "fieldtype": "Int", "width": 80},
		{"label": _("Done"), "fieldname": "done", "fieldtype": "Int", "width": 70},
		{"label": _("On Time"), "fieldname": "on_time", "fieldtype": "Int", "width": 80},
		{"label": _("Late"), "fieldname": "late", "fieldtype": "Int", "width": 70},
		{"label": _("On Time (%)"), "fieldname": "on_time_pct", "fieldtype": "Percent", "width": 100},
		{"label": _("Skipped"), "fieldname": "skipped", "fieldtype": "Int", "width": 80},
		{"label": _("Overdue Now"), "fieldname": "overdue", "fieldtype": "Int", "width": 100},
		{
			"label": _("Labour Hours"),
			"fieldname": "hours",
			"fieldtype": "Float",
			"precision": 1,
			"width": 110,
		},
	]
	chart = (
		{
			"data": {
				"labels": [r.task_type for r in rows],
				"datasets": [
					{"name": _("On Time"), "values": [cint(r.on_time) for r in rows]},
					{"name": _("Late"), "values": [r.late for r in rows]},
					{"name": _("Overdue"), "values": [cint(r.overdue) for r in rows]},
				],
			},
			"type": "bar",
			"barOptions": {"stacked": 1},
			"colors": ["#16a34a", "#f59e0b", "#dc2626"],
		}
		if rows
		else None
	)
	return columns, rows, None, chart
