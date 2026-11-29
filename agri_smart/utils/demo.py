"""Load Sample Data (AgriSmart Settings): a mixed farm built through the same code the desk uses, so every
page, report and chart has something to show.

Green Valley Farm has four plots drawn on the map, 7 months of weather with a forecast, input purchases,
and three crop plans:
- maize in the ground for 75 days, its plan's tasks done so far (fertiliser, seed, weeding, scouting,
  an armyworm spray)
- greenhouse tomatoes being picked, with a recent spray whose pre-harvest interval blocks harvesting today
- beans grown, harvested and sold last season, for the profit-per-area figures
- a potato crop planned for next week

It also has a dairy herd with milk, weights, treatments (one cow under milk withdrawal), breeding (a
pregnancy, a service awaiting its check, twins born) and a broiler flock. Expenses, an overhead shared
between the crops, sales, a soil test and a weather alert complete it. All people and places are made up,
and no emails are sent."""

import math
import random

import frappe
from frappe import _
from frappe.utils import add_days, getdate, now_datetime, nowdate

from agri_smart.utils import crops, livestock, weather

FARM = "Green Valley Farm"
LAT, LON = -0.2900, 36.0700


def _rect(lat: float, lon: float, width_m: float, height_m: float) -> str:
	"""A rectangular field as the GeoJSON the map field stores."""
	dlat = height_m / 111320.0
	dlon = width_m / (111320.0 * math.cos(math.radians(lat)))
	ring = [[lon, lat], [lon + dlon, lat], [lon + dlon, lat + dlat], [lon, lat + dlat], [lon, lat]]
	return frappe.as_json(
		{
			"type": "FeatureCollection",
			"features": [
				{"type": "Feature", "properties": {}, "geometry": {"type": "Polygon", "coordinates": [ring]}}
			],
		}
	)


def _insert(doctype: str, values: dict, submit: bool = False):
	doc = frappe.get_doc({"doctype": doctype, **values})
	doc.flags.ignore_permissions = True
	doc.insert()
	if submit:
		doc.submit()
	return doc


def _ago(days: int):
	return getdate(add_days(nowdate(), -days))


def load():
	if frappe.db.exists("Agri Farm", FARM):
		frappe.throw(_("The sample data is already loaded."))
	random.seed(12)
	frappe.flags.in_agri_demo = True
	try:
		plots = _farm()
		_weather()
		_inputs_and_purchases()
		workers, machines = _people_and_machines()
		plans = _plans()
		beans = _beans(plots, plans, workers)
		maize = _maize(plots, plans, workers, machines)
		tomato, lots = _tomato(plots, plans, workers)
		_planned_potato(plots)
		_soil_test(plots)
		_money(maize, beans, lots)
		_livestock(plots)
		weather.raise_alerts(FARM)
		for cycle in (beans, maize, tomato):
			crops.refresh_cycle(cycle)
	finally:
		frappe.flags.in_agri_demo = False
	return {"farm": FARM}


# ---------------------------------------------------------------- farm, plots, weather


def _farm() -> dict:
	members = (
		[{"user": frappe.session.user, "farm_role": "Manager"}]
		if frappe.session.user != "Administrator"
		else []
	)
	_insert(
		"Agri Farm",
		{
			"farm_name": FARM,
			"farm_code": "GVF",
			"farm_type": "Mixed",
			"region": "Rift Valley",
			"country": "Kenya" if frappe.db.exists("Country", "Kenya") else None,
			"latitude": LAT,
			"longitude": LON,
			"location": _rect(LAT - 0.002, LON - 0.002, 900, 700),
			"certifications": "GlobalG.A.P. (sample)",
			"members": members,
		},
	)
	plots = {}
	for name, use, soil, irrigation, offset, size in (
		("North Field", "Cropland", "Loam", "Rainfed", (0.0, 0.0), (240, 175)),
		("River Field", "Cropland", "Clay Loam", "Furrow", (-0.0018, 0.0), (180, 145)),
		("Greenhouse 1", "Greenhouse", "Sandy Loam", "Drip", (0.0, 0.0024), (60, 50)),
		("Hill Paddock", "Pasture", "Sandy Loam", "Rainfed", (0.0018, 0.0), (300, 200)),
	):
		doc = _insert(
			"Agri Plot",
			{
				"farm": FARM,
				"plot_name": name,
				"land_use": use,
				"soil_type": soil,
				"irrigation": irrigation,
				"area": 1,
				"boundary": _rect(LAT + offset[0], LON + offset[1], *size),
			},
		)
		plots[name] = doc.name
	return plots


