frappe.ui.form.on("Agri Health Event", {
	setup(frm) {
		frm.set_query("herd", () => ({ filters: { farm: frm.doc.farm } }));
		frm.set_query("animal", () => ({ filters: { herd: frm.doc.herd || undefined, status: "Active" } }));
		frm.set_query("input", () => ({ filters: { input_type: ["in", ["Veterinary Medicine", "Vaccine"]], is_active: 1 } }));
	},
});
