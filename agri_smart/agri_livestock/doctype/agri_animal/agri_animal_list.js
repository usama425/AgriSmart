frappe.listview_settings["Agri Animal"] = {
	add_fields: ["status"],
	get_indicator: (doc) => agri.indicator(doc.status, "status"),
};
