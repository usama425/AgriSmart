// Agri Farm: open the farm's pages, fetch its weather now or for past dates.
frappe.ui.form.on("Agri Farm", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Farm Map"), () => agri.go("agri-farm-map", { farm: frm.doc.name }), __("Open"));
		frm.add_custom_button(__("Field Planner"), () => agri.go("agri-field-planner", { farm: frm.doc.name }), __("Open"));
		frm.add_custom_button(__("Herd Board"), () => agri.go("agri-herd-board", { farm: frm.doc.name }), __("Open"));
		frm.add_custom_button(__("Weather Log"), () => frappe.set_route("List", "Agri Weather Log", { farm: frm.doc.name }), __("Open"));
		if (agri.can("Agri Agronomist", "Agri Livestock Officer")) {
			frm.add_custom_button(__("Fetch Weather Now"), () =>
				agri.run("agri_smart.api.fetch_weather", { farm: frm.doc.name }).then((r) => {
					frappe.show_alert({ message: __("{0} days of weather, {1} alert(s)", [r.days, r.alerts]), indicator: "green" });
					frm.reload_doc();
				}), __("Weather"));
			frm.add_custom_button(__("Fetch Past Weather"), () =>
				frappe.prompt(
					[
						{ fieldname: "start", fieldtype: "Date", label: __("From"), reqd: 1 },
						{ fieldname: "end", fieldtype: "Date", label: __("To"), default: frappe.datetime.add_days(frappe.datetime.get_today(), -1) },
					],
					(v) =>
						agri.run("agri_smart.api.backfill_weather", { farm: frm.doc.name, start: v.start, end: v.end || null }).then((r) =>
							frappe.show_alert({ message: __("{0} days saved", [r.days]), indicator: "green" })
						),
					__("Fetch Past Weather"),
					__("Fetch")
				), __("Weather"));
		}
		["Agri Plot", "Agri Crop Cycle", "Agri Herd", "Agri Worker"].forEach((doctype) =>
			frm.add_custom_button(__(doctype.replace("Agri ", "")), () => frappe.new_doc(doctype, { farm: frm.doc.name }), __("Create"))
		);
		if (frm.doc.weather_status) frm.dashboard.set_headline(agri.escape(frm.doc.weather_status));
	},
});
