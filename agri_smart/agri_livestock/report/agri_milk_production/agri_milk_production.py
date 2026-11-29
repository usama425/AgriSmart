# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

"""Milk per day by herd: litres kept and discarded (withdrawal), cows milked and average fat."""

import frappe
from frappe import _
from frappe.utils import add_days, getdate, nowdate

from agri_smart.utils.permissions import farm_condition


def execute(filters=None):
	filters = frappe._dict(filters or {})
	filters.from_date = getdate(filters.from_date or add_days(nowdate(), -30))
	filters.to_date = getdate(filters.to_date or nowdate())
	conditions = ["m.milk_date between %(from_date)s and %(to_date)s"]
	if filters.farm:
		conditions.append("m.farm = %(farm)s")
	if filters.herd:
		conditions.append("m.herd = %(herd)s")
	data = frappe.db.sql(
		f"""select m.milk_date, m.herd,
			sum(case when m.discarded = 0 then m.litres else 0 end) as kept,
			sum(case when m.discarded = 1 then m.litres else 0 end) as discarded,
			count(distinct m.animal) as cows, avg(nullif(m.fat, 0)) as fat
		from `tabAgri Milk Record` m where {" and ".join(conditions)}{farm_condition("m.farm")}
		group by m.milk_date, m.herd order by m.milk_date, m.herd""",
		filters,
		as_dict=True,
	)
	for row in data:
		row.per_cow = round(row.kept / row.cows, 1) if row.cows else None
	columns = [
		{"label": _("Date"), "fieldname": "milk_date", "fieldtype": "Date", "width": 100},
		{"label": _("Herd"), "fieldname": "herd", "fieldtype": "Link", "options": "Agri Herd", "width": 150},
		{"label": _("Litres Kept"), "fieldname": "kept", "fieldtype": "Float", "precision": 1, "width": 110},
		{
			"label": _("Litres Discarded"),
			"fieldname": "discarded",
			"fieldtype": "Float",
			"precision": 1,
			"width": 120,
		},
		{"label": _("Animals Milked"), "fieldname": "cows", "fieldtype": "Int", "width": 110},
		{
			"label": _("Litres per Animal"),
			"fieldname": "per_cow",
			"fieldtype": "Float",
			"precision": 1,
			"width": 120,
		},
		{"label": _("Fat (%)"), "fieldname": "fat", "fieldtype": "Float", "precision": 2, "width": 80},
	]
	days = sorted({str(r.milk_date) for r in data})
	chart = (
		{
			"data": {
				"labels": days,
				"datasets": [
					{
						"name": _("Kept"),
						"values": [sum(r.kept for r in data if str(r.milk_date) == d) for d in days],
					},
					{
						"name": _("Discarded"),
						"values": [sum(r.discarded for r in data if str(r.milk_date) == d) for d in days],
					},
				],
			},
			"type": "bar",
			"barOptions": {"stacked": 1},
			"colors": ["#0891b2", "#dc2626"],
		}
		if data
		else None
	)
	return columns, data, None, chart
