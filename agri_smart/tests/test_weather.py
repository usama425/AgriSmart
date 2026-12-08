"""Weather from Open-Meteo (the HTTP call is mocked): days saved once per farm and date, forecasts
replaced by real figures, hand-typed readings kept, alerts raised once, and failures recorded on the farm
instead of breaking the morning job."""

from unittest.mock import MagicMock, patch

import frappe
import requests
from frappe.utils import add_days, getdate, nowdate

from agri_smart.tests import factories as f
from agri_smart.tests.base import AgriTestCase
from agri_smart.utils import crops, weather


def response(payload, status=200):
	r = MagicMock()
	r.status_code = status
	r.json.return_value = payload
	r.text = str(payload)
	return r


def payload(days):
	"""Open-Meteo's daily block for ``days``: (offset from today, max, min, rain, wind)."""
	today = getdate(nowdate())
	return {
		"latitude": -0.29,
		"longitude": 36.07,
		"elevation": 1867.0,
		"timezone": "Africa/Nairobi",
		"daily": {
			"time": [str(add_days(today, d[0])) for d in days],
			"weather_code": [3 for _d in days],
			"temperature_2m_max": [d[1] for d in days],
			"temperature_2m_min": [d[2] for d in days],
			"precipitation_sum": [d[3] for d in days],
			"precipitation_probability_max": [40 for _d in days],
			"et0_fao_evapotranspiration": [4.5 for _d in days],
			"wind_speed_10m_max": [d[4] for d in days],
			"wind_gusts_10m_max": [d[4] * 1.5 for d in days],
			"shortwave_radiation_sum": [20.0 for _d in days],
			"relative_humidity_2m_mean": [65 for _d in days],
		},
	}


CALM = [(-1, 26, 13, 0, 10), (0, 27, 14, 0, 12), (1, 25, 12, 5, 9), (2, 24, 12, 0, 11)]
WILD = [(0, 27, 14, 0, 12), (1, 22, 1.0, 0, 45), (2, 24, 12, 35, 11)]
GET = "agri_smart.utils.weather.requests.get"


