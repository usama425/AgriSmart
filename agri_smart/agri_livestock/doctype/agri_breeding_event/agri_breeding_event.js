frappe.ui.form.on("Agri Breeding Event", {
	setup(frm) {
		frm.set_query("animal", () => ({ filters: { sex: "Female", status: "Active" } }));
	},
});
