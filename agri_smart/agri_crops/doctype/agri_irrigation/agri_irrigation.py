# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

from agri_smart.utils import crops


class AgriIrrigation(Document):
	def validate(self):
		crops.validate_irrigation(self)
		if not self.crop_cycle:
			self.crop_cycle = frappe.db.get_value("Agri Plot", self.plot, "current_cycle")

	def on_update(self):
		crops.refresh_cycle(self.crop_cycle)

	def after_delete(self):
		crops.refresh_cycle(self.crop_cycle)
