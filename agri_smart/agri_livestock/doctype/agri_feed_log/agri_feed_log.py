# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from agri_smart.utils import livestock, stock


class AgriFeedLog(Document):
	def validate(self):
		livestock.validate_feed(self)

	def on_submit(self):
		livestock.feed_submitted(self)

	def on_cancel(self):
		stock.reverse(self)
