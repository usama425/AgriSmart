# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from agri_smart.utils import livestock


class AgriAnimal(Document):
	def validate(self):
		livestock.validate_animal(self)

	def on_update(self):
		livestock.refresh_herd(self.herd)
		before = self.get_doc_before_save()
		if before and before.herd and before.herd != self.herd:
			livestock.refresh_herd(before.herd)
