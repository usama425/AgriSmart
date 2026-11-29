"""The farm store: purchases raise the moving-average cost, applications take stock out at it, a
shortage stops an application unless negative stock is allowed, and cancelling reverses the movements."""

import frappe

from agri_smart.tests import factories as f
from agri_smart.tests.base import AgriTestCase
from agri_smart.utils import stock


class TestStock(AgriTestCase):
	def setUp(self):
		super().setUp()
		f.purchase(items=[(f.UREA, 100, 0.80)])
		f.purchase(items=[(f.UREA, 100, 1.00)])
		self.cycle = f.cycle(f.plot(), area=1.0)

	def balance(self):
		return stock.input_balance(f.FARM, f.UREA)

	def test_purchases_average_the_cost(self):
		b = self.balance()
		self.assertEqual((b.qty, b.value, b.rate), (200, 180, 0.9))
		product = frappe.db.get_value(
			"Agri Input", f.UREA, ["stock_qty", "stock_value", "valuation_rate"], as_dict=True
		)
		self.assertEqual((product.stock_qty, product.stock_value, product.valuation_rate), (200, 180, 0.9))

	def test_application_takes_stock_at_average_cost(self):
		draft = f.application(self.cycle, f.UREA, 50, submit=False)
		self.assertEqual((draft.valuation_rate, draft.cost), (0.9, 45))  # estimate before it moves
		draft.submit()
		self.assertEqual(frappe.db.get_value("Agri Input Application", draft.name, "cost"), 45)
		b = self.balance()
		self.assertEqual((b.qty, b.value), (150, 135))
		self.assertEqual(self.cycle_value(self.cycle, "input_cost"), 45)

	def test_shortage_stops_the_application(self):
		with self.assertRaises(frappe.ValidationError):
			f.application(self.cycle, f.UREA, 500)
		self.assertEqual(self.balance().qty, 200)

	def test_negative_stock_when_allowed(self):
		f.settings(allow_negative_stock=1)
		f.application(self.cycle, f.UREA, 250)
		self.assertEqual(self.balance().qty, -50)
		self.assertEqual(self.balance().value, 0)

	def test_cancel_reverses_the_movement(self):
		app = f.application(self.cycle, f.UREA, 50)
		app.cancel()
		b = self.balance()
		self.assertEqual((b.qty, b.value), (200, 180))
		entries = frappe.get_all(
			"Agri Stock Entry", filters={"voucher_no": app.name}, fields=["qty_change", "is_cancelled"]
		)
		self.assertEqual(sorted(e.qty_change for e in entries), [-50, 50])
		self.assertTrue(all(e.is_cancelled for e in entries))
		self.assertEqual(self.cycle_value(self.cycle, "input_cost"), 0)

	def test_used_purchase_cannot_be_cancelled(self):
		purchase = f.purchase(items=[(f.fungicide(), 10, 12.0)])
		f.application(self.cycle, f.fungicide(), 8)
		with self.assertRaises(frappe.ValidationError):
			purchase.cancel()

	def test_unused_purchase_can_be_cancelled(self):
		purchase = f.purchase(items=[(f.fungicide(), 10, 12.0)])
		purchase.cancel()
		self.assertEqual(stock.input_balance(f.FARM, f.fungicide()).qty, 0)

	def test_stock_is_kept_per_farm(self):
		f.farm(f.OTHER_FARM, "THF")
		self.assertEqual(stock.input_balance(f.OTHER_FARM, f.UREA).qty, 0)
		other = f.cycle(f.plot(f.OTHER_FARM), area=1.0)
		with self.assertRaises(frappe.ValidationError):
			f.application(other, f.UREA, 10)

	def test_purchase_totals(self):
		purchase = f.purchase(items=[(f.UREA, 10, 1.25), (f.fungicide(), 2, 12.5)], submit=False)
		self.assertEqual([r.amount for r in purchase.items], [12.5, 25])
		self.assertEqual(purchase.total, 37.5)
