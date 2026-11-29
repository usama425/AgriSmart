# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from agri_smart.utils import livestock


class AgriWeightRecord(Document):
	def validate(self):
		livestock.validate_weight(self)

	def on_update(self):
		livestock.weight_updated(self)
