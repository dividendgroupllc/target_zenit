// Oylik Budjet — forma tugmalari va qulayliklari.
// Reja summalari QO'LDA kiritiladi; tugmalar faqat taklif/yordam beradi.

frappe.ui.form.on("Oylik Budjet", {
	refresh(frm) {
		if (!frm.doc.__islocal) {
			frm.add_custom_button(__("Budjet paneli"), () => {
				frappe.set_route("budjet-paneli", { oy: frm.doc.oy });
			});
		}

		if (frm.doc.docstatus === 0) {
			frm.add_custom_button(__("Boshlang'ich qoldiqni ERP'dan olish"), () => {
				if (!frm.doc.kurs) {
					frappe.msgprint(__("Avval USD kursini kiriting"));
					return;
				}
				frappe.call({
					method: "target_zenit.target_zenit.api.budjet.boshlangich_qoldiq_erpdan",
					args: {
						sana: frm.doc.boshlangich_sana || frappe.datetime.get_today(),
						kurs: frm.doc.kurs,
					},
					callback(r) {
						if (!r.message) return;
						frm.set_value("boshlangich_qoldiq", r.message.jami);
						const satrlar = (r.message.hisoblar || [])
							.map((h) => `${h.account}: ${format_number(h.uzs, null, 0)} so'm`)
							.join("<br>");
						frappe.msgprint({
							title: __("Kassa schyotlari qoldig'i"),
							message: satrlar || __("Qoldiq topilmadi"),
							indicator: "blue",
						});
					},
				});
			});

			frm.add_custom_button(__("O'tgan oy faktini yangilash"), () => {
				frappe.call({
					method: "target_zenit.target_zenit.api.budjet.otgan_oy_faktini_toldir",
					args: { budjet: frm.doc.name },
					freeze: true,
					callback() {
						frm.reload_doc();
					},
				});
			});
		}

		if (frm.doc.docstatus === 1) {
			frm.add_custom_button(__("Yangi oy rejasi"), () => {
				frappe.call({
					method: "target_zenit.target_zenit.api.budjet.yangi_oy_rejasi",
					args: { manba: frm.doc.name },
					freeze: true,
					callback(r) {
						if (r.message) frappe.set_route("Form", "Oylik Budjet", r.message);
					},
				});
			});
		}
	},

	kurs(frm) {
		// $ moddalarni jonli qayta hisoblash (server validate'da ham qayta hisoblanadi)
		(frm.doc.moddalar || []).forEach((m) => {
			if (flt(m.valyuta_summa) && !m.qolda) {
				frappe.model.set_value(m.doctype, m.name, "reja", flt(m.valyuta_summa) * flt(frm.doc.kurs));
			}
		});
	},
});

frappe.ui.form.on("Budjet Moddasi", {
	valyuta_summa(frm, cdt, cdn) {
		const m = locals[cdt][cdn];
		if (flt(m.valyuta_summa) && !m.qolda && flt(frm.doc.kurs)) {
			frappe.model.set_value(cdt, cdn, "reja", flt(m.valyuta_summa) * flt(frm.doc.kurs));
		}
	},
});
