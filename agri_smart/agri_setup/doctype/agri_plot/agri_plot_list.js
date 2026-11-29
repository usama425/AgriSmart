frappe.listview_settings["Agri Plot"] = {
	add_fields: ["status"],
	get_indicator: (doc) => agri.indicator(doc.status, "status"),
};
