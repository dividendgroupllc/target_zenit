// Copyright (c) 2026, Target Zenit
// For license information, please see license.txt

frappe.listview_settings["Tadbir"] = {
	add_fields: ["holat", "bekor_qilindi"],
	get_indicator: function (doc) {
		const rang = {
			"To'lanmagan": "red",
			"Qisman to'langan": "orange",
			"To'langan": "green",
			"Bekor qilindi": "gray",
		}[doc.holat] || "gray";
		return [__(doc.holat), rang, "holat,=," + doc.holat];
	},
};
