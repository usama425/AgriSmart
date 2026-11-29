# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from agri_smart.utils import accounting, finance


class AgriProduceSale(Document):
	def validate(self):
		finance.validate_sale(self)

	def on_submit(self):
		finance.sale_submitted(self)

	def before_cancel(self):
		accounting.before_cancel(self)

	def on_cancel(self):
		finance.sale_cancelled(self)
