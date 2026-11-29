# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

"""What each farm holds of each input: quantity, value, average cost, and whether it is below the reorder level."""

import frappe
from frappe import _
from frappe.utils import flt

from agri_smart.utils.permissions import farm_condition


def execute(filters=None):
	filters = frappe._dict(filters or {})
	conditions = ["e.item_type = 'Input'"]
	if filters.farm:
		conditions.append("e.farm = %(farm)s")
	if filters.input_type:
		conditions.append("i.input_type = %(input_type)s")
	data = frappe.db.sql(
		f"""select e.farm, e.input, i.input_type, i.unit, i.reorder_level, e.balance_qty, e.balance_value
		from `tabAgri Stock Entry` e
		inner join (select farm, input, max(name) as last from `tabAgri Stock Entry` where item_type = 'Input' group by farm, input) x
			on x.last = e.name
		inner join `tabAgri Input` i on i.name = e.input
		where {" and ".join(conditions)}{farm_condition("e.farm")}
		order by e.farm, i.input_type, e.input""",
		filters,
		as_dict=True,
	)
	last_purchase = dict(
		frappe.db.sql(
			"""select it.input, max(p.purchase_date) from `tabAgri Input Purchase Item` it
			inner join `tabAgri Input Purchase` p on p.name = it.parent where p.docstatus = 1 group by it.input"""
		)
	)
	for row in data:
		row.rate = round(flt(row.balance_value) / flt(row.balance_qty), 2) if flt(row.balance_qty) > 0 else 0
		row.reorder = 1 if flt(row.reorder_level) and flt(row.balance_qty) < flt(row.reorder_level) else 0
		row.last_purchase = last_purchase.get(row.input)
	if filters.below_reorder:
		data = [r for r in data if r.reorder]
	columns = [
		{"label": _("Farm"), "fieldname": "farm", "fieldtype": "Link", "options": "Agri Farm", "width": 150},
		{
			"label": _("Input"),
			"fieldname": "input",
			"fieldtype": "Link",
			"options": "Agri Input",
			"width": 180,
		},
		{"label": _("Kind"), "fieldname": "input_type", "fieldtype": "Data", "width": 110},
		{
			"label": _("In Stock"),
			"fieldname": "balance_qty",
			"fieldtype": "Float",
			"precision": 2,
			"width": 100,
		},
		{"label": _("Unit"), "fieldname": "unit", "fieldtype": "Data", "width": 50},
		{"label": _("Average Cost"), "fieldname": "rate", "fieldtype": "Currency", "width": 100},
		{"label": _("Value"), "fieldname": "balance_value", "fieldtype": "Currency", "width": 110},
		{
			"label": _("Reorder Below"),
			"fieldname": "reorder_level",
			"fieldtype": "Float",
			"precision": 2,
			"width": 110,
		},
		{"label": _("Reorder Now"), "fieldname": "reorder", "fieldtype": "Check", "width": 100},
		{"label": _("Last Bought"), "fieldname": "last_purchase", "fieldtype": "Date", "width": 100},
	]
	summary = [
		{
			"label": _("Stock Value"),
			"value": sum(flt(r.balance_value) for r in data),
			"datatype": "Currency",
			"indicator": "Blue",
		},
		{"label": _("To Reorder"), "value": sum(r.reorder for r in data), "indicator": "Red"},
	]
	return columns, data, None, None, summary
