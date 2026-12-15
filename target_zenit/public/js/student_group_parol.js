// Student Group formasida: shu guruh o'quvchilarining Moodle login/parolini
// bitta Excelga olish. Nega shu yerda: operator guruhni Moodle Settings'dan
// qidirmasdan, turgan joyidan — guruh kartochkasidan oladi.
//
// Parollar PROD shifrlash kaliti bilan yozilgan: lokal nusxada "Parol" ustuni
// bo'sh chiqadi, fayl PRODDA yaratilsin.
frappe.ui.form.on("Student Group", {
	refresh(frm) {
		const koradi =
			frappe.user.has_role("System Manager") ||
			frappe.user.has_role("Xojakbar_Operator");
		if (frm.is_new() || !koradi) return;

		frm.add_custom_button(__("Login/parol (Excel)"), () => {
			frappe.call({
				method: "target_zenit.integrations.moodle.guruh_parollari_fayl",
				args: { guruhlar: [frm.doc.name], faqat_faol: 1 },
				freeze: true,
				freeze_message: __("Fayl tayyorlanmoqda..."),
				callback: (r) => {
					const m = r.message || {};
					if (!m.file_url) return;
					window.open(m.file_url);
					let msg = __("{0} ta o'quvchi faylga chiqarildi.", [m.soni]);
					if (m.akkauntsiz)
						msg += "<br>" + __("{0} tasida Moodle akkaunti yo'q (sinxronni yurgizing).", [m.akkauntsiz]);
					if (m.parolsiz)
						msg += "<br>" + __("{0} tasida parol bo'sh (faylni PRODDA yarating).", [m.parolsiz]);
					frappe.msgprint({
						title: __("Fayl tayyor"),
						indicator: m.parolsiz || m.akkauntsiz || !m.soni ? "orange" : "green",
						message:
							msg +
							`<br><br><a href="${m.file_url}" download>⬇ ${frappe.utils.escape_html(m.fayl || "yuklab olish")}</a>`,
					});
				},
			});
		}, __("Moodle"));
	},
});
