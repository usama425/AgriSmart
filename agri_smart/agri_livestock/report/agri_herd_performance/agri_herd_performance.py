# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

"""Each herd (or each animal): head count, weight and daily gain, milk, and what feed and health cost."""

import frappe
from frappe import _
from frappe.utils import add_days, flt, getdate, nowdate

from agri_smart.utils.permissions import farm_condition


def execute(filters=None):
	filters = frappe._dict(filters or {})
	start = getdate(filters.from_date or add_days(nowdate(), -30))
	end = getdate(filters.to_date or nowdate())
	days = max(1, (end - start).days + 1)
	values = {"farm": filters.farm, "start": start, "end": end}
	farm = "and h.farm = %(farm)s" if filters.farm else ""
	if filters.view == "By Animal":
		return by_animal(filters, values, days)
	herds = frappe.db.sql(
		f"""select h.name as herd, h.species, h.purpose, h.head_count, h.average_weight, h.under_withdrawal
		from `tabAgri Herd` h where h.is_active = 1 {farm}{farm_condition("h.farm")} order by h.name""",
		values,
		as_dict=True,
	)
	for h in herds:
		h.adg = frappe.db.sql(
			"select avg(adg) from `tabAgri Animal` where herd = %s and status = 'Active' and adg is not null",
			h.herd,
		)[0][0]
		milk = frappe.db.sql(
			"""select sum(case when discarded = 0 then litres else 0 end), sum(case when discarded = 1 then litres else 0 end)
			from `tabAgri Milk Record` where herd = %s and milk_date between %s and %s""",
			(h.herd, start, end),
		)[0]
		h.milk_per_day = round(flt(milk[0]) / days, 1)
		h.discarded = flt(milk[1])
		h.feed_cost = flt(
			frappe.db.sql(
				"select sum(cost) from `tabAgri Feed Log` where herd = %s and docstatus = 1 and feed_date between %s and %s",
				(h.herd, start, end),
			)[0][0]
		)
		h.health_cost = flt(
			frappe.db.sql(
				"""select sum(input_cost + vet_fee) from `tabAgri Health Event`
				where herd = %s and docstatus = 1 and event_date between %s and %s""",
				(h.herd, start, end),
			)[0][0]
		)
		h.cost_per_head_day = (
			round((h.feed_cost + h.health_cost) / (flt(h.head_count) * days), 3)
			if flt(h.head_count)
			else None
		)
	columns = [
		{"label": _("Herd"), "fieldname": "herd", "fieldtype": "Link", "options": "Agri Herd", "width": 160},
		{"label": _("Species"), "fieldname": "species", "fieldtype": "Data", "width": 90},
		{"label": _("Purpose"), "fieldname": "purpose", "fieldtype": "Data", "width": 90},
		{"label": _("Head"), "fieldname": "head_count", "fieldtype": "Int", "width": 70},
		{
			"label": _("Avg Weight (kg)"),
			"fieldname": "average_weight",
			"fieldtype": "Float",
			"precision": 1,
			"width": 110,
		},
		{
			"label": _("Avg Daily Gain (kg)"),
			"fieldname": "adg",
			"fieldtype": "Float",
			"precision": 3,
			"width": 130,
		},
		{
			"label": _("Milk a Day (L)"),
			"fieldname": "milk_per_day",
			"fieldtype": "Float",
			"precision": 1,
			"width": 110,
		},
		{
			"label": _("Milk Discarded (L)"),
			"fieldname": "discarded",
			"fieldtype": "Float",
			"precision": 1,
			"width": 130,
		},
		{"label": _("Feed Cost"), "fieldname": "feed_cost", "fieldtype": "Currency", "width": 100},
		{"label": _("Health Cost"), "fieldname": "health_cost", "fieldtype": "Currency", "width": 100},
		{
			"label": _("Cost per Head per Day"),
			"fieldname": "cost_per_head_day",
			"fieldtype": "Currency",
			"width": 150,
		},
		{"label": _("Under Withdrawal"), "fieldname": "under_withdrawal", "fieldtype": "Int", "width": 120},
	]
	return columns, herds


def by_animal(filters, values, days):
	farm = "and a.farm = %(farm)s" if filters.farm else ""
	data = frappe.db.sql(
		f"""select a.name as animal, a.animal_name, a.herd, a.sex, a.breed, a.current_weight, a.adg, a.breeding_status,
			a.lactation_number, a.withdrawal_milk_until,
			(select sum(m.litres) from `tabAgri Milk Record` m where m.animal = a.name and m.discarded = 0
				and m.milk_date between %(start)s and %(end)s) as milk
		from `tabAgri Animal` a where a.status = 'Active' {farm}{farm_condition("a.farm")} order by a.herd, a.name""",
		values,
		as_dict=True,
	)
	for row in data:
		row.milk_per_day = round(flt(row.milk) / days, 1) if row.milk else None
	columns = [
		{
			"label": _("Animal"),
			"fieldname": "animal",
			"fieldtype": "Link",
			"options": "Agri Animal",
			"width": 110,
		},
		{"label": _("Name"), "fieldname": "animal_name", "fieldtype": "Data", "width": 110},
		{"label": _("Herd"), "fieldname": "herd", "fieldtype": "Link", "options": "Agri Herd", "width": 140},
		{"label": _("Sex"), "fieldname": "sex", "fieldtype": "Data", "width": 70},
		{"label": _("Breed"), "fieldname": "breed", "fieldtype": "Data", "width": 100},
		{
			"label": _("Weight (kg)"),
			"fieldname": "current_weight",
			"fieldtype": "Float",
			"precision": 1,
			"width": 100,
		},
		{
			"label": _("Daily Gain (kg)"),
			"fieldname": "adg",
			"fieldtype": "Float",
			"precision": 3,
			"width": 110,
		},
		{
			"label": _("Milk a Day (L)"),
			"fieldname": "milk_per_day",
			"fieldtype": "Float",
			"precision": 1,
			"width": 110,
		},
		{"label": _("Lactation"), "fieldname": "lactation_number", "fieldtype": "Int", "width": 80},
		{"label": _("Breeding"), "fieldname": "breeding_status", "fieldtype": "Data", "width": 90},
		{
			"label": _("Milk Withdrawal Until"),
			"fieldname": "withdrawal_milk_until",
			"fieldtype": "Date",
			"width": 150,
		},
	]
	return columns, data
