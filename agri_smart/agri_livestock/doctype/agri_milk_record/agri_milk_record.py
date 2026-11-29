# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from agri_smart.utils import livestock


class AgriMilkRecord(Document):
	def validate(self):
		livestock.validate_milk(self)

	def on_update(self):
		livestock.milk_updated(self)

	def after_delete(self):
		livestock.milk_updated(self)
