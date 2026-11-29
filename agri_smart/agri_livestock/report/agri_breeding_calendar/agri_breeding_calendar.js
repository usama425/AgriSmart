frappe.query_reports["Agri Breeding Calendar"] = {
	filters: [
		{ fieldname: "farm", label: __("Farm"), fieldtype: "Link", options: "Agri Farm", default: localStorage.getItem("agri_farm") || "" },
		{ fieldname: "herd", label: __("Herd"), fieldtype: "Link", options: "Agri Herd" },
		{ fieldname: "breeding_status", label: __("Status"), fieldtype: "Select", options: ["", "Open", "Served", "Pregnant", "Dry"] },
	],
};
