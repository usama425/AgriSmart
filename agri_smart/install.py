import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from agri_smart.utils.settings import erpnext_installed

ROLES = ("Agri Manager", "Agri Agronomist", "Agri Field Worker", "Agri Livestock Officer", "Agri Accounts")

CROPS = [
	# name, category, yield unit, typical yield / ha, base °C, cut-off °C, root depth m,
	# N, P2O5, K2O kg/ha, Kc early / mid / late, colour
	("Maize", "Cereal", "kg", 6000, 10, 30, 1.0, 120, 60, 40, 0.3, 1.2, 0.6, "#eab308"),
	("Wheat", "Cereal", "kg", 4500, 0, 26, 1.0, 100, 50, 30, 0.4, 1.15, 0.3, "#d97706"),
	("Beans", "Pulse", "kg", 1800, 10, 30, 0.6, 20, 50, 30, 0.4, 1.15, 0.35, "#84cc16"),
	("Tomato", "Vegetable", "kg", 60000, 10, 30, 0.7, 150, 80, 200, 0.6, 1.15, 0.8, "#dc2626"),
	("Potato", "Tuber", "kg", 25000, 7, 30, 0.4, 150, 100, 200, 0.5, 1.15, 0.75, "#a16207"),
	("Cabbage", "Vegetable", "kg", 40000, 5, 30, 0.5, 150, 60, 150, 0.7, 1.05, 0.95, "#22c55e"),
]
FERTILISERS = [
	# name, N, P2O5, K2O %
	("Urea 46-0-0", 46, 0, 0),
	("DAP 18-46-0", 18, 46, 0),
	("CAN 26-0-0", 26, 0, 0),
	("NPK 17-17-17", 17, 17, 17),
	("MOP 0-0-60", 0, 0, 60),
]


def get_custom_fields() -> dict:
	"""Accounting fields added to AgriSmart's own DocTypes when ERPNext is installed."""

	def account(fieldname, label, after, description=None):
		field = {
			"fieldname": fieldname,
			"fieldtype": "Link",
			"label": label,
			"options": "Account",
			"insert_after": after,
		}
		if description:
			field["description"] = description
		return field

	link = {
		"fieldtype": "Link",
		"options": "Journal Entry",
		"read_only": 1,
		"no_copy": 1,
		"allow_on_submit": 1,
		"label": "Journal Entry",
	}
	return {
		"AgriSmart Settings": [
			{
				"fieldname": "accounting_tab",
				"fieldtype": "Tab Break",
				"label": "Accounting",
				"insert_after": "trace_show_inputs",
			},
			{
				"fieldname": "accounting_section",
				"fieldtype": "Section Break",
				"label": "ERPNext",
				"insert_after": "accounting_tab",
				"description": "Sales, farm expenses and input purchases become draft Journal Entries for your accountant to review.",
			},
			{
				"fieldname": "post_to_erpnext",
				"fieldtype": "Check",
				"label": "Post to ERPNext",
				"insert_after": "accounting_section",
			},
			{
				"fieldname": "company",
				"fieldtype": "Link",
				"label": "Company",
				"options": "Company",
				"insert_after": "post_to_erpnext",
			},
			{
				"fieldname": "cost_center",
				"fieldtype": "Link",
				"label": "Cost Center",
				"options": "Cost Center",
				"insert_after": "company",
			},
			account(
				"receivable_account",
				"Receivable Account",
				"cost_center",
				"Debited with sales (a bank account for cash sales).",
			),
			account(
				"payable_account",
				"Payable Account",
				"receivable_account",
				"Credited with expenses and purchases.",
			),
			{
				"fieldname": "accounting_column",
				"fieldtype": "Column Break",
				"insert_after": "payable_account",
			},
			account("crop_income_account", "Crop Income Account", "accounting_column"),
			account(
				"livestock_income_account",
				"Livestock Income Account",
				"crop_income_account",
				"Milk and animals. Empty = crop income.",
			),
			account("expense_account", "Farm Expense Account", "livestock_income_account"),
			account(
				"inputs_account",
				"Inputs Account",
				"expense_account",
				"Stock or expense account for inputs bought. Empty = farm expense.",
			),
		],
		"Agri Produce Sale": [{"fieldname": "journal_entry", "insert_after": "notes", **link}],
		"Agri Farm Expense": [{"fieldname": "journal_entry", "insert_after": "bill", **link}],
		"Agri Input Purchase": [{"fieldname": "journal_entry", "insert_after": "notes", **link}],
	}


def sync_custom_fields():
	if erpnext_installed():
		create_custom_fields(get_custom_fields(), update=True)


def after_install():
	create_roles()
	create_masters()
	setup_settings()
	sync_custom_fields()
	frappe.db.commit()
	print(_("AgriSmart installed. Open /desk/agrismart to get started."))


def after_migrate():
	# ERPNext may be installed after AgriSmart, so (re)apply the accounting fields on every migrate
	create_roles()
	sync_custom_fields()


def before_tests():
	frappe.clear_cache()
	after_install()


def before_uninstall():
	for doctype, fields in get_custom_fields().items():
		for field in fields:
			frappe.db.delete("Custom Field", {"dt": doctype, "fieldname": field["fieldname"]})


def create_roles():
	for role in ROLES:
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1}).insert(
				ignore_permissions=True
			)


def create_masters():
	for name, category, unit, typical, base, cap, root, n, p, k, kc1, kc2, kc3, color in CROPS:
		if not frappe.db.exists("Agri Crop", name):
			frappe.get_doc(
				{
					"doctype": "Agri Crop",
					"crop_name": name,
					"category": category,
					"yield_unit": unit,
					"standard_yield": typical,
					"gdd_base": base,
					"gdd_cap": cap,
					"root_depth": root,
					"n_requirement": n,
					"p_requirement": p,
					"k_requirement": k,
					"kc_initial": kc1,
					"kc_mid": kc2,
					"kc_end": kc3,
					"color": color,
				}
			).insert(ignore_permissions=True)
	for name, n, p, k in FERTILISERS:
		if not frappe.db.exists("Agri Input", name):
			frappe.get_doc(
				{
					"doctype": "Agri Input",
					"input_name": name,
					"input_type": "Fertiliser",
					"unit": "kg",
					"n_percent": n,
					"p_percent": p,
					"k_percent": k,
				}
			).insert(ignore_permissions=True)


def setup_settings():
	settings = frappe.get_single("AgriSmart Settings")
	for df in settings.meta.fields:
		if (
			df.default
			and df.fieldtype not in ("Section Break", "Column Break", "Tab Break", "Check")
			and settings.get(df.fieldname) in (None, "", 0)
		):
			settings.set(df.fieldname, df.default)
	settings.flags.ignore_mandatory = True
	settings.flags.ignore_permissions = True
	settings.save()
