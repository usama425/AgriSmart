# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint


class AgriCropPlan(Document):
	def validate(self):
		if self.variety and frappe.db.get_value("Agri Variety", self.variety, "crop") != self.crop:
			frappe.throw(_("Variety {0} is not a variety of {1}.").format(self.variety, self.crop))
		for stage in self.stages:
			if cint(stage.end_day) < cint(stage.start_day):
				frappe.throw(_("Stage {0} ends before it starts.").format(stage.stage_name))
		for task in self.tasks:
			if cint(task.repeat_every) < 0:
				frappe.throw(_("Task {0}: the repeat can't be negative.").format(task.task_title))
			if cint(task.repeat_every) and cint(task.repeat_until) <= cint(task.day):
				frappe.throw(_("Task {0}: set the day the repeats stop.").format(task.task_title))
			if task.input and not task.rate:
				frappe.throw(_("Task {0}: enter the input rate per area unit.").format(task.task_title))
