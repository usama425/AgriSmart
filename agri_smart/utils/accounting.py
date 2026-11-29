"""Optional ERPNext accounting.

With ERPNext installed and "Post to ERPNext" ticked in AgriSmart Settings, submitted documents become
draft Journal Entries for the accountant:
- a produce or animal sale debits the receivable (or bank) account and credits crop or livestock income;
- a farm expense debits the expense account and credits the payable account;
- an input purchase debits the inputs (stock or expense) account and credits the payable account.
Without ERPNext none of this runs: the fields do not exist and the hooks do nothing."""

import frappe
from frappe import _
from frappe.utils import cint, get_link_to_form

from agri_smart.utils import calculations as calc
from agri_smart.utils.settings import erpnext_installed, get_settings, settings_link

LINKED = ("Agri Produce Sale", "Agri Farm Expense", "Agri Input Purchase")


def _require(value, label):
	if not value:
		frappe.throw(
			_("Set {0} in {1}.").format(
				frappe.bold(_(label)), settings_link() + " (" + _("Accounting tab") + ")"
			),
			title=_("Setup Required"),
		)
	return value


def posting_enabled(doctype: str) -> bool:
	return (
		erpnext_installed()
		and frappe.get_meta(doctype).has_field("journal_entry")
		and bool(cint(get_settings().get("post_to_erpnext")))
	)


def _journal(doc, posting_date, remark: str, debit_account: str, credit_account: str, amount: float):
	settings = get_settings()
	company = _require(settings.get("company"), "Company")
	cost_center = settings.get("cost_center") or frappe.get_cached_value("Company", company, "cost_center")
	je = frappe.new_doc("Journal Entry")
	je.update(
		{
			"voucher_type": "Journal Entry",
			"company": company,
			"posting_date": posting_date,
			"user_remark": remark,
		}
	)
	for account, debit, credit in ((debit_account, amount, 0), (credit_account, 0, amount)):
		je.append(
			"accounts",
			{
				"account": account,
				"debit_in_account_currency": calc.money(debit),
				"credit_in_account_currency": calc.money(credit),
				"cost_center": cost_center,
			},
		)
	je.flags.ignore_permissions = True
	je.insert()
	doc.db_set("journal_entry", je.name)
	return je.name


def sale_journal_entry(doc):
	if not posting_enabled(doc.doctype) or not doc.amount:
		return None
	settings = get_settings()
	income = settings.get("livestock_income_account") if doc.product in ("Milk", "Animals") else None
	income = income or settings.get("crop_income_account")
	return _journal(
		doc,
		doc.sale_date,
		_("Sale {0} to {1}").format(doc.name, doc.buyer),
		_require(settings.get("receivable_account"), "Receivable Account"),
		_require(income, "Crop Income Account"),
		doc.amount,
	)


def expense_journal_entry(doc):
	if not posting_enabled(doc.doctype):
		return None
	settings = get_settings()
	return _journal(
		doc,
		doc.expense_date,
		_("Farm expense {0}: {1}").format(doc.name, doc.description),
		_require(settings.get("expense_account"), "Expense Account"),
		_require(settings.get("payable_account"), "Payable Account"),
		doc.amount,
	)


def purchase_journal_entry(doc):
	if not posting_enabled(doc.doctype) or not doc.total:
		return None
	settings = get_settings()
	return _journal(
		doc,
		doc.purchase_date,
		_("Input purchase {0} from {1}").format(doc.name, doc.supplier),
		_require(settings.get("inputs_account") or settings.get("expense_account"), "Inputs Account"),
		_require(settings.get("payable_account"), "Payable Account"),
		doc.total,
	)


def before_cancel(doc):
	"""A draft entry goes with the document; a submitted one must be cancelled by the accountant first."""
	name = doc.get("journal_entry")
	if not name or not frappe.db.exists("Journal Entry", name):
		return
	if frappe.db.get_value("Journal Entry", name, "docstatus") == 1:
		frappe.throw(
			_("Cancel Journal Entry {0} in accounts first.").format(get_link_to_form("Journal Entry", name)),
			title=_("Booked in Accounts"),
		)
	doc.db_set("journal_entry", None)
	frappe.delete_doc("Journal Entry", name, ignore_permissions=True)


def on_journal_entry_cancel(doc, method=None):
	doc.ignore_linked_doctypes = (*tuple(doc.get("ignore_linked_doctypes") or ()), *LINKED)
	_unlink(doc)


def on_journal_entry_trash(doc, method=None):
	_unlink(doc)


def _unlink(doc):
	for doctype in LINKED:
		if frappe.db.has_column(doctype, "journal_entry"):
			frappe.db.sql(
				f"update `tab{doctype}` set journal_entry = null where journal_entry = %s", doc.name
			)
