# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from agri_smart.utils import livestock


class AgriHealthEvent(Document):
	def validate(self):
		livestock.validate_health(self)

	def on_submit(self):
		livestock.health_submitted(self)

	def on_cancel(self):
		livestock.health_cancelled(self)