def _weather():
	"""Seven months of plausible highland weather and a week's forecast with a heavy rain day."""
	days = []
	for i in range(-210, 7):
		day = add_days(nowdate(), i)
		season = math.sin(2 * math.pi * (getdate(day).timetuple().tm_yday / 365.0))
		wet = (i % 5 == 0) or (i % 7 == 3)
		rain = (
			round(random.uniform(4, 22), 1)
			if wet
			else (round(random.uniform(0, 2), 1) if i % 3 == 0 else 0.0)
		)
		if i == 2:
			rain = 38.0
		days.append(
			{
				"date": getdate(day),
				"weather_code": 63 if rain > 10 else (61 if rain > 0 else (2 if i % 2 else 1)),
				"temp_max": round(25.5 + 2.5 * season + random.uniform(-1.5, 1.5), 1),
				"temp_min": round(12.0 + 1.5 * season + random.uniform(-1.5, 1.0), 1),
				"precipitation": rain,
				"rain_probability": 80 if rain > 5 else 20,
				"et0": round(4.6 + 0.8 * season - (1.2 if rain > 5 else 0) + random.uniform(-0.4, 0.4), 2),
				"wind_max": round(random.uniform(7, 24), 1),
				"wind_gust": round(random.uniform(20, 38), 1),
				"humidity": 78 if rain > 5 else 58,
				"radiation": round(random.uniform(16, 25), 1),
			}
		)
	weather.save_days(FARM, days, "Sample Data")


def _inputs_and_purchases():
	for name, kind, unit, extra in (
		(
			"Lambda-Cyhalothrin 5 EC",
			"Insecticide",
			"L",
			{
				"active_ingredient": "lambda-cyhalothrin",
				"phi_days": 7,
				"rei_hours": 24,
				"reorder_level": 2,
				"safety_notes": "Gloves, goggles and a mask. Keep away from water courses.",
			},
		),
		(
			"Mancozeb 80 WP",
			"Fungicide",
			"kg",
			{
				"active_ingredient": "mancozeb",
				"phi_days": 7,
				"rei_hours": 24,
				"reorder_level": 3,
				"safety_notes": "Gloves and a mask when mixing.",
			},
		),
		("Maize Seed (Hybrid)", "Seed", "kg", {"reorder_level": 20}),
		("Bean Seed", "Seed", "kg", {}),
		("Tomato Seedlings", "Seed", "unit", {}),
		("Dairy Meal", "Feed", "kg", {"reorder_level": 300}),
		("Broiler Finisher", "Feed", "kg", {"reorder_level": 200}),
		(
			"Albendazole Drench",
			"Veterinary Medicine",
			"mL",
			{"active_ingredient": "albendazole", "withdrawal_meat_days": 14, "withdrawal_milk_days": 3},
		),
		(
			"Oxytetracycline LA",
			"Veterinary Medicine",
			"mL",
			{"active_ingredient": "oxytetracycline", "withdrawal_meat_days": 28, "withdrawal_milk_days": 7},
		),
		("FMD Vaccine", "Vaccine", "dose", {}),
	):
		if not frappe.db.exists("Agri Input", name):
			_insert("Agri Input", {"input_name": name, "input_type": kind, "unit": unit, **extra})
	frappe.db.set_value("Agri Input", "DAP 18-46-0", "reorder_level", 200)
	for days_ago, supplier, items in (
		(
			230,
			"Valley Agro Supplies",
			[
				("DAP 18-46-0", 1000, 0.9),
				("Bean Seed", 200, 2.5),
				("NPK 17-17-17", 200, 0.8),
				("Mancozeb 80 WP", 10, 9.0),
			],
		),
		(
			120,
			"Valley Agro Supplies",
			[
				("CAN 26-0-0", 600, 0.6),
				("Maize Seed (Hybrid)", 150, 4.0),
				("Lambda-Cyhalothrin 5 EC", 5, 18.0),
				("Tomato Seedlings", 8000, 0.12),
			],
		),
		(60, "Highland Feeds", [("Dairy Meal", 1500, 0.45), ("Broiler Finisher", 1200, 0.55)]),
		(
			150,
			"Vet Point",
			[("Albendazole Drench", 2000, 0.08), ("Oxytetracycline LA", 500, 0.15), ("FMD Vaccine", 20, 1.2)],
		),
	):
		_insert(
			"Agri Input Purchase",
			{
				"farm": FARM,
				"purchase_date": _ago(days_ago),
				"supplier": supplier,
				"paid": 1,
				"items": [{"input": i, "quantity": q, "rate": r} for i, q, r in items],
			},
			submit=True,
		)


