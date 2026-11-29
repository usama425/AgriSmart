// Farm Map: the farm's plots drawn on the map, coloured by crop, with what each needs today (stage,
// degree days, irrigation advice, open tasks, scouting issues, spray safety), the weather around today and
// any alerts. Satellite view where the site has one configured.
frappe.pages["agri-farm-map"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Farm Map"), single_column: true });
	wrapper.farm_map = new agri.FarmMap(page);
};

frappe.pages["agri-farm-map"].on_page_show = function (wrapper) {
	if (!wrapper.farm_map) return;
	const farm = (frappe.route_options && frappe.route_options.farm) || frappe.utils.get_url_arg("farm");
	frappe.route_options = null;
	if (farm && farm !== wrapper.farm_map.farm) {
		wrapper.farm_map.farm_field.set_value(farm);
		return;
	}
	wrapper.farm_map.load();
};

agri.FarmMap = class FarmMap {
	constructor(page) {
		this.page = page;
		this.make();
		frappe.realtime.on("agri_tasks", (data) => data && data.farm === this.farm && frappe.get_route()[0] === "agri-farm-map" && this.refresh_soon());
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
		this.page.set_primary_action(__("Field Planner"), () => agri.go("agri-field-planner", { farm: this.farm }));
		this.page.add_inner_button(__("Herd Board"), () => agri.go("agri-herd-board", { farm: this.farm }));
		this.page.add_inner_button(__("Fetch Weather"), () => {
			if (!this.farm) return;
			agri.run("agri_smart.api.fetch_weather", { farm: this.farm }, __("Asking Open-Meteo...")).then((r) => {
				frappe.show_alert({ message: __("{0} days of weather, {1} new alert(s)", [r.days, r.alerts]), indicator: "green" });
				this.load();
			});
		});
		this.$body = $(`
			<div class="agri-map">
				<div class="agri-map__kpis"></div>
				<div class="agri-map__layout">
					<div class="agri-map__canvas"><div class="agri-map__leaflet"></div></div>
					<div class="agri-map__side">
						<div class="agri-map__weather"></div>
						<div class="agri-map__alerts"></div>
						<div class="agri-map__plots"></div>
					</div>
				</div>
			</div>`).appendTo(this.page.body);
		this.$body.on("click", "[data-plot]", (e) => this.focus($(e.currentTarget).data("plot")));
		this.$body.on("click", "[data-ack]", (e) => {
			e.stopPropagation();
			frappe.xcall("agri_smart.api.acknowledge_alert", { alert: $(e.currentTarget).data("ack") }).then(() => this.load());
		});
	}

	refresh_soon() {
		clearTimeout(this.timer);
		this.timer = setTimeout(() => this.load(), 1500);
	}

	load() {
		if (!this.farm) {
			this.$body.find(".agri-map__kpis").html(`<div class="text-muted">${__("Choose a farm above.")}</div>`);
			return;
		}
		frappe.xcall("agri_smart.api.farm_map", { farm: this.farm }).then((data) => {
			this.data = data;
			this.page.set_title(`${__("Farm Map")} · ${data.farm.name}`);
			this.render_kpis();
			this.render_weather();
			this.render_side();
			agri.load_leaflet().then(() => this.render_map());
		});
	}

	render_kpis() {
		const k = this.data.kpis;
		const unit = this.data.area_label;
		const kpi = (v, l) => `<div class="agri-kpi"><div class="agri-kpi__value">${v}</div><div class="agri-kpi__label">${l}</div></div>`;
		this.$body.find(".agri-map__kpis").html(
			kpi(`${agri.num(k.planted, 1)} ${unit}`, __("Planted ({0} crops)", [k.cycles])) +
				kpi(k.tasks_today, __("Tasks today")) +
				kpi(k.overdue ? `<span class="text-danger">${k.overdue}</span>` : 0, __("Overdue")) +
				kpi(k.issues, __("Open scouting issues")) +
				kpi(k.animals, __("Animals")) +
				kpi(`${agri.num(k.milk, 0)} L`, __("Milk a day (7-day average)"))
		);
	}

	render_weather() {
		const today = frappe.datetime.get_today();
		const days = this.data.forecast
			.map((d) => {
				const label = d.weather_date === today ? __("Today") : frappe.datetime.str_to_obj(d.weather_date).toLocaleDateString(undefined, { weekday: "short" });
				return `<div class="agri-day ${d.weather_date === today ? "agri-day--today" : ""} ${d.is_forecast ? "agri-day--forecast" : ""}" title="${agri.escape(d.conditions || "")}">
					<div class="agri-day__name">${agri.escape(label)}</div>
					<div class="agri-day__temp">${agri.num(d.temp_max, 0)}° <span class="text-muted">${agri.num(d.temp_min, 0)}°</span></div>
					<div class="agri-day__rain">${d.precipitation ? `${agri.num(d.precipitation, 0)} mm` : "&nbsp;"}</div>
					<div class="agri-day__wind text-muted">${agri.num(d.wind_max, 0)} km/h</div>
				</div>`;
			})
			.join("");
		const status = this.data.farm.weather_status ? `<div class="text-muted small">${agri.escape(this.data.farm.weather_status)}</div>` : "";
		this.$body.find(".agri-map__weather").html(`<div class="agri-card__title">${__("Weather")}</div><div class="agri-days">${days || `<span class="text-muted">${__("No weather yet: add coordinates and fetch it.")}</span>`}</div>${status}`);
	}

	render_side() {
		const alerts = this.data.alerts
			.map((a) => `<div class="agri-alert agri-alert--${agri.escape(a.alert_type.toLowerCase().replace(" ", "-"))}"><b>${agri.escape(__(a.alert_type))}</b> · ${agri.date(a.alert_date)}<div class="small">${agri.escape(a.message)}</div><a class="small" data-ack="${agri.escape(a.name)}">${__("Acknowledge")}</a></div>`)
			.join("");
		this.$body.find(".agri-map__alerts").html(alerts);
		const unit = this.data.area_label;
		const plots = this.data.plots
			.map((p) => {
				const c = p.cycle;
				const issues = p.issues.length ? `<span class="text-danger">⚠ ${p.issues.map((i) => agri.escape(i.issue)).join(", ")}</span>` : "";
				const lines = c
					? [
							`<b>${agri.escape(c.crop)}</b> · ${agri.escape(c.current_stage || __(c.status))} · ${__("day {0}", [c.days_since_sowing || 0])}`,
							c.gdd_target ? __("{0} of {1} degree days", [agri.num(c.gdd, 0), agri.num(c.gdd_target, 0)]) : "",
							c.irrigation_advice ? agri.escape(c.irrigation_advice) : "",
							c.expected_harvest ? __("Harvest about {0}", [agri.date(c.expected_harvest)]) : "",
							c.phi_clear_date && c.phi_clear_date > frappe.datetime.get_today() ? `<span class="text-danger">${__("No harvest before {0}", [agri.date(c.phi_clear_date)])}</span>` : "",
						]
					: [`<span class="text-muted">${agri.escape(__(p.status))} · ${agri.escape(__(p.land_use))}</span>`];
				if (p.reentry_until) lines.push(`<span class="text-danger">${__("No entry until {0}", [agri.date(p.reentry_until)])}</span>`);
				return `<div class="agri-plot" data-plot="${agri.escape(p.name)}" style="border-left-color:${p.color}">
					<div class="agri-plot__head"><b>${agri.escape(p.plot_name)}</b><span class="text-muted">${agri.num(p.area, 2)} ${unit}</span></div>
					${lines.filter(Boolean).map((l) => `<div class="small">${l}</div>`).join("")}
					<div class="small">${p.open_tasks ? __("{0} task(s) this week", [p.open_tasks]) : ""} ${issues}</div>
				</div>`;
			})
			.join("");
		this.$body.find(".agri-map__plots").html(plots || `<div class="text-muted">${__("No plots yet.")}</div>`);
	}

	render_map() {
		const $canvas = this.$body.find(".agri-map__leaflet");
		if (typeof L === "undefined") {
			$canvas.html(`<div class="agri-map__fallback">${__("The map library is not available: the plots are listed on the right.")}</div>`);
			return;
		}
		if (!this.map) {
			const defaults = frappe.utils.map_defaults || {};
			if (defaults.image_path) L.Icon.Default.imagePath = defaults.image_path;
			this.map = L.map($canvas.get(0)).setView([0, 20], 3);
			const tiles = defaults.tiles || {};
			const street = tiles.default_tile || { url: "https://tile.openstreetmap.org/{z}/{x}/{y}.png", options: { attribution: "&copy; OpenStreetMap contributors" } };
			const base = { [__("Map")]: L.tileLayer(street.url, street.options) };
			if (tiles.satellite_tile) base[__("Satellite")] = L.tileLayer(tiles.satellite_tile.url, tiles.satellite_tile.options);
			base[__("Map")].addTo(this.map);
			if (Object.keys(base).length > 1) L.control.layers(base).addTo(this.map);
			this.layer = L.featureGroup().addTo(this.map);
		}
		this.layer.clearLayers();
		this.shapes = {};
		const farm = this.data.farm;
		if (farm.location) {
			try {
				this.geo(farm.location, { color: "#334155", weight: 2, dashArray: "6 4", fill: false }).addTo(this.layer);
			} catch (e) {
				// a broken drawing is ignored
			}
		}
		this.data.plots.forEach((p) => {
			if (!p.boundary) return;
			try {
				const shape = this.geo(p.boundary, {
					color: p.worst >= 3 ? "#dc2626" : p.color,
					weight: p.worst >= 3 ? 3 : 2,
					fillColor: p.color,
					fillOpacity: p.status === "Planted" ? 0.45 : 0.15,
				}).bindPopup(this.popup(p));
				shape.addTo(this.layer);
				this.shapes[p.name] = shape;
			} catch (e) {
				// a broken drawing is ignored
			}
		});
		if (farm.latitude && !Object.keys(this.shapes).length && !farm.location) {
			L.marker([farm.latitude, farm.longitude]).addTo(this.layer).bindPopup(agri.escape(farm.name));
		}
		const bounds = this.layer.getBounds();
		if (bounds.isValid()) this.map.fitBounds(bounds, { padding: [20, 20] });
		else if (farm.latitude) this.map.setView([farm.latitude, farm.longitude], 15);
		setTimeout(() => this.map.invalidateSize(), 100);
	}

	// a Geolocation field's drawing as a layer; circles are stored as points with a radius
	geo(json, style) {
		return L.geoJSON(JSON.parse(json), {
			style,
			pointToLayer: (feature, latlng) =>
				feature.properties && feature.properties.point_type === "circle"
					? L.circle(latlng, { ...style, radius: feature.properties.radius })
					: L.marker(latlng),
		});
	}

	popup(p) {
		const c = p.cycle;
		return `<div class="agri-popup"><b>${agri.escape(p.plot_name)}</b><br>${c ? `${agri.escape(c.crop)} · ${agri.escape(c.current_stage || "")}<br>${agri.escape(c.irrigation_advice || "")}` : agri.escape(__(p.status))}
			<br><a href="/desk/agri-plot/${encodeURIComponent(p.name)}">${__("Open plot")}</a>${c ? ` · <a href="/desk/agri-crop-cycle/${encodeURIComponent(c.name)}">${__("Crop cycle")}</a>` : ""}</div>`;
	}

	focus(plot) {
		const shape = this.shapes && this.shapes[plot];
		if (!shape || !this.map) {
			frappe.set_route("Form", "Agri Plot", plot);
			return;
		}
		this.map.fitBounds(shape.getBounds(), { maxZoom: 18 });
		shape.openPopup();
	}
};
