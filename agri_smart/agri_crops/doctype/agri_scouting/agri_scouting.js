frappe.ui.form.on("Agri Scouting", {
	setup(frm) {
		frm.set_query("plot", () => ({ filters: { farm: frm.doc.farm, is_active: 1 } }));
		frm.set_query("crop_cycle", () => ({ filters: { plot: frm.doc.plot } }));
	},
	refresh(frm) {
		if (frm.is_new()) return;
		if (frm.doc.follow_up_task) {
			frm.add_custom_button(__("Follow-up Task"), () => frappe.set_route("Form", "Agri Task", frm.doc.follow_up_task));
		} else if (frm.doc.status !== "Resolved") {
			frm.add_custom_button(__("Create a Follow-up Task"), () =>
				frappe.xcall("agri_smart.api.scouting_task", { scouting: frm.doc.name }).then((task) => frappe.set_route("Form", "Agri Task", task))
			).addClass("btn-primary");
		}
	},
});
