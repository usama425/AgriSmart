<div align="center">

<img src="agri_smart/public/images/agrismart-logo.svg" width="72" alt="AgriSmart logo">

# AgriSmart

**Farm, crop and livestock management for Frappe**

Farms and Fields on the Map · Crop Plans and Field Tasks · Sprays with Safety Intervals · Harvest Lots and Traceability · Weather from Open-Meteo · Irrigation Advice · Herds, Health, Breeding and Milk · Yield and Cost per Hectare

![Frappe](https://img.shields.io/badge/Frappe-v14%20%7C%20v15%20%7C%20v16-0089FF?logo=frappe&logoColor=white)
![ERPNext](https://img.shields.io/badge/ERPNext-optional-2F9E44)
![Open-Meteo](https://img.shields.io/badge/Weather-Open--Meteo-F59E0B)
![Leaflet](https://img.shields.io/badge/Maps-Leaflet-199900?logo=leaflet&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-yellow)

</div>

---

AgriSmart runs a mixed farm from the first ploughing to the last sale:
- **Draw farms and fields on the map.** A plot's area is worked out from its outline: polygons, polygons with holes and circles, on the sphere, in hectares or acres. The **Farm Map** colours each plot by its crop and shows what it needs today.
- **Crop plans turn into field work.** A plan lists a crop's growth stages and its tasks, counted in days from sowing ("top-dress with urea on day 35", "scout every 14 days until day 84"). Start a crop cycle and the plan becomes dated tasks, sized to the area planted. Move the sowing date and the open tasks move with it.
- **The Field Planner** shows a week of tasks plot by plot, with the forecast on top. Drag a task to another day, or click it to record who worked, for how long, with which machine, and which inputs went on. Those hours and inputs become the cycle's labour, machinery and input costs.
- **Every spray is safe and on record.** Each application carries its **pre-harvest interval** (no harvest before a date) and **re-entry interval** (no one in the field until a time). A harvest inside an interval is refused unless a farm manager overrides it with a reason. The **Spray Register** is the record auditors ask for: product, active ingredient, rate, operator, wind and temperature.
- **Weather arrives every morning from Open-Meteo**, free and without an API key: the past week and a 7-day forecast for each farm. Frost, heat, heavy rain and strong wind become alerts for the farm's team. Poor spraying days are flagged on the tasks planned for them.
- **Crops keep their own figures**: growth stage, **degree days** against the variety's target (with a projected maturity date), and the **soil water deficit** from an FAO-56 water balance, with advice like "Irrigate about 35 mm".
- **Each harvest is a lot** with a code like `GVF-261120-03` and a QR label. Anyone can scan the label to see on a public page where the produce was grown, when it was sown and harvested, and what it received.
- **Livestock** are kept one by one or as flocks: health events with **milk and meat withdrawal**, breeding from service to birth (the young are added as animals), weights and daily gain, a **milking sheet** for a whole milking at once, feed and mortality.
- **Money per hectare.** Direct expenses land on their crop. Overheads such as rent are shared between the crops in the ground by area and days. Inputs are valued at moving-average cost. Every cycle shows its cost, sales and **profit per hectare and per kilo**.

It runs on **plain Frappe**. With **ERPNext** installed, sales, expenses and input purchases can also be posted as draft **Journal Entries**.

## Table of contents

- [Features](#features)
- [How a season flows](#how-a-season-flows)
- [Modules and DocTypes](#modules-and-doctypes)
- [Installation](#installation)
- [Getting started](#getting-started)
- [The farm arithmetic](#the-farm-arithmetic)
- [Safety intervals and withdrawal](#safety-intervals-and-withdrawal)
- [Weather](#weather)
- [Traceability](#traceability)
- [Roles and permissions](#roles-and-permissions)
- [Reports, screens and dashboard](#reports-screens-and-dashboard)
- [Print formats and emails](#print-formats-and-emails)
- [Automation](#automation)
- [ERPNext integration (optional)](#erpnext-integration-optional)
- [API](#api)
- [Running tests](#running-tests)
- [Project structure](#project-structure)
- [Technical highlights](#technical-highlights)

## Features

### Farms and fields
- Farms with a short code, coordinates or a drawn outline, certifications and a **team** (managers, agronomists, field workers, livestock officers, accounts)
- Plots drawn on the map with land use (cropland, pasture, orchard, greenhouse, fallow), soil texture, irrigation method and the soil's water-holding capacity (defaults by texture)
- Area from the drawing, or typed in; the farm's total area adds up its plots
- Workers with hourly rates (a worker given a login gets the Field Worker role) and equipment with hourly cost, fuel use and hours worked
- Soil tests with pH, organic matter, salinity and available N, P2O5 and K2O, turned into **what to apply for a target yield**, the matching amounts of each fertiliser in the catalogue, and lime advice

### Crops and field work
- Crops with typical yield, degree-day base and cut-off, root depth, nutrient needs and FAO-56 crop coefficients; six common crops come ready (maize, wheat, beans, tomato, potato, cabbage)
- Varieties with days and degree days to maturity, and crop plans with stages (each optionally with its own crop coefficient) and tasks that repeat
- Crop cycles: one crop on one plot for one season. A plot can't hold more crops at once than its area allows
- Tasks by kind (land preparation, sowing, irrigation, fertilising, spraying, weeding, scouting, pruning, harvesting, livestock care, maintenance) with priority, assignee, planned hours and inputs, and a calendar view
- Completing a task logs the hours of each worker and machine and submits an input application for each input used, taking it out of stock
- Scouting records (pest, disease, weeds, deficiency) with severity and incidence. Serious findings alert the team and become a spraying task in one click
- Irrigation records in millimetres, with the volume worked out from the plot's area

### Inputs and stock
- Inputs: fertilisers (with N-P-K analysis), herbicides, insecticides, fungicides (with active ingredient, pre-harvest and re-entry intervals), seed, feed, veterinary medicines and vaccines (with milk and meat withdrawal days), fuel
- Input purchases bring stock in at their price. Applications, treatments and feeding take it out at the **moving-average cost**, and that cost lands on the crop or herd
- An application can't take more than is in store unless negative stock is allowed; reorder levels raise low-stock alerts
- Produce is kept in store by crop and grade: harvests put it in, sales take it out

### Harvest and sales
- Harvests by lot with grade, moisture and storage, the final harvest closing the cycle
- Lot codes from the farm code and the day, numbered per day, and a lot label with a QR code
- Sales of crop produce (from a lot or a cycle), milk, animals (each animal marked sold, refused while under meat withdrawal) and other produce, with a delivery note and payment status

### Weather
- Daily weather per farm from Open-Meteo: temperatures, rain and its probability, reference evapotranspiration (ET0), wind and gusts, humidity, radiation and the conditions in words
- History back to any date from Open-Meteo's archive, e.g. from a crop's sowing date
- Readings typed in by hand or from a weather station are never overwritten
- Alerts for frost, heat, heavy rain and strong wind in the days ahead, raised once and acknowledged from the Farm Map

### Livestock
- Herds and flocks kept as individuals (tagged animals) or as a group (a head count), with a paddock
- Animals with breed, sex, birth date (age in months), dam and sire, purchase cost and photo
- Health events (vaccination, treatment, deworming, examination, injury, mortality) for one animal or a whole herd, with the product, dose, vet fee, next dose due and withdrawal periods
- Breeding: heat, insemination or natural service (expected birth from the species' gestation), pregnancy check, birth (the young created as animals with their dam and sire, twins included), abortion and dry-off
- Weights with average daily gain, milk records by milking (discarded automatically under withdrawal), feed logs with cost per head

## How a season flows

```
Crop Plan ──► Crop Cycle ──► Agri Tasks ──► Complete ──► Work Logs (labour, machinery cost)
 stages        crop, plot,    dated from      task    └─► Input Applications ──► stock out at average cost
 tasks         area, sowing   sowing                        │  PHI: harvest not before …
                    │                                       │  REI: no entry until …
                    ▼                                       ▼
          weather ► degree days, stage,              Harvest (lot code, QR) ──► store ──► Produce Sale
                    water deficit, advice            refused inside a PHI                  revenue
                                                     unless a manager overrides            │
                                                                                           ▼
                  Farm Expenses (direct or overhead shared by area x days) ──► cost and profit per ha
```

## Modules and DocTypes

| Module | DocTypes |
|---|---|
| **Agri Setup** | AgriSmart Settings, Agri Farm, Agri Farm Member, Agri Plot, Agri Crop, Agri Variety, Agri Input, Agri Worker, Agri Equipment |
| **Agri Crops** | Agri Crop Plan, Agri Plan Stage, Agri Plan Task, Agri Crop Cycle, Agri Task, Agri Task Resource, Agri Task Input, Agri Input Application, Agri Scouting, Agri Harvest, Agri Irrigation, Agri Soil Test |
| **Agri Livestock** | Agri Herd, Agri Animal, Agri Health Event, Agri Breeding Event, Agri Weight Record, Agri Milk Record, Agri Feed Log |
| **Agri Weather** | Agri Weather Log, Agri Weather Alert |
| **Agri Finance** | Agri Farm Expense, Agri Work Log, Agri Produce Sale, Agri Sale Animal, Agri Input Purchase, Agri Input Purchase Item, Agri Stock Entry |

37 DocTypes. Input applications, harvests, health events, feed logs, expenses, sales and purchases are submittable.

## Installation

Use the branch that matches your bench:

| Branch | Frappe | ERPNext (optional) | Python |
|---|---|---|---|
| [`version-16`](https://github.com/usama425/AgriSmart/tree/version-16) | v16 | v16 | 3.14 |
| [`version-15`](https://github.com/usama425/AgriSmart/tree/version-15) | v15 | v15 | 3.10 or newer |
| [`version-14`](https://github.com/usama425/AgriSmart/tree/version-14) | v14 | v14 | 3.10 or newer |

```bash
cd ~/frappe-bench

# get the app (the branch must match your Frappe version)
bench get-app https://github.com/usama425/AgriSmart --branch version-16

# install on any site (ERPNext is optional)
bench --site your-site.local install-app agri_smart
bench build --app agri_smart
bench --site your-site.local migrate
```

Requirements:
- Frappe v14, v15 or v16, with the scheduler and the socket.io server running (both part of every standard bench)
- Internet access from the server for the weather (Open-Meteo needs no account or key)
- Optional: **ERPNext** v14, v15 or v16 for accounting
- No extra Python packages: `requests` and PyQRCode ship with Frappe, and the maps use the Leaflet library already in Frappe's desk

On install, AgriSmart creates:
- **Roles**: Agri Manager, Agri Agronomist, Agri Field Worker, Agri Livestock Officer, Agri Accounts
- **6 crops** with typical yields, degree-day limits, root depths, nutrient needs and crop coefficients: Maize, Wheat, Beans, Tomato, Potato, Cabbage
- **5 fertilisers** with their analysis: Urea 46-0-0, DAP 18-46-0, CAN 26-0-0, NPK 17-17-17, MOP 0-0-60
- **AgriSmart Settings** with sensible defaults: hectares, daily weather, alerts at 2 °C frost, 35 °C heat, 30 mm rain and 40 km/h wind, a 20 km/h spraying limit, degree days on a 10 °C base, harvests blocked inside pre-harvest intervals, withdrawal milk discarded, pregnancy checks 35 days after service, dry-off 60 days before birth, the morning briefing, low-stock emails and the public traceability page

## Getting started

1. Open **AgriSmart** from the apps screen (the sidebar on v14), or go to `/desk/agrismart`.
2. To see everything at once, open **AgriSmart Settings** and click **Load Sample Data**. It builds **Green Valley Farm** through the same code the desk uses, without sending emails:
   - four plots drawn on the map (North Field, River Field, Greenhouse 1 and Hill Paddock), seven months of weather and a forecast with heavy rain coming
   - three crop plans; **maize** 75 days in the ground with its tasks done so far (seed and fertiliser, weeding, scouting, an armyworm spray), **greenhouse tomatoes** being picked, with a recent spray whose pre-harvest interval blocks harvesting today, **beans** grown, harvested and sold last season, and a potato crop planned for next week
   - input purchases, workers and a tractor, a soil test, expenses with a rent overhead shared between the crops, produce and milk sales
   - a **dairy herd** with milk, weights, treatments (one cow under milk withdrawal), breeding (a pregnancy, a service awaiting its check, twins born) and a **broiler flock** with mortality
3. Or start from scratch:
   1. Add your **farm** with its coordinates (or draw it), its code and its team.
   2. Draw its **plots**.
   3. Add a **crop plan**, or use one from the sample data as a model.
   4. Start a **crop cycle** and click **Generate Tasks From the Plan**.
   5. Record **input purchases** so applications have stock to draw from.
   6. Open the **Field Planner** and work through the week.

## The farm arithmetic

All the arithmetic lives in `utils/calculations.py`, free of Frappe, and is covered by pure unit tests.

- **Areas** of drawn fields use the spherical-excess formula GeoJSON tools use (Chamberlain and Duquette), with holes subtracted and circles as πr².
- **Growing degree days**, McMaster and Wilhelm method 2: both daily temperatures are held between the crop's base temperature and its upper cut-off, `GDD = (Tmax* + Tmin*) / 2 − base`. Maturity is projected from the variety's degree-day target at the pace of the last 14 days.
- **Water balance (FAO-56)**: each day the crop uses `ET0 × Kc` (Kc from the stage, or the FAO curve: initial, rising, mid-season, late). Effective rain (80 % of what falls beyond the first 2 mm) and irrigation put water back. The deficit is kept between field capacity and the total available water, `TAW = water-holding capacity (mm/m) × root depth`. Irrigation is advised once the deficit passes half of TAW, to refill the root zone.
- **Crop plans** expand into dated tasks, repeating tasks numbered, with quantities and hours scaled to the area planted.
- **Moving-average stock**: a receipt changes the average cost, an issue takes value out at the current average, and cancellations post exact reversals.
- **Overheads** are shared in cents by area × days in the ground during the overhead's period (largest remainder, so the shares add up to the cent).
- **Soil tests**: nutrient need = the crop's requirement scaled to the target yield, less what the soil supplies; product amount = need × 100 / analysis.
- **Livestock**: gestation by species (cattle 283 days, goats 150, sheep 147, pigs 114, rabbits 31), age in months, average daily gain and calving interval.

## Safety intervals and withdrawal

- An application's **pre-harvest interval** gives the first day the crop may be harvested. The crop cycle shows the latest of these, and so do the Farm Map and the crop cycle report.
- A harvest dated inside an interval is refused. Only an Agri Manager (or System Manager) can override it, with a reason kept on the lot, which is then marked as not respecting the intervals. Sprays applied after a harvest's date don't count against it, so harvests can be entered late. The block can be turned off in settings: harvests are then only marked.
- An application's **re-entry interval** closes the plot until a given time. The plot, the Farm Map and the task cards say so, and tasks planned there are warned.
- A treatment's **withdrawal periods** run from the treatment day. Milk recorded in that window is marked discarded (and shows on the Milk Production report). A sale of the animal for meat is refused until the period ends. A herd-wide treatment covers every animal in the herd.

## Weather

[Open-Meteo](https://open-meteo.com) provides free forecasts and history with no API key:
- every morning at 05:15, for each farm with coordinates (or a drawing), the forecast API with `past_days=7` and `forecast_days=7`, daily variables and `timezone=auto`
- **Fetch Weather Now** on the farm (or **Fetch Weather** on the Farm Map) does the same on demand. **Fetch Past Weather** fills in a date range from the archive API, a year at a time
- one **Agri Weather Log** per farm and day (named `<farm>-<date>`): forecast days are replaced by the real figures once they pass, and manual or weather-station readings are kept
- the farm records the elevation and time zone Open-Meteo reports, and the outcome of the last fetch, so a failure is visible instead of silent
- both URLs and the timeout are in settings, for a self-hosted Open-Meteo or a proxy

## Traceability

`/trace?lot=GVF-261120-03` (or the QR code on a lot label or delivery note) shows anyone:
- the crop and variety, the farm and region, the sowing and harvest dates and days in the field, the grade and the farm's certifications
- whether every pre-harvest interval was respected
- optionally, the inputs the crop received with their active ingredients

Only submitted lots marked **public** are shown, never costs, quantities or the exact location. The page can be switched off in settings.

## Roles and permissions

| Role | Can |
|---|---|
| **Agri Manager** | everything on every farm, including overriding a pre-harvest interval and loading sample data |
| **Agri Agronomist** | plots, crop plans, cycles, tasks, applications, harvests, scouting, soil tests and weather on their farms; closes cycles; buys inputs; records expenses and sales as drafts |
| **Agri Field Worker** | sees their farms' tasks and completes them; records applications, harvests, scouting, irrigation and milk |
| **Agri Livestock Officer** | herds, animals, health, breeding, weights, milk and feed on their farms |
| **Agri Accounts** | every farm's expenses, sales, purchases and stock; reads everything else |

Agri Managers, Agri Accounts and System Managers see every farm. Everyone else sees only the farms they manage, created or are on the team of, and everything recorded on them. One rule (in `utils/permissions.py`) drives:
- list views and reports (`permission_query_conditions`)
- opening a document (`has_permission`)
- the desk pages and their APIs (`require_farm_access`)

## Reports, screens and dashboard

**Screens**
- **Farm Map**: the farm's plots on a Leaflet map (street or satellite) coloured by crop, plots with serious scouting issues outlined in red. Beside the map: KPIs, the weather from three days back to six days ahead, alerts to acknowledge, and each plot's stage, degree days, irrigation advice, expected harvest, safety intervals, tasks and issues.
- **Field Planner**: a week grid of plots × days, with the forecast in each day's header and an overdue column. Drag and drop to reschedule, filter by assignee, and complete, start or skip a task from its card. Re-entry and poor spraying weather show on the cards.
- **Herd Board**: herd cards (head count, milk a day, average weight, animals under withdrawal), lists of what is due (treatments, pregnancy checks, births, dry-offs, weighings), the latest health events, and the **milking sheet** and **weigh animals** dialogs.

All three refresh live (socket.io) when someone else changes a task or a record.

**Reports** (Script Reports, filtered to the farms the user can see)

| Report | Shows |
|---|---|
| Agri Crop Profitability | each cycle's yield, input, labour, machinery and other costs, sales, profit, all per hectare and per kilo, margin, with a chart |
| Agri Yield Analysis | yield per hectare by crop, variety, plot or season against the typical yield |
| Agri Input Usage | inputs applied by plot and product, season rate per hectare, cost and N, P2O5 and K2O per hectare |
| Agri Spray Register | every crop protection application with active ingredient, rate, method, operator, wind, temperature and intervals |
| Agri Task Performance | tasks planned, done on time or late, skipped and overdue by kind of work, with labour hours |
| Agri Weather Summary | rain, ET0, rain minus ET0, temperatures, wind and degree days by day, week or month, with running totals |
| Agri Input Stock | each farm's stock of each input: quantity, average cost, value, reorder level and last purchase |
| Agri Herd Performance | by herd or by animal: head count, weight, daily gain, milk a day, milk discarded, feed and health cost per head per day |
| Agri Milk Production | litres kept and discarded per day and herd, animals milked, litres per animal and fat |
| Agri Breeding Calendar | every breeding female: status, checks, dry-off and birth due, days open, calving interval |

**Workspace**: number cards for crops in the ground, area planted, tasks today, overdue tasks, open scouting issues, weather alerts, sales this month and milk this week. Charts for monthly sales, expenses by type, daily milk and open tasks by kind. Shortcuts to the three screens.

## Print formats and emails

| Print format | For |
|---|---|
| AgriSmart Crop Cycle Report | stages, inputs with nutrients, harvests, weather since sowing, costs and returns per hectare |
| AgriSmart Spray Record | the application record with conditions, a safety-interval panel, label safety notes and signatures |
| AgriSmart Harvest Lot Label | a 100 × 66 mm label with crop, grade, lot code, dates and the traceability QR code |
| AgriSmart Job Card | the task for the field: where, inputs with their safety notes, the day's weather, warnings, blank lines for hours and notes |
| AgriSmart Animal Record | identity, breeding and milk, withdrawal warnings, health, breeding, weights and offspring |
| AgriSmart Delivery Note | produce, milk or animals sold, amount in words, the lot's QR code and signatures |
| AgriSmart Soil Test Report | results with what they mean, nutrients to apply for the target yield, fertiliser options and lime advice |

Emails: the **morning briefing** (today's and overdue tasks, weather, alerts, serious scouting findings, animals due), **weather alerts**, **serious scouting findings**, **task assigned** and **low stock**. Nothing is sent without an outgoing email account, and the sample data sends nothing.

## Automation

| When | What |
|---|---|
| 05:15 daily | weather and alerts for every farm; degree days, stage, water balance and advice for every growing crop; past alerts closed |
| 06:00 daily | the morning briefing to each farm's managers, skipped when there is nothing to report |
| daily | plot statuses (re-entry intervals running out), herd figures (milk, withdrawal counts), the low-stock email |

Each farm, crop or herd is processed in its own savepoint: one failure is logged and the others carry on.

## ERPNext integration (optional)

With ERPNext installed, AgriSmart adds an **Accounting** tab to its settings (company, cost center, receivable, payable, crop income, livestock income, expense and inputs accounts) and a Journal Entry link on sales, expenses and purchases. With **Post to ERPNext** ticked, submitting one creates a **draft Journal Entry** for the accountant to review:
- a sale debits the receivable (or bank) account and credits crop or livestock income
- an expense debits the farm expense account and credits payable
- a purchase debits inputs (stock or expense) and credits payable

Cancelling the document deletes a draft entry, and refuses while a submitted one stands. Without ERPNext none of these fields exist and nothing runs.

## API

Whitelisted endpoints in `agri_smart/api.py` (all check the user's role and farm team):

| Endpoint | Purpose |
|---|---|
| `farms`, `farm_map`, `planner`, `task_detail`, `herd_board` | data for the three screens |
| `fetch_weather`, `backfill_weather`, `acknowledge_alert` | weather |
| `generate_tasks`, `refresh_cycle`, `close_cycle`, `phi_status` | crop cycles |
| `complete_task`, `reschedule_task`, `set_task_status`, `task_warnings`, `scouting_task` | field work |
| `fertiliser_options`, `input_balance` | soil tests and stock |
| `milking_sheet`, `save_milking`, `weigh_animals` | livestock |
| `load_sample_data` | the demo farm (managers only) |

## Running tests

```bash
bench --site your-site.local set-config allow_tests true
bench --site your-site.local run-tests --app agri_smart
```

The suite covers:
- **`tests/test_calculations.py`** (41 tests, pure functions, no database needed): areas of polygons, holes, multipolygons and circles; degree days with the cut-off and maturity projection; stages and crop coefficients; effective rain and the water balance; irrigation advice; crop plan expansion with repeats; rates and nutrients; safety intervals; moving-average stock; overhead sharing to the cent; soil test needs and lime; gestation, age, daily gain, withdrawal and calving interval; offspring tags; Open-Meteo parsing, alerts and spraying windows; lot codes.
- **`tests/test_crops.py`** (15 tests): areas from the map, plot capacity, cycle status, title, stage and expected harvest, plans turned into tasks once, tasks moving with the sowing date, completing a task (work logs, applications, costs, stock), rescheduling and skipping, degree days and the water balance from weather, irrigation advice.
- **`tests/test_stock.py`** (9 tests): moving average, applications at average cost, shortages, negative stock, cancellations and their reversals, used purchases that can't be cancelled, stock per farm.
- **`tests/test_harvest.py`** (10 tests): harvests refused inside a pre-harvest interval, the manager's override and the agronomist's refusal, late entries, lot codes, produce in store, the final harvest, cancellation, the public traceability page.
- **`tests/test_livestock.py`** (12 tests): head counts, withdrawal from the treatment day (milk before, during and after), herd treatments, meat withdrawal blocking a sale, service to birth with twins created, weights and gain, the milking sheet, flock mortality, feed cost per head, the due list.
- **`tests/test_weather.py`** (10 tests, Open-Meteo mocked): days saved once, forecasts replaced, manual readings kept, alerts raised once, spraying warnings, connection and API errors recorded on the farm, farms without coordinates, the archive.
- **`tests/test_finance.py`** (10 tests): direct expenses, overheads shared by area and days, work logs, produce sales from the store, profit per hectare, milk sales.
- **`tests/test_permissions.py`** (8 tests): team members see only their farm in lists, documents, pages and reports; managers see every farm; farm managers without a team entry; roles for closing cycles; worker logins.

Integration tests build their own farms, plots, plans, herds and logins inside the test transaction and roll everything back after each test.

## Project structure

```
agri_smart/
├── agri_smart/
│   ├── hooks.py                    # apps screen, assets, calendars, farm-team permissions, scheduler, JE hooks, jinja
│   ├── install.py                  # roles, crops, fertilisers, settings, ERPNext fields
│   ├── api.py                      # desk endpoints for the forms and screens
│   ├── tasks.py                    # scheduled jobs
│   ├── utils/
│   │   ├── calculations.py         # pure farm arithmetic: areas, GDD, FAO-56, plans, stock, overheads, soil, livestock, Open-Meteo
│   │   ├── crops.py                # plots, cycles, tasks, applications, harvests, irrigation, soil tests
│   │   ├── livestock.py            # herds, animals, health and withdrawal, breeding, weights, milk, feed
│   │   ├── finance.py              # expenses, work logs, sales, purchases
│   │   ├── stock.py                # moving-average input stock and produce store
│   │   ├── weather.py              # Open-Meteo forecast and archive, alerts, spraying warnings
│   │   ├── permissions.py          # who sees which farm
│   │   ├── dashboard.py            # data for the Farm Map, Field Planner and Herd Board
│   │   ├── accounting.py           # optional ERPNext journal entries
│   │   ├── emails.py, notify.py    # emails, notifications and live refresh
│   │   ├── jinja.py, qr.py         # print format helpers and QR codes
│   │   ├── trace.py                # the public traceability data
│   │   ├── settings.py             # settings helpers
│   │   └── demo.py                 # Load Sample Data
│   ├── agri_setup/                 # settings, farms, plots, crops, inputs, workers, equipment; the Farm Map; the workspace
│   ├── agri_crops/                 # plans, cycles, tasks, applications, harvests, scouting, irrigation, soil; the Field Planner
│   ├── agri_livestock/             # herds, animals, health, breeding, weights, milk, feed; the Herd Board
│   ├── agri_weather/               # weather logs and alerts
│   ├── agri_finance/               # expenses, work logs, sales, purchases, stock entries
│   ├── templates/emails/           # 5 email templates
│   ├── www/trace.*                 # the public traceability page
│   ├── public/                     # desk and web CSS, shared desk JS, logo
│   └── tests/                      # pure and integration tests, factories
├── pyproject.toml
├── license.txt
└── README.md
```

## Technical highlights

- **One permission rule everywhere**: the same team subquery filters list views, opens documents, guards the screens' APIs and is spliced into every report's SQL, so no path shows another farm's data.
- **External API integration done defensively**: timeouts, readable errors kept on the farm, idempotent daily logs keyed by farm and date, and forecasts replaced without touching manual readings.
- **Geolocation fields** used for real: plot areas from the drawn GeoJSON on the sphere (circles included), farm centres for the weather, and Leaflet layers on the Farm Map.
- **Agronomy in code**: degree days with cut-offs, FAO-56 crop water use with stage coefficients, irrigation thresholds, soil-test fertiliser plans. All pure functions with unit tests.
- **Stock that can't be double-spent**: each input movement locks the input row, carries a running balance on a sequential ledger, and reverses exactly on cancel.
- **Costs that follow the work**: hours, machines, inputs at average cost, direct expenses and shared overheads all land on the crop cycle, giving cost and profit per hectare and per kilo.
- **Safety rules enforced, not just recorded**: pre-harvest intervals block harvests (with an audited manager override), withdrawal periods discard milk and block sales, and re-entry intervals warn field workers.
- **Live screens**: socket.io events refresh the Farm Map, Field Planner and Herd Board when a colleague changes something.

## License

MIT
