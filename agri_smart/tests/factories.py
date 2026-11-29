"""Test data made through the documents themselves, so their validation and hooks run as when someone enters
it in the desk: a farm with plots, workers and a tractor, inputs bought into stock, a maize plan, crop
cycles, days of weather, a dairy herd, and users on (or off) the farm's team."""

import frappe
from frappe.utils import add_days, getdate, now_datetime, nowdate

from agri_smart import install
from agri_smart.utils import weather

DOMAIN = "agritest.example"
FARM = "Test Valley Farm"
OTHER_FARM = "Test Hill Farm"
UREA = "Urea 46-0-0"
CACHED = ("AgriSmart Settings", "Agri Farm", "Agri Crop", "Agri Variety", "Agri Crop Plan", "Agri Input")
SETTINGS = {
	"area_unit": "Hectare",
	"fetch_weather": 0,
	"block_harvest_during_phi": 1,
	"allow_negative_stock": 0,
	"discard_withdrawal_milk": 1,
	"send_morning_briefing": 0,
	"low_stock_alerts": 0,
	"public_trace": 1,
	"trace_show_inputs": 1,
	"wind_limit": 20,
	"frost_threshold": 2,
	"heat_threshold": 35,
	"heavy_rain_mm": 30,
	"alert_days": 3,
	"default_gdd_base": 10,
	"default_gdd_cap": 30,
	"pregnancy_check_days": 35,
	"dry_off_days": 60,
	"weighing_interval_days": 30,
	"scouting_alert_severity": "High",
}


def reset_caches():
	"""Tests roll back, and naming series hand out the same names again: forget every cached document."""
	# Frappe 14's clear_document_cache needs a document name, so drop the whole cache instead
	frappe.local.document_cache = {}
	frappe.cache().delete_value("document_cache")


def setup():
	install.create_roles()
	install.create_masters()
	install.setup_settings()
	settings()


def settings(**values):
	for key, value in {**SETTINGS, **values}.items():
		frappe.db.set_single_value("AgriSmart Settings", key, value)
	reset_caches()


def days_ago(days: int):
	return add_days(getdate(nowdate()), -days)


# ---------------------------------------------------------------- people


def user(first: str, roles=()) -> str:
	email = f"{first.lower()}@{DOMAIN}"
	if not frappe.db.exists("User", email):
		doc = frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": first,
				"last_name": "Tester",
				"send_welcome_email": 0,
				"roles": [{"role": role} for role in roles],
			}
		)
		doc.flags.ignore_permissions = True
		doc.insert()
	return email


def worker(
	farm_name: str = FARM, name: str = "Wanjiru Tester", rate: float = 5.0, login: str | None = None
) -> str:
	existing = frappe.db.get_value("Agri Worker", {"worker_name": name, "farm": farm_name})
	if existing:
		return existing
	doc = frappe.get_doc(
		{"doctype": "Agri Worker", "worker_name": name, "farm": farm_name, "hourly_rate": rate, "user": login}
	)
	doc.insert(ignore_permissions=True)
	return doc.name


def equipment(farm_name: str = FARM, name: str = "Test Tractor", cost: float = 20.0) -> str:
	if not frappe.db.exists("Agri Equipment", name):
		frappe.get_doc(
			{
				"doctype": "Agri Equipment",
				"equipment_name": name,
				"equipment_type": "Tractor",
				"farm": farm_name,
				"hourly_cost": cost,
			}
		).insert(ignore_permissions=True)
	return name


# ---------------------------------------------------------------- land


def farm(name: str = FARM, code: str = "TVF", members=(), **values) -> str:
	"""A farm near Nakuru; ``members`` is a list of (user, farm role)."""
	if not frappe.db.exists("Agri Farm", name):
		frappe.get_doc(
			{
				"doctype": "Agri Farm",
				"farm_name": name,
				"farm_code": code,
				"farm_type": "Mixed",
				"latitude": -0.29,
				"longitude": 36.07,
				"members": [{"user": u, "farm_role": role} for u, role in members],
				**values,
			}
		).insert(ignore_permissions=True)
	return name


