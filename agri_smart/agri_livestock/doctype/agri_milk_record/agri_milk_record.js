frappe.ui.form.on("Agri Milk Record", {
	setup(frm) {
		frm.set_query("animal", () => ({ filters: { sex: "Female", status: "Active", herd: frm.doc.herd || undefined } }));
	},
});
