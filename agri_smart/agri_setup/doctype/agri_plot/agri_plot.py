# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from agri_smart.utils import crops


class AgriPlot(Document):
	def autoname(self):
		# "North Field (Green Valley Farm)": readable in links, unique across farms
		self.name = f"{self.plot_name.strip()} ({self.farm})"

	def validate(self):
		crops.validate_plot(self)

	def on_update(self):
		crops.refresh_farm_area(self.farm)
		crops.refresh_plot(self.name)

	def on_trash(self):
		if frappe.db.exists("Agri Crop Cycle", {"plot": self.name}):
			frappe.throw(_("This plot has crop cycles: make it inactive instead."))

	def after_delete(self):
		crops.refresh_farm_area(self.farm)
