frappe.ui.form.on("Agri Weather Alert", {
	refresh(frm) {
		if (!frm.is_new() && frm.doc.status === "Active") {
			frm.add_custom_button(__("Acknowledge"), () => frappe.xcall("agri_smart.api.acknowledge_alert", { alert: frm.doc.name }).then(() => frm.reload_doc())).addClass("btn-primary");
		}
	},
});
