# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class AgriFarm(Document):
	def validate(self):
		self.farm_code = re.sub(r"[^A-Z0-9]", "", (self.farm_code or "").upper())[:8]
		if not self.farm_code:
			frappe.throw(_("Enter a short farm code (letters and digits)."))
		if not -90 <= flt(self.latitude) <= 90 or not -180 <= flt(self.longitude) <= 180:
			frappe.throw(_("Latitude must be between -90 and 90, and longitude between -180 and 180."))
		users = [m.user for m in self.members]
		if len(users) != len(set(users)):
			frappe.throw(_("Someone is on the team twice."))

	def on_trash(self):
		if frappe.db.exists("Agri Plot", {"farm": self.name}) or frappe.db.exists(
			"Agri Animal", {"farm": self.name}
		):
			frappe.throw(_("This farm has plots or animals: make it inactive instead."))
