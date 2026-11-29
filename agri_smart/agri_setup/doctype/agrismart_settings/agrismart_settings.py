# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt


class AgriSmartSettings(Document):
	def validate(self):
		if flt(self.heat_threshold) <= flt(self.frost_threshold):
			frappe.throw(_("The heat threshold must be above the frost threshold."))
		if cint(self.request_timeout) < 3:
			self.request_timeout = 3
		before = self.get_doc_before_save()
		if before and before.area_unit != self.area_unit and frappe.db.count("Agri Plot"):
			frappe.msgprint(
				_(
					"Plots already entered keep their numbers: check their areas after changing the area unit."
				),
				indicator="orange",
			)