def _people_and_machines():
	workers = [
		_insert(
			"Agri Worker", {"worker_name": name, "farm": FARM, "hourly_rate": rate, "skills": skills}
		).name
		for name, rate, skills in (
			("Joseph Kamau", 2.5, "Tractor driver"),
			("Grace Wanjiru", 2.2, "Certified sprayer operator"),
			("Samuel Otieno", 2.0, "Livestock, milking"),
		)
	]
	machines = [
		_insert(
			"Agri Equipment",
			{
				"equipment_name": "Tractor TX-60",
				"equipment_type": "Tractor",
				"farm": FARM,
				"hourly_cost": 25,
				"fuel_per_hour": 6,
			},
		).name,
		_insert(
			"Agri Equipment",
			{
				"equipment_name": "Knapsack Sprayer",
				"equipment_type": "Sprayer",
				"farm": FARM,
				"hourly_cost": 1,
			},
		).name,
	]
	return workers, machines


def _plans() -> dict:
	varieties = {
		"maize": _insert(
			"Agri Variety",
			{
				"crop": "Maize",
				"variety_name": "Highland Hybrid",
				"days_to_maturity": 140,
				"gdd_to_maturity": 1550,
				"seed_rate": 25,
			},
		).name,
		"tomato": _insert(
			"Agri Variety", {"crop": "Tomato", "variety_name": "Greenhouse F1", "days_to_maturity": 150}
		).name,
		"beans": _insert(
			"Agri Variety",
			{"crop": "Beans", "variety_name": "Red Mottled", "days_to_maturity": 90, "standard_yield": 1700},
		).name,
	}
	plans = {}
	plans["maize"] = _insert(
		"Agri Crop Plan",
		{
			"plan_name": "Maize - Rainfed",
			"crop": "Maize",
			"variety": varieties["maize"],
			"duration_days": 140,
			"stages": [
				{"stage_name": "Emergence", "start_day": 0, "end_day": 12, "kc": 0.3},
				{"stage_name": "Vegetative", "start_day": 13, "end_day": 50, "kc": 0.7},
				{"stage_name": "Tasselling", "start_day": 51, "end_day": 80, "kc": 1.2},
				{"stage_name": "Grain Fill", "start_day": 81, "end_day": 120, "kc": 1.0},
				{"stage_name": "Maturity", "start_day": 121, "end_day": 140, "kc": 0.6},
			],
			"tasks": [
				{
					"task_title": "Plough and harrow",
					"task_type": "Land Preparation",
					"day": -14,
					"hours_per_area": 2,
				},
				{
					"task_title": "Plant with DAP",
					"task_type": "Sowing",
					"day": 0,
					"input": "DAP 18-46-0",
					"rate": 125,
					"hours_per_area": 3,
				},
				{
					"task_title": "Sow seed",
					"task_type": "Sowing",
					"day": 0,
					"input": "Maize Seed (Hybrid)",
					"rate": 25,
					"hours_per_area": 3,
				},
				{"task_title": "Weeding", "task_type": "Weeding", "day": 21, "hours_per_area": 10},
				{
					"task_title": "Top dress with CAN",
					"task_type": "Fertilising",
					"day": 35,
					"input": "CAN 26-0-0",
					"rate": 100,
					"hours_per_area": 2,
					"priority": "High",
				},
				{
					"task_title": "Scout for armyworm",
					"task_type": "Scouting",
					"day": 14,
					"repeat_every": 7,
					"repeat_until": 70,
					"hours_per_area": 0.25,
				},
				{
					"task_title": "Harvest",
					"task_type": "Harvesting",
					"day": 140,
					"hours_per_area": 16,
					"priority": "High",
				},
			],
		},
	).name
	plans["tomato"] = _insert(
		"Agri Crop Plan",
		{
			"plan_name": "Tomato - Greenhouse",
			"crop": "Tomato",
			"variety": varieties["tomato"],
			"duration_days": 150,
			"stages": [
				{"stage_name": "Establishment", "start_day": 0, "end_day": 15, "kc": 0.6},
				{"stage_name": "Vegetative", "start_day": 16, "end_day": 45, "kc": 0.8},
				{"stage_name": "Flowering", "start_day": 46, "end_day": 70, "kc": 1.15},
				{"stage_name": "Picking", "start_day": 71, "end_day": 150, "kc": 1.0},
			],
			"tasks": [
				{
					"task_title": "Transplant seedlings",
					"task_type": "Sowing",
					"day": 0,
					"input": "Tomato Seedlings",
					"rate": 25000,
					"hours_per_area": 40,
				},
				{
					"task_title": "Basal fertiliser",
					"task_type": "Fertilising",
					"day": 0,
					"input": "NPK 17-17-17",
					"rate": 300,
					"hours_per_area": 6,
				},
				{
					"task_title": "Fungicide spray",
					"task_type": "Spraying",
					"day": 14,
					"repeat_every": 14,
					"repeat_until": 126,
					"input": "Mancozeb 80 WP",
					"rate": 2,
					"hours_per_area": 6,
				},
				{
					"task_title": "Insecticide spray",
					"task_type": "Spraying",
					"day": 21,
					"repeat_every": 21,
					"repeat_until": 105,
					"input": "Lambda-Cyhalothrin 5 EC",
					"rate": 0.5,
					"hours_per_area": 6,
				},
				{
					"task_title": "Prune and train",
					"task_type": "Pruning",
					"day": 20,
					"repeat_every": 7,
					"repeat_until": 120,
					"hours_per_area": 8,
				},
				{
					"task_title": "Pick",
					"task_type": "Harvesting",
					"day": 75,
					"repeat_every": 4,
					"repeat_until": 150,
					"hours_per_area": 12,
				},
			],
		},
	).name
	plans["beans"] = _insert(
		"Agri Crop Plan",
		{
			"plan_name": "Beans - Short Rains",
			"crop": "Beans",
			"variety": varieties["beans"],
			"duration_days": 90,
			"stages": [
				{"stage_name": "Emergence", "start_day": 0, "end_day": 10, "kc": 0.4},
				{"stage_name": "Vegetative", "start_day": 11, "end_day": 40, "kc": 0.8},
				{"stage_name": "Flowering and Pods", "start_day": 41, "end_day": 75, "kc": 1.15},
				{"stage_name": "Drying", "start_day": 76, "end_day": 90, "kc": 0.35},
			],
			"tasks": [
				{
					"task_title": "Plant with DAP",
					"task_type": "Sowing",
					"day": 0,
					"input": "DAP 18-46-0",
					"rate": 100,
					"hours_per_area": 3,
				},
				{
					"task_title": "Sow seed",
					"task_type": "Sowing",
					"day": 0,
					"input": "Bean Seed",
					"rate": 60,
					"hours_per_area": 3,
				},
				{"task_title": "Weeding", "task_type": "Weeding", "day": 20, "hours_per_area": 10},
				{
					"task_title": "Scout",
					"task_type": "Scouting",
					"day": 14,
					"repeat_every": 14,
					"repeat_until": 70,
					"hours_per_area": 0.25,
				},
				{"task_title": "Harvest and dry", "task_type": "Harvesting", "day": 90, "hours_per_area": 20},
			],
		},
	).name
	plans["varieties"] = varieties
	return plans


