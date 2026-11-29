# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from agri_smart.utils import crops


class AgriHarvest(Document):
	def validate(self):
		crops.validate_harvest(self)

	def on_submit(self):
		crops.harvest_submitted(self)

	def on_cancel(self):
		crops.harvest_cancelled(self)
