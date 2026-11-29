frappe.ui.form.on("Agri Plot", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("New Crop Cycle"), () => frappe.new_doc("Agri Crop Cycle", { farm: frm.doc.farm, plot: frm.doc.name }));
		if (frm.doc.current_cycle) frm.add_custom_button(__("Current Crop Cycle"), () => frappe.set_route("Form", "Agri Crop Cycle", frm.doc.current_cycle));
		frm.add_custom_button(__("Soil Test"), () => frappe.new_doc("Agri Soil Test", { farm: frm.doc.farm, plot: frm.doc.name }), __("Create"));
		frm.add_custom_button(__("Scouting"), () => frappe.new_doc("Agri Scouting", { farm: frm.doc.farm, plot: frm.doc.name }), __("Create"));
		if (frm.doc.reentry_until) frm.dashboard.set_headline(__("No entry until {0} (spray re-entry interval)", [frappe.datetime.str_to_user(frm.doc.reentry_until)]), "red");
	},
});
