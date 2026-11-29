# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint


class AgriVariety(Document):
	def autoname(self):
		self.name = f"{self.crop} {self.variety_name.strip()}"

	def validate(self):
		if cint(self.days_to_maturity) <= 0:
			frappe.throw(_("Enter the days from sowing to maturity."))
