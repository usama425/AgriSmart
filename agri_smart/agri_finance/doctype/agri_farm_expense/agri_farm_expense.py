# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from agri_smart.utils import accounting, finance


class AgriFarmExpense(Document):
	def validate(self):
		finance.validate_expense(self)

	def on_submit(self):
		accounting.expense_journal_entry(self)
		finance.expense_changed(self)

	def before_cancel(self):
		accounting.before_cancel(self)

	def on_cancel(self):
		finance.expense_changed(self)
