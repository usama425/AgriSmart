frappe.query_reports["Agri Crop Profitability"] = {
	filters: [
		{ fieldname: "farm", label: __("Farm"), fieldtype: "Link", options: "Agri Farm", default: localStorage.getItem("agri_farm") || "" },
		{ fieldname: "crop", label: __("Crop"), fieldtype: "Link", options: "Agri Crop" },
		{ fieldname: "season", label: __("Season"), fieldtype: "Data" },
		{ fieldname: "status", label: __("Status"), fieldtype: "Select", options: ["", "Growing", "Harvesting", "Completed", "Abandoned"] },
		{ fieldname: "from_date", label: __("Sown From"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("Sown To"), fieldtype: "Date" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (data && ["profit", "profit_per_area", "balance"].includes(column.fieldname) && data[column.fieldname] < 0) value = `<span class="text-danger">${value}</span>`;
		return value;
	},
};
