# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class AgriCrop(Document):
	def validate(self):
		for field in ("kc_initial", "kc_mid", "kc_end"):
			if not 0 <= flt(self.get(field)) <= 2:
				frappe.throw(_("Crop coefficients are between 0 and 2."))
		if self.gdd_cap and self.gdd_base is not None and flt(self.gdd_cap) <= flt(self.gdd_base):
			frappe.throw(_("The upper cut-off must be above the base temperature."))
