# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

"""Inputs applied by product and plot: quantities, rates per area, cost and nutrients."""

import frappe
from frappe import _

from agri_smart.utils.permissions import farm_condition
from agri_smart.utils.settings import area_label


def execute(filters=None):
	filters = frappe._dict(filters or {})
	conditions = ["a.docstatus = 1"]
	for field in ("farm", "crop_cycle", "plot"):
		if filters.get(field):
			conditions.append(f"a.{field} = %({field})s")
	if filters.input_type:
		conditions.append("a.input_type = %(input_type)s")
	if filters.from_date:
		conditions.append("a.application_time >= %(from_date)s")
	if filters.to_date:
		conditions.append("date(a.application_time) <= %(to_date)s")
	data = frappe.db.sql(
		f"""select a.plot, a.crop_cycle, a.input, a.input_type, a.unit, count(*) as applications,
			sum(a.quantity) as quantity, sum(a.area_treated) as area, sum(a.cost) as cost,
			sum(a.rate_per_area) as rate, sum(a.n_applied) as n, sum(a.p_applied) as p, sum(a.k_applied) as k,
			max(a.application_time) as last_applied
		from `tabAgri Input Application` a where {" and ".join(conditions)}{farm_condition("a.farm")}
		group by a.plot, a.crop_cycle, a.input order by a.plot, a.input""",
		filters,
		as_dict=True,
	)
	unit = area_label()
	columns = [
		{"label": _("Plot"), "fieldname": "plot", "fieldtype": "Link", "options": "Agri Plot", "width": 160},
		{
			"label": _("Crop Cycle"),
			"fieldname": "crop_cycle",
			"fieldtype": "Link",
			"options": "Agri Crop Cycle",
			"width": 120,
		},
		{
			"label": _("Input"),
			"fieldname": "input",
			"fieldtype": "Link",
			"options": "Agri Input",
			"width": 170,
		},
		{"label": _("Kind"), "fieldname": "input_type", "fieldtype": "Data", "width": 100},
		{"label": _("Applications"), "fieldname": "applications", "fieldtype": "Int", "width": 100},
		{"label": _("Quantity"), "fieldname": "quantity", "fieldtype": "Float", "precision": 2, "width": 90},
		{"label": _("Unit"), "fieldname": "unit", "fieldtype": "Data", "width": 50},
		{
			"label": _("Per {0} (Season)").format(unit),
			"fieldname": "rate",
			"fieldtype": "Float",
			"precision": 2,
			"width": 110,
		},
		{"label": _("Cost"), "fieldname": "cost", "fieldtype": "Currency", "width": 100},
		{
			"label": _("N / {0}").format(unit),
			"fieldname": "n",
			"fieldtype": "Float",
			"precision": 1,
			"width": 80,
		},
		{
			"label": _("P2O5 / {0}").format(unit),
			"fieldname": "p",
			"fieldtype": "Float",
			"precision": 1,
			"width": 90,
		},
		{
			"label": _("K2O / {0}").format(unit),
			"fieldname": "k",
			"fieldtype": "Float",
			"precision": 1,
			"width": 90,
		},
		{"label": _("Last Applied"), "fieldname": "last_applied", "fieldtype": "Datetime", "width": 150},
	]
	return columns, data
