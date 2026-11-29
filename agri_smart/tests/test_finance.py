"""Money: direct expenses and work land on their crop cycle, farm overheads are shared between the crops in
the ground by area and days, and produce sales come out of the store and into the cycle's revenue."""

import frappe

from agri_smart.tests import factories as f
from agri_smart.tests.base import AgriTestCase
from agri_smart.utils import stock


def expense(amount, allocate_to="Farm Overhead", submit=True, **values):
	doc = frappe.get_doc(
		{
			"doctype": "Agri Farm Expense",
			"farm": f.FARM,
			"expense_type": "Rent",
			"description": "Test expense",
			"amount": amount,
			"allocate_to": allocate_to,
			**values,
		}
	).insert()
	if submit:
		doc.submit()
	return doc


class TestFinance(AgriTestCase):
	def setUp(self):
		super().setUp()
		self.cycle = f.cycle(f.plot("Test Valley Farm", "North Field", 2.0), sown=60, area=2.0)

	def test_direct_expense(self):
		expense(120, "Crop Cycle", crop_cycle=self.cycle.name, expense_type="Certification")
		self.assertEqual(self.cycle_value(self.cycle, "other_cost"), 120)
		self.assertEqual(self.cycle_value(self.cycle, "cost_per_area"), 60)

	def test_overhead_shared_by_area_and_days(self):
		other = f.cycle(f.plot(name="South Field", area=2.0), sown=60, area=1.0)
		expense(100, period_from=f.days_ago(30), period_to=f.days_ago(1))
		self.assertEqual(self.cycle_value(self.cycle, "other_cost"), 66.67)  # 2 ha x 30 days
		self.assertEqual(self.cycle_value(other, "other_cost"), 33.33)  # 1 ha x 30 days

	def test_overhead_before_a_crop_was_sown_is_not_charged_to_it(self):
		late = f.cycle(f.plot(name="South Field", area=2.0), sown=10, area=2.0)
		expense(90, period_from=f.days_ago(40), period_to=f.days_ago(11))
		self.assertEqual(self.cycle_value(self.cycle, "other_cost"), 90)
		self.assertEqual(self.cycle_value(late, "other_cost"), 0)

	def test_expense_period_must_make_sense(self):
		with self.assertRaises(frappe.ValidationError):
			expense(50, period_from=f.days_ago(1), period_to=f.days_ago(5), submit=False)
		with self.assertRaises(frappe.ValidationError):
			expense(0, submit=False)

	def test_work_logs(self):
		worker, tractor = f.worker(rate=5), f.equipment(cost=20)
		for values in (
			{"resource_type": "Worker", "worker": worker, "hours": 4},
			{"resource_type": "Equipment", "equipment": tractor, "hours": 3},
		):
			frappe.get_doc(
				{
					"doctype": "Agri Work Log",
					"farm": f.FARM,
					"crop_cycle": self.cycle.name,
					"activity": "Weeding",
					**values,
				}
			).insert()
		self.assertEqual(self.cycle_value(self.cycle, "labour_cost"), 20)
		self.assertEqual(self.cycle_value(self.cycle, "machinery_cost"), 60)
		self.assertEqual(frappe.db.get_value("Agri Equipment", tractor, "hours_used"), 3)
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc(
				{
					"doctype": "Agri Work Log",
					"farm": f.FARM,
					"resource_type": "Worker",
					"worker": worker,
					"hours": 30,
				}
			).insert()

	def test_produce_sale(self):
		lot = f.harvest(self.cycle, 1000)
		sale = f.sale(harvest=lot.name, quantity=400, rate=0.5)
		self.assertEqual(
			(sale.crop, sale.crop_cycle, sale.grade, sale.amount), ("Maize", self.cycle.name, "Grade A", 200)
		)
		self.assertEqual(stock.produce_balance(f.FARM, "Maize", "Grade A"), 600)
		self.assertEqual(self.cycle_value(self.cycle, "revenue"), 200)
		self.assertEqual(self.cycle_value(self.cycle, "profit"), 200)
		sale.cancel()
		self.assertEqual(stock.produce_balance(f.FARM, "Maize", "Grade A"), 1000)
		self.assertEqual(self.cycle_value(self.cycle, "revenue"), 0)

	def test_cannot_sell_more_than_is_in_store(self):
		f.harvest(self.cycle, 1000)
		with self.assertRaises(frappe.ValidationError):
			f.sale(crop_cycle=self.cycle.name, grade="Grade A", quantity=1200, rate=0.5)

	def test_profit_per_area(self):
		f.harvest(self.cycle, 1000)
		expense(300, "Crop Cycle", crop_cycle=self.cycle.name)
		f.sale(crop_cycle=self.cycle.name, grade="Grade A", quantity=1000, rate=0.5)
		figures = frappe.db.get_value(
			"Agri Crop Cycle",
			self.cycle.name,
			["revenue", "total_cost", "profit", "profit_per_area", "cost_per_unit"],
			as_dict=True,
		)
		self.assertEqual((figures.revenue, figures.total_cost, figures.profit), (500, 300, 200))
		self.assertEqual((figures.profit_per_area, figures.cost_per_unit), (100, 0.3))

	def test_milk_sale_needs_no_store(self):
		sale = f.sale(product_kind="Milk", herd=f.herd(), quantity=120, rate=0.45)
		self.assertEqual((sale.amount, sale.crop, sale.crop_cycle), (54, None, None))

	def test_sale_needs_a_crop(self):
		with self.assertRaises(frappe.ValidationError):
			f.sale(quantity=10, rate=1, submit=False)
