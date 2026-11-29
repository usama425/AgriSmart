# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from agri_smart.utils import finance


class AgriWorkLog(Document):
	def validate(self):
		finance.validate_work_log(self)

	def on_update(self):
		finance.work_log_changed(self)

	def after_delete(self):
		finance.work_log_changed(self)
