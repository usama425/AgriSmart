frappe.ui.form.on("Agri Feed Log", {
	setup(frm) {
		frm.set_query("herd", () => ({ filters: { farm: frm.doc.farm } }));
		frm.set_query("input", () => ({ filters: { input_type: "Feed", is_active: 1 } }));
	},
});