# ---------------------------------------------------------------- crops


def _cycle(plots, plot, crop, variety, plan, sown_days_ago, area, season):
	doc = _insert(
		"Agri Crop Cycle",
		{
			"farm": FARM,
			"plot": plots[plot],
			"crop": crop,
			"variety": variety,
			"plan": plan,
			"season": season,
			"area": area,
			"sowing_date": _ago(sown_days_ago),
		},
	)
	if plan:
		crops.generate_tasks(doc.name)
	return doc.name


def _work_through(
	cycle: str, workers: list, machines: list | None = None, skip=lambda task: False, until_days_ago: int = 1
):
	"""Complete the cycle's tasks planned up to ``until_days_ago``, as the farm team would have."""
	tasks = frappe.get_all(
		"Agri Task",
		filters={"crop_cycle": cycle, "status": "Open", "planned_date": ("<=", _ago(until_days_ago))},
		fields=["name", "task_type", "planned_date"],
		order_by="planned_date asc, name asc",
	)
	for n, task in enumerate(tasks):
		if skip(task):
			crops.set_task_status(task.name, "Skipped", _("Not needed"))
			continue
		detail = frappe.get_doc("Agri Task", task.name)
		hours = sum(r.planned_hours or 0 for r in detail.resources) or 2
		resources = [{"worker": workers[n % len(workers)], "hours": min(10, round(hours, 1))}]
		if task.task_type in ("Land Preparation", "Sowing") and machines:
			resources.append({"equipment": machines[0], "hours": min(8, round(hours / 2, 1))})
		if task.task_type == "Spraying" and machines:
			resources.append({"equipment": machines[1], "hours": min(8, round(hours, 1))})
		inputs = [{"input": r.input, "qty": r.planned_qty} for r in detail.inputs]
		crops.complete_task(task.name, task.planned_date, resources, inputs)


