frappe.listview_settings["Agri Weather Log"] = {
	add_fields: ["is_forecast"],
	get_indicator: (doc) => (doc.is_forecast ? [__("Forecast"), "blue", "is_forecast,=,1"] : [__("Observed"), "green", "is_forecast,=,0"]),
};
