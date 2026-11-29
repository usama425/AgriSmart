// Herd Board: a farm's herds and flocks, and what needs doing with the animals soon (treatments and
// boosters, pregnancy checks, births, dry-offs, weighings), who is under withdrawal, and a milking sheet to
// enter a whole milking at once. Weighings due can be entered in one go too.
frappe.pages["agri-herd-board"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Herd Board"), single_column: true });
	wrapper.board = new agri.HerdBoard(page);
};

frappe.pages["agri-herd-board"].on_page_show = function (wrapper) {
	if (!wrapper.board) return;
	const options = frappe.route_options || {};
	frappe.route_options = null;
	const farm = options.farm || frappe.utils.get_url_arg("farm");
	if (options.herd) wrapper.board.default_herd = options.herd;
	if (farm && farm !== wrapper.board.farm) {
		wrapper.board.farm_field.set_value(farm);
		return;
	}
	wrapper.board.load();
};

agri.HerdBoard = class HerdBoard {
	constructor(page) {
		this.page = page;
		this.make();
		frappe.realtime.on("agri_herd", (data) => data && data.farm === this.farm && frappe.get_route()[0] === "agri-herd-board" && this.refresh_soon());
	}

	make() {
		this.farm_field = this.page.add_field({
			fieldtype: "Link",
			fieldname: "farm",
			options: "Agri Farm",
			label: __("Farm"),
			default: localStorage.getItem("agri_farm") || "",
			change: () => {
				this.farm = this.farm_field.get_value();
				localStorage.setItem("agri_farm", this.farm || "");
				this.load();
			},
		});
		this.farm = this.farm_field.get_value();
		this.page.set_primary_action(__("Milking Sheet"), () => this.milking());
		this.page.add_inner_button(__("Weigh Animals"), () => this.weigh());
		this.page.add_inner_button(__("Animals"), () => frappe.set_route("List", "Agri Animal", { farm: this.farm, status: "Active" }));
		this.$body = $(`<div class="agri-herd"></div>`).appendTo(this.page.body);
	}

	refresh_soon() {
		clearTimeout(this.timer);
		this.timer = setTimeout(() => this.load(), 1500);
	}

	load() {
		if (!this.farm) {
			this.$body.html(`<div class="text-muted">${__("Choose a farm above.")}</div>`);
			return;
		}
		frappe.xcall("agri_smart.api.herd_board", { farm: this.farm }).then((data) => {
			this.data = data;
			this.render();
		});
	}

	render() {
		const d = this.data;
		this.page.set_title(`${__("Herd Board")} · ${this.farm}`);
		const herds = d.herds
			.map(
				(h) => `<div class="agri-herd__card">
					<div class="agri-herd__name"><a href="/desk/agri-herd/${encodeURIComponent(h.name)}">${agri.escape(h.name)}</a></div>
					<div class="text-muted small">${agri.escape(__(h.species))} · ${agri.escape(__(h.purpose || ""))}</div>
					<div class="agri-herd__figures">
						<div><b>${h.head_count || 0}</b><span>${__("head")}</span></div>
						${h.milk_7d ? `<div><b>${agri.num(h.milk_7d, 0)} L</b><span>${__("milk a day")}</span></div>` : ""}
						${h.average_weight ? `<div><b>${agri.num(h.average_weight, 0)} kg</b><span>${__("average weight")}</span></div>` : ""}
						${h.under_withdrawal ? `<div class="text-danger"><b>${h.under_withdrawal}</b><span>${__("under withdrawal")}</span></div>` : ""}
					</div>
				</div>`
			)
			.join("");
		const list = (title, rows, line, empty) =>
			`<div class="agri-card"><div class="agri-card__title">${title} <span class="text-muted">(${rows.length})</span></div>${
				rows.length ? rows.map((r) => `<div class="agri-herd__row"><a href="/desk/agri-animal/${encodeURIComponent(r.name)}">${agri.escape(r.name)}</a> ${agri.escape(r.animal_name || "")}<span class="text-muted small"> · ${line(r)}</span></div>`).join("") : `<div class="text-muted small">${empty}</div>`
			}</div>`;
		const due = d.due;
		const recent = d.recent
			.map((e) => `<div class="agri-herd__row"><a href="/desk/agri-health-event/${encodeURIComponent(e.name)}">${agri.date(e.event_date)}</a> · ${agri.escape(__(e.event_type))} · ${agri.escape(e.condition || "")} <span class="text-muted small">${agri.escape(e.animal || e.herd || "")}</span></div>`)
			.join("");
		this.$body.html(`
			<div class="agri-herd__cards">${herds || `<div class="text-muted">${__("No herds yet.")}</div>`}</div>
			<div class="agri-herd__grid">
				${list(__("Under withdrawal"), due.withdrawal, (r) => [r.withdrawal_milk_until ? __("milk until {0}", [agri.date(r.withdrawal_milk_until)]) : "", r.withdrawal_meat_until ? __("meat until {0}", [agri.date(r.withdrawal_meat_until)]) : ""].filter(Boolean).join(", "), __("No animal is under withdrawal."))}
				${list(__("Treatments and boosters due"), due.treatments, (r) => agri.date(r.next_treatment_due), __("Nothing due in the next two weeks."))}
				${list(__("Pregnancy checks due"), due.pregnancy_checks, (r) => agri.date(r.pregnancy_check_due), __("None due."))}
				${list(__("Births expected"), due.births, (r) => agri.date(r.expected_due), __("None in the next month."))}
				${list(__("Dry-offs due"), due.dry_offs, (r) => agri.date(r.dry_off_due), __("None due."))}
				${list(__("To weigh"), due.weighings, (r) => (r.last_weighed ? __("last {0}", [agri.date(r.last_weighed)]) : __("never weighed")), __("Everyone has been weighed recently."))}
			</div>
			<div class="agri-card"><div class="agri-card__title">${__("Latest health events")}</div>${recent || `<div class="text-muted small">${__("None yet.")}</div>`}</div>`);
	}

	herd_options() {
		return (this.data ? this.data.herds : []).filter((h) => h.managed_as === "Individuals").map((h) => h.name);
	}

	milking() {
		const herds = this.herd_options();
		if (!herds.length) {
			frappe.msgprint(__("This farm has no herd kept as individuals."));
			return;
		}
		const d = new frappe.ui.Dialog({
			title: __("Milking Sheet"),
			size: "large",
			fields: [
				{ fieldname: "herd", fieldtype: "Select", label: __("Herd"), options: herds, default: this.default_herd && herds.includes(this.default_herd) ? this.default_herd : herds[0], reqd: 1, change: () => this.load_sheet(d) },
				{ fieldname: "col", fieldtype: "Column Break" },
				{ fieldname: "milk_date", fieldtype: "Date", label: __("Date"), default: frappe.datetime.get_today(), reqd: 1, change: () => this.load_sheet(d) },
				{ fieldname: "col2", fieldtype: "Column Break" },
				{ fieldname: "session", fieldtype: "Select", label: __("Milking"), options: ["Morning", "Midday", "Evening", "Whole Day"], default: new Date().getHours() < 12 ? "Morning" : "Evening", change: () => this.load_sheet(d) },
				{ fieldname: "sb", fieldtype: "Section Break" },
				{ fieldname: "sheet", fieldtype: "HTML" },
			],
			primary_action_label: __("Save Milking"),
			primary_action: (v) => {
				const rows = d.fields_dict.sheet.$wrapper.find("[data-animal]").map((i, el) => ({ animal: $(el).data("animal"), litres: $(el).val() })).get();
				frappe.xcall("agri_smart.api.save_milking", { herd: v.herd, milk_date: v.milk_date, session: v.session, rows: JSON.stringify(rows) }).then((n) => {
					d.hide();
					frappe.show_alert({ message: __("{0} milk records saved", [n]), indicator: "green" });
					this.load();
				});
			},
		});
		d.show();
		this.load_sheet(d);
	}

	load_sheet(d) {
		const v = d.get_values(true);
		if (!v.herd || !v.milk_date || !v.session) return;
		frappe.xcall("agri_smart.api.milking_sheet", { herd: v.herd, milk_date: v.milk_date, session: v.session }).then((sheet) => {
			const rows = sheet.animals
				.map(
					(a) => `<tr class="${a.withdrawal ? "agri-herd__withdrawal" : ""}">
						<td><b>${agri.escape(a.name)}</b> ${agri.escape(a.animal_name || "")}${a.withdrawal ? ` <span class="text-danger small">${__("withdrawal: milk discarded")}</span>` : ""}</td>
						<td class="text-muted small">${a.milk_7d ? __("{0} L a day", [agri.num(a.milk_7d, 1)]) : ""}</td>
						<td style="width:120px"><input class="form-control input-sm text-right" type="number" step="0.1" min="0" data-animal="${agri.escape(a.name)}" value="${a.litres == null ? "" : a.litres}"></td>
					</tr>`
				)
				.join("");
			d.fields_dict.sheet.$wrapper.html(
				rows
					? `<table class="table table-sm"><thead><tr><th>${__("Animal")}</th><th></th><th class="text-right">${__("Litres")}</th></tr></thead><tbody>${rows}</tbody></table>`
					: `<div class="text-muted">${__("No females in milk in this herd.")}</div>`
			);
		});
	}

	weigh() {
		const due = this.data ? this.data.due.weighings : [];
		if (!due.length) {
			frappe.msgprint(__("Everyone has been weighed recently."));
			return;
		}
		const d = new frappe.ui.Dialog({
			title: __("Weigh Animals"),
			fields: [
				{ fieldname: "weigh_date", fieldtype: "Date", label: __("Date"), default: frappe.datetime.get_today(), reqd: 1 },
				{
					fieldname: "rows",
					fieldtype: "Table",
					label: __("Weights"),
					cannot_add_rows: true,
					in_place_edit: true,
					data: due.map((r) => ({ animal: r.name, weight: null })),
					fields: [
						{ fieldname: "animal", fieldtype: "Link", options: "Agri Animal", label: __("Animal"), in_list_view: 1, read_only: 1 },
						{ fieldname: "weight", fieldtype: "Float", label: __("Weight (kg)"), in_list_view: 1 },
					],
				},
			],
			primary_action_label: __("Save Weights"),
			primary_action: (v) => {
				frappe.xcall("agri_smart.api.weigh_animals", { weigh_date: v.weigh_date, rows: JSON.stringify(v.rows || []) }).then((n) => {
					d.hide();
					frappe.show_alert({ message: __("{0} weights saved", [n]), indicator: "green" });
					this.load();
				});
			},
		});
		d.show();
	}
};
