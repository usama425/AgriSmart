# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

"""Yield per area by crop, variety, plot or season, against the typical yield."""

import frappe
from frappe import _
from frappe.utils import flt

from agri_smart.utils.permissions import farm_condition
from agri_smart.utils.settings import area_label

GROUPS = {"Crop": "c.crop", "Variety": "c.variety", "Plot": "c.plot", "Season": "c.season"}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	group = GROUPS.get(filters.group_by or "Crop", "c.crop")
	conditions = ["c.status in ('Harvesting', 'Completed')"]
	if filters.farm:
		conditions.append("c.farm = %(farm)s")
	if filters.crop:
		conditions.append("c.crop = %(crop)s")
	data = frappe.db.sql(
		f"""select {group} as grp, c.crop, count(*) as cycles, sum(c.area) as area, sum(c.actual_yield) as harvested,
			sum(c.expected_yield) as expected, max(c.yield_unit) as unit
		from `tabAgri Crop Cycle` c where {" and ".join(conditions)}{farm_condition("c.farm")}
		group by {group}, c.crop order by c.crop, grp""",
		filters,
		as_dict=True,
	)
	for row in data:
		row.yield_per_area = round(flt(row.harvested) / flt(row.area), 1) if flt(row.area) else 0
		row.typical_per_area = round(flt(row.expected) / flt(row.area), 1) if flt(row.area) else 0
		row.vs_typical = round(100 * flt(row.harvested) / flt(row.expected), 1) if flt(row.expected) else None
		row.grp = row.grp or _("(none)")
	unit = area_label()
	columns = [
		{"label": _(filters.group_by or "Crop"), "fieldname": "grp", "fieldtype": "Data", "width": 180},
		{"label": _("Crop"), "fieldname": "crop", "fieldtype": "Link", "options": "Agri Crop", "width": 100},
		{"label": _("Cycles"), "fieldname": "cycles", "fieldtype": "Int", "width": 70},
		{
			"label": _("Area ({0})").format(unit),
			"fieldname": "area",
			"fieldtype": "Float",
			"precision": 2,
			"width": 90,
		},
		{
			"label": _("Harvested"),
			"fieldname": "harvested",
			"fieldtype": "Float",
			"precision": 0,
			"width": 100,
		},
		{"label": _("Unit"), "fieldname": "unit", "fieldtype": "Data", "width": 50},
		{
			"label": _("Yield / {0}").format(unit),
			"fieldname": "yield_per_area",
			"fieldtype": "Float",
			"precision": 1,
			"width": 110,
		},
		{
			"label": _("Typical / {0}").format(unit),
			"fieldname": "typical_per_area",
			"fieldtype": "Float",
			"precision": 1,
			"width": 110,
		},
		{"label": _("Of Typical"), "fieldname": "vs_typical", "fieldtype": "Percent", "width": 100},
	]
	chart = (
		{
			"data": {
				"labels": [f"{r.grp}" for r in data],
				"datasets": [
					{"name": _("Yield / {0}").format(unit), "values": [r.yield_per_area for r in data]},
					{"name": _("Typical / {0}").format(unit), "values": [r.typical_per_area for r in data]},
				],
			},
			"type": "bar",
			"colors": ["#16a34a", "#94a3b8"],
		}
		if data
		else None
	)
	return columns, data, None, chart
