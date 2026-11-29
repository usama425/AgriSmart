frappe.provide("agri.forms");

frappe.ui.form.on("Agri Input Application", {
	setup(frm) {
		frm.set_query("plot", () => ({ filters: { farm: frm.doc.farm, is_active: 1 } }));
		frm.set_query("crop_cycle", () => ({ filters: { plot: frm.doc.plot, status: ["in", ["Planned", "Growing", "Harvesting"]] } }));
		frm.set_query("input", () => ({ filters: { is_active: 1, input_type: ["in", ["Fertiliser", "Herbicide", "Insecticide", "Fungicide", "Seed", "Other"]] } }));
		frm.set_query("operator", () => ({ filters: { farm: frm.doc.farm, is_active: 1 } }));
		frm.set_query("equipment", () => ({ filters: { farm: frm.doc.farm } }));
	},
	input(frm) {
		agri.forms.application.stock(frm);
	},
	refresh(frm) {
		if (frm.doc.docstatus === 0) agri.forms.application.stock(frm);
		if (frm.doc.rei_until && frm.doc.docstatus === 1) {
			frm.dashboard.set_headline(__("No entry until {0} · no harvest before {1}", [agri.date(frm.doc.rei_until), agri.date(frm.doc.phi_until) || "-"]));
		}
	},
});

agri.forms.application = {
	stock(frm) {
		if (!frm.doc.input || !frm.doc.farm) return;
		frappe.xcall("agri_smart.api.input_balance", { farm: frm.doc.farm, input: frm.doc.input }).then((b) =>
			frm.set_intro(__("In stock at this farm: {0} {1}, at {2} per {1}", [agri.num(b.qty, 2), b.unit, agri.money(b.rate)]), b.qty > 0 ? "blue" : "red")
		);
	},
};
