"""Harvests: the pre-harvest interval of every spray is respected (a farm manager may override it with a
reason), each harvest gets a lot code and goes into the store, and the last one completes the cycle."""

import frappe
from frappe.utils import add_to_date, getdate, now_datetime, nowdate

from agri_smart.tests import factories as f
from agri_smart.tests.base import AgriTestCase
from agri_smart.utils import calculations as calc
from agri_smart.utils import stock, trace


class TestHarvest(AgriTestCase):
	def setUp(self):
		super().setUp()
		f.purchase(items=[(f.fungicide(), 20, 15.0)])
		self.cycle = f.cycle(f.plot(), sown=100, area=1.0)

	def spray(self, days_ago: int = 0):
		return f.application(self.cycle, f.fungicide(), 2, when=add_to_date(now_datetime(), days=-days_ago))

	def test_harvest_inside_the_interval_is_refused(self):
		app = self.spray()
		self.assertEqual(getdate(app.phi_until), getdate(calc.phi_until(getdate(nowdate()), 7)))
		with self.assertRaises(frappe.ValidationError):
			f.harvest(self.cycle, 500)
		self.assertEqual(self.cycle_value(self.cycle, "phi_clear_date"), getdate(app.phi_until))

	def test_manager_overrides_with_a_reason(self):
		self.spray()
		with self.assertRaises(frappe.ValidationError):
			f.harvest(self.cycle, 500, phi_override="  ")
		lot = f.harvest(self.cycle, 500, phi_override="Buyer collected before the storm")
		self.assertEqual((lot.docstatus, lot.phi_ok), (1, 0))

	def test_agronomist_cannot_override(self):
		agronomist = f.user("Agnes", ["Agri Agronomist"])
		farm = frappe.get_doc("Agri Farm", f.FARM)
		farm.append("members", {"user": agronomist, "farm_role": "Agronomist"})
		farm.save()
		self.spray()
		frappe.set_user(agronomist)
		with self.assertRaises(frappe.ValidationError):
			f.harvest(self.cycle, 500, phi_override="Please")

	def test_interval_that_has_run_out(self):
		self.spray(days_ago=10)
		lot = f.harvest(self.cycle, 500)
		self.assertEqual(lot.phi_ok, 1)

	def test_spray_after_the_harvest_does_not_count(self):
		self.spray()
		lot = f.harvest(self.cycle, 500, harvest_date=f.days_ago(1))  # entered late
		self.assertEqual(lot.phi_ok, 1)

	def test_blocking_can_be_turned_off(self):
		f.settings(block_harvest_during_phi=0)
		self.spray()
		lot = f.harvest(self.cycle, 500)
		self.assertEqual(lot.phi_ok, 0)  # still marked

	def test_lots_store_and_completion(self):
		first = f.harvest(self.cycle, 800)
		second = f.harvest(self.cycle, 200, grade="Grade B")
		day = getdate(nowdate()).strftime("%y%m%d")
		self.assertEqual((first.lot_code, second.lot_code), (f"TVF-{day}-01", f"TVF-{day}-02"))
		self.assertEqual(stock.produce_balance(f.FARM, "Maize", "Grade A"), 800)
		self.assertEqual(stock.produce_balance(f.FARM, "Maize", "Grade B"), 200)
		self.assertEqual(self.cycle_value(self.cycle, "status"), "Harvesting")
		self.assertEqual(self.cycle_value(self.cycle, "actual_yield"), 1000)
		self.assertEqual(self.cycle_value(self.cycle, "yield_per_area"), 1000)

		f.harvest(self.cycle, 100, final_harvest=1)
		self.assertEqual(self.cycle_value(self.cycle, "status"), "Completed")
		self.assertEqual(self.cycle_value(self.cycle, "completed_on"), getdate(nowdate()))
		with self.assertRaises(frappe.ValidationError):
			f.harvest(self.cycle, 50)  # the cycle is finished
		self.assertEqual(frappe.db.get_value("Agri Plot", self.cycle.plot, "status"), "Available")

	def test_cancelling_the_only_harvest(self):
		lot = f.harvest(self.cycle, 500, final_harvest=1)
		lot.cancel()
		self.assertEqual(self.cycle_value(self.cycle, "status"), "Growing")
		self.assertIsNone(self.cycle_value(self.cycle, "completed_on"))
		self.assertEqual(stock.produce_balance(f.FARM, "Maize", "Grade A"), 0)

	def test_cannot_harvest_before_sowing(self):
		with self.assertRaises(frappe.ValidationError):
			f.harvest(self.cycle, 10, harvest_date=f.days_ago(101))

	def test_public_trace(self):
		self.spray(days_ago=10)
		lot = f.harvest(self.cycle, 500)
		result = trace.lot(lot.lot_code.lower())
		self.assertEqual(result["harvest"].name, lot.name)
		self.assertEqual(result["days_in_ground"], 100)
		self.assertEqual([a.input for a in result["applications"]], [f.fungicide()])
		self.assertEqual(result["applications"][0].active_ingredient, "Mancozeb")
		frappe.db.set_value("Agri Harvest", lot.name, "public", 0)
		self.assertIsNone(trace.lot(lot.lot_code))
