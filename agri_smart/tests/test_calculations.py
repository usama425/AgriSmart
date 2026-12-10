"""Pure-logic tests: no database needed."""

import json
import math
from datetime import date, datetime
from typing import ClassVar

try:
	from frappe.tests import UnitTestCase
except ImportError:  # Frappe 15
	from frappe.tests.utils import FrappeTestCase as UnitTestCase

from agri_smart.utils.calculations import (
	EARTH_RADIUS,
	age_months,
	allocate,
	area_in,
	calving_interval,
	conditions,
	crop_coefficient,
	cumulative_gdd,
	daily_gain,
	daily_gdd,
	effective_rain,
	expand_plan,
	expected_due,
	geojson_area,
	geojson_center,
	harvest_allowed,
	irrigation_advice,
	issue,
	latest,
	lime_advice,
	lot_code,
	money,
	nutrient_need,
	nutrients,
	overhead_weights,
	overlap_days,
	parse_daily,
	parse_offspring,
	per_area,
	per_unit,
	phi_until,
	polygon_area,
	product_amount,
	project_maturity,
	receive,
	rei_until,
	ring_area,
	rnd,
	spray_window,
	stage_for_day,
	total_available_water,
	under_withdrawal,
	water_balance,
	weather_alerts,
	withdrawal_until,
	yield_per_area,
)

# 100 m expressed in degrees on the sphere the area formula uses
D = math.degrees(100 / EARTH_RADIUS)


def square(side_deg: float, lon0: float = 0.0, lat0: float = 0.0) -> list:
	return [
		[lon0, lat0],
		[lon0 + side_deg, lat0],
		[lon0 + side_deg, lat0 + side_deg],
		[lon0, lat0 + side_deg],
		[lon0, lat0],
	]


def collection(*geometries, properties=None) -> dict:
	return {
		"type": "FeatureCollection",
		"features": [{"type": "Feature", "properties": properties or {}, "geometry": g} for g in geometries],
	}


class TestRounding(UnitTestCase):
	def test_money_rounds_half_up(self):
		self.assertEqual(money(0.125), 0.13)
		self.assertEqual(money(2.675), 2.68)
		self.assertEqual(money(None), 0.0)

	def test_rnd(self):
		self.assertEqual(rnd(1.25, 1), 1.3)
		self.assertEqual(rnd(None), 0.0)


class TestAreas(UnitTestCase):
	def test_square_near_the_equator_is_one_hectare(self):
		drawn = collection({"type": "Polygon", "coordinates": [square(D)]})
		self.assertAlmostEqual(area_in(geojson_area(drawn), "Hectare"), 1.0, places=2)
		self.assertAlmostEqual(area_in(geojson_area(drawn), "Acre"), 2.471, places=2)

	def test_hole_is_left_out(self):
		outer, hole = square(2 * D), square(D, D / 2, D / 2)
		drawn = collection({"type": "Polygon", "coordinates": [outer, hole]})
		self.assertAlmostEqual(area_in(geojson_area(drawn), "Hectare"), 3.0, places=2)

	def test_circle_and_string_input(self):
		drawn = collection(
			{"type": "Point", "coordinates": [36.0, -0.3]}, properties={"point_type": "circle", "radius": 100}
		)
		self.assertAlmostEqual(geojson_area(json.dumps(drawn)), math.pi * 100**2, places=3)

	def test_multipolygon_and_plain_points(self):
		multi = {"type": "MultiPolygon", "coordinates": [[square(D)], [square(D, 1.0, 1.0)]]}
		pin = {"type": "Point", "coordinates": [36.0, -0.3]}
		self.assertAlmostEqual(area_in(geojson_area(collection(multi, pin)), "Hectare"), 2.0, places=2)

	def test_nothing_drawn(self):
		self.assertEqual(geojson_area(None), 0.0)
		self.assertEqual(geojson_area(collection()), 0.0)
		self.assertIsNone(geojson_center(None))

	def test_center_is_inside_the_field(self):
		lat, lon = geojson_center(collection({"type": "Polygon", "coordinates": [square(D, 36.0, -0.3)]}))
		self.assertTrue(-0.3 < lat < -0.3 + D)
		self.assertTrue(36.0 < lon < 36.0 + D)

	def test_acre(self):
		self.assertEqual(area_in(4046.8564224, "Acre"), 1.0)


