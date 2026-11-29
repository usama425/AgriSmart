frappe.query_reports["Agri Yield Analysis"] = {
	filters: [
		{ fieldname: "farm", label: __("Farm"), fieldtype: "Link", options: "Agri Farm", default: localStorage.getItem("agri_farm") || "" },
		{ fieldname: "crop", label: __("Crop"), fieldtype: "Link", options: "Agri Crop" },
		{ fieldname: "group_by", label: __("By"), fieldtype: "Select", options: ["Crop", "Variety", "Plot", "Season"], default: "Crop" },
	],
};
