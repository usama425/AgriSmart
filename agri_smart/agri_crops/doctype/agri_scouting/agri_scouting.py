# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from agri_smart.utils import emails, notify
from agri_smart.utils.settings import setting

LEVELS = {"Low": 1, "Medium": 2, "High": 3, "Critical": 4}


class AgriScouting(Document):
	def validate(self):
		if self.crop_cycle:
			cycle = frappe.db.get_value("Agri Crop Cycle", self.crop_cycle, ["farm", "plot"], as_dict=True)
			self.farm, self.plot = cycle.farm, cycle.plot
		elif self.plot:
			self.crop_cycle = frappe.db.get_value("Agri Plot", self.plot, "current_cycle")
		if frappe.db.get_value("Agri Plot", self.plot, "farm") != self.farm:
			frappe.throw(_("Plot {0} is not on farm {1}.").format(self.plot, self.farm))

	def on_update(self):
		before = self.get_doc_before_save()
		threshold = LEVELS.get(setting("scouting_alert_severity", "High"), 3)
		level = LEVELS.get(self.severity, 0)
		if (
			level >= threshold
			and (not before or LEVELS.get(before.severity, 0) < threshold)
			and self.status != "Resolved"
		):
			notify.notify(
				notify.farm_team(self.farm, ("Manager", "Agronomist")),
				_("{0} {1} on {2}").format(_(self.severity), self.issue, self.plot),
				doctype=self.doctype,
				name=self.name,
			)
			emails.scouting_alert(self)
