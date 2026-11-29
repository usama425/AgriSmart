"""Who sees which farm.

Agri Managers, Agri Accounts and System Managers see every farm. Everyone else (agronomists, field workers,
livestock officers) sees the farms they manage, created or are on the team of (the Team section of the
farm), and everything recorded on them: plots, crop cycles, tasks, applications, harvests, animals,
weather, expenses and stock. Crops, varieties, inputs and crop plans are shared by all farms.

The same rule drives list views and reports (``permission_query_conditions``), opening a document
(``has_permission``) and the desk pages and APIs (``require_farm_access``)."""

import frappe
from frappe import _

ALL_FARMS_ROLES = {"System Manager", "Agri Manager", "Agri Accounts"}
AGRI_ROLES = {
	"Agri Manager",
	"Agri Agronomist",
	"Agri Field Worker",
	"Agri Livestock Officer",
	"Agri Accounts",
}


def sees_all_farms(user: str | None = None) -> bool:
	user = user or frappe.session.user
	if user == "Administrator":
		return True
	return bool(ALL_FARMS_ROLES & set(frappe.get_roles(user)))


def _team_farms_sql(user: str) -> str:
	user = frappe.db.escape(user)
	return (
		f"(select fm.parent from `tabAgri Farm Member` fm where fm.parenttype = 'Agri Farm' and fm.user = {user} "
		f"union select f.name from `tabAgri Farm` f where f.manager = {user} or f.owner = {user})"
	)


def team_farms(user: str | None = None) -> list[str]:
	return frappe.db.sql_list(_team_farms_sql(user or frappe.session.user))


def can_access_farm(farm: str | None, user: str | None = None) -> bool:
	user = user or frappe.session.user
	if sees_all_farms(user):
		return True
	if not farm:
		return False
	return farm in team_farms(user)


def require_farm_access(farm: str | None, user: str | None = None):
	if not can_access_farm(farm, user):
		frappe.throw(_("You are not on the team of farm {0}.").format(farm), frappe.PermissionError)


def has_any_role(*roles: str, user: str | None = None) -> bool:
	user = user or frappe.session.user
	return user == "Administrator" or bool(set(roles) & set(frappe.get_roles(user)))


def require_role(*roles: str):
	if not has_any_role("System Manager", "Agri Manager", *roles):
		frappe.throw(_("You are not permitted to do this."), frappe.PermissionError)


def has_app_permission() -> bool:
	return has_any_role("System Manager", *AGRI_ROLES)


def farm_condition(column: str, user: str | None = None) -> str:
	"""For report SQL: '' for users who see every farm, otherwise ' and <column> in (their farms)'."""
	user = user or frappe.session.user
	if sees_all_farms(user):
		return ""
	return f" and {column} in {_team_farms_sql(user)}"


# ---------------------------------------------------------------- list views and reports


def _farm_query(doctype: str, user: str | None, field: str = "farm") -> str:
	user = user or frappe.session.user
	if sees_all_farms(user):
		return ""
	return f"`tab{doctype}`.`{field}` in {_team_farms_sql(user)}"


def farm_query(user=None):
	return _farm_query("Agri Farm", user, "name")


def _make(doctype: str):
	def query(user=None):
		return _farm_query(doctype, user)

	query.__name__ = "query_" + frappe.scrub(doctype)
	return query


FARM_DOCTYPES = (
	"Agri Plot",
	"Agri Worker",
	"Agri Equipment",
	"Agri Crop Cycle",
	"Agri Task",
	"Agri Input Application",
	"Agri Scouting",
	"Agri Harvest",
	"Agri Irrigation",
	"Agri Soil Test",
	"Agri Herd",
	"Agri Animal",
	"Agri Health Event",
	"Agri Breeding Event",
	"Agri Weight Record",
	"Agri Milk Record",
	"Agri Feed Log",
	"Agri Weather Log",
	"Agri Weather Alert",
	"Agri Farm Expense",
	"Agri Work Log",
	"Agri Produce Sale",
	"Agri Input Purchase",
	"Agri Stock Entry",
)

plot_query = _make("Agri Plot")
worker_query = _make("Agri Worker")
equipment_query = _make("Agri Equipment")
crop_cycle_query = _make("Agri Crop Cycle")
task_query = _make("Agri Task")
application_query = _make("Agri Input Application")
scouting_query = _make("Agri Scouting")
harvest_query = _make("Agri Harvest")
irrigation_query = _make("Agri Irrigation")
soil_test_query = _make("Agri Soil Test")
herd_query = _make("Agri Herd")
animal_query = _make("Agri Animal")
health_query = _make("Agri Health Event")
breeding_query = _make("Agri Breeding Event")
weight_query = _make("Agri Weight Record")
milk_query = _make("Agri Milk Record")
feed_query = _make("Agri Feed Log")
weather_query = _make("Agri Weather Log")
weather_alert_query = _make("Agri Weather Alert")
expense_query = _make("Agri Farm Expense")
work_log_query = _make("Agri Work Log")
sale_query = _make("Agri Produce Sale")
purchase_query = _make("Agri Input Purchase")
stock_query = _make("Agri Stock Entry")


# ---------------------------------------------------------------- opening a document


def farm_permission(doc, ptype=None, user=None):
	"""Documents that belong to a farm. New documents are allowed here; the role permissions still apply."""
	user = user or frappe.session.user
	if sees_all_farms(user):
		return True
	if doc.doctype == "Agri Farm":
		if doc.get("__islocal") or not doc.name or user in (doc.owner, doc.manager):
			return True
		return can_access_farm(doc.name, user)
	farm = doc.get("farm")
	if not farm:
		return True
	return can_access_farm(farm, user)


def grant_role(user: str | None, role: str):
	"""Give an existing, enabled user a role directly (used for workers given a login)."""
	if not user or user in ("Administrator", "Guest") or not frappe.db.get_value("User", user, "enabled"):
		return
	if frappe.db.exists("Has Role", {"parent": user, "parenttype": "User", "role": role}):
		return
	now = frappe.utils.now_datetime()
	frappe.get_doc(
		{
			"doctype": "Has Role",
			"parent": user,
			"parenttype": "User",
			"parentfield": "roles",
			"role": role,
			"creation": now,
			"modified": now,
			"owner": "Administrator",
			"modified_by": "Administrator",
		}
	).db_insert()
	frappe.clear_cache(user=user)
