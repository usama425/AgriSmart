"""Weather from Open-Meteo (free, no API key).

Every morning each farm with coordinates gets the past week and a 7-day forecast (forecast API, with
``past_days``). The history API fills in older days on request, e.g. from a crop's sowing date. Each day is
one Agri Weather Log per farm: forecast days are replaced by the real figures once they have passed, and
readings typed in by hand or from a weather station are never overwritten. From the forecast come frost,
heat, heavy rain and strong wind alerts for the farm's team, and from the logs come the crops' degree days
and water use (see crops.py)."""

import frappe
import requests
from frappe import _
from frappe.utils import add_days, cint, flt, getdate, now_datetime, nowdate

from agri_smart.utils import calculations as calc
from agri_smart.utils import notify
from agri_smart.utils.settings import alert_days, alert_limits, get_settings


def coordinates(farm) -> tuple[float, float] | None:
	"""(latitude, longitude) of a farm: its own fields, or the middle of its map."""
	doc = frappe.get_cached_doc("Agri Farm", farm) if isinstance(farm, str) else farm
	if doc.latitude or doc.longitude:
		return flt(doc.latitude), flt(doc.longitude)
	return calc.geojson_center(doc.location)


def _get(url: str, params: dict) -> dict:
	timeout = cint(get_settings().request_timeout) or 15
	response = requests.get(url, params=params, timeout=timeout)
	if response.status_code != 200:
		try:
			reason = response.json().get("reason")
		except ValueError:
			reason = response.text[:200]
		raise frappe.ValidationError(_("Open-Meteo answered {0}: {1}").format(response.status_code, reason))
	return response.json()


def fetch_farm(farm: str, past_days: int = 7, forecast_days: int = 7, raise_errors: bool = False) -> int:
	"""Fetch the recent past and the forecast for a farm. Returns the number of days saved."""
	settings = get_settings()
	point = coordinates(farm)
	if not point:
		if raise_errors:
			frappe.throw(_("Give farm {0} a latitude and longitude, or draw it on the map.").format(farm))
		return 0
	try:
		payload = _get(
			settings.forecast_url or "https://api.open-meteo.com/v1/forecast",
			{
				"latitude": point[0],
				"longitude": point[1],
				"daily": ",".join(calc.DAILY_VARIABLES),
				"timezone": "auto",
				"past_days": max(0, min(92, cint(past_days))),
				"forecast_days": max(1, min(16, cint(forecast_days))),
			},
		)
	except Exception as e:
		message = (
			str(e)
			if isinstance(e, frappe.ValidationError)
			else _("Could not reach Open-Meteo: {0}").format(e)
		)
		frappe.db.set_value(
			"Agri Farm",
			farm,
			{"weather_status": message, "last_weather_fetch": now_datetime()},
			update_modified=False,
		)
		if raise_errors:
			frappe.throw(message, title=_("Weather Not Fetched"))
		frappe.log_error(title=f"AgriSmart: weather for {farm}", message=frappe.get_traceback())
		return 0
	saved = save_days(farm, calc.parse_daily(payload), "Open-Meteo")
	frappe.db.set_value(
		"Agri Farm",
		farm,
		{
			"weather_status": _("OK: {0} days from Open-Meteo").format(saved),
			"last_weather_fetch": now_datetime(),
			"elevation": flt(payload.get("elevation")),
			"timezone": payload.get("timezone"),
		},
		update_modified=False,
	)
	return saved


def backfill(farm: str, start, end=None) -> int:
	"""Past weather from the history API (a few days behind real time), e.g. since a crop was sown."""
	settings = get_settings()
	point = coordinates(farm)
	if not point:
		frappe.throw(_("Give farm {0} a latitude and longitude, or draw it on the map.").format(farm))
	start = getdate(start)
	end = getdate(end or add_days(nowdate(), -1))
	if (end - start).days > 366:
		frappe.throw(_("Fetch at most a year at a time."))
	payload = _get(
		settings.archive_url or "https://archive-api.open-meteo.com/v1/archive",
		{
			"latitude": point[0],
			"longitude": point[1],
			"daily": ",".join(calc.ARCHIVE_VARIABLES),
			"timezone": "auto",
			"start_date": str(start),
			"end_date": str(end),
		},
	)
	return save_days(farm, calc.parse_daily(payload), "Open-Meteo")


def log_name(farm: str, day) -> str:
	return f"{farm}-{getdate(day)}"


