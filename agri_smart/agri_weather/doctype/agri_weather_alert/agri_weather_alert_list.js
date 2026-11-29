frappe.listview_settings["Agri Weather Alert"] = {
	add_fields: ["status"],
	get_indicator: (doc) => agri.indicator(doc.status, "status"),
};
