# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from agri_smart.utils import crops, emails, notify


class AgriTask(Document):
	def validate(self):
		crops.validate_task(self)

	def on_update(self):
		before = self.get_doc_before_save()
		if (
			self.assigned_to
			and (not before or before.assigned_to != self.assigned_to)
			and self.status in ("Open", "In Progress")
		):
			emails.task_assigned(self)
			notify.notify([self.assigned_to], self.title, doctype=self.doctype, name=self.name)
		notify.tasks_changed(self.farm, task=self.name)
