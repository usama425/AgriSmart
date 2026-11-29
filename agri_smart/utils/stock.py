"""The farm store: inputs (fertiliser, sprays, seed, feed, medicines) and produce, per farm.

Every movement is an Agri Stock Entry carrying the running balance, like a bank statement. Inputs are
valued at their moving-average cost: a purchase raises the average, an application or a treatment takes
stock out at the current average, and that cost lands on the crop cycle or herd that used it. Produce is
counted in quantity by crop and grade. Moving one input is serialised with a row lock on the input, so
two applications can't both take the last bag. Cancelling a document posts the reverse movement."""

import frappe
from frappe import _
from frappe.utils import cint, flt, nowdate

from agri_smart.utils import calculations as calc
from agri_smart.utils.settings import setting


def _lock_input(input_name: str):
	frappe.db.sql("select name from `tabAgri Input` where name = %s for update", input_name)


def _last(filters: dict) -> frappe._dict:
	rows = frappe.get_all(
		"Agri Stock Entry",
		filters=filters,
		fields=["balance_qty", "balance_value"],
		order_by="name desc",  # sequential names: the newest entry carries the balance
		limit=1,
	)
	return rows[0] if rows else frappe._dict(balance_qty=0.0, balance_value=0.0)


def input_balance(farm: str, input_name: str) -> frappe._dict:
	"""Quantity and value of an input at a farm, and its average cost."""
	last = _last({"farm": farm, "item_type": "Input", "input": input_name})
	qty, value = flt(last.balance_qty), flt(last.balance_value)
	return frappe._dict(qty=qty, value=value, rate=calc.money(value / qty) if qty > 0 else 0.0)


def produce_balance(farm: str, crop: str, grade: str | None = None) -> float:
	return flt(_last({"farm": farm, "item_type": "Produce", "crop": crop, "grade": grade or ""}).balance_qty)


def _entry(voucher, **values):
	doc = frappe.get_doc(
		{
			"doctype": "Agri Stock Entry",
			"posting_date": values.pop("posting_date", None) or nowdate(),
			"voucher_type": voucher.doctype,
			"voucher_no": voucher.name,
			**values,
		}
	)
	doc.flags.ignore_permissions = True
	doc.insert()
	return doc


def receive_input(voucher, farm: str, input_name: str, qty: float, rate: float, posting_date=None) -> float:
	"""Stock in at ``rate``; returns the new average cost."""
	_lock_input(input_name)
	current = input_balance(farm, input_name)
	new_qty, new_value, new_rate = calc.receive(current.qty, current.value, flt(qty), flt(rate))
	_entry(
		voucher,
		posting_date=posting_date,
		farm=farm,
		item_type="Input",
		input=input_name,
		qty_change=flt(qty),
		rate=flt(rate),
		value_change=calc.money(flt(qty) * flt(rate)),
		balance_qty=new_qty,
		balance_value=new_value,
	)
	refresh_input(input_name)
	return new_rate


def issue_input(voucher, farm: str, input_name: str, qty: float, posting_date=None) -> float:
	"""Stock out at the current average cost; returns the value taken out (the cost of what was used)."""
	_lock_input(input_name)
	current = input_balance(farm, input_name)
	if flt(qty) > current.qty + 1e-9 and not cint(setting("allow_negative_stock", 0)):
		unit = frappe.get_cached_value("Agri Input", input_name, "unit")
		frappe.throw(
			_(
				"Only {0} {1} of {2} is in stock at {3}. Record the purchase first, or allow negative stock in AgriSmart Settings."
			).format(calc.rnd(current.qty, 3), unit, frappe.bold(input_name), farm),
			title=_("Not Enough Stock"),
		)
	new_qty, new_value, value_out = calc.issue(current.qty, current.value, flt(qty))
	_entry(
		voucher,
		posting_date=posting_date,
		farm=farm,
		item_type="Input",
		input=input_name,
		qty_change=-flt(qty),
		rate=current.rate,
		value_change=-value_out,
		balance_qty=new_qty,
		balance_value=new_value,
	)
	refresh_input(input_name)
	return value_out