def _harvest(cycle, days_ago, quantity, grade="Grade A", final=False, override=None):
	return _insert(
		"Agri Harvest",
		{
			"crop_cycle": cycle,
			"farm": FARM,
			"harvest_date": _ago(days_ago),
			"quantity": quantity,
			"grade": grade,
			"final_harvest": 1 if final else 0,
			"storage": "Farm store",
			"phi_override": override,
		},
		submit=True,
	)


def _beans(plots, plans, workers):
	cycle = _cycle(
		plots, "River Field", "Beans", plans["varieties"]["beans"], plans["beans"], 200, 2.5, "Short Rains"
	)
	_work_through(cycle, workers)
	_harvest(cycle, 110, 3800, "Grade A")
	_harvest(cycle, 109, 450, "Grade B", final=True)
	return cycle


def _maize(plots, plans, workers, machines):
	cycle = _cycle(
		plots, "North Field", "Maize", plans["varieties"]["maize"], plans["maize"], 75, 4.0, "Long Rains"
	)
	_work_through(cycle, workers, machines)
	scouting = _insert(
		"Agri Scouting",
		{
			"farm": FARM,
			"plot": plots["North Field"],
			"crop_cycle": cycle,
			"scouting_date": _ago(31),
			"issue_type": "Pest",
			"issue": "Fall armyworm",
			"severity": "High",
			"incidence": 18,
			"recommendation": "Spray lambda-cyhalothrin into the funnels in the early morning.",
			"status": "Resolved",
		},
	)
	_insert(
		"Agri Input Application",
		{
			"farm": FARM,
			"plot": plots["North Field"],
			"crop_cycle": cycle,
			"application_time": f"{_ago(30)} 07:30:00",
			"input": "Lambda-Cyhalothrin 5 EC",
			"quantity": 2.0,
			"area_treated": 4.0,
			"method": "Foliar Spray",
			"target": scouting.issue,
			"operator": workers[1],
		},
		submit=True,
	)
	_insert(
		"Agri Scouting",
		{
			"farm": FARM,
			"plot": plots["North Field"],
			"crop_cycle": cycle,
			"scouting_date": _ago(2),
			"issue_type": "Nutrient Deficiency",
			"issue": "Yellowing lower leaves (nitrogen)",
			"severity": "Medium",
			"incidence": 10,
			"recommendation": "Check after the rain; consider a second CAN top dressing.",
		},
	)
	return cycle


