"""Money on the farm: expenses, the hours people and machines worked, produce and animal sales, and input
purchases. Each lands on the crop cycle or herd it belongs to, so a cycle's cost and profit per area are
always current. Farm overheads (rent, insurance...) are shared out between the crops in the ground during
their period, by area and days."""

import frappe
from frappe import _
from frappe.utils import flt, getdate

from agri_smart.utils import calculations as calc
from agri_smart.utils import crops, livestock, stock


def validate_expense(doc):
	if flt(doc.amount) <= 0:
		frappe.throw(_("The amount must be more than zero."))
	if doc.allocate_to == "Crop Cycle":
		if frappe.db.get_value("Agri Crop Cycle", doc.crop_cycle, "farm") != doc.farm:
			frappe.throw(_("Crop cycle {0} is on another farm.").format(doc.crop_cycle))
		doc.herd = doc.period_from = doc.period_to = None
	elif doc.allocate_to == "Herd":
		if frappe.db.get_value("Agri Herd", doc.herd, "farm") != doc.farm:
			frappe.throw(_("Herd {0} is on another farm.").format(doc.herd))
		doc.crop_cycle = doc.period_from = doc.period_to = None
	else:
		doc.crop_cycle = doc.herd = None
		doc.period_from = doc.period_from or doc.expense_date
		doc.period_to = doc.period_to or doc.period_from
		if getdate(doc.period_to) < getdate(doc.period_from):
			frappe.throw(_("The period must end after it starts."))


def expense_changed(doc):
	"""Refresh what the expense is charged to: one cycle, or every cycle sharing an overhead."""
	if doc.allocate_to == "Crop Cycle":
		crops.refresh_cycle(doc.crop_cycle)
	elif doc.allocate_to == "Farm Overhead":
		for cycle in frappe.get_all(
			"Agri Crop Cycle",
			filters={"farm": doc.farm, "sowing_date": ("<=", doc.period_to)},
			pluck="name",
		):
			crops.refresh_cycle(cycle)


def validate_work_log(doc):
	if doc.resource_type == "Worker":
		doc.equipment = None
		doc.rate = flt(frappe.db.get_value("Agri Worker", doc.worker, "hourly_rate"))
	else:
		doc.worker = None
		doc.rate = flt(frappe.db.get_value("Agri Equipment", doc.equipment, "hourly_cost"))
	if flt(doc.hours) <= 0 or flt(doc.hours) > 24:
		frappe.throw(_("Hours must be between 0 and 24."))
	doc.amount = calc.money(flt(doc.hours) * flt(doc.rate))
	if doc.task and not doc.crop_cycle:
		doc.crop_cycle = frappe.db.get_value("Agri Task", doc.task, "crop_cycle")
	if doc.crop_cycle and frappe.db.get_value("Agri Crop Cycle", doc.crop_cycle, "farm") != doc.farm:
		frappe.throw(_("Crop cycle {0} is on another farm.").format(doc.crop_cycle))


def work_log_changed(doc):
	crops.refresh_cycle(doc.crop_cycle)
	if doc.equipment:
		hours = frappe.db.sql(
			"select sum(hours) from `tabAgri Work Log` where equipment = %s", doc.equipment
		)[0][0]
		frappe.db.set_value(
			"Agri Equipment", doc.equipment, "hours_used", calc.rnd(hours, 1), update_modified=False
		)


def validate_sale(doc):
	if doc.product == "Animals":
		if not doc.animals:
			frappe.throw(_("Add the animals sold."))
		doc.quantity = len(doc.animals)
		doc.unit = _("animals")
		doc.amount = calc.money(sum(flt(r.price) for r in doc.animals))
		doc.rate = calc.money(doc.amount / doc.quantity)
		for row in doc.animals:
			if frappe.db.get_value("Agri Animal", row.animal, "farm") != doc.farm:
				frappe.throw(_("Animal {0} is on another farm.").format(row.animal))
	else:
		doc.set("animals", [])
		if flt(doc.quantity) <= 0 or flt(doc.rate) < 0:
			frappe.throw(_("Enter the quantity and the price."))
		doc.amount = calc.money(flt(doc.quantity) * flt(doc.rate))
	if doc.product == "Crop Produce":
		if doc.harvest:
			lot = frappe.db.get_value(
				"Agri Harvest", doc.harvest, ["crop_cycle", "crop", "grade", "docstatus"], as_dict=True
			)
			if lot.docstatus != 1:
				frappe.throw(_("Harvest lot {0} is not submitted.").format(doc.harvest))
			doc.crop_cycle, doc.crop = lot.crop_cycle, lot.crop
			doc.grade = doc.grade or lot.grade
		if doc.crop_cycle:
			cycle = frappe.db.get_value("Agri Crop Cycle", doc.crop_cycle, ["farm", "crop"], as_dict=True)
			if cycle.farm != doc.farm:
				frappe.throw(_("Crop cycle {0} is on another farm.").format(doc.crop_cycle))
			doc.crop = cycle.crop
		if not doc.crop:
			frappe.throw(_("Choose the crop (or the crop cycle) sold."))
		doc.unit = doc.unit or frappe.get_cached_value("Agri Crop", doc.crop, "yield_unit")
	else:
		doc.crop_cycle = doc.harvest = doc.crop = None


def sale_submitted(doc):
	if doc.product == "Crop Produce":
		stock.issue_produce(doc, doc.farm, doc.crop, doc.grade, doc.quantity, posting_date=doc.sale_date)
	elif doc.product == "Animals":
		livestock.animals_sold(doc)
	from agri_smart.utils import accounting

	accounting.sale_journal_entry(doc)
	crops.refresh_cycle(doc.crop_cycle)


def sale_cancelled(doc):
	stock.reverse(doc)
	if doc.product == "Animals":
		livestock.animals_unsold(doc)
	crops.refresh_cycle(doc.crop_cycle)


def validate_purchase(doc):
	if not doc.items:
		frappe.throw(_("Add the inputs bought."))
	for row in doc.items:
		if flt(row.quantity) <= 0 or flt(row.rate) < 0:
			frappe.throw(_("Row {0}: enter the quantity and the price.").format(row.idx))
		row.amount = calc.money(flt(row.quantity) * flt(row.rate))
	doc.total = calc.money(sum(flt(r.amount) for r in doc.items))


def purchase_submitted(doc):
	for row in doc.items:
		stock.receive_input(doc, doc.farm, row.input, row.quantity, row.rate, posting_date=doc.purchase_date)
	from agri_smart.utils import accounting

	accounting.purchase_journal_entry(doc)


def purchase_cancelled(doc):
	stock.reverse(doc)
