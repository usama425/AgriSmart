import frappe
from frappe import _

from agri_smart.utils.trace import lot

no_cache = 1


def get_context(context):
	context.no_cache = 1
	context.code = (frappe.form_dict.get("lot") or "").strip()
	context.result = lot(context.code) if context.code else None
	context.title = _("Where Your Food Comes From")
	context.metatags = {
		"title": context.title,
		"description": _("Trace a harvest lot back to the farm and field it came from."),
	}
	return context
