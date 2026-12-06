// Oy Yopilishi — forma tugmalari: Hisoblash (og'ishlarni to'ldirish),
// Qayta ochish (sabab bilan, cancel orqali — iz versiyada qoladi).

frappe.ui.form.on("Oy Yopilishi", {
	onload(frm) {
		if (frm.doc.__islocal && !frm.doc.oy) {
			frm.set_value("oy", frappe.datetime.get_today().slice(0, 7));
		}
	},

	refresh(frm) {
		if (frm.doc.docstatus === 0 && !frm.doc.__islocal) {
			frm.add_custom_button(__("Hisoblash"), () => {
				frm.call("hisobla").then((r) => {
					frm.refresh();
					const m = r.message || {};
					frappe.show_alert({
						message: __("{0} modda, {1} tasiga izoh shart, taqsimlanmagan {2}", [
							m.moddalar || 0, m.izoh_shart || 0, m.taqsimlanmagan || 0,
						]),
						indicator: m.taqsimlanmagan ? "orange" : "green",
					});
				});
			});
		}

		if (frm.doc.docstatus === 1) {
			frm.add_custom_button(__("Oyni qayta ochish"), () => {
				frappe.prompt(
					{ fieldname: "sabab", label: __("Qayta ochish sababi"), fieldtype: "Small Text", reqd: 1 },
					(q) => {
						frappe.call({
							method: "target_zenit.target_zenit.doctype.oy_yopilishi.oy_yopilishi.oyni_qayta_och",
							args: { name: frm.doc.name, sabab: q.sabab },
							freeze: true,
							callback() { frm.reload_doc(); },
						});
					},
					__("Oyni qayta ochish"), __("Ochish")
				);
			});
		}

		frm.add_custom_button(__("Budjet paneli"), () => {
			frappe.set_route("budjet-paneli", { oy: frm.doc.oy });
		});
	},
});
