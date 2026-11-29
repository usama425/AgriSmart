frappe.provide("agri.forms");

// Agri Harvest: warns as soon as the date falls inside a pre-harvest interval.
frappe.ui.form.on("Agri Harvest", {
	setup(frm) {
		frm.set_query("crop_cycle", () => ({ filters: { farm: frm.doc.farm, status: ["in", ["Growing", "Harvesting"]] } }));
	},
	crop_cycle(frm) {
		agri.forms.harvest.check(frm);
	},
	harvest_date(frm) {
		agri.forms.harvest.check(frm);
	},
	refresh(frm) {
		if (frm.doc.docstatus === 0) agri.forms.harvest.check(frm);
		if (frm.doc.docstatus === 1) {
			frm.add_custom_button(__("Print Lot Label"), () => frm.print_doc());
			frm.add_custom_button(__("Traceability Page"), () => window.open(`/trace?lot=${encodeURIComponent(frm.doc.lot_code)}`, "_blank"));
		}
	},
});

agri.forms.harvest = {
	check(frm) {
		if (!frm.doc.crop_cycle || !frm.doc.harvest_date) return;
		frappe.xcall("agri_smart.api.phi_status", { cycle: frm.doc.crop_cycle, harvest_date: frm.doc.harvest_date }).then((rows) => {
			if (!rows.length) {
				frm.set_intro(__("Every pre-harvest interval has passed."), "green");
				return;
			}
			const lines = rows.map((r) => __("{0}, applied {1}: harvest not before {2}", [agri.escape(r.input), agri.date(r.application_time), agri.date(r.phi_until)]));
			frm.set_intro(`<b>${__("Inside a pre-harvest interval")}</b><br>${lines.join("<br>")}`, "red");
		});
	},
};
