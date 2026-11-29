frappe.listview_settings["Agri Milk Record"] = {
	add_fields: ["discarded"],
	get_indicator: (doc) => (doc.discarded ? [__("Discarded"), "red", "discarded,=,1"] : [__("Kept"), "green", "discarded,=,0"]),
};
