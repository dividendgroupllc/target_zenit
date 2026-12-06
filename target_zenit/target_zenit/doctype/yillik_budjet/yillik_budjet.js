// Yillik Budjet — forma qulayliklari:
//  - «Katalogdan yuklash»: barcha faol moddalarni qatorlarga qo'shadi
//  - 12 oylik matritsa (faqat ko'rish uchun; tahrir — qator formasida)
//  - kurs o'zgarsa $ qatorlar qayta hisoblanadi (server validate'da ham)

frappe.ui.form.on("Yillik Budjet", {
	onload(frm) {
		if (frm.doc.__islocal && !frm.doc.yil) {
			// Sentabr moliya yili: sentabrgacha — o'tgan yil, sentabrdan — joriy yil
			const bugun = frappe.datetime.str_to_obj(frappe.datetime.get_today());
			frm.set_value("yil", bugun.getMonth() + 1 >= 9 ? bugun.getFullYear() : bugun.getFullYear() - 1);
		}
	},

	refresh(frm) {
		yillik_matritsa(frm);

		if (frm.doc.docstatus === 0) {
			frm.add_custom_button(__("Katalogdan moddalarni yuklash"), () => {
				frappe.call({
					method: "frappe.client.get_list",
					args: {
						doctype: "Budjet Modda Katalogi",
						filters: { faol: 1 },
						fields: ["name", "nomi", "turi", "dds_kategoriya"],
						order_by: "name",
						limit_page_length: 0,
					},
					callback(r) {
						const bor = new Set((frm.doc.qatorlar || []).map((q) => q.katalog));
						let qoshildi = 0;
						(r.message || []).forEach((k) => {
							if (bor.has(k.name)) return;
							const q = frm.add_child("qatorlar");
							q.katalog = k.name;
							q.nomi = k.nomi;
							q.turi = k.turi;
							q.dds_kategoriya = k.dds_kategoriya;
							q.phasing = "Teng taqsim";
							qoshildi++;
						});
						frm.refresh_field("qatorlar");
						frappe.show_alert({
							message: __("{0} ta modda qo'shildi", [qoshildi]),
							indicator: "green",
						});
					},
				});
			});
		}

		if (frm.doc.docstatus === 1) {
			frm.add_custom_button(__("Budjet paneli"), () => {
				frappe.set_route("budjet-paneli");
			});
			frm.add_custom_button(__("Oy limitlari"), () => {
				frappe.set_route("List", "Budjet Oy Limiti", { yillik_budjet: frm.doc.name });
			});
		}
	},

	kurs(frm) {
		(frm.doc.qatorlar || []).forEach((q) => {
			if (flt(q.valyuta_summa) && !q.qolda) {
				frappe.model.set_value(q.doctype, q.name, "yillik_summa",
					flt(q.valyuta_summa) * flt(frm.doc.kurs));
			}
		});
	},
});

function yillik_matritsa(frm) {
	const joy = frm.get_field("matritsa_html");
	if (!joy || !joy.$wrapper) return;
	const qatorlar = frm.doc.qatorlar || [];
	if (!qatorlar.length) {
		joy.$wrapper.html('<div class="text-muted">Qatorlar kiritilgach matritsa shu yerda ko\'rinadi</div>');
		return;
	}
	const OYLAR = ["Sen", "Okt", "Noy", "Dek", "Yan", "Fev", "Mar", "Apr", "May", "Iyun", "Iyul", "Avg"];
	const mln = (v) => {
		const n = (v || 0) / 1e6;
		return Math.abs(n) < 0.05 ? "·" : n.toLocaleString("ru-RU", { maximumFractionDigits: 1 });
	};
	const esc = frappe.utils.escape_html;
	let h = `<div style="overflow-x:auto"><table class="table table-bordered" style="font-size:12px;white-space:nowrap">
		<thead><tr><th>Modda</th>${OYLAR.map((o) => `<th style="text-align:right">${o}</th>`).join("")}
		<th style="text-align:right">Yillik</th></tr></thead><tbody>`;
	const sec = (nom, rows) => {
		if (!rows.length) return;
		h += `<tr><td colspan="14" style="font-weight:700;background:var(--subtle-fg)">${nom}</td></tr>`;
		rows.forEach((q) => {
			h += `<tr><td>${esc(q.nomi || q.katalog || "")}</td>`;
			for (let i = 1; i <= 12; i++) {
				h += `<td style="text-align:right;font-variant-numeric:tabular-nums">${mln(q[`oy_${String(i).padStart(2, "0")}`])}</td>`;
			}
			h += `<td style="text-align:right;font-weight:600;font-variant-numeric:tabular-nums">${mln(q.yillik_summa)}</td></tr>`;
		});
	};
	sec("TUSHUM", qatorlar.filter((q) => q.turi === "Tushum"));
	sec("CHIQIM", qatorlar.filter((q) => q.turi === "Chiqim"));
	h += `</tbody></table></div>
	<div class="text-muted" style="font-size:12px">mln so'm · «·» = 0. Oylarni tahrirlash: qator ustiga bosib formani oching (phasing «Qo'lda» bo'lsa).</div>`;
	joy.$wrapper.html(h);
}