def _tomato(plots, plans, workers):
	cycle = _cycle(
		plots,
		"Greenhouse 1",
		"Tomato",
		plans["varieties"]["tomato"],
		plans["tomato"],
		110,
		0.3,
		"Greenhouse 2026",
	)
	picking_days = {79, 83, 91, 95}
	sowing = getdate(frappe.db.get_value("Agri Crop Cycle", cycle, "sowing_date"))

	def skip(task):
		day = (getdate(task.planned_date) - sowing).days
		return task.task_type == "Harvesting" and day not in picking_days

	_work_through(cycle, workers, skip=skip)
	lots = []
	for day, quantity, grade in (
		(79, 1850, "Grade A"),
		(83, 2100, "Grade A"),
		(91, 2300, "Grade A"),
		(95, 640, "Grade B"),
	):
		lots.append(_harvest(cycle, 110 - day, quantity, grade).name)
	for days_ago in range(105, 0, -7):
		_insert(
			"Agri Irrigation",
			{
				"farm": FARM,
				"plot": plots["Greenhouse 1"],
				"crop_cycle": cycle,
				"irrigation_date": _ago(days_ago),
				"method": "Drip",
				"water_mm": 18,
				"duration_hours": 3,
			},
		)
	return cycle, lots


def _planned_potato(plots):
	_insert(
		"Agri Crop Cycle",
		{
			"farm": FARM,
			"plot": plots["River Field"],
			"crop": "Potato",
			"season": "Long Rains",
			"area": 2.0,
			"sowing_date": add_days(nowdate(), 10),
		},
	)


def _soil_test(plots):
	_insert(
		"Agri Soil Test",
		{
			"farm": FARM,
			"plot": plots["North Field"],
			"sample_date": _ago(100),
			"lab": "County Soil Lab",
			"ph": 5.3,
			"organic_matter": 2.1,
			"texture": "Loam",
			"n_available": 40,
			"p_available": 15,
			"k_available": 80,
			"target_crop": "Maize",
			"target_yield": 7000,
		},
	)


# ---------------------------------------------------------------- money


