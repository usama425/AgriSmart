# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

"""Every breeding female: where she is in the cycle, what is due next, days open and the calving interval."""

import frappe
from frappe import _
from frappe.utils import getdate, nowdate

from agri_smart.utils import calculations as calc
from agri_smart.utils.permissions import farm_condition


def execute(filters=None):
	filters = frappe._dict(filters or {})
	conditions = [
		"a.status = 'Active'",
		"a.sex = 'Female'",
		"a.species in ('Cattle', 'Goats', 'Sheep', 'Pigs', 'Rabbits')",
	]
	for field in ("farm", "herd", "breeding_status"):
		if filters.get(field):
			conditions.append(f"a.{field} = %({field})s")
	data = frappe.db.sql(
		f"""select a.name as animal, a.animal_name, a.herd, a.species, a.breeding_status, a.last_service,
			a.pregnancy_check_due, a.expected_due, a.dry_off_due, a.last_calving, a.lactation_number, a.date_of_birth
		from `tabAgri Animal` a where {" and ".join(conditions)}{farm_condition("a.farm")}
		order by coalesce(a.expected_due, a.pregnancy_check_due, '2999-12-31'), a.name""",
		filters,
		as_dict=True,
	)
	today = getdate(nowdate())
	for row in data:
		births = frappe.get_all(
			"Agri Breeding Event", filters={"animal": row.animal, "event_type": "Birth"}, pluck="event_date"
		)
		row.calving_interval = calc.calving_interval(births)
		row.days_open = (
			(today - getdate(row.last_calving)).days
			if row.last_calving and row.breeding_status in ("Open", "Served")
			else None
		)
		row.age_months = calc.age_months(row.date_of_birth, today)
		row.next = next(
			(
				label
				for label, value in (
					(_("Pregnancy check"), row.pregnancy_check_due),
					(_("Dry off"), row.dry_off_due),
					(_("Birth"), row.expected_due),
				)
				if value
			),
			None,
		)
	columns = [
		{
			"label": _("Animal"),
			"fieldname": "animal",
			"fieldtype": "Link",
			"options": "Agri Animal",
			"width": 110,
		},
		{"label": _("Name"), "fieldname": "animal_name", "fieldtype": "Data", "width": 100},
		{"label": _("Herd"), "fieldname": "herd", "fieldtype": "Link", "options": "Agri Herd", "width": 130},
		{"label": _("Status"), "fieldname": "breeding_status", "fieldtype": "Data", "width": 90},
		{"label": _("Age (Months)"), "fieldname": "age_months", "fieldtype": "Int", "width": 100},
		{"label": _("Last Served"), "fieldname": "last_service", "fieldtype": "Date", "width": 100},
		{"label": _("Check Due"), "fieldname": "pregnancy_check_due", "fieldtype": "Date", "width": 100},
		{"label": _("Dry Off Due"), "fieldname": "dry_off_due", "fieldtype": "Date", "width": 100},
		{"label": _("Expected Birth"), "fieldname": "expected_due", "fieldtype": "Date", "width": 110},
		{"label": _("Next"), "fieldname": "next", "fieldtype": "Data", "width": 120},
		{"label": _("Last Birth"), "fieldname": "last_calving", "fieldtype": "Date", "width": 100},
		{"label": _("Lactation"), "fieldname": "lactation_number", "fieldtype": "Int", "width": 80},
		{"label": _("Days Open"), "fieldname": "days_open", "fieldtype": "Int", "width": 90},
		{
			"label": _("Calving Interval (Days)"),
			"fieldname": "calving_interval",
			"fieldtype": "Int",
			"width": 150,
		},
	]
	return columns, data
