"""Scheduled jobs (see hooks.py). Each item runs in its own savepoint: one bad record is logged and
skipped without undoing the others."""

import frappe
from frappe.utils import cint

from agri_smart.utils import crops, livestock, weather
from agri_smart.utils.settings import get_settings


def _each(items, action, title: str):
	done = 0
	for item in items:
		frappe.db.savepoint("agri_task")
		try:
			action(item)
			done += 1
		except Exception:
			frappe.db.rollback(save_point="agri_task")
			frappe.log_error(title=f"AgriSmart: {title}", message=frappe.get_traceback())
			continue
		if not frappe.flags.in_test:
			frappe.db.commit()
	return done


def active_farms() -> list[str]:
	return frappe.get_all("Agri Farm", filters={"is_active": 1}, pluck="name")


def morning_weather():
	"""05:15: every farm's weather and alerts, then the growing crops' degree days and water."""
	if cint(get_settings().fetch_weather):
		_each(active_farms(), lambda farm: weather.daily([farm]), "weather")
	refresh_cycles()
	weather.pass_old_alerts()


def refresh_cycles():
	cycles = frappe.get_all("Agri Crop Cycle", filters={"status": ("in", crops.ACTIVE)}, pluck="name")
	return _each(cycles, crops.refresh_cycle, "crop cycle figures")


def morning_briefing():
	"""06:00: today's tasks, weather, alerts and livestock due, to each farm's managers."""
	from agri_smart.utils import emails

	if cint(get_settings().send_morning_briefing):
		_each(active_farms(), emails.morning_briefing, "morning briefing")


def daily():
	"""Plot statuses, herd figures (milk, withdrawal) and the low-stock email."""
	from agri_smart.utils import emails, stock

	_each(
		frappe.get_all("Agri Plot", filters={"is_active": 1}, pluck="name"), crops.refresh_plot, "plot status"
	)
	_each(
		frappe.get_all("Agri Herd", filters={"is_active": 1}, pluck="name"),
		livestock.refresh_herd,
		"herd figures",
	)
	if cint(get_settings().low_stock_alerts):
		_each([None], lambda _x: emails.low_stock(stock.low_stock()), "low stock")
