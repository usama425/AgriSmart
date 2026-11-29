frappe.listview_settings["Agri Scouting"] = {
	add_fields: ["severity", "status"],
	get_indicator: (doc) => agri.indicator(doc.severity, "severity"),
};
