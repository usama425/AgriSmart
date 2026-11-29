"""Plots, crop cycles and their tasks: areas from the map, plot capacity, plans turned into dated tasks
that move with the sowing date, completing work, degree days and the soil water balance."""

import json
import math

import frappe
from frappe.utils import add_days, getdate, nowdate

from agri_smart.tests import factories as f
from agri_smart.tests.base import AgriTestCase
from agri_smart.utils import crops
from agri_smart.utils.calculations import EARTH_RADIUS


def one_hectare(lon: float = 36.07, lat: float = -0.29) -> str:
	d = math.degrees(100 / EARTH_RADIUS)
	ring = [[lon, lat], [lon + d, lat], [lon + d, lat + d], [lon, lat + d], [lon, lat]]
	return json.dumps(
		{
			"type": "FeatureCollection",
			"features": [
				{"type": "Feature", "properties": {}, "geometry": {"type": "Polygon", "coordinates": [ring]}}
			],
		}
	)


class TestPlots(AgriTestCase):
	def test_area_from_the_map(self):
		plot = f.plot(name="Mapped Field", area=5, boundary=one_hectare(), use_map_area=1)
		self.assertAlmostEqual(frappe.db.get_value("Agri Plot", plot, "area"), 1.0, places=2)
		self.assertAlmostEqual(frappe.db.get_value("Agri Plot", plot, "area_from_map"), 1.0, places=2)
		self.assertEqual(frappe.db.get_value("Agri Plot", plot, "water_holding"), 160)  # loam

	def test_farm_area_adds_up(self):
		f.plot(name="North Field", area=2.0)
		f.plot(name="South Field", area=1.5)
		self.assertEqual(frappe.db.get_value("Agri Farm", f.FARM, "total_area"), 3.5)

	def test_plot_needs_an_area(self):
		with self.assertRaises(frappe.ValidationError):
			f.plot(name="Empty Field", area=0)


class TestCropCycles(AgriTestCase):
	def test_growing_cycle(self):
		cycle = f.cycle(f.plot(), sown=30, area=1.0, plan=f.plan())
		self.assertEqual(cycle.status, "Growing")
		self.assertEqual(cycle.title, "Maize · North Field · Test Season")
		self.assertEqual(getdate(cycle.expected_harvest), add_days(getdate(nowdate()), 90))  # 120-day plan
		self.assertEqual(cycle.expected_yield, 6000)  # maize's typical 6 t/ha on 1 ha
		self.assertEqual(self.cycle_value(cycle, "current_stage"), "Vegetative")
		self.assertEqual(self.cycle_value(cycle, "days_since_sowing"), 30)
		plot = frappe.db.get_value(
			"Agri Plot", cycle.plot, ["status", "current_cycle", "current_crop"], as_dict=True
		)
		self.assertEqual(
			(plot.status, plot.current_cycle, plot.current_crop), ("Planted", cycle.name, "Maize")
		)

	def test_future_cycle_is_planned(self):
		cycle = f.cycle(f.plot(), sown=-10)
		self.assertEqual(cycle.status, "Planned")
		self.assertEqual(self.cycle_value(cycle, "current_stage"), "Not sown yet")

	def test_plot_cannot_be_overfilled(self):
		plot = f.plot(area=2.0)
		f.cycle(plot, area=1.5)
		with self.assertRaises(frappe.ValidationError):
			f.cycle(plot, area=1.0)
		f.cycle(plot, area=0.5)  # what is left fits
		# a crop sown after the first one is harvested doesn't compete for the space
		f.cycle(plot, sown=-200, area=2.0)

	def test_plan_must_match_the_crop(self):
		with self.assertRaises(frappe.ValidationError):
			f.cycle(f.plot(), crop="Beans", plan=f.plan())

	def test_close_cycle_skips_open_tasks(self):
		cycle = f.cycle(f.plot(), plan=f.plan())
		crops.generate_tasks(cycle.name)
		crops.set_cycle_status(cycle.name, "Abandoned", "Hail")
		self.assertEqual(self.cycle_value(cycle, "status"), "Abandoned")
		self.assertIn("Hail", self.cycle_value(cycle, "notes"))
		statuses = set(frappe.get_all("Agri Task", filters={"crop_cycle": cycle.name}, pluck="status"))
		self.assertEqual(statuses, {"Skipped"})
		self.assertEqual(frappe.db.get_value("Agri Plot", cycle.plot, "status"), "Available")


