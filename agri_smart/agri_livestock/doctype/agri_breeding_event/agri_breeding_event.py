# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from agri_smart.utils import livestock


class AgriBreedingEvent(Document):
	def validate(self):
		livestock.validate_breeding(self)

	def on_update(self):
		livestock.breeding_updated(self)
