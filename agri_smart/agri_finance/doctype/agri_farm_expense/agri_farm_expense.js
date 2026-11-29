frappe.ui.form.on("Agri Farm Expense", {
	setup(frm) {
		frm.set_query("crop_cycle", () => ({ filters: { farm: frm.doc.farm } }));
		frm.set_query("herd", () => ({ filters: { farm: frm.doc.farm } }));
	},
});
