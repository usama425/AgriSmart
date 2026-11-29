# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from agri_smart.utils.permissions import grant_role


class AgriWorker(Document):
	def on_update(self):
		# a worker given a login can open their tasks
		if self.user:
			grant_role(self.user, "Agri Field Worker")
