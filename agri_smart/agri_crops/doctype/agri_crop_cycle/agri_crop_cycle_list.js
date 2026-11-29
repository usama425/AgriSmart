frappe.listview_settings["Agri Crop Cycle"] = {
	add_fields: ["status"],
	get_indicator: (doc) => agri.indicator(doc.status, "status"),
};
