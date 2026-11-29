import frappe
from frappe import _
from frappe.utils import cint, flt

SETTINGS = "AgriSmart Settings"


def get_settings():
	return frappe.get_cached_doc(SETTINGS)


def setting(fieldname, default=None):
	value = get_settings().get(fieldname)
	return default if value in (None, "") else value


def settings_link() -> str:
	return '<a href="/desk/agrismart-settings">' + _("AgriSmart Settings") + "</a>"


def erpnext_installed() -> bool:
	return "erpnext" in frappe.get_installed_apps()


def area_unit() -> str:
	return setting("area_unit", "Hectare")


def area_label() -> str:
	return _("ha") if area_unit() == "Hectare" else _("ac")


def business_name() -> str:
	return setting("business_name") or "AgriSmart"


def currency() -> str:
	return setting("currency") or frappe.db.get_default("currency") or "USD"


def gdd_limits(crop=None) -> tuple[float, float | None]:
	"""(base temperature, upper cut-off) for degree days: the crop's own, or the defaults in settings."""
	settings = get_settings()
	base = (
		flt(crop.gdd_base)
		if crop is not None and crop.get("gdd_base")
		else flt(settings.default_gdd_base or 10)
	)
	cap = (
		flt(crop.gdd_cap) if crop is not None and crop.get("gdd_cap") else flt(settings.default_gdd_cap or 30)
	)
	return base, (cap or None)


def alert_limits() -> dict:
	settings = get_settings()
	return {
		"frost": flt(settings.frost_threshold if settings.frost_threshold is not None else 2),
		"heat": flt(settings.heat_threshold or 35),
		"rain": flt(settings.heavy_rain_mm or 30),
		"wind": flt(settings.wind_limit or 20),
	}


def alert_days() -> int:
	return cint(setting("alert_days", 3)) or 3
