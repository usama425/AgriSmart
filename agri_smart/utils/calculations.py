"""The farm arithmetic behind AgriSmart, kept free of Frappe so it can be tested on its own:
areas of drawn fields, growing degree days, FAO-56 crop water use and irrigation advice, crop plan
schedules, application rates, nutrients and safety intervals, moving-average stock, overhead sharing,
soil test recommendations, livestock dates and gains, and the Open-Meteo weather feed."""

import json
import math
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from itertools import pairwise

# ---------------------------------------------------------------- rounding


def money(value) -> float:
	"""Round half up to cents (Python's round() would turn 0.125 into 0.12)."""
	return float(Decimal(str(value or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def rnd(value, places: int = 2) -> float:
	return float(Decimal(str(value or 0)).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP))


def to_date(value) -> date | None:
	if value in (None, ""):
		return None
	if isinstance(value, datetime):
		return value.date()
	if isinstance(value, date):
		return value
	return date.fromisoformat(str(value)[:10])


# ---------------------------------------------------------------- areas of drawn fields
EARTH_RADIUS = 6378137.0  # metres (WGS 84)
SQUARE_METRES = {"Hectare": 10000.0, "Acre": 4046.8564224}


def ring_area(ring: list) -> float:
	"""Area in m² of a closed ring of [longitude, latitude] points on the sphere (Chamberlain and Duquette,
	the formula GeoJSON tools use). Accurate for fields of any shape and size."""
	points = [p for p in ring if p and len(p) >= 2]
	if len(points) > 1 and list(points[0][:2]) == list(points[-1][:2]):
		points = points[:-1]
	if len(points) < 3:
		return 0.0
	total = 0.0
	for i, (lon1, lat1, *_r) in enumerate(points):
		lon2, lat2, *_s = points[(i + 1) % len(points)]
		total += math.radians(lon2 - lon1) * (2 + math.sin(math.radians(lat1)) + math.sin(math.radians(lat2)))
	return abs(total * EARTH_RADIUS**2 / 2)


def polygon_area(rings: list) -> float:
	"""A polygon's outer ring less its holes."""
	if not rings:
		return 0.0
	return max(0.0, ring_area(rings[0]) - sum(ring_area(hole) for hole in rings[1:]))


def _geometries(geojson) -> list:
	if not geojson:
		return []
	data = json.loads(geojson) if isinstance(geojson, str) else geojson
	kind = data.get("type")
	if kind == "FeatureCollection":
		return [f for f in data.get("features") or [] if f]
	if kind == "Feature":
		return [data]
	return [{"type": "Feature", "properties": {}, "geometry": data}]


def geojson_area(geojson) -> float:
	"""Total area in m² of what was drawn on a map: polygons, multipolygons and circles."""
	total = 0.0
	for feature in _geometries(geojson):
		geometry = feature.get("geometry") or {}
		props = feature.get("properties") or {}
		if geometry.get("type") == "Polygon":
			total += polygon_area(geometry.get("coordinates") or [])
		elif geometry.get("type") == "MultiPolygon":
			total += sum(polygon_area(p) for p in geometry.get("coordinates") or [])
		elif geometry.get("type") == "Point" and props.get("point_type") == "circle":
			total += math.pi * float(props.get("radius") or 0) ** 2
	return total


def geojson_center(geojson) -> tuple[float, float] | None:
	"""(latitude, longitude) at the middle of what was drawn: good enough for the weather."""
	lats, lons = [], []

	def walk(coords):
		if coords and isinstance(coords[0], int | float):
			lons.append(float(coords[0]))
			lats.append(float(coords[1]))
		else:
			for c in coords or []:
				walk(c)

	for feature in _geometries(geojson):
		walk((feature.get("geometry") or {}).get("coordinates"))
	if not lats:
		return None
	return rnd(sum(lats) / len(lats), 6), rnd(sum(lons) / len(lons), 6)


def area_in(square_metres: float, unit: str) -> float:
	return rnd(square_metres / SQUARE_METRES.get(unit or "Hectare", 10000.0), 4)


# ---------------------------------------------------------------- degree days


def daily_gdd(tmax, tmin, base: float, cap: float | None = None) -> float:
	"""Growing degree days for one day (McMaster and Wilhelm method 2): both temperatures are held between
	the base, below which the crop does not grow, and the upper cut-off, above which it grows no faster."""
	if tmax is None or tmin is None:
		return 0.0
	upper = cap if cap is not None and cap > base else None

	def bound(t):
		t = max(float(t), base)
		return min(t, upper) if upper is not None else t

	return rnd(max(0.0, (bound(tmax) + bound(tmin)) / 2 - base), 2)


def cumulative_gdd(days: list[dict], base: float, cap: float | None = None) -> float:
	return rnd(sum(daily_gdd(d.get("temp_max"), d.get("temp_min"), base, cap) for d in days), 1)


def project_maturity(gdd_so_far: float, gdd_target: float, recent: list[float], today: date) -> date | None:
	"""When the crop should reach maturity at the recent pace of degree days (average of the last 14 days)."""
	if not gdd_target:
		return None
	left = gdd_target - (gdd_so_far or 0)
	if left <= 0:
		return today
	pace = [g for g in recent[-14:] if g is not None]
	rate = sum(pace) / len(pace) if pace else 0
	if rate <= 0:
		return None
	return today + timedelta(days=math.ceil(left / rate))


# ---------------------------------------------------------------- crop stages and water (FAO-56)
SOIL_WATER = {
	# plant-available water, mm per metre of soil
	"Sand": 60,
	"Loamy Sand": 90,
	"Sandy Loam": 120,
	"Loam": 160,
	"Silt Loam": 190,
	"Clay Loam": 170,
	"Clay": 150,
}


def stage_for_day(stages: list[dict], day: int) -> dict | None:
	"""The growth stage a crop is in ``day`` days after sowing (the last stage once past the end)."""
	ordered = sorted(stages or [], key=lambda s: (int(s.get("start_day") or 0), int(s.get("end_day") or 0)))
	if not ordered or day < int(ordered[0].get("start_day") or 0):
		return None
	for stage in ordered:
		if int(stage.get("start_day") or 0) <= day <= int(stage.get("end_day") or 0):
			return stage
	return ordered[-1] if day > int(ordered[-1].get("end_day") or 0) else None


def crop_coefficient(day: int, season_days: int, kc: dict, stages: list[dict] | None = None) -> float:
	"""Kc for a day of the season: the stage's own Kc when the plan gives one, otherwise the FAO-56 curve
	(initial for the first 20% of the season, rising to mid-season by 45%, flat to 80%, falling to the end)."""
	stage = stage_for_day(stages or [], day)
	if stage and stage.get("kc"):
		return float(stage["kc"])
	initial, mid, end = (float(kc.get(k) or d) for k, d in (("initial", 0.4), ("mid", 1.15), ("end", 0.6)))
	f = max(0.0, day / season_days) if season_days else 0.0
	if f <= 0.2:
		return initial
	if f <= 0.45:
		return rnd(initial + (mid - initial) * (f - 0.2) / 0.25, 3)
	if f <= 0.8:
		return mid
	if f <= 1.0:
		return rnd(mid + (end - mid) * (f - 0.8) / 0.2, 3)
	return end


def effective_rain(mm) -> float:
	"""Rain that reaches the roots: the first 2 mm wets leaves and evaporates, 80% of the rest soaks in."""
	return rnd(max(0.0, 0.8 * float(mm or 0) - 2.0), 2)


def total_available_water(water_mm_per_m: float, root_depth_m: float) -> float:
	return rnd(float(water_mm_per_m or 0) * float(root_depth_m or 0), 1)


def water_balance(days: list[dict], taw: float, start_deficit: float = 0.0) -> list[float]:
	"""Root-zone water deficit (mm below field capacity) day by day: crop water use (ET0 x Kc) takes water
	out, effective rain and irrigation put it back, between full (0) and wilting point (TAW)."""
	deficit, out = max(0.0, float(start_deficit or 0)), []
	for d in days:
		use = float(d.get("et0") or 0) * float(d.get("kc") or 1)  # ETc = ET0 x Kc
		deficit = deficit + use - effective_rain(d.get("rain")) - float(d.get("irrigation") or 0)
		deficit = min(max(deficit, 0.0), taw) if taw else max(deficit, 0.0)
		out.append(rnd(deficit, 1))
	return out


def irrigation_advice(deficit: float, taw: float, depletion: float = 0.5) -> tuple[bool, float]:
	"""(irrigate now?, mm to apply). Plants start to suffer once the deficit passes the readily available
	water (a share ``depletion`` of TAW, 0.5 for most crops); then the soil is refilled."""
	if not taw or deficit < depletion * taw:
		return False, 0.0
	return True, rnd(deficit, 0)


# ---------------------------------------------------------------- crop plans


def expand_plan(tasks: list[dict], sowing: date, area: float) -> list[dict]:
	"""Dated tasks from a crop plan: each plan task on its day (days after sowing, negative before), again
	every ``repeat_every`` days up to ``repeat_until``. Quantities and hours scale with the area."""
	out = []
	for task in tasks:
		day = int(task.get("day") or 0)
		every = int(task.get("repeat_every") or 0)
		until = int(task.get("repeat_until") or day)
		days = list(range(day, until + 1, every)) if every > 0 and until > day else [day]
		for n, d in enumerate(days, start=1):
			out.append(
				{
					**task,
					"key": f"{task.get('key')}:{n}",
					"occurrence": n,
					"date": sowing + timedelta(days=d),
					"planned_qty": rnd(float(task.get("rate") or 0) * area, 3) if task.get("input") else 0,
					"planned_hours": rnd(float(task.get("hours_per_area") or 0) * area, 1),
				}
			)
	return sorted(out, key=lambda t: (t["date"], t.get("key")))


# ---------------------------------------------------------------- applications and safety intervals


def per_area(quantity, area) -> float:
	return rnd(float(quantity or 0) / float(area), 3) if area else 0.0


def nutrients(rate_kg_per_area: float, n_pct, p_pct, k_pct) -> tuple[float, float, float]:
	"""kg of N, P2O5 and K2O per area unit from a fertiliser's analysis (e.g. 17-17-17)."""
	rate = float(rate_kg_per_area or 0)
	return tuple(rnd(rate * float(pct or 0) / 100, 2) for pct in (n_pct, p_pct, k_pct))


def phi_until(applied: date | datetime, phi_days: int) -> date | None:
	"""First day the crop may be harvested after an application with a pre-harvest interval."""
	return to_date(applied) + timedelta(days=int(phi_days)) if phi_days else None


def rei_until(applied: datetime, rei_hours: int) -> datetime | None:
	"""When people may walk into the field again after a spray."""
	return applied + timedelta(hours=int(rei_hours)) if rei_hours else None


def latest(values: list):
	values = [v for v in values if v]
	return max(values) if values else None


def harvest_allowed(harvest_date: date, phi_dates: list[date]) -> tuple[bool, date | None]:
	clear = latest([to_date(d) for d in phi_dates])
	return (clear is None or to_date(harvest_date) >= clear), clear


# ---------------------------------------------------------------- stock


def receive(balance_qty: float, balance_value: float, qty: float, rate: float) -> tuple[float, float, float]:
	"""Moving average: (new quantity, new value, new average cost) after receiving ``qty`` at ``rate``."""
	new_qty = float(balance_qty or 0) + float(qty)
	new_value = money(float(balance_value or 0) + float(qty) * float(rate))
	return rnd(new_qty, 3), new_value, (money(new_value / new_qty) if new_qty > 0 else money(rate))


def issue(balance_qty: float, balance_value: float, qty: float) -> tuple[float, float, float]:
	"""(new quantity, new value, value issued) when ``qty`` leaves at the current average cost."""
	balance_qty, balance_value = float(balance_qty or 0), float(balance_value or 0)
	rate = balance_value / balance_qty if balance_qty > 0 else 0.0
	value_out = money(rate * float(qty))
	new_qty = rnd(balance_qty - float(qty), 3)
	new_value = money(balance_value - value_out) if new_qty > 0 else 0.0
	return new_qty, new_value, value_out


# ---------------------------------------------------------------- results and overheads


def yield_per_area(quantity, area) -> float:
	return rnd(float(quantity or 0) / float(area), 2) if area else 0.0


def per_unit(cost, quantity) -> float:
	return money(float(cost or 0) / float(quantity)) if quantity else 0.0


def overlap_days(a_start: date, a_end: date, b_start: date, b_end: date) -> int:
	"""Days two periods share, counting both ends."""
	start, end = max(to_date(a_start), to_date(b_start)), min(to_date(a_end), to_date(b_end))
	return max(0, (end - start).days + 1)


def allocate(amount: float, weights: dict) -> dict:
	"""Share an amount by weight, in cents, so the shares add up exactly (largest remainder)."""
	cents = round(money(amount) * 100)
	total = sum(w for w in weights.values() if w > 0)
	if not total or not cents:
		return dict.fromkeys(weights, 0.0)
	raw = {k: cents * max(w, 0) / total for k, w in weights.items()}
	shares = {k: math.floor(v) for k, v in raw.items()}
	left = cents - sum(shares.values())
	for k in sorted(raw, key=lambda k: (raw[k] - shares[k], k), reverse=True)[:left]:
		shares[k] += 1
	return {k: v / 100 for k, v in shares.items()}


def overhead_weights(cycles: list[dict], period_start: date, period_end: date) -> dict:
	"""Area x days each crop cycle was in the ground during an overhead's period."""
	return {
		c["name"]: float(c.get("area") or 0)
		* overlap_days(c["start"], c.get("end") or period_end, period_start, period_end)
		for c in cycles
	}


# ---------------------------------------------------------------- soil tests


def nutrient_need(
	requirement: float, soil_supply: float, target_yield: float = 0, standard_yield: float = 0
) -> float:
	"""kg of a nutrient still to apply: the crop's need (scaled to the target yield) less what the soil
	test says is available."""
	need = float(requirement or 0)
	if target_yield and standard_yield:
		need *= float(target_yield) / float(standard_yield)
	return rnd(max(0.0, need - float(soil_supply or 0)), 1)


def product_amount(nutrient_kg: float, percent) -> float:
	"""kg of a product that supplies ``nutrient_kg`` of a nutrient it contains at ``percent``."""
	return rnd(float(nutrient_kg) * 100 / float(percent), 1) if percent else 0.0


def lime_advice(ph) -> str | None:
	"""lime / consider_lime / alkaline, or None when the pH suits most crops."""
	if ph in (None, "", 0):
		return None
	ph = float(ph)
	if ph < 5.5:
		return "lime"
	if ph < 6.0:
		return "consider_lime"
	if ph > 7.8:
		return "alkaline"
	return None


# ---------------------------------------------------------------- livestock
GESTATION_DAYS = {"Cattle": 283, "Goats": 150, "Sheep": 147, "Pigs": 114, "Rabbits": 31}


def expected_due(species: str, service: date) -> date | None:
	days = GESTATION_DAYS.get(species)
	return to_date(service) + timedelta(days=days) if days and service else None


def age_months(born: date, today: date) -> int | None:
	if not born:
		return None
	born, today = to_date(born), to_date(today)
	months = (today.year - born.year) * 12 + today.month - born.month
	return months - (1 if today.day < born.day else 0)


def daily_gain(previous_weight, previous_date, weight, weigh_date) -> float | None:
	"""Average daily gain in kg/day between two weighings."""
	if previous_weight in (None, "") or not previous_date:
		return None
	days = (to_date(weigh_date) - to_date(previous_date)).days
	return rnd((float(weight) - float(previous_weight)) / days, 3) if days > 0 else None


def withdrawal_until(treated: date, days: int) -> date | None:
	"""Last day of a withdrawal period: milk or meat from the animal may be sold the day after."""
	return to_date(treated) + timedelta(days=int(days)) if days else None


def under_withdrawal(on: date, until: date | None) -> bool:
	return bool(until) and to_date(on) <= to_date(until)


def calving_interval(births: list[date]) -> float | None:
	"""Average days between births."""
	dates = sorted(to_date(d) for d in births if d)
	if len(dates) < 2:
		return None
	gaps = [(b - a).days for a, b in pairwise(dates)]
	return rnd(sum(gaps) / len(gaps), 0)


def parse_offspring(text: str) -> list[tuple[str, str]]:
	"""'K-0421 F' lines -> [('K-0421', 'Female')]. Sex defaults to female when it is left out."""
	out = []
	for line in (text or "").splitlines():
		parts = line.strip().split()
		if not parts:
			continue
		sex = "Male" if len(parts) > 1 and parts[-1].upper() in ("M", "MALE") else "Female"
		tag = (
			parts[0]
			if len(parts) == 1 or parts[-1].upper() in ("M", "F", "MALE", "FEMALE")
			else " ".join(parts)
		)
		out.append((tag, sex))
	return out


# ---------------------------------------------------------------- weather (Open-Meteo)
DAILY_VARIABLES = (
	"weather_code",
	"temperature_2m_max",
	"temperature_2m_min",
	"precipitation_sum",
	"precipitation_probability_max",
	"et0_fao_evapotranspiration",
	"wind_speed_10m_max",
	"wind_gusts_10m_max",
	"shortwave_radiation_sum",
	"relative_humidity_2m_mean",
)
ARCHIVE_VARIABLES = (
	"weather_code",
	"temperature_2m_max",
	"temperature_2m_min",
	"precipitation_sum",
	"et0_fao_evapotranspiration",
	"wind_speed_10m_max",
	"wind_gusts_10m_max",
	"shortwave_radiation_sum",
)
FIELDS = {
	"weather_code": "weather_code",
	"temperature_2m_max": "temp_max",
	"temperature_2m_min": "temp_min",
	"precipitation_sum": "precipitation",
	"precipitation_probability_max": "rain_probability",
	"et0_fao_evapotranspiration": "et0",
	"wind_speed_10m_max": "wind_max",
	"wind_gusts_10m_max": "wind_gust",
	"shortwave_radiation_sum": "radiation",
	"relative_humidity_2m_mean": "humidity",
}
WMO = {
	0: "Clear sky",
	1: "Mainly clear",
	2: "Partly cloudy",
	3: "Overcast",
	45: "Fog",
	48: "Freezing fog",
	51: "Light drizzle",
	53: "Drizzle",
	55: "Heavy drizzle",
	56: "Freezing drizzle",
	57: "Freezing drizzle",
	61: "Light rain",
	63: "Rain",
	65: "Heavy rain",
	66: "Freezing rain",
	67: "Freezing rain",
	71: "Light snow",
	73: "Snow",
	75: "Heavy snow",
	77: "Snow grains",
	80: "Light showers",
	81: "Showers",
	82: "Violent showers",
	85: "Snow showers",
	86: "Heavy snow showers",
	95: "Thunderstorm",
	96: "Thunderstorm with hail",
	99: "Thunderstorm with heavy hail",
}


def conditions(code) -> str:
	if code in (None, ""):
		return ""
	return WMO.get(int(code), f"Code {int(code)}")


def parse_daily(payload: dict) -> list[dict]:
	"""One dict per day from an Open-Meteo response: date plus our field names. Days without
	temperatures (beyond the forecast range) are dropped."""
	daily = (payload or {}).get("daily") or {}
	days = []
	for i, day in enumerate(daily.get("time") or []):
		row = {"date": to_date(day)}
		for source, target in FIELDS.items():
			values = daily.get(source)
			row[target] = values[i] if values and i < len(values) else None
		if row["temp_max"] is None and row["temp_min"] is None:
			continue
		days.append(row)
	return days


def weather_alerts(days: list[dict], limits: dict, today: date, look_ahead: int) -> list[dict]:
	"""Frost, heat, heavy rain and strong wind in the days ahead: dicts with date, type and value."""
	alerts = []
	last = today + timedelta(days=max(0, int(look_ahead or 0)))
	for d in days:
		day = to_date(d["date"])
		if not (today <= day <= last):
			continue
		checks = (
			("Frost", d.get("temp_min"), lambda v: v <= limits["frost"]),
			("Heat", d.get("temp_max"), lambda v: v >= limits["heat"]),
			("Heavy Rain", d.get("precipitation"), lambda v: v >= limits["rain"]),
			("Strong Wind", d.get("wind_max"), lambda v: v >= limits["wind"] * 2),
		)
		for kind, value, hit in checks:
			if value is not None and hit(float(value)):
				alerts.append({"date": day, "type": kind, "value": float(value)})
	return alerts


def spray_window(day: dict | None, wind_limit: float, rain_mm: float = 2.0) -> list[str]:
	"""Why a day is not good for spraying (empty list = fine): too windy, or rain expected that would
	wash the product off."""
	if not day:
		return []
	reasons = []
	if day.get("wind_max") is not None and float(day["wind_max"]) > wind_limit:
		reasons.append("wind")
	if day.get("precipitation") is not None and float(day["precipitation"]) > rain_mm:
		reasons.append("rain")
	return reasons


# ---------------------------------------------------------------- harvest lots


def lot_code(farm_code: str, harvest_date: date, sequence: int) -> str:
	"""GVF-261120-03: farm, harvest day and the lot's number that day."""
	code = "".join(ch for ch in (farm_code or "LOT").upper() if ch.isalnum()) or "LOT"
	return f"{code}-{to_date(harvest_date).strftime('%y%m%d')}-{int(sequence):02d}"