class TestDegreeDays(UnitTestCase):
	def test_daily(self):
		self.assertEqual(daily_gdd(30, 10, 10), 10.0)
		self.assertEqual(daily_gdd(35, 12, 10, 30), 11.0)  # the maximum is cut off at 30
		self.assertEqual(daily_gdd(8, 2, 10), 0.0)  # too cold to grow
		self.assertEqual(daily_gdd(None, 10, 10), 0.0)

	def test_cumulative(self):
		days = [{"temp_max": 30, "temp_min": 10}, {"temp_max": 25, "temp_min": 15}]
		self.assertEqual(cumulative_gdd(days, 10), 20.0)

	def test_projected_maturity(self):
		today = date(2026, 1, 1)
		self.assertEqual(project_maturity(800, 1000, [10.0] * 20, today), date(2026, 1, 21))
		self.assertEqual(project_maturity(1000, 1000, [10.0], today), today)
		self.assertIsNone(project_maturity(800, 0, [10.0], today))
		self.assertIsNone(project_maturity(800, 1000, [0.0, 0.0], today))


STAGES = [
	{"stage_name": "Emergence", "start_day": 0, "end_day": 10},
	{"stage_name": "Vegetative", "start_day": 11, "end_day": 50, "kc": 0.8},
	{"stage_name": "Maturity", "start_day": 51, "end_day": 100},
]


class TestWater(UnitTestCase):
	def test_stage_for_day(self):
		self.assertEqual(stage_for_day(STAGES, 5)["stage_name"], "Emergence")
		self.assertEqual(stage_for_day(STAGES, 50)["stage_name"], "Vegetative")
		self.assertEqual(stage_for_day(STAGES, 120)["stage_name"], "Maturity")
		self.assertIsNone(stage_for_day(STAGES, -3))
		self.assertIsNone(stage_for_day([], 5))

	def test_crop_coefficient(self):
		kc = {"initial": 0.3, "mid": 1.2, "end": 0.5}
		self.assertEqual(crop_coefficient(20, 100, kc, STAGES), 0.8)  # the stage's own Kc wins
		self.assertEqual(crop_coefficient(10, 100, kc), 0.3)
		self.assertEqual(crop_coefficient(30, 100, kc), 0.66)
		self.assertEqual(crop_coefficient(60, 100, kc), 1.2)
		self.assertEqual(crop_coefficient(90, 100, kc), 0.85)
		self.assertEqual(crop_coefficient(120, 100, kc), 0.5)

	def test_effective_rain(self):
		self.assertEqual(effective_rain(10), 6.0)
		self.assertEqual(effective_rain(2), 0.0)
		self.assertEqual(effective_rain(None), 0.0)

	def test_water_balance(self):
		taw = total_available_water(160, 0.6)
		self.assertEqual(taw, 96.0)
		days = [
			{"et0": 5, "kc": 1.0, "rain": 0},
			{"et0": 5, "kc": 1.0, "rain": 0},
			{"et0": 4, "kc": 1.0, "rain": 20},  # 14 mm of the rain reaches the roots
			{"et0": 5, "kc": 1.0, "rain": 0, "irrigation": 30},
		]
		self.assertEqual(water_balance(days, taw), [5.0, 10.0, 0.0, 0.0])
		self.assertEqual(water_balance([{"et0": 10, "kc": 1.0}], taw, start_deficit=90), [96.0])

	def test_irrigation_advice(self):
		self.assertEqual(irrigation_advice(50, 96), (True, 50.0))
		self.assertEqual(irrigation_advice(40, 96), (False, 0.0))
		self.assertEqual(irrigation_advice(40, 0), (False, 0.0))


