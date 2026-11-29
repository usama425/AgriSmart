frappe.ui.form.on("Agri Work Log", {
	setup(frm) {
		frm.set_query("worker", () => ({ filters: { farm: frm.doc.farm, is_active: 1 } }));
		frm.set_query("equipment", () => ({ filters: { farm: frm.doc.farm } }));
		frm.set_query("task", () => ({ filters: { farm: frm.doc.farm } }));
		frm.set_query("crop_cycle", () => ({ filters: { farm: frm.doc.farm } }));
		frm.set_query("herd", () => ({ filters: { farm: frm.doc.farm } }));
	},
});