class TestWeather(AgriTestCase):
	def log(self, offset, field):
		return frappe.db.get_value(
			"Agri Weather Log", weather.log_name(f.FARM, add_days(nowdate(), offset)), field
		)

	def test_fetch_saves_each_day_once(self):
		with patch(GET, return_value=response(payload(CALM))) as get:
			self.assertEqual(weather.fetch_farm(f.FARM), 4)
			params = get.call_args.kwargs["params"]
			self.assertEqual(
				(params["latitude"], params["past_days"], params["timezone"]), (-0.29, 7, "auto")
			)
			self.assertEqual(weather.fetch_farm(f.FARM), 4)  # again: updated, not doubled
		self.assertEqual(frappe.db.count("Agri Weather Log", {"farm": f.FARM}), 4)
		self.assertEqual((self.log(1, "is_forecast"), self.log(0, "is_forecast")), (1, 0))
		self.assertEqual(self.log(1, "conditions"), "Overcast")
		self.assertEqual(self.log(1, "rain_probability"), 40)
		farm = frappe.db.get_value(
			"Agri Farm", f.FARM, ["elevation", "timezone", "weather_status"], as_dict=True
		)
		self.assertEqual((farm.elevation, farm.timezone), (1867, "Africa/Nairobi"))
		self.assertIn("4 days", farm.weather_status)

	def test_forecast_becomes_the_real_figure(self):
		yesterday = getdate(add_days(nowdate(), -1))
		weather.save_days(f.FARM, [{"date": yesterday, "temp_max": 30, "temp_min": 15}], "Open-Meteo")
		frappe.db.set_value("Agri Weather Log", weather.log_name(f.FARM, yesterday), "is_forecast", 1)
		with patch(GET, return_value=response(payload(CALM))):
			weather.fetch_farm(f.FARM)
		self.assertEqual((self.log(-1, "is_forecast"), self.log(-1, "temp_max")), (0, 26))

	def test_hand_typed_readings_are_kept(self):
		frappe.get_doc(
			{
				"doctype": "Agri Weather Log",
				"farm": f.FARM,
				"weather_date": add_days(nowdate(), -1),
				"source": "Manual",
				"temp_max": 20,
				"temp_min": 9,
				"precipitation": 12,
			}
		).insert()
		with patch(GET, return_value=response(payload(CALM))):
			self.assertEqual(weather.fetch_farm(f.FARM), 3)
		self.assertEqual((self.log(-1, "temp_max"), self.log(-1, "precipitation")), (20, 12))

	def test_alerts_are_raised_once(self):
		with patch(GET, return_value=response(payload(WILD))):
			weather.fetch_farm(f.FARM)
		created = weather.raise_alerts(f.FARM)
		kinds = sorted(frappe.db.get_value("Agri Weather Alert", name, "alert_type") for name in created)
		self.assertEqual(kinds, ["Frost", "Heavy Rain", "Strong Wind"])
		self.assertEqual(weather.raise_alerts(f.FARM), [])
		frost = frappe.get_doc("Agri Weather Alert", {"farm": f.FARM, "alert_type": "Frost"})
		self.assertEqual(getdate(frost.alert_date), getdate(add_days(nowdate(), 1)))
		self.assertIn("1.0 °C", frost.message)

	def test_old_alerts_pass(self):
		alert = frappe.get_doc(
			{
				"doctype": "Agri Weather Alert",
				"farm": f.FARM,
				"alert_date": add_days(nowdate(), -2),
				"alert_type": "Heat",
				"value": 37,
				"message": "Hot",
			}
		).insert()
		weather.pass_old_alerts()
		self.assertEqual(frappe.db.get_value("Agri Weather Alert", alert.name, "status"), "Passed")

	def test_spraying_weather_warning_on_tasks(self):
		with patch(GET, return_value=response(payload(WILD))):
			weather.fetch_farm(f.FARM)
		task = frappe.get_doc(
			{
				"doctype": "Agri Task",
				"title": "Spray blight",
				"task_type": "Spraying",
				"farm": f.FARM,
				"planned_date": add_days(nowdate(), 1),
			}
		).insert()
		self.assertTrue(any("wind up to 45 km/h" in w for w in crops.task_warnings(task)))

	def test_unreachable_service_is_recorded(self):
		with patch(GET, side_effect=requests.ConnectionError("no route to host")):
			self.assertEqual(weather.fetch_farm(f.FARM), 0)
			self.assertIn(
				"Could not reach Open-Meteo", frappe.db.get_value("Agri Farm", f.FARM, "weather_status")
			)
			with self.assertRaises(frappe.ValidationError):
				weather.fetch_farm(f.FARM, raise_errors=True)

	def test_error_answer(self):
		with (
			patch(
				GET, return_value=response({"error": True, "reason": "Latitude must be in range"}, status=400)
			),
			self.assertRaises(frappe.ValidationError),
		):
			weather.fetch_farm(f.FARM, raise_errors=True)
		self.assertIn("Latitude must be in range", frappe.db.get_value("Agri Farm", f.FARM, "weather_status"))

	def test_farm_without_coordinates(self):
		f.farm("Test Unmapped Farm", "TUF", latitude=0, longitude=0)
		with patch(GET) as get:
			self.assertEqual(weather.fetch_farm("Test Unmapped Farm"), 0)
			get.assert_not_called()
		with self.assertRaises(frappe.ValidationError):
			weather.fetch_farm("Test Unmapped Farm", raise_errors=True)

	def test_backfill_uses_the_archive(self):
		with patch(GET, return_value=response(payload([(-40, 25, 12, 1, 8), (-39, 26, 13, 0, 9)]))) as get:
			self.assertEqual(weather.backfill(f.FARM, add_days(nowdate(), -40), add_days(nowdate(), -39)), 2)
			self.assertIn("archive", get.call_args.args[0])
		with self.assertRaises(frappe.ValidationError):
			weather.backfill(f.FARM, add_days(nowdate(), -800))