def receive_produce(voucher, farm: str, crop: str, grade: str | None, qty: float, posting_date=None):
	frappe.db.sql("select name from `tabAgri Crop` where name = %s for update", crop)
	balance = produce_balance(farm, crop, grade)
	_entry(
		voucher,
		posting_date=posting_date,
		farm=farm,
		item_type="Produce",
		crop=crop,
		grade=grade or "",
		qty_change=flt(qty),
		balance_qty=calc.rnd(balance + flt(qty), 3),
	)


def issue_produce(voucher, farm: str, crop: str, grade: str | None, qty: float, posting_date=None):
	frappe.db.sql("select name from `tabAgri Crop` where name = %s for update", crop)
	balance = produce_balance(farm, crop, grade)
	if flt(qty) > balance + 1e-9 and not cint(setting("allow_negative_stock", 0)):
		frappe.throw(
			_("Only {0} of {1} {2} is in store at {3}.").format(
				calc.rnd(balance, 2), crop, grade or "", farm
			),
			title=_("Not Enough Produce"),
		)
	_entry(
		voucher,
		posting_date=posting_date,
		farm=farm,
		item_type="Produce",
		crop=crop,
		grade=grade or "",
		qty_change=-flt(qty),
		balance_qty=calc.rnd(balance - flt(qty), 3),
	)


def reverse(voucher):
	"""Undo a cancelled document's stock movements, newest first, at the rates they moved at."""
	entries = frappe.get_all(
		"Agri Stock Entry",
		filters={"voucher_type": voucher.doctype, "voucher_no": voucher.name, "is_cancelled": 0},
		fields=["name", "farm", "item_type", "input", "crop", "grade", "qty_change", "rate", "value_change"],
		order_by="name desc",
	)
	for e in entries:
		frappe.db.set_value("Agri Stock Entry", e.name, "is_cancelled", 1, update_modified=False)
		if e.item_type == "Input":
			_lock_input(e.input)
			current = input_balance(e.farm, e.input)
			if (
				flt(e.qty_change) > 0
				and flt(e.qty_change) > current.qty + 1e-9
				and not cint(setting("allow_negative_stock", 0))
			):
				frappe.throw(
					_("{0} of this purchase has already been used, so it can't be cancelled.").format(
						e.input
					),
					title=_("Stock Already Used"),
				)
			new_qty = calc.rnd(current.qty - flt(e.qty_change), 3)
			new_value = calc.money(current.value - flt(e.value_change)) if new_qty > 0 else 0.0
			_entry(
				voucher,
				farm=e.farm,
				item_type="Input",
				input=e.input,
				qty_change=-flt(e.qty_change),
				rate=e.rate,
				value_change=-flt(e.value_change),
				balance_qty=new_qty,
				balance_value=new_value,
				is_cancelled=1,
			)
			refresh_input(e.input)
		else:
			balance = produce_balance(e.farm, e.crop, e.grade)
			_entry(
				voucher,
				farm=e.farm,
				item_type="Produce",
				crop=e.crop,
				grade=e.grade or "",
				qty_change=-flt(e.qty_change),
				balance_qty=calc.rnd(balance - flt(e.qty_change), 3),
				is_cancelled=1,
			)


def refresh_input(input_name: str):
	"""The totals shown on the input: quantity and value across all farms, and the average cost."""
	farms = frappe.get_all(
		"Agri Stock Entry", filters={"item_type": "Input", "input": input_name}, pluck="farm", distinct=True
	)
	qty = value = 0.0
	for farm in farms:
		balance = input_balance(farm, input_name)
		qty += balance.qty
		value += balance.value
	frappe.db.set_value(
		"Agri Input",
		input_name,
		{
			"stock_qty": calc.rnd(qty, 3),
			"stock_value": calc.money(value),
			"valuation_rate": calc.money(value / qty) if qty > 0 else 0,
		},
		update_modified=False,
	)


def estimated_cost(farm: str, input_name: str, qty: float) -> tuple[float, float]:
	"""(average cost per unit, cost) before the stock moves, for draft documents."""
	balance = input_balance(farm, input_name)
	rate = balance.rate or flt(frappe.get_cached_value("Agri Input", input_name, "valuation_rate"))
	return rate, calc.money(rate * flt(qty))


def low_stock() -> list:
	return frappe.db.sql(
		"""select name, input_type, unit, stock_qty, reorder_level from `tabAgri Input`
		where is_active = 1 and reorder_level > 0 and stock_qty < reorder_level order by name""",
		as_dict=True,
	)
