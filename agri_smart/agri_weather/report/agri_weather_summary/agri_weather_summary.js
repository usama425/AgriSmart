frappe.query_reports["Agri Weather Summary"] = {
	filters: [
		{ fieldname: "farm", label: __("Farm"), fieldtype: "Link", options: "Agri Farm", reqd: 1, default: localStorage.getItem("agri_farm") || "" },
		{ fieldname: "from_date", label: __("From"), fieldtype: "Date", default: frappe.datetime.add_months(frappe.datetime.get_today(), -6) },
		{ fieldname: "to_date", label: __("To"), fieldtype: "Date", default: frappe.datetime.get_today() },
		{ fieldname: "period", label: __("By"), fieldtype: "Select", options: ["Day", "Week", "Month"], default: "Week" },
		{ fieldname: "base", label: __("Base Temperature (°C)"), fieldtype: "Float" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (data && ["profit", "profit_per_area", "balance"].includes(column.fieldname) && data[column.fieldname] < 0) value = `<span class="text-danger">${value}</span>`;
		return value;
	},
};
