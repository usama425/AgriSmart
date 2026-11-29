frappe.ui.form.on("Agri Soil Test", {
	setup(frm) {
		frm.set_query("plot", () => ({ filters: { farm: frm.doc.farm } }));
	},
	refresh(frm) {
		if (frm.is_new() || !frm.doc.target_crop) return;
		frm.add_custom_button(__("Fertiliser Options"), () =>
			frappe.xcall("agri_smart.api.fertiliser_options", { soil_test: frm.doc.name }).then((rows) => {
				const body = rows.length
					? rows.map((r) => `<tr><td>${agri.escape(r.nutrient)}</td><td>${agri.escape(r.input)}</td><td class="text-right">${agri.num(r.per_area, 1)}</td><td class="text-right">${agri.money(r.cost_per_area)}</td></tr>`).join("")
					: `<tr><td colspan="4" class="text-muted">${__("No fertiliser in the catalogue supplies what is needed.")}</td></tr>`;
				frappe.msgprint({
					title: __("Per area unit, to cover each nutrient on its own"),
					message: `<table class="table table-sm"><thead><tr><th>${__("Nutrient")}</th><th>${__("Product")}</th><th class="text-right">${__("kg")}</th><th class="text-right">${__("Cost")}</th></tr></thead><tbody>${body}</tbody></table>`,
					wide: true,
				});
			})
		);
	},
});
