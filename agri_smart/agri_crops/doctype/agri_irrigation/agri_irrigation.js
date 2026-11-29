frappe.ui.form.on("Agri Irrigation", {
	setup(frm) {
		frm.set_query("plot", () => ({ filters: { farm: frm.doc.farm, is_active: 1 } }));
		frm.set_query("crop_cycle", () => ({ filters: { plot: frm.doc.plot } }));
	},
});