def plot(farm_name: str = FARM, name: str = "North Field", area: float = 2.0, **values) -> str:
	plot_id = f"{name} ({farm_name})"
	if not frappe.db.exists("Agri Plot", plot_id):
		frappe.get_doc(
			{
				"doctype": "Agri Plot",
				"farm": farm_name,
				"plot_name": name,
				"land_use": "Cropland",
				"area": area,
				"soil_type": "Loam",
				"irrigation": "Rainfed",
				**values,
			}
		).insert(ignore_permissions=True)
	return plot_id


def weather_days(farm_name: str = FARM, first: int = 30, count: int = 30, **values) -> int:
	"""``count`` days of weather starting ``first`` days ago (28/14 °C, dry, ET0 5 mm, light wind)."""
	rows = [
		{
			"date": days_ago(first - i),
			"weather_code": 1,
			"temp_max": 28.0,
			"temp_min": 14.0,
			"precipitation": 0.0,
			"et0": 5.0,
			"wind_max": 10.0,
			**values,
		}
		for i in range(count)
	]
	return weather.save_days(farm_name, rows, "Sample Data")


# ---------------------------------------------------------------- inputs and stock


def product(name: str, input_type: str = "Fungicide", unit: str = "L", **values) -> str:
	if not frappe.db.exists("Agri Input", name):
		frappe.get_doc(
			{"doctype": "Agri Input", "input_name": name, "input_type": input_type, "unit": unit, **values}
		).insert(ignore_permissions=True)
	return name


def fungicide() -> str:
	"""7-day pre-harvest interval, 24-hour re-entry interval."""
	return product("Test Fungicide", "Fungicide", "L", phi_days=7, rei_hours=24, active_ingredient="Mancozeb")


def antibiotic() -> str:
	"""Milk withdrawal 4 days, meat 14 days."""
	return product(
		"Test Antibiotic", "Veterinary Medicine", "mL", withdrawal_milk_days=4, withdrawal_meat_days=14
	)


def feed() -> str:
	return product("Test Dairy Meal", "Feed", "kg")


def purchase(farm_name: str = FARM, items=(), purchase_date=None, submit: bool = True):
	"""``items``: (input, quantity, rate) rows."""
	doc = frappe.get_doc(
		{
			"doctype": "Agri Input Purchase",
			"farm": farm_name,
			"supplier": "Test Agrovet",
			"purchase_date": purchase_date or days_ago(60),
			"items": [{"input": i, "quantity": q, "rate": r} for i, q, r in items],
		}
	)
	doc.insert(ignore_permissions=True)
	if submit:
		doc.submit()
	return doc


# ---------------------------------------------------------------- crops


def plan(crop: str = "Maize", name: str = "Test Maize Plan") -> str:
	"""4 stages over 120 days and 7 tasks: plough (day -7), plant with 50 kg/ha of urea (day 0), scout every
	two weeks from day 14 to 56, harvest (day 120)."""
	if not frappe.db.exists("Agri Crop Plan", name):
		frappe.get_doc(
			{
				"doctype": "Agri Crop Plan",
				"plan_name": name,
				"crop": crop,
				"duration_days": 120,
				"stages": [
					{"stage_name": "Emergence", "start_day": 0, "end_day": 14, "kc": 0.3},
					{"stage_name": "Vegetative", "start_day": 15, "end_day": 60},
					{"stage_name": "Flowering", "start_day": 61, "end_day": 90},
					{"stage_name": "Maturity", "start_day": 91, "end_day": 120},
				],
				"tasks": [
					{"task_title": "Plough", "task_type": "Land Preparation", "day": -7, "hours_per_area": 3},
					{
						"task_title": "Plant and fertilise",
						"task_type": "Sowing",
						"day": 0,
						"hours_per_area": 6,
						"input": UREA,
						"rate": 50,
					},
					{
						"task_title": "Scout",
						"task_type": "Scouting",
						"day": 14,
						"repeat_every": 14,
						"repeat_until": 56,
						"hours_per_area": 0.5,
					},
					{"task_title": "Harvest", "task_type": "Harvesting", "day": 120, "hours_per_area": 10},
				],
			}
		).insert(ignore_permissions=True)
	return name


def cycle(plot_id: str | None = None, crop: str = "Maize", sown: int = 30, area: float = 1.0, **values):
	"""A crop cycle sown ``sown`` days ago (negative: in the future)."""
	plot_id = plot_id or plot()
	doc = frappe.get_doc(
		{
			"doctype": "Agri Crop Cycle",
			"farm": frappe.db.get_value("Agri Plot", plot_id, "farm"),
			"plot": plot_id,
			"crop": crop,
			"area": area,
			"sowing_date": days_ago(sown),
			"season": "Test Season",
			**values,
		}
	)
	doc.insert(ignore_permissions=True)
	return doc