class TestPlans(UnitTestCase):
	def test_expand_plan(self):
		tasks = [
			{"key": "sow", "task_title": "Sow", "day": 0, "hours_per_area": 4, "input": "Seed", "rate": 25},
			{
				"key": "scout",
				"task_title": "Scout",
				"day": 7,
				"repeat_every": 7,
				"repeat_until": 28,
				"hours_per_area": 0.5,
			},
			{"key": "prep", "task_title": "Plough", "day": -3},
		]
		out = expand_plan(tasks, date(2026, 3, 1), 2.0)
		self.assertEqual(
			[t["key"] for t in out], ["prep:1", "sow:1", "scout:1", "scout:2", "scout:3", "scout:4"]
		)
		self.assertEqual(out[0]["date"], date(2026, 2, 26))
		self.assertEqual((out[1]["planned_qty"], out[1]["planned_hours"]), (50.0, 8.0))
		self.assertEqual(out[-1]["date"], date(2026, 3, 29))
		self.assertEqual(out[-1]["planned_hours"], 1.0)
		self.assertEqual(out[2]["planned_qty"], 0)


class TestApplications(UnitTestCase):
	def test_rates_and_nutrients(self):
		self.assertEqual(per_area(30, 2), 15.0)
		self.assertEqual(per_area(5, 0), 0.0)
		self.assertEqual(nutrients(100, 17, 17, 17), (17.0, 17.0, 17.0))
		self.assertEqual(nutrients(50, 46, 0, 0), (23.0, 0.0, 0.0))

	def test_safety_intervals(self):
		sprayed = datetime(2026, 3, 1, 9, 0)
		self.assertEqual(phi_until(sprayed, 14), date(2026, 3, 15))
		self.assertIsNone(phi_until(sprayed, 0))
		self.assertEqual(rei_until(sprayed, 12), datetime(2026, 3, 1, 21, 0))
		self.assertIsNone(rei_until(sprayed, 0))

	def test_harvest_allowed(self):
		phi = [date(2026, 3, 15), None, date(2026, 3, 5)]
		self.assertEqual(harvest_allowed(date(2026, 3, 10), phi), (False, date(2026, 3, 15)))
		self.assertEqual(harvest_allowed(date(2026, 3, 15), phi), (True, date(2026, 3, 15)))
		self.assertEqual(harvest_allowed(date(2026, 3, 10), []), (True, None))


class TestStock(UnitTestCase):
	def test_moving_average(self):
		self.assertEqual(receive(0, 0, 100, 2.5), (100.0, 250.0, 2.5))
		self.assertEqual(receive(100, 250, 100, 3.0), (200.0, 550.0, 2.75))
		self.assertEqual(issue(200, 550, 50), (150.0, 412.5, 137.5))
		self.assertEqual(issue(150, 412.5, 150), (0.0, 0.0, 412.5))

	def test_issue_from_nothing(self):
		self.assertEqual(issue(0, 0, 5), (-5.0, 0.0, 0.0))


class TestResults(UnitTestCase):
	def test_per_area_and_unit(self):
		self.assertEqual(yield_per_area(9000, 2), 4500.0)
		self.assertEqual(per_unit(1000, 400), 2.5)
		self.assertEqual(per_unit(10, 0), 0.0)

	def test_overlap_days(self):
		self.assertEqual(
			overlap_days(date(2026, 1, 1), date(2026, 1, 31), date(2026, 1, 15), date(2026, 2, 15)), 17
		)
		self.assertEqual(
			overlap_days(date(2026, 1, 1), date(2026, 1, 10), date(2026, 2, 1), date(2026, 2, 5)), 0
		)

	def test_allocate_adds_up_to_the_cent(self):
		shares = allocate(100, {"a": 1, "b": 1, "c": 1})
		self.assertEqual(shares, {"a": 33.33, "b": 33.33, "c": 33.34})
		self.assertEqual(round(sum(shares.values()), 2), 100.0)
		self.assertEqual(allocate(0, {"a": 1}), {"a": 0.0})
		self.assertEqual(allocate(50, {"a": 0}), {"a": 0.0})

	def test_overhead_weights(self):
		cycles = [
			{"name": "A", "area": 2, "start": date(2026, 1, 1), "end": date(2026, 1, 10)},
			{"name": "B", "area": 1, "start": date(2026, 1, 6)},  # still in the ground
		]
		self.assertEqual(
			overhead_weights(cycles, date(2026, 1, 1), date(2026, 1, 31)), {"A": 20.0, "B": 26.0}
		)


