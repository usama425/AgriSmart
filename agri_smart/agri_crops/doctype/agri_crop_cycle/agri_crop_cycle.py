# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from agri_smart.utils import crops


class AgriCropCycle(Document):
	def validate(self):
		crops.validate_cycle(self)

	def on_update(self):
		crops.cycle_updated(self)
		crops.refresh_cycle(self.name)

	def on_trash(self):
		for doctype in ("Agri Harvest", "Agri Input Application", "Agri Produce Sale"):
			if frappe.db.exists(doctype, {"crop_cycle": self.name, "docstatus": 1}):
				frappe.throw(_("This crop cycle has submitted records: abandon it instead of deleting it."))
		for task in frappe.get_all(
			"Agri Task",
			filters={"crop_cycle": self.name, "status": ("in", ("Open", "Skipped"))},
			pluck="name",
		):
			frappe.delete_doc("Agri Task", task, ignore_permissions=True)

	def after_delete(self):
		crops.refresh_plot(self.plot)
