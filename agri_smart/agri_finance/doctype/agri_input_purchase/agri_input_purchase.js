frappe.ui.form.on("Agri Input Purchase", {
	setup(frm) {
		frm.set_query("input", "items", () => ({ filters: { is_active: 1 } }));
	},
});