def _money(maize, beans, lots):
	year_start = getdate(f"{getdate(nowdate()).year}-01-01")
	_insert(
		"Agri Farm Expense",
		{
			"farm": FARM,
			"expense_date": year_start,
			"expense_type": "Rent",
			"description": "Land rent for the year",
			"amount": 1800,
			"allocate_to": "Farm Overhead",
			"period_from": add_days(year_start, -180),
			"period_to": add_days(year_start, 364),
			"paid": 1,
		},
		submit=True,
	)
	_insert(
		"Agri Farm Expense",
		{
			"farm": FARM,
			"expense_date": _ago(40),
			"expense_type": "Fuel",
			"description": "Diesel for the maize season",
			"amount": 210,
			"allocate_to": "Crop Cycle",
			"crop_cycle": maize,
			"paid": 1,
		},
		submit=True,
	)
	_insert(
		"Agri Farm Expense",
		{
			"farm": FARM,
			"expense_date": _ago(90),
			"expense_type": "Certification",
			"description": "Food safety audit",
			"amount": 350,
			"allocate_to": "Farm Overhead",
			"paid": 0,
		},
		submit=True,
	)
	for days_ago, quantity, rate, grade in ((105, 3500, 1.1, "Grade A"), (100, 400, 0.8, "Grade B")):
		_insert(
			"Agri Produce Sale",
			{
				"farm": FARM,
				"sale_date": _ago(days_ago),
				"buyer": "Lakeside Grain Traders",
				"product": "Crop Produce",
				"crop_cycle": beans,
				"grade": grade,
				"quantity": quantity,
				"rate": rate,
				"payment_status": "Paid",
			},
			submit=True,
		)
	for lot, buyer, rate in zip(
		lots,
		("Fresh Market Co-op", "Fresh Market Co-op", "City Greengrocers", "Fresh Market Co-op"),
		(0.55, 0.55, 0.6, 0.35),
		strict=True,
	):
		quantity = frappe.db.get_value("Agri Harvest", lot, "quantity")
		_insert(
			"Agri Produce Sale",
			{
				"farm": FARM,
				"sale_date": frappe.db.get_value("Agri Harvest", lot, "harvest_date"),
				"buyer": buyer,
				"product": "Crop Produce",
				"harvest": lot,
				"quantity": quantity - 50,
				"rate": rate,
				"payment_status": "Paid",
			},
			submit=True,
		)


# ---------------------------------------------------------------- livestock


