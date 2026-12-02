// Copyright (c) 2026, Target Zenit
// For license information, please see license.txt

function qator_hisobla(frm, cdt, cdn) {
	const qator = locals[cdt][cdn];
	frappe.model.set_value(cdt, cdn, "umumiy_narx", flt(qator.soni) * flt(qator.narx));
	jami_hisobla(frm);
}

function jami_hisobla(frm) {
	let jami = 0;
	(frm.doc.xarajatlar || []).forEach((q) => {
		jami += flt(q.umumiy_narx);
	});
	frm.set_value("umumiy_summa", jami);
}

frappe.ui.form.on("Tadbir", {
	refresh: function (frm) {
		// Qoldiq bor va foydalanuvchi kassa yoza oladi — to'lovga yo'naltiramiz.
		// Kassa formasi tadbir linkidan hisob/papka/summani o'zi to'ldiradi.
		if (!frm.is_new() && flt(frm.doc.qoldiq_summa) > 0 && frappe.model.can_create("Kassa")) {
			frm.add_custom_button(__("Kassadan to'lash"), function () {
				frappe.route_options = { tadbir: frm.doc.name };
				frappe.new_doc("Kassa");
			}).addClass("btn-primary");
		}
	},
});

frappe.ui.form.on("Tadbir Xarajati", {
	soni: qator_hisobla,
	narx: qator_hisobla,
	xarajatlar_remove: function (frm) {
		jami_hisobla(frm);
	},
});
