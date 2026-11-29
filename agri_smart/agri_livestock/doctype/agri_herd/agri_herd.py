# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from agri_smart.utils import livestock


class AgriHerd(Document):
	def validate(self):
		if self.paddock and frappe.db.get_value("Agri Plot", self.paddock, "farm") != self.farm:
			frappe.throw(_("Paddock {0} is on another farm.").format(self.paddock))

	def on_update(self):
		livestock.refresh_herd(self.name)

	def on_trash(self):
		if frappe.db.exists("Agri Animal", {"herd": self.name}):
			frappe.throw(_("This herd has animals: move them first, or make the herd inactive."))
