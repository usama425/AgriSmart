frappe.ui.form.on("Agri Crop Plan", {
	setup(frm) {
		frm.set_query("variety", () => ({ filters: { crop: frm.doc.crop } }));
	},
});
