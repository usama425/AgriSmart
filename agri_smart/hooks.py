app_name = "agri_smart"
app_title = "AgriSmart"
app_publisher = "Usama Abdullah"
app_description = "Farm, crop and livestock management on Frappe: farms and plots drawn on the map, crop plans that generate field tasks, input applications with pre-harvest and re-entry intervals, harvest lots with public traceability, daily weather from Open-Meteo with degree days, irrigation advice and alerts, livestock health, breeding and milk records, and yield and cost per area analytics (ERPNext optional)"
app_email = "uabdullah425@gmail.com"
app_license = "MIT"
required_apps = ["frappe"]

add_to_apps_screen = [
	{
		"name": "agri_smart",
		"logo": "/assets/agri_smart/images/agrismart-logo.svg",
		"title": "AgriSmart",
		"route": "/desk/agrismart",
		"has_permission": "agri_smart.utils.permissions.has_app_permission",
	}
]

# Assets
app_include_css = "/assets/agri_smart/css/agri_smart.css"
app_include_js = "/assets/agri_smart/js/agri_smart.js"
web_include_css = "/assets/agri_smart/css/agri_smart_web.css"

# Installation
after_install = "agri_smart.install.after_install"
after_migrate = "agri_smart.install.after_migrate"
before_uninstall = "agri_smart.install.before_uninstall"
before_tests = "agri_smart.install.before_tests"

calendars = ["Agri Task", "Agri Crop Cycle"]

# Agronomists, field workers and livestock officers only see the farms they are on
_P = "agri_smart.utils.permissions."
permission_query_conditions = {
	"Agri Farm": _P + "farm_query",
	"Agri Plot": _P + "plot_query",
	"Agri Worker": _P + "worker_query",
	"Agri Equipment": _P + "equipment_query",
	"Agri Crop Cycle": _P + "crop_cycle_query",
	"Agri Task": _P + "task_query",
	"Agri Input Application": _P + "application_query",
	"Agri Scouting": _P + "scouting_query",
	"Agri Harvest": _P + "harvest_query",
	"Agri Irrigation": _P + "irrigation_query",
	"Agri Soil Test": _P + "soil_test_query",
	"Agri Herd": _P + "herd_query",
	"Agri Animal": _P + "animal_query",
	"Agri Health Event": _P + "health_query",
	"Agri Breeding Event": _P + "breeding_query",
	"Agri Weight Record": _P + "weight_query",
	"Agri Milk Record": _P + "milk_query",
	"Agri Feed Log": _P + "feed_query",
	"Agri Weather Log": _P + "weather_query",
	"Agri Weather Alert": _P + "weather_alert_query",
	"Agri Farm Expense": _P + "expense_query",
	"Agri Work Log": _P + "work_log_query",
	"Agri Produce Sale": _P + "sale_query",
	"Agri Input Purchase": _P + "purchase_query",
	"Agri Stock Entry": _P + "stock_query",
}
has_permission = {doctype: _P + "farm_permission" for doctype in permission_query_conditions}

# Optional ERPNext accounting: a cancelled / deleted Journal Entry frees its document
doc_events = {
	"Journal Entry": {
		"on_cancel": "agri_smart.utils.accounting.on_journal_entry_cancel",
		"on_trash": "agri_smart.utils.accounting.on_journal_entry_trash",
	},
}

scheduler_events = {
	"cron": {
		# weather and alerts for every farm, then the crops' degree days and water balance
		"15 5 * * *": ["agri_smart.tasks.morning_weather"],
		# the morning briefing to farm managers
		"0 6 * * *": ["agri_smart.tasks.morning_briefing"],
	},
	"daily": [
		# plot statuses, herd figures and low input stock
		"agri_smart.tasks.daily",
	],
}

jinja = {
	"methods": [
		"agri_smart.utils.jinja.agri_business",
		"agri_smart.utils.jinja.agri_area",
		"agri_smart.utils.jinja.agri_farm",
		"agri_smart.utils.jinja.agri_qr",
		"agri_smart.utils.jinja.agri_trace_url",
		"agri_smart.utils.jinja.agri_money_words",
		"agri_smart.utils.jinja.agri_cycle_report",
		"agri_smart.utils.jinja.agri_animal_history",
		"agri_smart.utils.jinja.agri_task_card",
		"agri_smart.utils.jinja.agri_fertiliser_options",
	],
}
