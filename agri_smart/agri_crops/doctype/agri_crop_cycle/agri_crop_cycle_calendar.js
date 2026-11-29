frappe.views.calendar["Agri Crop Cycle"] = {
	field_map: {
		start: "sowing_date",
		end: "expected_harvest",
		id: "name",
		title: "title",
		allDay: "allDay",
		status: "status",
	},
	filters: [{ fieldtype: "Link", fieldname: "farm", options: "Agri Farm", label: __("Farm") }],
	style_map: {
		Planned: "default",
		Growing: "success",
		Harvesting: "warning",
		Completed: "info",
		Abandoned: "danger",
	},
	get_events_method: "frappe.desk.calendar.get_events",
};
