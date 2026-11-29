# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

"""Rain, evapotranspiration, temperature and degree days by day, week or month, with running totals."""

import frappe
from frappe import _
from frappe.utils import add_days, flt, getdate, nowdate

from agri_smart.utils import calculations as calc
from agri_smart.utils.permissions import require_farm_access
from agri_smart.utils.settings import get_settings


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.farm:
		return [], []
	require_farm_access(filters.farm)
	start = getdate(filters.from_date or add_days(nowdate(), -90))
	end = getdate(filters.to_date or nowdate())
	settings = get_settings()
	base = flt(filters.base) if filters.base not in (None, "") else flt(settings.default_gdd_base or 10)
	cap = flt(settings.default_gdd_cap or 30)
	logs = frappe.get_all(
		"Agri Weather Log",
		filters={"farm": filters.farm, "weather_date": ("between", (start, end)), "is_forecast": 0},
		fields=["weather_date", "temp_max", "temp_min", "precipitation", "et0", "wind_max"],
		order_by="weather_date asc",
	)
	buckets = {}
	for log in logs:
		day = getdate(log.weather_date)
		key = {"Week": day.strftime("%G-W%V"), "Month": day.strftime("%Y-%m")}.get(filters.period, str(day))
		b = buckets.setdefault(
			key, frappe._dict(period=key, days=0, rain=0.0, et0=0.0, gdd=0.0, tmax=[], tmin=[], wind=0.0)
		)
		b.days += 1
		b.rain += flt(log.precipitation)
		b.et0 += flt(log.et0)
		b.gdd += calc.daily_gdd(log.temp_max, log.temp_min, base, cap)
		if log.temp_max is not None:
			b.tmax.append(flt(log.temp_max))
		if log.temp_min is not None:
			b.tmin.append(flt(log.temp_min))
		b.wind = max(b.wind, flt(log.wind_max))
	data, rain_total, gdd_total = [], 0.0, 0.0
	for key in sorted(buckets):
		b = buckets[key]
		rain_total += b.rain
		gdd_total += b.gdd
		data.append(
			{
				"period": key,
				"days": b.days,
				"rain": calc.rnd(b.rain, 1),
				"et0": calc.rnd(b.et0, 1),
				"balance": calc.rnd(b.rain - b.et0, 1),
				"tmax": calc.rnd(sum(b.tmax) / len(b.tmax), 1) if b.tmax else None,
				"tmin": calc.rnd(sum(b.tmin) / len(b.tmin), 1) if b.tmin else None,
				"wind": b.wind,
				"gdd": calc.rnd(b.gdd, 0),
				"rain_total": calc.rnd(rain_total, 0),
				"gdd_total": calc.rnd(gdd_total, 0),
			}
		)
	columns = [
		{"label": _("Period"), "fieldname": "period", "fieldtype": "Data", "width": 110},
		{"label": _("Days"), "fieldname": "days", "fieldtype": "Int", "width": 60},
		{"label": _("Rain (mm)"), "fieldname": "rain", "fieldtype": "Float", "precision": 1, "width": 90},
		{"label": _("ET0 (mm)"), "fieldname": "et0", "fieldtype": "Float", "precision": 1, "width": 90},
		{
			"label": _("Rain - ET0"),
			"fieldname": "balance",
			"fieldtype": "Float",
			"precision": 1,
			"width": 100,
		},
		{"label": _("Avg Max (°C)"), "fieldname": "tmax", "fieldtype": "Float", "precision": 1, "width": 100},
		{"label": _("Avg Min (°C)"), "fieldname": "tmin", "fieldtype": "Float", "precision": 1, "width": 100},
		{
			"label": _("Max Wind (km/h)"),
			"fieldname": "wind",
			"fieldtype": "Float",
			"precision": 0,
			"width": 110,
		},
		{"label": _("Degree Days"), "fieldname": "gdd", "fieldtype": "Float", "precision": 0, "width": 100},
		{
			"label": _("Rain So Far"),
			"fieldname": "rain_total",
			"fieldtype": "Float",
			"precision": 0,
			"width": 100,
		},
		{
			"label": _("Degree Days So Far"),
			"fieldname": "gdd_total",
			"fieldtype": "Float",
			"precision": 0,
			"width": 130,
		},
	]
	chart = (
		{
			"data": {
				"labels": [d["period"] for d in data],
				"datasets": [
					{"name": _("Rain"), "chartType": "bar", "values": [d["rain"] for d in data]},
					{"name": _("ET0"), "chartType": "line", "values": [d["et0"] for d in data]},
				],
			},
			"type": "axis-mixed",
			"colors": ["#0891b2", "#ea580c"],
		}
		if data
		else None
	)
	return columns, data, None, chart
