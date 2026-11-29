# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from agri_smart.utils import crops


class AgriInputApplication(Document):
	def validate(self):
		crops.validate_application(self)

	def on_submit(self):
		crops.application_submitted(self)

	def on_cancel(self):
		crops.application_cancelled(self)
