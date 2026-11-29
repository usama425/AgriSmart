"""Farm-to-fork traceability: what the public page at /trace shows for a harvest lot's code. Only
submitted lots marked public, and never costs, quantities or the exact location."""

import frappe
from frappe import _
from frappe.utils import cint, getdate

from agri_smart.utils.jinja import agri_farm
from agri_smart.utils.settings import get_settings


def lot(lot_code: str | None) -> dict | None:
	settings = get_settings()
	if not cint(settings.public_trace) or not lot_code:
		return None
	name = frappe.db.get_value(
		"Agri Harvest", {"lot_code": lot_code.strip().upper(), "docstatus": 1, "public": 1}, "name"
	)
	if not name:
		return None
	harvest = frappe.get_doc("Agri Harvest", name)
	cycle = frappe.db.get_value(
		"Agri Crop Cycle", harvest.crop_cycle, ["sowing_date", "season", "plan", "area"], as_dict=True
	)
	applications = []
	if cint(settings.trace_show_inputs):
		applications = frappe.get_all(
			"Agri Input Application",
			filters={
				"crop_cycle": harvest.crop_cycle,
				"docstatus": 1,
				"application_time": ("<=", f"{harvest.harvest_date} 23:59:59"),
			},
			fields=["application_time", "input", "input_type", "method"],
			order_by="application_time asc",
		)
		for a in applications:
			a.active_ingredient = frappe.get_cached_value("Agri Input", a.input, "active_ingredient")
	days = (getdate(harvest.harvest_date) - getdate(cycle.sowing_date)).days
	return {
		"harvest": harvest,
		"farm": agri_farm(harvest.farm),
		"cycle": cycle,
		"days_in_ground": days,
		"applications": applications,
		"phi_ok": cint(harvest.phi_ok),
		"crop_category": frappe.get_cached_value("Agri Crop", harvest.crop, "category"),
		"business": settings.business_name,
	}
