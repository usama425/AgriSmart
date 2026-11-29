// Field Planner: a farm's week of tasks, plot by plot and day by day, with the forecast on top. Drag a
// task to another day to move it; click it to complete it (recording hours and inputs), start, skip or
// open it. Overdue tasks wait in the first column. Re-entry intervals and poor spraying weather are
// flagged on the cards.
frappe.pages["agri-field-planner"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Field Planner"), single_column: true });
	wrapper.planner = new agri.FieldPlanner(page);
};

frappe.pages["agri-field-planner"].on_page_show = function (wrapper) {
	if (!wrapper.planner) return;
	const farm = (frappe.route_options && frappe.route_options.farm) || frappe.utils.get_url_arg("farm");
	frappe.route_options = null;
	if (farm && farm !== wrapper.planner.farm) {
		wrapper.planner.farm_field.set_value(farm);
		return;
	}
	wrapper.planner.load();
};

agri.FieldPlanner = class FieldPlanner {
	constructor(page) {
		this.page = page;
		this.start = null;
		this.make();
		frappe.realtime.on("agri_tasks", (data) => data && data.farm === this.farm && frappe.get_route()[0] === "agri-field-planner" && !this.busy && this.refresh_soon());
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
		this.who_field = this.page.add_field({
			fieldtype: "Link",
			fieldname: "assigned_to",
			options: "User",
			label: __("Assigned To"),
			change: () => this.load(),
		});
		this.farm = this.farm_field.get_value();
		this.page.add_inner_button(__("Previous Week"), () => this.shift(-7));
		this.page.add_inner_button(__("This Week"), () => {
			this.start = null;
			this.load();
		});
		this.page.add_inner_button(__("Next Week"), () => this.shift(7));
		this.page.set_primary_action(__("New Task"), () => frappe.new_doc("Agri Task", { farm: this.farm, planned_date: frappe.datetime.get_today() }));
		this.$body = $(`<div class="agri-planner"></div>`).appendTo(this.page.body);
	}

	shift(days) {
		this.start = frappe.datetime.add_days(this.data ? this.data.start : frappe.datetime.get_today(), days);
		this.load();
	}

	refresh_soon() {
		clearTimeout(this.timer);
		this.timer = setTimeout(() => this.load(), 1200);
	}

	load() {
		if (!this.farm) {
			this.$body.html(`<div class="text-muted">${__("Choose a farm above.")}</div>`);
			return;
		}
		frappe.xcall("agri_smart.api.planner", { farm: this.farm, start: this.start, assigned_to: this.who_field.get_value() || null }).then((data) => {
			this.data = data;
			this.render();
		});
	}

	card(t) {
		const color = agri.TASK_COLORS[t.task_type] || "#6b7280";
		const done = ["Done", "Skipped"].includes(t.status);
		const warn = (t.warnings || []).length ? `<div class="agri-task__warn" title="${agri.escape(t.warnings.join("\n"))}">⚠ ${agri.escape(t.warnings[0])}</div>` : "";
		return `<div class="agri-task ${done ? "agri-task--done" : ""}" draggable="${done ? "false" : "true"}" data-task="${agri.escape(t.name)}" style="border-left-color:${color}">
			<div class="agri-task__title">${agri.escape(t.title)}</div>
			<div class="agri-task__meta">${agri.escape(__(t.task_type))}${t.priority === "High" ? ` · <b class="text-danger">${__("High")}</b>` : ""}${done ? ` · ${agri.escape(__(t.status))}` : ""}</div>
			${warn}
		</div>`;
	}

	render() {
		const data = this.data;
		const today = frappe.datetime.get_today();
		this.page.set_title(`${__("Field Planner")} · ${agri.date(data.start)} – ${agri.date(data.end)}`);
		const rows = [...data.plots.map((p) => ({ key: p.name, label: p.plot_name, sub: p.current_crop || __(p.status) })), { key: "", label: __("Livestock and general"), sub: "" }];
		const head = data.days
			.map((d) => {
				const w = data.forecast[d];
				const name = frappe.datetime.str_to_obj(d).toLocaleDateString(undefined, { weekday: "short", day: "numeric" });
				const weather = w ? `<div class="agri-planner__wx">${agri.num(w.temp_max, 0)}° · ${w.precipitation ? `${agri.num(w.precipitation, 0)} mm · ` : ""}${agri.num(w.wind_max, 0)} km/h</div>` : "";
				return `<th class="${d === today ? "agri-planner__today" : ""}">${agri.escape(name)}${weather}</th>`;
			})
			.join("");
		const body = rows
			.map((row) => {
				const overdue = data.overdue.filter((t) => (t.plot || "") === row.key);
				const cells = data.days
					.map((d) => {
						const tasks = data.tasks.filter((t) => (t.plot || "") === row.key && t.planned_date === d);
						return `<td class="agri-planner__cell ${d === today ? "agri-planner__today" : ""}" data-day="${d}" data-plot="${agri.escape(row.key)}">${tasks.map((t) => this.card(t)).join("")}</td>`;
					})
					.join("");
				return `<tr><th class="agri-planner__plot">${agri.escape(row.label)}<div class="text-muted small">${agri.escape(row.sub || "")}</div></th>
					<td class="agri-planner__overdue">${overdue.map((t) => this.card(t)).join("")}</td>${cells}</tr>`;
			})
			.join("");
		this.$body.html(`
			<div class="agri-planner__wrap">
				<table class="agri-planner__grid">
					<thead><tr><th>${__("Plot")}</th><th class="agri-planner__overdue">${__("Overdue")} (${data.overdue.length})</th>${head}</tr></thead>
					<tbody>${body}</tbody>
				</table>
			</div>
			<div class="agri-planner__legend">${Object.entries(agri.TASK_COLORS).map(([k, c]) => `<span><i style="background:${c}"></i>${agri.escape(__(k))}</span>`).join("")}</div>`);
		this.bind();
	}

	bind() {
		const me = this;
		this.$body.find("[draggable=true]").on("dragstart", function (e) {
			e.originalEvent.dataTransfer.setData("text/plain", $(this).data("task"));
		});
		this.$body
			.find(".agri-planner__cell")
			.on("dragover", (e) => {
				e.preventDefault();
				$(e.currentTarget).addClass("agri-planner__cell--over");
			})
			.on("dragleave", (e) => $(e.currentTarget).removeClass("agri-planner__cell--over"))
			.on("drop", function (e) {
				e.preventDefault();
				$(this).removeClass("agri-planner__cell--over");
				const task = e.originalEvent.dataTransfer.getData("text/plain");
				if (!task) return;
				me.busy = true;
				frappe
					.xcall("agri_smart.api.reschedule_task", { task, planned_date: $(this).data("day") })
					.then(() => me.load())
					.finally(() => (me.busy = false));
			});
		this.$body.find(".agri-task").on("click", function () {
			me.actions($(this).data("task"));
		});
	}

	actions(task) {
		const t = [...this.data.tasks, ...this.data.overdue].find((x) => x.name === task);
		if (!t) return;
		const open = ["Open", "In Progress"].includes(t.status);
		const d = new frappe.ui.Dialog({
			title: t.title,
			fields: [
				{
					fieldname: "info",
					fieldtype: "HTML",
					options: `<div>${agri.pill(t.status)} · ${agri.escape(__(t.task_type))} · ${agri.date(t.planned_date)}</div>${(t.warnings || []).map((w) => `<div class="text-danger small">⚠ ${agri.escape(w)}</div>`).join("")}`,
				},
			],
			primary_action_label: open ? __("Complete") : __("Open Task"),
			primary_action: () => {
				d.hide();
				if (open) agri.complete_task(task, () => this.load());
				else frappe.set_route("Form", "Agri Task", task);
			},
		});
		if (open) {
			d.add_custom_action(__("Open Task"), () => frappe.set_route("Form", "Agri Task", task));
			if (t.status === "Open") {
				d.add_custom_action(__("Start"), () => frappe.xcall("agri_smart.api.set_task_status", { task, status: "In Progress" }).then(() => {
					d.hide();
					this.load();
				}));
			}
			d.add_custom_action(__("Skip"), () => {
				d.hide();
				frappe.prompt({ fieldname: "notes", fieldtype: "Small Text", label: __("Why"), reqd: 1 }, (v) =>
					frappe.xcall("agri_smart.api.set_task_status", { task, status: "Skipped", notes: v.notes }).then(() => this.load()), __("Skip"));
			});
		}
		d.show();
	}
};
