frappe.listview_settings["Agri Task"] = {
	add_fields: ["status", "planned_date", "due_date"],
	get_indicator(doc) {
		const today = frappe.datetime.get_today();
		if (["Open", "In Progress"].includes(doc.status) && (doc.due_date || doc.planned_date) < today) return [__("Overdue"), "red", "status,=,Open"];
		return agri.indicator(doc.status);
	},
	onload(listview) {
		listview.page.add_inner_button(__("My Tasks"), () => listview.filter_area.add([["Agri Task", "assigned_to", "=", frappe.session.user]]));
		listview.page.add_inner_button(__("Field Planner"), () => frappe.set_route("agri-field-planner"));
	},
};
