frappe.query_reports["Agri Input Stock"] = {
	filters: [
		{ fieldname: "farm", label: __("Farm"), fieldtype: "Link", options: "Agri Farm", default: localStorage.getItem("agri_farm") || "" },
		{ fieldname: "input_type", label: __("Kind"), fieldtype: "Select", options: ["", "Fertiliser", "Herbicide", "Insecticide", "Fungicide", "Seed", "Feed", "Veterinary Medicine", "Vaccine", "Fuel", "Other"] },
		{ fieldname: "below_reorder", label: __("Only Below Reorder Level"), fieldtype: "Check" },
	],
};