class TestSoil(UnitTestCase):
	def test_nutrient_need(self):
		self.assertEqual(nutrient_need(120, 40), 80.0)
		self.assertEqual(nutrient_need(120, 40, 6000, 4000), 140.0)  # a higher target needs more
		self.assertEqual(nutrient_need(50, 80), 0.0)

	def test_product_amount(self):
		self.assertEqual(product_amount(46, 46), 100.0)
		self.assertEqual(product_amount(10, 0), 0.0)

	def test_lime_advice(self):
		self.assertEqual(lime_advice(5.0), "lime")
		self.assertEqual(lime_advice(5.8), "consider_lime")
		self.assertIsNone(lime_advice(6.5))
		self.assertEqual(lime_advice(8.1), "alkaline")
		self.assertIsNone(lime_advice(None))


class TestLivestock(UnitTestCase):
	def test_expected_due(self):
		self.assertEqual(expected_due("Cattle", date(2026, 1, 1)), date(2026, 10, 11))
		self.assertEqual(expected_due("Goats", date(2026, 1, 1)), date(2026, 5, 31))
		self.assertIsNone(expected_due("Poultry", date(2026, 1, 1)))

	def test_age_months(self):
		self.assertEqual(age_months(date(2024, 5, 20), date(2026, 5, 19)), 23)
		self.assertEqual(age_months(date(2024, 5, 20), date(2026, 5, 20)), 24)
		self.assertIsNone(age_months(None, date(2026, 5, 20)))

	def test_daily_gain(self):
		self.assertEqual(daily_gain(300, date(2026, 1, 1), 330, date(2026, 1, 31)), 1.0)
		self.assertIsNone(daily_gain(None, None, 330, date(2026, 1, 31)))
		self.assertIsNone(daily_gain(300, date(2026, 1, 31), 330, date(2026, 1, 31)))

	def test_withdrawal(self):
		self.assertEqual(withdrawal_until(date(2026, 3, 1), 4), date(2026, 3, 5))
		self.assertIsNone(withdrawal_until(date(2026, 3, 1), 0))
		self.assertTrue(under_withdrawal(date(2026, 3, 5), date(2026, 3, 5)))
		self.assertFalse(under_withdrawal(date(2026, 3, 6), date(2026, 3, 5)))
		self.assertFalse(under_withdrawal(date(2026, 3, 6), None))

	def test_calving_interval(self):
		births = [date(2024, 1, 1), date(2025, 1, 10), date(2026, 1, 1)]  # 375 and 356 days apart
		self.assertEqual(calving_interval(births), 366.0)
		self.assertIsNone(calving_interval([date(2026, 1, 1)]))

	def test_parse_offspring(self):
		self.assertEqual(
			parse_offspring("K-0421 F\nK-0422 m\n\nK-0423\nCalf One"),
			[("K-0421", "Female"), ("K-0422", "Male"), ("K-0423", "Female"), ("Calf One", "Female")],
		)


