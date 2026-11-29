frappe.views.calendar["Agri Task"] = {
	field_map: {
		start: "planned_date",
		end: "due_date",
		id: "name",
		title: "title",
		allDay: "allDay",
		status: "status",
	},
	filters: [{ fieldtype: "Link", fieldname: "farm", options: "Agri Farm", label: __("Farm") }],
	style_map: {
		Open: "warning",
		"In Progress": "info",
		Done: "success",
		Skipped: "default",
	},
	get_events_method: "frappe.desk.calendar.get_events",
};
