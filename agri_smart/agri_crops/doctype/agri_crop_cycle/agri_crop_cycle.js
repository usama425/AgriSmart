frappe.provide("agri.forms");

// Agri Crop Cycle: generate the plan's tasks, record what happens in the field, and read the figures.
frappe.ui.form.on("Agri Crop Cycle", {
	setup(frm) {
		frm.set_query("plot", () => ({ filters: { farm: frm.doc.farm, is_active: 1 } }));
		frm.set_query("variety", () => ({ filters: { crop: frm.doc.crop } }));
		frm.set_query("plan", () => ({ filters: { crop: frm.doc.crop, is_active: 1 } }));
	},
	crop(frm) {
		if (frm.doc.crop && !frm.doc.plan) {
			frappe.db.get_value("Agri Crop", frm.doc.crop, "default_plan").then((r) => r.message && r.message.default_plan && frm.set_value("plan", r.message.default_plan));
		}
	},
	refresh(frm) {
		if (frm.is_new()) return;
		const active = ["Planned", "Growing", "Harvesting"].includes(frm.doc.status);
		if (active && frm.doc.plan && !frm.doc.tasks_generated) {
			frm.add_custom_button(__("Generate Tasks From the Plan"), () =>
				frappe.xcall("agri_smart.api.generate_tasks", { cycle: frm.doc.name }).then((n) => {
					frappe.show_alert({ message: __("{0} tasks created", [n]), indicator: "green" });
					frm.reload_doc();
				})
			).addClass("btn-primary");
		}
		if (active) {
			const make = (doctype, extra) => frappe.new_doc(doctype, { farm: frm.doc.farm, plot: frm.doc.plot, crop_cycle: frm.doc.name, ...(extra || {}) });
			frm.add_custom_button(__("Harvest"), () => make("Agri Harvest"), __("Record"));
			frm.add_custom_button(__("Input Application"), () => make("Agri Input Application"), __("Record"));
			frm.add_custom_button(__("Irrigation"), () => make("Agri Irrigation"), __("Record"));
			frm.add_custom_button(__("Scouting"), () => make("Agri Scouting"), __("Record"));
			frm.add_custom_button(__("Task"), () => make("Agri Task", { planned_date: frappe.datetime.get_today() }), __("Record"));
			frm.add_custom_button(__("Complete the Cycle"), () => agri.forms.cycle.close(frm, "Completed"), __("Actions"));
			frm.add_custom_button(__("Abandon the Cycle"), () => agri.forms.cycle.close(frm, "Abandoned"), __("Actions"));
		}
		frm.add_custom_button(__("Refresh Figures"), () => frappe.xcall("agri_smart.api.refresh_cycle", { cycle: frm.doc.name }).then(() => frm.reload_doc()), __("Actions"));
		frm.add_custom_button(__("Tasks"), () => frappe.set_route("List", "Agri Task", { crop_cycle: frm.doc.name }), __("Open"));
		frm.add_custom_button(__("Field Planner"), () => agri.go("agri-field-planner", { farm: frm.doc.farm }), __("Open"));
		agri.forms.cycle.headline(frm);
	},
});

agri.forms.cycle = {
	close(frm, status) {
		frappe.prompt({ fieldname: "reason", fieldtype: "Small Text", label: __("Note"), reqd: status === "Abandoned" }, (v) =>
			frappe.xcall("agri_smart.api.close_cycle", { cycle: frm.doc.name, status, reason: v.reason || null }).then(() => frm.reload_doc()),
			__(status === "Completed" ? "Complete the Cycle" : "Abandon the Cycle")
		);
	},
	headline(frm) {
		const bits = [];
		if (frm.doc.current_stage) bits.push(`${__("Stage")}: <b>${agri.escape(frm.doc.current_stage)}</b>`);
		if (frm.doc.gdd_target) bits.push(__("{0} of {1} degree days", [agri.num(frm.doc.gdd, 0), agri.num(frm.doc.gdd_target, 0)]));
		if (frm.doc.irrigation_advice) bits.push(agri.escape(frm.doc.irrigation_advice));
		if (frm.doc.phi_clear_date && frm.doc.phi_clear_date > frappe.datetime.get_today()) bits.push(`<span class="text-danger">${__("Harvest allowed from {0}", [agri.date(frm.doc.phi_clear_date)])}</span>`);
		if (bits.length) frm.dashboard.set_headline(bits.join(" · "));
	},
};
