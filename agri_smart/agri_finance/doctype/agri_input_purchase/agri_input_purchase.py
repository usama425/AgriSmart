# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from agri_smart.utils import accounting, finance


class AgriInputPurchase(Document):
	def validate(self):
		finance.validate_purchase(self)

	def on_submit(self):
		finance.purchase_submitted(self)

	def before_cancel(self):
		accounting.before_cancel(self)

	def on_cancel(self):
		finance.purchase_cancelled(self)
