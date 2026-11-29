frappe.ui.form.on("AgriSmart Settings", {
	refresh(frm) {
		if (!frappe.user.has_role(["System Manager", "Agri Manager"])) return;
		frm.add_custom_button(__("Load Sample Data"), () =>
			frappe.confirm(__("Add a sample mixed farm with crops, weather, livestock and sales? Emails are not sent."), () =>
				agri.run("agri_smart.api.load_sample_data", {}, __("Building the sample farm...")).then(() =>
					frappe.msgprint(__("Sample data loaded. Open the Farm Map to look around."))
				)
			)
		);
	},
});
