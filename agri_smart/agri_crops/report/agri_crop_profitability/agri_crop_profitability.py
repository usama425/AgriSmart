# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

"""Each crop cycle's yield, costs, sales and profit, in total and per area unit."""

import frappe
from frappe import _
from frappe.utils import flt

from agri_smart.utils.permissions import farm_condition
from agri_smart.utils.settings import area_label


def execute(filters=None):
	filters = frappe._dict(filters or {})
	conditions = ["c.status != 'Planned'"]
	for field in ("farm", "crop", "season", "status"):
		if filters.get(field):
			conditions.append(f"c.{field} = %({field})s")
	if filters.from_date:
		conditions.append("c.sowing_date >= %(from_date)s")
	if filters.to_date:
		conditions.append("c.sowing_date <= %(to_date)s")
	data = frappe.db.sql(
		f"""select c.name as crop_cycle, c.farm, c.plot, c.crop, c.variety, c.season, c.status, c.sowing_date, c.area,
			c.actual_yield, c.yield_unit, c.yield_per_area, c.revenue, c.input_cost, c.labour_cost, c.machinery_cost,
			c.other_cost, c.total_cost, c.cost_per_area, c.cost_per_unit, c.profit, c.profit_per_area
		from `tabAgri Crop Cycle` c where {" and ".join(conditions)}{farm_condition("c.farm")}
		order by c.sowing_date desc""",
		filters,
		as_dict=True,
	)
	for row in data:
		row.margin = round(100 * flt(row.profit) / flt(row.revenue), 1) if flt(row.revenue) else None
	unit = area_label()
	columns = [
		{
			"label": _("Crop Cycle"),
			"fieldname": "crop_cycle",
			"fieldtype": "Link",
			"options": "Agri Crop Cycle",
			"width": 120,
		},
		{"label": _("Plot"), "fieldname": "plot", "fieldtype": "Link", "options": "Agri Plot", "width": 160},
		{"label": _("Crop"), "fieldname": "crop", "fieldtype": "Link", "options": "Agri Crop", "width": 90},
		{"label": _("Season"), "fieldname": "season", "fieldtype": "Data", "width": 110},
		{"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 90},
		{
			"label": _("Area ({0})").format(unit),
			"fieldname": "area",
			"fieldtype": "Float",
			"precision": 2,
			"width": 80,
		},
		{
			"label": _("Harvested"),
			"fieldname": "actual_yield",
			"fieldtype": "Float",
			"precision": 0,
			"width": 95,
		},
		{"label": _("Unit"), "fieldname": "yield_unit", "fieldtype": "Data", "width": 50},
		{
			"label": _("Yield / {0}").format(unit),
			"fieldname": "yield_per_area",
			"fieldtype": "Float",
			"precision": 0,
			"width": 95,
		},
		{"label": _("Sales"), "fieldname": "revenue", "fieldtype": "Currency", "width": 110},
		{"label": _("Inputs"), "fieldname": "input_cost", "fieldtype": "Currency", "width": 100},
		{"label": _("Labour"), "fieldname": "labour_cost", "fieldtype": "Currency", "width": 100},
		{"label": _("Machinery"), "fieldname": "machinery_cost", "fieldtype": "Currency", "width": 100},
		{"label": _("Other"), "fieldname": "other_cost", "fieldtype": "Currency", "width": 100},
		{"label": _("Total Cost"), "fieldname": "total_cost", "fieldtype": "Currency", "width": 110},
		{
			"label": _("Cost / {0}").format(unit),
			"fieldname": "cost_per_area",
			"fieldtype": "Currency",
			"width": 100,
		},
		{"label": _("Cost / Unit"), "fieldname": "cost_per_unit", "fieldtype": "Currency", "width": 90},
		{"label": _("Profit"), "fieldname": "profit", "fieldtype": "Currency", "width": 110},
		{
			"label": _("Profit / {0}").format(unit),
			"fieldname": "profit_per_area",
			"fieldtype": "Currency",
			"width": 110,
		},
		{"label": _("Margin"), "fieldname": "margin", "fieldtype": "Percent", "width": 80},
	]
	chart = (
		{
			"data": {
				"labels": [f"{r.crop} {r.season or ''}".strip() for r in data[:10]],
				"datasets": [
					{
						"name": _("Cost / {0}").format(unit),
						"values": [flt(r.cost_per_area) for r in data[:10]],
					},
					{
						"name": _("Profit / {0}").format(unit),
						"values": [flt(r.profit_per_area) for r in data[:10]],
					},
				],
			},
			"type": "bar",
			"colors": ["#ea580c", "#16a34a"],
		}
		if data
		else None
	)
	summary = [
		{
			"label": _("Sales"),
			"value": sum(flt(r.revenue) for r in data),
			"datatype": "Currency",
			"indicator": "Blue",
		},
		{
			"label": _("Costs"),
			"value": sum(flt(r.total_cost) for r in data),
			"datatype": "Currency",
			"indicator": "Orange",
		},
		{
			"label": _("Profit"),
			"value": sum(flt(r.profit) for r in data),
			"datatype": "Currency",
			"indicator": "Green",
		},
	]
	return columns, data, None, chart, summary
