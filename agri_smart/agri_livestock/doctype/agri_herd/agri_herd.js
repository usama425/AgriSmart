frappe.ui.form.on("Agri Herd", {
	setup(frm) {
		frm.set_query("paddock", () => ({ filters: { farm: frm.doc.farm } }));
	},
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Herd Board"), () => agri.go("agri-herd-board", { farm: frm.doc.farm, herd: frm.doc.name }), __("Open"));
		frm.add_custom_button(__("Animals"), () => frappe.set_route("List", "Agri Animal", { herd: frm.doc.name }), __("Open"));
		frm.add_custom_button(__("Milk Records"), () => frappe.set_route("List", "Agri Milk Record", { herd: frm.doc.name }), __("Open"));
		["Agri Health Event", "Agri Feed Log"].forEach((doctype) =>
			frm.add_custom_button(__(doctype.replace("Agri ", "")), () => frappe.new_doc(doctype, { farm: frm.doc.farm, herd: frm.doc.name }), __("Record"))
		);
	},
});
