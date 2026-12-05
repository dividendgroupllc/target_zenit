// Tolov Sorovi — forma xulqi Kassa'dagidek:
//  - party_type ro'yxati: standart turlar + xarajat guruhlari (jonli, ERP'dan)
//  - guruh tanlansa: schyot faqat shu guruh bolalari, kontragent so'ralmaydi
//  - Supplier/Shareholder: barcha xarajat schyotlari + kontragent
//  - Приход: schyot o'rniga kirim turi (payment_category)

frappe.ui.form.on("Tolov Sorovi", {
	setup(frm) {
		frm.set_query("expense_account", () => {
			const pt = frm.doc.party_type;
			const filters = { company: frm.doc.company };
			// guruh tanlangan bo'lsa — faqat shu papka ichidagi leaf schyotlar
			if (pt && !["Customer", "Supplier", "Shareholder", "Employee"].includes(pt)) {
				filters.expense_group = pt;
			}
			return {
				query: "target_zenit.target_zenit.doctype.kassa.kassa.get_expense_accounts",
				filters,
			};
		});
	},

	onload(frm) {
		if (!frm.doc.company) {
			frm.set_value("company", frappe.defaults.get_default("company") || "Target Zenit");
		}
		tolov_sorovi_party_types(frm);
	},

	refresh(frm) {
		tolov_sorovi_party_types(frm);
		if (frm.doc.linked_kassa) {
			frm.add_custom_button(__("Kassa yozuvi"), () => {
				frappe.set_route("Form", "Kassa", frm.doc.linked_kassa);
			});
		}
		frm.add_custom_button(__("Budjet paneli"), () => {
			const oy = (frm.doc.sana || frappe.datetime.get_today()).slice(0, 7);
			frappe.set_route("budjet-paneli", { oy });
		});
	},

	transaction_type(frm) {
		tolov_sorovi_party_types(frm);
	},

	party_type(frm) {
		frm.set_value("party", "");
		frm.set_value("expense_account", "");
	},
});

function tolov_sorovi_party_types(frm) {
	frappe.call({
		method: "target_zenit.target_zenit.doctype.kassa.kassa.get_party_type_options",
		args: { company: frm.doc.company || frappe.defaults.get_default("company") },
		callback(r) {
			if (!r.message) return;
			let options = r.message;
			if (frm.doc.transaction_type === "Приход") {
				// kirimda xarajat guruhlari ma'nosiz
				options = options.filter((o) =>
					["Customer", "Supplier", "Shareholder", "Employee"].includes(o)
				);
			}
			frm.set_df_property("party_type", "options", [""].concat(options));
		},
	});
}
