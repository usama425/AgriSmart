# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class AgriInput(Document):
	def validate(self):
		if flt(self.n_percent) + flt(self.p_percent) + flt(self.k_percent) > 100:
			frappe.throw(_("N, P2O5 and K2O can't add up to more than 100%."))
		if self.input_type != "Fertiliser":
			self.n_percent = self.p_percent = self.k_percent = 0