class TestTasks(AgriTestCase):
	def test_plan_becomes_dated_tasks_once(self):
		cycle = f.cycle(f.plot(), sown=30, area=1.0, plan=f.plan())
		self.assertEqual(crops.generate_tasks(cycle.name), 7)
		self.assertEqual(crops.generate_tasks(cycle.name), 0)
		tasks = frappe.get_all(
			"Agri Task",
			filters={"crop_cycle": cycle.name},
			fields=["title", "planned_date"],
			order_by="planned_date",
		)
		self.assertEqual(tasks[0].title, "Plough")
		self.assertEqual(getdate(tasks[0].planned_date), getdate(add_days(cycle.sowing_date, -7)))
		self.assertEqual(
			[t.title for t in tasks if t.title.startswith("Scout")], [f"Scout ({n})" for n in range(1, 5)]
		)
		plant = frappe.get_doc("Agri Task", {"crop_cycle": cycle.name, "title": "Plant and fertilise"})
		self.assertEqual((plant.inputs[0].input, plant.inputs[0].planned_qty), (f.UREA, 50))
		self.assertEqual(plant.resources[0].planned_hours, 6)
		self.assertEqual(self.cycle_value(cycle, "tasks_generated"), 1)

	def test_open_tasks_move_with_the_sowing_date(self):
		cycle = f.cycle(f.plot(), sown=30, plan=f.plan())
		crops.generate_tasks(cycle.name)
		plough = frappe.get_doc("Agri Task", {"crop_cycle": cycle.name, "title": "Plough"})
		frappe.db.set_value("Agri Task", plough.name, "status", "Done")
		harvest = frappe.get_doc("Agri Task", {"crop_cycle": cycle.name, "title": "Harvest"})
		cycle.reload()
		cycle.sowing_date = add_days(cycle.sowing_date, 5)
		cycle.save()
		self.assertEqual(
			getdate(frappe.db.get_value("Agri Task", harvest.name, "planned_date")),
			getdate(add_days(harvest.planned_date, 5)),
		)
		self.assertEqual(
			frappe.db.get_value("Agri Task", plough.name, "planned_date"), getdate(plough.planned_date)
		)

	def test_completing_a_task_records_hours_and_inputs(self):
		f.purchase(items=[(f.UREA, 200, 0.8)])
		worker, tractor = f.worker(rate=5), f.equipment(cost=20)
		cycle = f.cycle(f.plot(), sown=30, area=1.0, plan=f.plan())
		crops.generate_tasks(cycle.name)
		task = frappe.db.get_value("Agri Task", {"crop_cycle": cycle.name, "title": "Plant and fertilise"})
		crops.complete_task(
			task,
			resources=[{"worker": worker, "hours": 6}, {"equipment": tractor, "hours": 2}],
			inputs=[{"input": f.UREA, "qty": 50}],
			notes="Planted in good moisture",
		)
		doc = frappe.get_doc("Agri Task", task)
		self.assertEqual((doc.status, getdate(doc.completed_on)), ("Done", getdate(nowdate())))
		logs = frappe.get_all("Agri Work Log", filters={"task": task}, fields=["resource_type", "amount"])
		self.assertEqual(
			sorted((r.resource_type, r.amount) for r in logs), [("Equipment", 40), ("Worker", 30)]
		)
		app = frappe.get_doc("Agri Input Application", doc.inputs[0].application)
		self.assertEqual((app.docstatus, app.rate_per_area, app.n_applied, app.cost), (1, 50, 23, 40))
		figures = frappe.db.get_value(
			"Agri Crop Cycle",
			cycle.name,
			["input_cost", "labour_cost", "machinery_cost", "total_cost"],
			as_dict=True,
		)
		self.assertEqual(
			(figures.input_cost, figures.labour_cost, figures.machinery_cost, figures.total_cost),
			(40, 30, 40, 110),
		)
		self.assertEqual(frappe.db.get_value("Agri Input", f.UREA, "stock_qty"), 150)
		with self.assertRaises(frappe.ValidationError):
			crops.complete_task(task)

	def test_reschedule_and_skip(self):
		task = frappe.get_doc(
			{
				"doctype": "Agri Task",
				"title": "Fix fence",
				"task_type": "Maintenance",
				"farm": f.FARM,
				"planned_date": nowdate(),
			}
		).insert()
		self.assertEqual(task.due_date, task.planned_date)
		crops.reschedule_task(task.name, add_days(nowdate(), 3))
		self.assertEqual(
			getdate(frappe.db.get_value("Agri Task", task.name, "due_date")), add_days(getdate(nowdate()), 3)
		)
		crops.set_task_status(task.name, "Skipped", "Done by the neighbour")
		with self.assertRaises(frappe.ValidationError):
			crops.reschedule_task(task.name, nowdate())

	def test_overdue_warning(self):
		task = frappe.get_doc(
			{
				"doctype": "Agri Task",
				"title": "Weed",
				"task_type": "Weeding",
				"farm": f.FARM,
				"planned_date": f.days_ago(3),
			}
		).insert()
		self.assertTrue(any("Overdue" in w for w in crops.task_warnings(task)))


class TestGrowth(AgriTestCase):
	def test_degree_days_and_water_from_the_weather(self):
		f.weather_days(first=30, count=30)  # 28/14 °C: 11 degree days a day above maize's 10 °C base
		cycle = f.cycle(f.plot(), sown=30, area=1.0, plan=f.plan())
		crops.refresh_cycle(cycle.name)
		self.assertEqual(self.cycle_value(cycle, "gdd"), 330)
		deficit = self.cycle_value(cycle, "water_deficit")
		self.assertTrue(0 < deficit < 80)  # 30 dry days of young maize: below half the 160 mm available
		self.assertEqual(self.cycle_value(cycle, "irrigation_advice"), "No irrigation needed")

		irrigation = frappe.get_doc(
			{
				"doctype": "Agri Irrigation",
				"farm": f.FARM,
				"plot": cycle.plot,
				"irrigation_date": f.days_ago(1),
				"water_mm": 30,
			}
		).insert()
		self.assertEqual(irrigation.crop_cycle, cycle.name)
		self.assertEqual(irrigation.volume_m3, 600)  # 30 mm on the 2 ha plot
		self.assertLess(self.cycle_value(cycle, "water_deficit"), deficit)

	def test_dry_spell_asks_for_irrigation(self):
		f.weather_days(first=80, count=80, et0=7.0)
		cycle = f.cycle(f.plot(), sown=80, area=1.0, plan=f.plan())
		crops.refresh_cycle(cycle.name)
		self.assertTrue(self.cycle_value(cycle, "irrigation_advice").startswith("Irrigate about"))
