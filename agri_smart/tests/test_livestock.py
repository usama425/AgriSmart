"""Livestock: head counts, treatments that put milk and meat under withdrawal (from the treatment day),
breeding from service to birth with the young created as animals, weights and daily gain, the milking
sheet, flock mortality and feed costs."""

import frappe
from frappe.utils import add_days, getdate, nowdate

from agri_smart.tests import factories as f
from agri_smart.tests.base import AgriTestCase
from agri_smart.utils import livestock


class TestLivestock(AgriTestCase):
	def setUp(self):
		super().setUp()
		self.herd = f.herd()
		self.cows = [f.animal(tag) for tag in ("TC-101", "TC-102", "TC-103")]

	def animal(self, tag, field):
		return frappe.db.get_value("Agri Animal", tag, field)

	def test_head_count(self):
		self.assertEqual(frappe.db.get_value("Agri Herd", self.herd, "head_count"), 3)
		frappe.db.set_value("Agri Animal", "TC-103", "status", "Culled")
		livestock.refresh_herd(self.herd)
		self.assertEqual(frappe.db.get_value("Agri Herd", self.herd, "head_count"), 2)

	def test_animal_must_match_its_herd(self):
		f.herd(name="Test Goats", species="Goats")
		with self.assertRaises(frappe.ValidationError):
			f.animal("TG-1", "Test Goats", species="Cattle")

	def test_treatment_withdrawal_runs_from_the_treatment_day(self):
		f.purchase(items=[(f.antibiotic(), 500, 0.5)])
		event = f.health("TC-101", input_name=f.antibiotic(), dose=20, event_date=f.days_ago(10))
		self.assertEqual((event.quantity, event.input_cost), (20, 10))
		self.assertEqual(getdate(event.withdrawal_milk_until), f.days_ago(6))
		self.assertEqual(
			getdate(self.animal("TC-101", "withdrawal_meat_until")), add_days(f.days_ago(10), 14)
		)
		self.assertEqual(f.milk("TC-101", 12, f.days_ago(8)).discarded, 1)  # inside the 4 days
		self.assertEqual(f.milk("TC-101", 12, f.days_ago(12)).discarded, 0)  # before the treatment
		self.assertEqual(f.milk("TC-101", 12).discarded, 0)  # after it ran out
		self.assertEqual(f.milk("TC-102", 15, f.days_ago(8)).discarded, 0)  # another cow

	def test_herd_treatment_covers_every_animal(self):
		f.purchase(items=[(f.antibiotic(), 500, 0.5)])
		event = f.health(herd_name=self.herd, input_name=f.antibiotic(), dose=5, event_type="Deworming")
		self.assertEqual((event.animals, event.quantity), (3, 15))
		for tag in self.cows:
			self.assertEqual(
				getdate(self.animal(tag, "withdrawal_meat_until")), add_days(getdate(nowdate()), 14)
			)
		self.assertEqual(frappe.db.get_value("Agri Herd", self.herd, "under_withdrawal"), 3)
		event.cancel()
		self.assertIsNone(self.animal("TC-101", "withdrawal_meat_until"))

	def test_meat_withdrawal_blocks_the_sale(self):
		f.purchase(items=[(f.antibiotic(), 500, 0.5)])
		f.health("TC-102", input_name=f.antibiotic(), dose=20)
		with self.assertRaises(frappe.ValidationError):
			f.sale(product_kind="Animals", animals=[{"animal": "TC-102", "weight": 520, "price": 900}])
		sale = f.sale(product_kind="Animals", animals=[{"animal": "TC-103", "weight": 540, "price": 950}])
		self.assertEqual((sale.quantity, sale.amount), (1, 950))
		self.assertEqual(self.animal("TC-103", "status"), "Sold")
		self.assertEqual(frappe.db.get_value("Agri Herd", self.herd, "head_count"), 2)
		sale.cancel()
		self.assertEqual(self.animal("TC-103", "status"), "Active")

	def test_from_service_to_birth(self):
		service = f.days_ago(300)
		f.breeding("TC-101", "Insemination", service, sire="Bull Alpha")
		self.assertEqual(self.animal("TC-101", "breeding_status"), "Served")
		self.assertEqual(getdate(self.animal("TC-101", "expected_due")), add_days(service, 283))
		self.assertEqual(getdate(self.animal("TC-101", "pregnancy_check_due")), add_days(service, 35))

		f.breeding("TC-101", "Pregnancy Check", add_days(service, 40), result="Pregnant")
		self.assertEqual(self.animal("TC-101", "breeding_status"), "Pregnant")
		self.assertEqual(getdate(self.animal("TC-101", "dry_off_due")), add_days(service, 283 - 60))

		birth = f.breeding("TC-101", "Birth", add_days(service, 283), offspring_tags="TC-900 F\nTC-901 M")
		self.assertEqual(
			frappe.db.get_value("Agri Breeding Event", birth.name, "offspring"), "TC-900\nTC-901"
		)
		calf = frappe.get_doc("Agri Animal", "TC-901")
		self.assertEqual(
			(calf.sex, calf.dam, calf.sire, calf.herd), ("Male", "TC-101", "Bull Alpha", self.herd)
		)
		self.assertEqual(getdate(calf.date_of_birth), add_days(service, 283))
		self.assertEqual(self.animal("TC-101", "breeding_status"), "Open")
		self.assertEqual(self.animal("TC-101", "lactation_number"), 1)
		self.assertEqual(frappe.db.get_value("Agri Herd", self.herd, "head_count"), 5)

	def test_check_needs_a_result_and_males_do_not_breed(self):
		with self.assertRaises(frappe.ValidationError):
			f.breeding("TC-101", "Pregnancy Check", nowdate())
		f.animal("TB-1", sex="Male")
		with self.assertRaises(frappe.ValidationError):
			f.breeding("TB-1", "Heat", nowdate())

	def test_weights_and_daily_gain(self):
		for weight, day in ((300, 30), (330, 0)):
			frappe.get_doc(
				{
					"doctype": "Agri Weight Record",
					"animal": "TC-102",
					"weigh_date": f.days_ago(day),
					"weight": weight,
				}
			).insert()
		self.assertEqual(self.animal("TC-102", "current_weight"), 330)
		self.assertEqual(self.animal("TC-102", "adg"), 1)
		self.assertEqual(getdate(self.animal("TC-102", "last_weighed")), getdate(nowdate()))

	def test_milking_sheet(self):
		sheet = livestock.milking_sheet(self.herd, nowdate(), "Morning")
		self.assertEqual([a.name for a in sheet["animals"]], self.cows)
		rows = [
			{"animal": "TC-101", "litres": 14.5},
			{"animal": "TC-102", "litres": 12},
			{"animal": "TC-103", "litres": ""},
		]
		self.assertEqual(livestock.save_milking(self.herd, nowdate(), "Morning", rows), 2)
		self.assertEqual(
			livestock.save_milking(self.herd, nowdate(), "Morning", [{"animal": "TC-101", "litres": 15}]), 1
		)
		records = frappe.get_all("Agri Milk Record", filters={"herd": self.herd}, fields=["animal", "litres"])
		self.assertEqual(sorted((r.animal, r.litres) for r in records), [("TC-101", 15), ("TC-102", 12)])
		self.assertEqual(frappe.db.get_value("Agri Herd", self.herd, "milk_7d"), 3.9)  # 27 L over 7 days
		with self.assertRaises(frappe.ValidationError):
			f.milk("TC-101", 10)  # this milking is already recorded

	def test_flock_mortality(self):
		flock = f.herd(
			name="Test Broilers", species="Poultry", purpose="Broilers", managed_as="Group", head_count=500
		)
		event = f.health(herd_name=flock, event_type="Mortality", animals=3, condition="Heat stress")
		self.assertEqual(frappe.db.get_value("Agri Herd", flock, "head_count"), 497)
		event.cancel()
		self.assertEqual(frappe.db.get_value("Agri Herd", flock, "head_count"), 500)

	def test_feed_cost_per_head(self):
		f.purchase(items=[(f.feed(), 1000, 0.30)])
		log = frappe.get_doc(
			{
				"doctype": "Agri Feed Log",
				"farm": f.FARM,
				"herd": self.herd,
				"input": f.feed(),
				"quantity": 120,
			}
		).insert()
		log.submit()
		self.assertEqual((log.head_count, log.per_head), (3, 40))
		self.assertEqual(frappe.db.get_value("Agri Feed Log", log.name, "cost"), 36)

	def test_due_list(self):
		frappe.db.set_value("Agri Animal", "TC-103", "next_treatment_due", add_days(nowdate(), 3))
		due = livestock.due_list(f.FARM, 7)
		self.assertEqual([a.name for a in due["treatments"]], ["TC-103"])
		self.assertEqual(len(due["weighings"]), 3)  # never weighed