class TestWeather(UnitTestCase):
	PAYLOAD: ClassVar[dict] = {
		"latitude": -0.3,
		"longitude": 36.1,
		"elevation": 1850.0,
		"timezone": "Africa/Nairobi",
		"daily": {
			"time": ["2026-11-20", "2026-11-21", "2026-11-22"],
			"weather_code": [3, 63, None],
			"temperature_2m_max": [25.1, 26.0, None],
			"temperature_2m_min": [12.0, 13.5, None],
			"precipitation_sum": [0.0, 12.4, None],
			"et0_fao_evapotranspiration": [4.2, 3.1, None],
			"wind_speed_10m_max": [14.0, 22.0, None],
		},
	}

	def test_conditions(self):
		self.assertEqual(conditions(3), "Overcast")
		self.assertEqual(conditions(None), "")
		self.assertEqual(conditions(42), "Code 42")

	def test_parse_daily(self):
		days = parse_daily(self.PAYLOAD)
		self.assertEqual(len(days), 2)  # the day without temperatures is dropped
		self.assertEqual(days[1]["date"], date(2026, 11, 21))
		self.assertEqual((days[1]["precipitation"], days[1]["weather_code"], days[1]["et0"]), (12.4, 63, 3.1))
		self.assertIsNone(days[0]["rain_probability"])  # not asked for: no error
		self.assertEqual(parse_daily({}), [])

	def test_alerts(self):
		limits = {"frost": 2, "heat": 35, "rain": 30, "wind": 20}
		days = [
			{"date": date(2026, 11, 19), "temp_min": -5},  # yesterday: ignored
			{"date": date(2026, 11, 20), "temp_min": 1.5, "temp_max": 20},
			{"date": date(2026, 11, 21), "temp_max": 36, "temp_min": 18, "precipitation": 31, "wind_max": 41},
			{"date": date(2026, 11, 25), "temp_min": -3},  # beyond the look-ahead
		]
		alerts = weather_alerts(days, limits, date(2026, 11, 20), 3)
		self.assertEqual([a["type"] for a in alerts], ["Frost", "Heat", "Heavy Rain", "Strong Wind"])
		self.assertEqual(alerts[0]["date"], date(2026, 11, 20))

	def test_spray_window(self):
		self.assertEqual(spray_window({"wind_max": 25, "precipitation": 5}, 20), ["wind", "rain"])
		self.assertEqual(spray_window({"wind_max": 10, "precipitation": 0}, 20), [])
		self.assertEqual(spray_window(None, 20), [])


class TestLots(UnitTestCase):
	def test_lot_code(self):
		self.assertEqual(lot_code("gv-f", date(2026, 11, 20), 3), "GVF-261120-03")
		self.assertEqual(lot_code("", date(2026, 1, 5), 12), "LOT-260105-12")


class TestFieldPolygons(UnitTestCase):
	SQUARE: ClassVar[list] = [[0, 0], [0.01, 0], [0.01, 0.01], [0, 0.01]]

	def test_small_square_near_the_equator(self):
		side = EARTH_RADIUS * math.radians(0.01)
		self.assertAlmostEqual(ring_area(self.SQUARE) / (side * side), 1, places=3)

	def test_closing_point_is_optional(self):
		self.assertAlmostEqual(ring_area([*self.SQUARE, self.SQUARE[0]]), ring_area(self.SQUARE), places=6)

	def test_degenerate_rings_have_no_area(self):
		self.assertEqual(ring_area([[0, 0], [1, 1]]), 0)
		self.assertEqual(ring_area([]), 0)
		self.assertEqual(polygon_area([]), 0)

	def test_holes_are_subtracted(self):
		hole = [[0.0025, 0.0025], [0.0075, 0.0025], [0.0075, 0.0075], [0.0025, 0.0075]]
		self.assertAlmostEqual(polygon_area([self.SQUARE, hole]) / ring_area(self.SQUARE), 0.75, places=3)

	def test_latest_ignores_empty_values(self):
		self.assertEqual(latest([None, date(2026, 3, 1), "", date(2026, 5, 1)]), date(2026, 5, 1))
		self.assertIsNone(latest([None, ""]))