def save_days(farm: str, days: list[dict], source: str) -> int:
	"""Insert or update one log per day. Hand-typed and station readings of past days are kept."""
	today = getdate(nowdate())
	saved = 0
	for day in days:
		name = log_name(farm, day["date"])
		forecast = day["date"] > today
		values = {
			"farm": farm,
			"weather_date": day["date"],
			"is_forecast": 1 if forecast else 0,
			"source": source,
			"weather_code": day.get("weather_code"),
			"conditions": calc.conditions(day.get("weather_code")),
			"temp_max": day.get("temp_max"),
			"temp_min": day.get("temp_min"),
			"precipitation": day.get("precipitation"),
			"rain_probability": day.get("rain_probability"),
			"et0": day.get("et0"),
			"wind_max": day.get("wind_max"),
			"wind_gust": day.get("wind_gust"),
			"humidity": day.get("humidity"),
			"radiation": day.get("radiation"),
			"fetched_on": now_datetime(),
		}
		existing = frappe.db.get_value("Agri Weather Log", name, ["source", "is_forecast"], as_dict=True)
		if existing:
			if existing.source in ("Manual", "Weather Station") and not existing.is_forecast:
				continue
			frappe.db.set_value("Agri Weather Log", name, values, update_modified=False)
		else:
			doc = frappe.get_doc({"doctype": "Agri Weather Log", **values})
			doc.flags.ignore_permissions = True
			doc.insert()
		saved += 1
	return saved


def logs(farm: str, start, end, observed_only: bool = False) -> list:
	filters = {"farm": farm, "weather_date": ("between", (getdate(start), getdate(end)))}
	if observed_only:
		filters["is_forecast"] = 0
	return frappe.get_all(
		"Agri Weather Log",
		filters=filters,
		fields=[
			"weather_date",
			"temp_max",
			"temp_min",
			"precipitation",
			"et0",
			"wind_max",
			"rain_probability",
			"conditions",
			"weather_code",
			"is_forecast",
		],
		order_by="weather_date asc",
	)


def day_weather(farm: str, day) -> frappe._dict | None:
	rows = logs(farm, day, day)
	return rows[0] if rows else None


def forecast(farm: str, days: int = 7) -> list:
	return logs(farm, nowdate(), add_days(nowdate(), days - 1))


# ---------------------------------------------------------------- alerts


def raise_alerts(farm: str) -> list[str]:
	"""Frost, heat, heavy rain and strong wind in the coming days, each raised once and sent to the team."""
	today = getdate(nowdate())
	days = [dict(r, date=r.weather_date) for r in logs(farm, today, add_days(today, alert_days()))]
	created = []
	for alert in calc.weather_alerts(days, alert_limits(), today, alert_days()):
		if frappe.db.exists(
			"Agri Weather Alert",
			{
				"farm": farm,
				"alert_date": alert["date"],
				"alert_type": alert["type"],
				"status": ("!=", "Passed"),
			},
		):
			continue
		message = alert_message(alert)
		doc = frappe.get_doc(
			{
				"doctype": "Agri Weather Alert",
				"farm": farm,
				"alert_date": alert["date"],
				"alert_type": alert["type"],
				"value": alert["value"],
				"message": message,
			}
		)
		doc.flags.ignore_permissions = True
		doc.insert()
		created.append(doc.name)
	if created:
		team = notify.farm_team(farm, ("Manager", "Agronomist", "Livestock Officer"))
		notify.notify(
			team,
			_("{0} weather alert(s) for {1}").format(len(created), farm),
			doctype="Agri Weather Alert",
			name=created[0],
		)
		from agri_smart.utils import emails

		emails.weather_alerts(farm, created)
	return created


def alert_message(alert: dict) -> str:
	day = frappe.format(alert["date"], "Date")
	value = calc.rnd(alert["value"], 1)
	return {
		"Frost": _("Frost risk on {0}: down to {1} °C. Protect sensitive crops and young stock."),
		"Heat": _("Heat on {0}: up to {1} °C. Irrigate early and give animals shade and water."),
		"Heavy Rain": _("Heavy rain on {0}: {1} mm. Hold off spraying and fertilising; check drainage."),
		"Strong Wind": _("Strong wind on {0}: {1} km/h. No spraying; secure structures."),
	}[alert["type"]].format(day, value)


def pass_old_alerts():
	frappe.db.sql(
		"""update `tabAgri Weather Alert` set status = 'Passed' where status != 'Passed' and alert_date < %s""",
		nowdate(),
	)


def spray_warning(farm: str, day) -> str | None:
	"""Why a day is a poor choice for spraying, from the forecast, or None."""
	weather = day_weather(farm, day)
	if not weather:
		return None
	reasons = calc.spray_window(dict(weather), alert_limits()["wind"])
	if not reasons:
		return None
	words = {
		"wind": _("wind up to {0} km/h").format(int(calc.rnd(weather.wind_max, 0))),
		"rain": _("{0} mm of rain").format(calc.rnd(weather.precipitation, 1)),
	}
	return _("Poor spraying weather: {0}.").format(", ".join(words[r] for r in reasons))


# ---------------------------------------------------------------- the morning job


def daily(farms: list[str] | None = None) -> dict:
	"""Fetch every farm's weather, raise alerts and bring the growing crops up to date."""
	if not cint(get_settings().fetch_weather):
		return {}
	done = {}
	for farm in farms or frappe.get_all("Agri Farm", filters={"is_active": 1}, pluck="name"):
		if coordinates(farm):
			done[farm] = fetch_farm(farm)
			raise_alerts(farm)
	return done