def application(cycle_doc, input_name: str, quantity: float, when=None, submit: bool = True, **values):
	doc = frappe.get_doc(
		{
			"doctype": "Agri Input Application",
			"farm": cycle_doc.farm,
			"plot": cycle_doc.plot,
			"crop_cycle": cycle_doc.name,
			"input": input_name,
			"quantity": quantity,
			"application_time": when or now_datetime(),
			"wind_speed": 5,
			"temperature": 22,
			**values,
		}
	)
	doc.insert(ignore_permissions=True)
	if submit:
		doc.submit()
	return doc


def harvest(
	cycle_doc, quantity: float, harvest_date=None, grade: str = "Grade A", submit: bool = True, **values
):
	doc = frappe.get_doc(
		{
			"doctype": "Agri Harvest",
			"farm": cycle_doc.farm,
			"crop_cycle": cycle_doc.name,
			"quantity": quantity,
			"harvest_date": harvest_date or nowdate(),
			"grade": grade,
			"public": 1,
			**values,
		}
	)
	doc.insert(ignore_permissions=True)
	if submit:
		doc.submit()
	return doc


# ---------------------------------------------------------------- livestock


def herd(farm_name: str = FARM, name: str = "Test Dairy Herd", species: str = "Cattle", **values) -> str:
	if not frappe.db.exists("Agri Herd", name):
		frappe.get_doc(
			{
				"doctype": "Agri Herd",
				"herd_name": name,
				"farm": farm_name,
				"species": species,
				"purpose": "Dairy",
				"managed_as": "Individuals",
				**values,
			}
		).insert(ignore_permissions=True)
	return name


def animal(tag: str, herd_name: str | None = None, sex: str = "Female", born: int = 1200, **values) -> str:
	herd_name = herd_name or herd()
	h = frappe.db.get_value("Agri Herd", herd_name, ["farm", "species", "purpose"], as_dict=True)
	if not frappe.db.exists("Agri Animal", tag):
		frappe.get_doc(
			{
				"doctype": "Agri Animal",
				"tag_number": tag,
				"farm": h.farm,
				"herd": herd_name,
				"species": h.species,
				"purpose": h.purpose,
				"sex": sex,
				"breed": "Friesian",
				"date_of_birth": days_ago(born),
				"acquired": "Purchased",
				**values,
			}
		).insert(ignore_permissions=True)
	return tag


def health(animal_tag=None, herd_name=None, input_name=None, dose=10, event_date=None, submit=True, **values):
	doc = frappe.get_doc(
		{
			"doctype": "Agri Health Event",
			"event_type": "Treatment",
			"event_date": event_date or nowdate(),
			"animal": animal_tag,
			"herd": herd_name,
			"input": input_name,
			"dose": dose if input_name else 0,
			"condition": "Mastitis",
			**values,
		}
	)
	doc.insert(ignore_permissions=True)
	if submit:
		doc.submit()
	return doc


def milk(animal_tag: str, litres: float, milk_date=None, session: str = "Morning"):
	doc = frappe.get_doc(
		{
			"doctype": "Agri Milk Record",
			"animal": animal_tag,
			"milk_date": milk_date or nowdate(),
			"session": session,
			"litres": litres,
		}
	)
	doc.insert(ignore_permissions=True)
	return doc


def breeding(animal_tag: str, event_type: str, event_date, **values):
	doc = frappe.get_doc(
		{
			"doctype": "Agri Breeding Event",
			"animal": animal_tag,
			"event_type": event_type,
			"event_date": event_date,
			**values,
		}
	)
	doc.insert(ignore_permissions=True)
	return doc


def sale(farm_name: str = FARM, product_kind: str = "Crop Produce", submit: bool = True, **values):
	doc = frappe.get_doc(
		{
			"doctype": "Agri Produce Sale",
			"farm": farm_name,
			"buyer": "Test Grocers",
			"sale_date": nowdate(),
			"product": product_kind,
			**values,
		}
	)
	doc.insert(ignore_permissions=True)
	if submit:
		doc.submit()
	return doc
