// Agri Task: complete it (recording hours and inputs), start, skip or move it.
frappe.ui.form.on("Agri Task", {
	setup(frm) {
		frm.set_query("plot", () => ({ filters: { farm: frm.doc.farm, is_active: 1 } }));
		frm.set_query("crop_cycle", () => ({ filters: { farm: frm.doc.farm, status: ["in", ["Planned", "Growing", "Harvesting"]] } }));
		frm.set_query("herd", () => ({ filters: { farm: frm.doc.farm } }));
		frm.set_query("worker", "resources", () => ({ filters: { farm: frm.doc.farm, is_active: 1 } }));
		frm.set_query("equipment", "resources", () => ({ filters: { farm: frm.doc.farm } }));
	},
	refresh(frm) {
		if (frm.is_new()) return;
		const open = ["Open", "In Progress"].includes(frm.doc.status);
		if (open) {
			frm.add_custom_button(__("Complete"), () => agri.complete_task(frm.doc.name, () => frm.reload_doc())).addClass("btn-primary");
			if (frm.doc.status === "Open") {
				frm.add_custom_button(__("Start"), () => frappe.xcall("agri_smart.api.set_task_status", { task: frm.doc.name, status: "In Progress" }).then(() => frm.reload_doc()), __("Actions"));
			}
			frm.add_custom_button(__("Move to Another Day"), () => agri.reschedule(frm.doc.name, () => frm.reload_doc()), __("Actions"));
			frm.add_custom_button(__("Skip"), () =>
				frappe.prompt({ fieldname: "notes", fieldtype: "Small Text", label: __("Why"), reqd: 1 }, (v) =>
					frappe.xcall("agri_smart.api.set_task_status", { task: frm.doc.name, status: "Skipped", notes: v.notes }).then(() => frm.reload_doc()), __("Skip")), __("Actions"));
			frappe.xcall("agri_smart.api.task_warnings", { task: frm.doc.name }).then((warnings) => {
				if (warnings.length) frm.set_intro(warnings.map(agri.escape).join("<br>"), "orange");
			});
		}
		if (frm.doc.crop_cycle) frm.add_custom_button(__("Crop Cycle"), () => frappe.set_route("Form", "Agri Crop Cycle", frm.doc.crop_cycle), __("Open"));
	},
});
