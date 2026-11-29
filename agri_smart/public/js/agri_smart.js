// Shared desk helpers for AgriSmart (loaded on every desk page through app_include_js): status colours,
// formatting, the task completion dialog used by the Task form and the Field Planner, and desk pop-ups for
// AgriSmart notifications.
frappe.provide("agri");

agri.STATUS_COLORS = {
	Available: "green",
	Planted: "blue",
	Resting: "gray",
	Planned: "gray",
	Growing: "green",
	Harvesting: "orange",
	Completed: "blue",
	Abandoned: "red",
	Open: "orange",
	"In Progress": "blue",
	Done: "green",
	Skipped: "gray",
	Overdue: "red",
	Low: "gray",
	Medium: "yellow",
	High: "orange",
	Critical: "red",
	"Action Planned": "blue",
	Resolved: "green",
	Active: "green",
	Sold: "blue",
	Dead: "red",
	Culled: "gray",
	Served: "yellow",
	Pregnant: "green",
	Dry: "gray",
	Acknowledged: "blue",
	Passed: "gray",
	Paid: "green",
	Unpaid: "orange",
};
agri.TASK_COLORS = {
	"Land Preparation": "#a16207",
	Sowing: "#16a34a",
	Irrigation: "#0891b2",
	Fertilising: "#65a30d",
	Spraying: "#dc2626",
	Weeding: "#ca8a04",
	Scouting: "#7c3aed",
	Pruning: "#0d9488",
	Harvesting: "#ea580c",
	"Livestock Care": "#db2777",
	Maintenance: "#64748b",
	Other: "#6b7280",
};

agri.indicator = (status, field = "status") => [__(status), agri.STATUS_COLORS[status] || "gray", `${field},=,${status}`];
agri.pill = (text, color) => `<span class="indicator-pill ${color || agri.STATUS_COLORS[text] || "gray"}">${agri.escape(__(text || ""))}</span>`;
agri.escape = (value) => frappe.utils.escape_html(value == null ? "" : String(value));
agri.money = (value) => format_currency(value || 0);
agri.date = (value) => (value ? frappe.datetime.str_to_user(value) : "");
agri.num = (value, digits = 1) => (value == null || value === "" ? "" : flt(value, digits).toLocaleString());
agri.can = (...roles) => frappe.user.has_role(["System Manager", "Agri Manager", ...roles]);
agri.go = (page, options) => {
	frappe.route_options = options || null;
	frappe.set_route(page);
};
// a server call that freezes the screen while it runs
agri.run = (method, args, message) => frappe.call({ method, args, freeze: true, freeze_message: message }).then((r) => r.message);
// Leaflet ships in every desk page up to Frappe 15; Frappe 16 loads it on demand
agri.load_leaflet = () => (window.L ? Promise.resolve() : frappe.require(["leaflet.bundle.js", "leaflet.bundle.css"]));

// ---------------------------------------------------------------- completing a task
agri.complete_task = function (task, after) {
	Promise.all([
		frappe.xcall("agri_smart.api.task_detail", { task }),
		frappe.db.get_value("Agri Task", task, "farm"),
	]).then(([detail, farm]) => {
		farm = (farm.message || {}).farm;
		const d = new frappe.ui.Dialog({
			title: __("Complete: {0}", [detail.title]),
			size: "large",
			fields: [
				{ fieldname: "warnings", fieldtype: "HTML" },
				{ fieldname: "done_on", fieldtype: "Date", label: __("Done On"), default: frappe.datetime.get_today(), reqd: 1 },
				{ fieldname: "sb1", fieldtype: "Section Break", label: __("Who and What Worked") },
				{
					fieldname: "resources",
					fieldtype: "Table",
					label: __("Hours"),
					cannot_add_rows: false,
					in_place_edit: true,
					data: detail.resources.map((r) => ({ worker: r.worker, equipment: r.equipment, hours: r.hours })),
					fields: [
						{ fieldname: "worker", fieldtype: "Link", options: "Agri Worker", label: __("Worker"), in_list_view: 1, get_query: () => ({ filters: { farm, is_active: 1 } }) },
						{ fieldname: "equipment", fieldtype: "Link", options: "Agri Equipment", label: __("Equipment"), in_list_view: 1, get_query: () => ({ filters: { farm } }) },
						{ fieldname: "hours", fieldtype: "Float", label: __("Hours"), in_list_view: 1 },
					],
				},
				{ fieldname: "sb2", fieldtype: "Section Break", label: __("Inputs Used"), hidden: !detail.plot },
				{
					fieldname: "inputs",
					fieldtype: "Table",
					label: __("Inputs"),
					in_place_edit: true,
					data: detail.inputs.map((r) => ({ input: r.input, qty: r.qty })),
					fields: [
						{ fieldname: "input", fieldtype: "Link", options: "Agri Input", label: __("Input"), in_list_view: 1 },
						{ fieldname: "qty", fieldtype: "Float", label: __("Quantity"), in_list_view: 1 },
					],
				},
				{ fieldname: "sb3", fieldtype: "Section Break" },
				{ fieldname: "notes", fieldtype: "Small Text", label: __("What Was Done") },
			],
			primary_action_label: __("Complete"),
			primary_action: (v) => {
				const resources = (v.resources || []).filter((r) => (r.worker || r.equipment) && flt(r.hours) > 0);
				const inputs = (v.inputs || []).filter((r) => r.input && flt(r.qty) > 0);
				frappe
					.xcall("agri_smart.api.complete_task", { task, done_on: v.done_on, resources: JSON.stringify(resources), inputs: JSON.stringify(inputs), notes: v.notes || null })
					.then(() => {
						d.hide();
						frappe.show_alert({ message: __("Task done: hours and inputs recorded"), indicator: "green" });
						after && after();
					});
			},
		});
		if (detail.warnings.length) {
			d.fields_dict.warnings.$wrapper.html(`<div class="alert alert-warning small">${detail.warnings.map(agri.escape).join("<br>")}</div>`);
		}
		d.show();
	});
};

agri.reschedule = function (task, after) {
	frappe.prompt({ fieldname: "planned_date", fieldtype: "Date", label: __("New Date"), reqd: 1 }, (v) =>
		frappe.xcall("agri_smart.api.reschedule_task", { task, planned_date: v.planned_date }).then(() => after && after()),
		__("Move Task"),
		__("Move")
	);
};

// ---------------------------------------------------------------- notifications
$(document).on("app_ready", () => {
	frappe.realtime.on("agri_alert", (data) => frappe.show_alert({ message: agri.escape(data.subject), indicator: "blue" }, 8));
});
