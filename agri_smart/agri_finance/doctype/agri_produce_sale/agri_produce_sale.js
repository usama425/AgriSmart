frappe.ui.form.on("Agri Produce Sale", {
	setup(frm) {
		frm.set_query("crop_cycle", () => ({ filters: { farm: frm.doc.farm } }));
		frm.set_query("harvest", () => ({ filters: { farm: frm.doc.farm, docstatus: 1 } }));
		frm.set_query("herd", () => ({ filters: { farm: frm.doc.farm } }));
		frm.set_query("animal", "animals", () => ({ filters: { farm: frm.doc.farm, status: "Active" } }));
	},
});