def _livestock(plots):
	dairy = _insert(
		"Agri Herd",
		{
			"herd_name": "Dairy Herd",
			"farm": FARM,
			"species": "Cattle",
			"purpose": "Dairy",
			"managed_as": "Individuals",
			"paddock": plots["Hill Paddock"],
		},
	).name
	cows = []
	for tag, name, years, weight in (
		("GV-101", "Daisy", 6, 560),
		("GV-102", "Bella", 5, 540),
		("GV-103", "Rosie", 4, 520),
		("GV-104", "Molly", 4, 515),
		("GV-105", "Luna", 3, 490),
		("GV-106", "Hazel", 2, 380),
	):
		_insert(
			"Agri Animal",
			{
				"tag_number": tag,
				"animal_name": name,
				"farm": FARM,
				"herd": dairy,
				"species": "Cattle",
				"breed": "Friesian",
				"sex": "Female",
				"purpose": "Dairy",
				"date_of_birth": _ago(int(years * 365.25)),
			},
		)
		cows.append((tag, weight))
	for tag, weight in cows:
		for days_ago, delta in ((60, -18), (30, -8), (1, 0)):
			_insert(
				"Agri Weight Record",
				{
					"animal": tag,
					"weigh_date": _ago(days_ago),
					"weight": weight + delta + random.randint(-3, 3),
					"body_condition": 3.0,
				},
			)
	# health: deworming and vaccination for the herd, a mastitis treatment for Rosie three days ago
	_insert(
		"Agri Health Event",
		{
			"farm": FARM,
			"herd": dairy,
			"event_date": _ago(40),
			"event_type": "Deworming",
			"condition": "Routine deworming",
			"input": "Albendazole Drench",
			"dose": 30,
		},
		submit=True,
	)
	_insert(
		"Agri Health Event",
		{
			"farm": FARM,
			"herd": dairy,
			"event_date": _ago(170),
			"event_type": "Vaccination",
			"condition": "Foot-and-mouth disease",
			"input": "FMD Vaccine",
			"dose": 1,
			"next_due": add_days(nowdate(), 10),
		},
		submit=True,
	)
	_insert(
		"Agri Health Event",
		{
			"farm": FARM,
			"animal": "GV-103",
			"event_date": _ago(3),
			"event_type": "Treatment",
			"condition": "Mastitis (front left)",
			"input": "Oxytetracycline LA",
			"dose": 40,
			"veterinarian": "Dr. A. Njeri",
			"vet_fee": 25,
		},
		submit=True,
	)
	# breeding: Bella confirmed pregnant, Molly served last month, Luna had twins 40 days ago
	_insert(
		"Agri Breeding Event",
		{
			"animal": "GV-102",
			"event_date": _ago(120),
			"event_type": "Insemination",
			"sire": "AI-FR-2207",
			"technician": "County AI service",
		},
	)
	_insert(
		"Agri Breeding Event",
		{"animal": "GV-102", "event_date": _ago(80), "event_type": "Pregnancy Check", "result": "Pregnant"},
	)
	_insert(
		"Agri Breeding Event",
		{
			"animal": "GV-104",
			"event_date": _ago(30),
			"event_type": "Insemination",
			"sire": "AI-FR-2207",
			"technician": "County AI service",
		},
	)
	_insert(
		"Agri Breeding Event",
		{"animal": "GV-105", "event_date": _ago(323), "event_type": "Insemination", "sire": "AI-FR-1984"},
	)
	_insert(
		"Agri Breeding Event",
		{
			"animal": "GV-105",
			"event_date": _ago(40),
			"event_type": "Birth",
			"offspring_tags": "GV-107 F\nGV-108 M",
		},
	)
	# two weeks of milk from the five cows in milk (Rosie's milk since her treatment is discarded)
	for days_ago in range(13, -1, -1):
		for tag, base in (("GV-101", 11), ("GV-102", 9), ("GV-103", 10), ("GV-104", 12), ("GV-105", 13)):
			for session in ("Morning", "Evening"):
				litres = base + random.uniform(-1.2, 1.2) - (1.5 if session == "Evening" else 0)
				_insert(
					"Agri Milk Record",
					{
						"animal": tag,
						"milk_date": _ago(days_ago),
						"session": session,
						"litres": round(litres, 1),
						"fat": 3.8,
					},
				)
	for days_ago in range(13, 0, -3):
		litres = frappe.db.sql(
			"select sum(litres) from `tabAgri Milk Record` where herd = %s and milk_date = %s and discarded = 0",
			(dairy, _ago(days_ago)),
		)[0][0]
		_insert(
			"Agri Produce Sale",
			{
				"farm": FARM,
				"sale_date": _ago(days_ago),
				"buyer": "Valley Dairy Co-operative",
				"product": "Milk",
				"herd": dairy,
				"quantity": round(litres or 0, 1),
				"unit": "L",
				"rate": 0.42,
				"payment_status": "Paid",
			},
			submit=True,
		)
	_insert(
		"Agri Produce Sale",
		{
			"farm": FARM,
			"sale_date": _ago(12),
			"buyer": "Neighbouring farm",
			"product": "Animals",
			"herd": dairy,
			"animals": [{"animal": "GV-108", "weight": 55, "price": 120}],
			"payment_status": "Paid",
		},
		submit=True,
	)
	for days_ago in range(55, 0, -7):
		_insert(
			"Agri Feed Log",
			{
				"farm": FARM,
				"herd": dairy,
				"feed_date": _ago(days_ago),
				"input": "Dairy Meal",
				"quantity": 140,
			},
			submit=True,
		)
	# a broiler flock kept as a head count
	flock = _insert(
		"Agri Herd",
		{
			"herd_name": "Broiler Flock 7",
			"farm": FARM,
			"species": "Poultry",
			"purpose": "Broilers",
			"managed_as": "Group",
			"head_count": 500,
		},
	).name
	for days_ago in range(28, 0, -7):
		_insert(
			"Agri Feed Log",
			{
				"farm": FARM,
				"herd": flock,
				"feed_date": _ago(days_ago),
				"input": "Broiler Finisher",
				"quantity": 210,
			},
			submit=True,
		)
	_insert(
		"Agri Health Event",
		{
			"farm": FARM,
			"herd": flock,
			"event_date": _ago(9),
			"event_type": "Mortality",
			"condition": "Heat stress",
			"animals": 6,
		},
		submit=True,
	)
	livestock.refresh_herd(dairy)
	livestock.refresh_herd(flock)
	frappe.db.set_value("Agri Farm", FARM, "last_weather_fetch", now_datetime(), update_modified=False)
	frappe.db.set_value("Agri Farm", FARM, "weather_status", _("Sample weather"), update_modified=False)
