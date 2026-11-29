# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

"""The crop protection record auditors ask for: every herbicide, insecticide and fungicide application
with the product, active ingredient, rate, operator, weather and safety intervals."""

import frappe
from frappe import _

from agri_smart.utils.permissions import farm_condition
from agri_smart.utils.settings import area_label


def execute(filters=None):
	filters = frappe._dict(filters or {})
	conditions = ["a.docstatus = 1", "a.input_type in ('Herbicide', 'Insecticide', 'Fungicide')"]
	for field in ("farm", "plot", "crop_cycle"):
		if filters.get(field):
			conditions.append(f"a.{field} = %({field})s")
	if filters.from_date:
		conditions.append("a.application_time >= %(from_date)s")
	if filters.to_date:
		conditions.append("date(a.application_time) <= %(to_date)s")
	data = frappe.db.sql(
		f"""select a.name as application, a.application_time, a.plot, a.crop_cycle, c.crop, a.input, i.active_ingredient,
			a.input_type, a.target, a.quantity, a.unit, a.area_treated, a.rate_per_area, a.method, w.worker_name as operator,
			a.wind_speed, a.temperature, a.phi_until, a.rei_until
		from `tabAgri Input Application` a
		left join `tabAgri Input` i on i.name = a.input
		left join `tabAgri Crop Cycle` c on c.name = a.crop_cycle
		left join `tabAgri Worker` w on w.name = a.operator
		where {" and ".join(conditions)}{farm_condition("a.farm")}
		order by a.application_time desc""",
		filters,
		as_dict=True,
	)
	unit = area_label()
	columns = [
		{
			"label": _("Application"),
			"fieldname": "application",
			"fieldtype": "Link",
			"options": "Agri Input Application",
			"width": 120,
		},
		{"label": _("Applied At"), "fieldname": "application_time", "fieldtype": "Datetime", "width": 150},
		{"label": _("Plot"), "fieldname": "plot", "fieldtype": "Link", "options": "Agri Plot", "width": 150},
		{"label": _("Crop"), "fieldname": "crop", "fieldtype": "Data", "width": 80},
		{
			"label": _("Product"),
			"fieldname": "input",
			"fieldtype": "Link",
			"options": "Agri Input",
			"width": 160,
		},
		{
			"label": _("Active Ingredient"),
			"fieldname": "active_ingredient",
			"fieldtype": "Data",
			"width": 140,
		},
		{"label": _("Kind"), "fieldname": "input_type", "fieldtype": "Data", "width": 90},
		{"label": _("Target"), "fieldname": "target", "fieldtype": "Data", "width": 120},
		{"label": _("Quantity"), "fieldname": "quantity", "fieldtype": "Float", "precision": 3, "width": 80},
		{"label": _("Unit"), "fieldname": "unit", "fieldtype": "Data", "width": 50},
		{
			"label": _("Area ({0})").format(unit),
			"fieldname": "area_treated",
			"fieldtype": "Float",
			"precision": 2,
			"width": 80,
		},
		{
			"label": _("Rate / {0}").format(unit),
			"fieldname": "rate_per_area",
			"fieldtype": "Float",
			"precision": 3,
			"width": 90,
		},
		{"label": _("Method"), "fieldname": "method", "fieldtype": "Data", "width": 100},
		{"label": _("Operator"), "fieldname": "operator", "fieldtype": "Data", "width": 120},
		{
			"label": _("Wind (km/h)"),
			"fieldname": "wind_speed",
			"fieldtype": "Float",
			"precision": 1,
			"width": 90,
		},
		{
			"label": _("Temp (°C)"),
			"fieldname": "temperature",
			"fieldtype": "Float",
			"precision": 1,
			"width": 80,
		},
		{"label": _("Harvest Not Before"), "fieldname": "phi_until", "fieldtype": "Date", "width": 120},
		{"label": _("No Entry Until"), "fieldname": "rei_until", "fieldtype": "Datetime", "width": 150},
	]
	return columns, data
