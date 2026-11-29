// Agri Animal: record weights, treatments and breeding, and see withdrawal at a glance.
frappe.ui.form.on("Agri Animal", {
	setup(frm) {
		frm.set_query("herd", () => ({ filters: { farm: frm.doc.farm, species: frm.doc.species } }));
		frm.set_query("dam", () => ({ filters: { sex: "Female", species: frm.doc.species } }));
	},
	refresh(frm) {
		if (frm.is_new()) return;
		if (frm.doc.status === "Active") {
			frm.add_custom_button(__("Weight"), () =>
				frappe.prompt(
					[
						{ fieldname: "weight", fieldtype: "Float", label: __("Weight (kg)"), reqd: 1 },
						{ fieldname: "weigh_date", fieldtype: "Date", label: __("Date"), default: frappe.datetime.get_today(), reqd: 1 },
					],
					(v) => frappe.xcall("agri_smart.api.weigh_animals", { weigh_date: v.weigh_date, rows: JSON.stringify([{ animal: frm.doc.name, weight: v.weight }]) }).then(() => frm.reload_doc()),
					__("Record a Weight")
				), __("Record"));
			frm.add_custom_button(__("Health Event"), () => frappe.new_doc("Agri Health Event", { farm: frm.doc.farm, herd: frm.doc.herd, animal: frm.doc.name }), __("Record"));
			if (frm.doc.sex === "Female") {
				frm.add_custom_button(__("Breeding Event"), () => frappe.new_doc("Agri Breeding Event", { animal: frm.doc.name }), __("Record"));
				frm.add_custom_button(__("Milk"), () => frappe.new_doc("Agri Milk Record", { animal: frm.doc.name, herd: frm.doc.herd }), __("Record"));
			}
		}
		frm.add_custom_button(__("Offspring"), () => frappe.set_route("List", "Agri Animal", { dam: frm.doc.name }), __("Open"));
		const today = frappe.datetime.get_today();
		const notes = [];
		if (frm.doc.withdrawal_milk_until && frm.doc.withdrawal_milk_until >= today) notes.push(__("Milk withdrawal until {0}", [agri.date(frm.doc.withdrawal_milk_until)]));
		if (frm.doc.withdrawal_meat_until && frm.doc.withdrawal_meat_until >= today) notes.push(__("Meat withdrawal until {0}", [agri.date(frm.doc.withdrawal_meat_until)]));
		if (notes.length) frm.dashboard.set_headline(notes.join(" · "), "red");
		else if (frm.doc.expected_due) frm.dashboard.set_headline(__("Expected to give birth on {0}", [agri.date(frm.doc.expected_due)]));
	},
});
