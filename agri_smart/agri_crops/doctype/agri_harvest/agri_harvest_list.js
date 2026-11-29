frappe.listview_settings["Agri Harvest"] = {
	add_fields: ["phi_ok", "docstatus", "grade"],
	get_indicator(doc) {
		if (doc.docstatus === 0) return [__("Draft"), "orange", "docstatus,=,0"];
		if (doc.docstatus === 2) return [__("Cancelled"), "red", "docstatus,=,2"];
		return doc.phi_ok ? [__(doc.grade), "green", "phi_ok,=,1"] : [__("PHI Overridden"), "red", "phi_ok,=,0"];
	},
};
