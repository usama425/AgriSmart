frappe.query_reports["Agri Input Usage"] = {
	filters: [
		{ fieldname: "farm", label: __("Farm"), fieldtype: "Link", options: "Agri Farm", default: localStorage.getItem("agri_farm") || "" },
		{ fieldname: "crop_cycle", label: __("Crop Cycle"), fieldtype: "Link", options: "Agri Crop Cycle" },
		{ fieldname: "plot", label: __("Plot"), fieldtype: "Link", options: "Agri Plot" },
		{ fieldname: "input_type", label: __("Kind"), fieldtype: "Select", options: ["", "Fertiliser", "Herbicide", "Insecticide", "Fungicide", "Seed", "Other"] },
		{ fieldname: "from_date", label: __("From"), fieldtype: "Date", default: frappe.datetime.add_months(frappe.datetime.get_today(), -6) },
		{ fieldname: "to_date", label: __("To"), fieldtype: "Date", default: frappe.datetime.get_today() },
	],
};
