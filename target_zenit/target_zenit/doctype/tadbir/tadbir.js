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
		if (frm.is_new()) return;
		frm._tz_tasdiq_ogoh = null;

		// Bekor qilingan tadbir: hech qanday to'lov amali ko'rsatilmaydi
		if (frm.doc.bekor_qilindi) {
			frm.dashboard.clear_headline();
			frm.dashboard.set_headline(
				`<span style="color:#b42318">${__("Tadbir bekor qilindi")}</span>` +
				(frm.doc.bekor_sababi ? ` — ${esc_html(frm.doc.bekor_sababi)}` : "")
			);
			if (frm.perm[0] && frm.perm[0].write) {
				frm.add_custom_button(__("Qayta ochish"), function () {
					frappe.confirm(
						__("Tadbir qayta ochilsinmi? Bekor qilingan to'lov so'rovi tiklanmaydi — kerak bo'lsa qaytadan yuboriladi."),
						function () {
							frappe.call({
								method: "target_zenit.target_zenit.doctype.tadbir.tadbir.qayta_ochish",
								args: { tadbir: frm.doc.name },
								freeze: true,
								callback: () => frm.reload_doc(),
							});
						}
					);
				});
			}
			reja_faktni_chizish(frm);
			rasmlarni_chizish(frm);
			return;
		}

		// Kassa huquqi bor foydalanuvchi (kassir/buxgalter) — event manager'da bu
		// huquq yo'q, shuning uchun unga to'lov tugmalari umuman ko'rinmaydi.
		const kassa_huquqi = frappe.model.can_create("Kassa");
		const tasdiqlangan = frm.doc.tolov_sorovi &&
			frm.doc.sorov_tasdiq_holati === "Tasdiqlandi" &&
			frm.doc.sorov_holati !== "Bekor";

		// To'lov FAQAT CEO tasdig'idan keyin: tasdiqlanmagan tadbirga kassadan
		// chiqim yozilmaydi (server tomonda ham bloklanadi).
		if (kassa_huquqi && flt(frm.doc.maktab_qarzi) > 0) {
			if (tasdiqlangan) {
				frm.add_custom_button(__("Kassadan to'lash"), function () {
					frappe.route_options = { tadbir: frm.doc.name };
					frappe.new_doc("Kassa");
				}).addClass("btn-primary");
			} else {
				frm._tz_tasdiq_ogoh = frm.doc.tolov_sorovi
					? __("To'lov so'rovi {0} CEO tasdig'ini kutmoqda — to'lov kassir navbatida chiqadi", [frm.doc.tolov_sorovi])
					: __("CEO tasdig'i so'ralmagan — to'lov uchun avval «CEO tasdig'iga yuborish»");
			}
		}

		// Maktab ulushini CEO tasdig'iga yuborish (ota-ona ulushi bu yerga kirmaydi)
		if (flt(frm.doc.maktab_qarzi) > 0 && frm.perm[0] && frm.perm[0].write) {
			// Event manager'da Tolov Sorovi'ni o'qish huquqi yo'q — unga havola
			// tugmasi ko'rsatilmaydi, so'rov holatini maydondan ko'radi
			const ochiq_sorov = frm.doc.tolov_sorovi && frm.doc.sorov_holati &&
				!["To'landi", "Bekor"].includes(frm.doc.sorov_holati);
			if (ochiq_sorov) {
				if (frappe.model.can_read("Tolov Sorovi")) {
					frm.add_custom_button(__("To'lov so'rovini ochish"), function () {
						frappe.set_route("Form", "Tolov Sorovi", frm.doc.tolov_sorovi);
					});
				}
			} else {
				frm.add_custom_button(__("CEO tasdig'iga yuborish"), function () {
					sorov_dialogi(frm);
				}).addClass("btn-primary");
			}
		}

		// Pul allaqachon chiqib ketgan tadbirlar uchun: mavjud submitted chiqimni
		// biriktirish (hujjat cancel qilinmaydi, provodkaga tegilmaydi)
		if (kassa_huquqi && frm.perm[0] && frm.perm[0].write) {
			frm.add_custom_button(__("Mavjud chiqimni biriktirish"), function () {
				biriktirish_dialogi(frm);
			});
		}

		// Bekor qilish — o'chirish o'rniga (navbatga yuborilgan so'rov ham bekor bo'ladi)
		if (frm.perm[0] && frm.perm[0].write) {
			frm.add_custom_button(__("Tadbirni bekor qilish"), function () {
				bekor_dialogi(frm);
			});
		}

		moliya_xulosasi(frm);
		rasmlarni_chizish(frm);
		reja_faktni_chizish(frm);
	},

	moliya_turi: function (frm) {
		if (frm.doc.moliya_turi === "Maktab to'laydi") {
			frm.set_value("ota_ona_summasi", 0);
			frm.set_value("ota_ona_yigilgan", 0);
		} else if (frm.doc.moliya_turi === "Ota-ona to'laydi") {
			frm.set_value("ota_ona_summasi", flt(frm.doc.umumiy_summa));
		}
		moliya_jonli(frm);
	},

	ota_ona_summasi: moliya_jonli,
	ota_ona_yigilgan: moliya_jonli,
});

// Maktab ulushini formada jonli ko'rsatish (server saqlashda qayta hisoblaydi)
function moliya_jonli(frm) {
	const jami = flt(frm.doc.umumiy_summa);
	const ota = frm.doc.moliya_turi === "Maktab to'laydi" ? 0 : flt(frm.doc.ota_ona_summasi);
	frm.set_value("maktab_summasi", Math.max(jami - ota, 0));
	frm.set_value("maktab_qarzi", Math.max(jami - ota - flt(frm.doc.tolangan_summa), 0));
}

// Formada qisqa moliya xulosasi: kim qancha to'laydi, qancha qoldi
function moliya_xulosasi(frm) {
	const v = (x) => format_currency(flt(x), "UZS", 0);
	const ota = flt(frm.doc.ota_ona_summasi);
	const qismlar = [
		`${__("Maktab ulushi")}: <b>${v(frm.doc.maktab_summasi)}</b>`,
		`${__("To'langan")}: <b>${v(frm.doc.tolangan_summa)}</b>`,
		`${__("Maktab qarzi")}: <b style="color:${flt(frm.doc.maktab_qarzi) > 0 ? "#b42318" : "#067647"}">${v(frm.doc.maktab_qarzi)}</b>`,
	];
	if (ota > 0) {
		qismlar.splice(1, 0,
			`${__("Ota-ona ulushi")}: <b>${v(ota)}</b> (${__("yig'ilgan")}: <b>${v(frm.doc.ota_ona_yigilgan)}</b>, ${esc_html(frm.doc.ota_ona_holati || "")})`);
	}
	let matn = qismlar.join(" &nbsp;·&nbsp; ");
	if (frm._tz_tasdiq_ogoh) {
		matn += `<div style="color:#b54708;margin-top:4px">${esc_html(frm._tz_tasdiq_ogoh)}</div>`;
	}
	frm.dashboard.clear_headline();
	frm.dashboard.set_headline(matn);
}

// Bekor qilish: sabab majburiy — hujjat tarixida kim nega bekor qilgani qoladi
function bekor_dialogi(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Tadbirni bekor qilish"),
		fields: [
			{
				fieldtype: "HTML", fieldname: "ogoh",
				options: `<div class="text-muted" style="margin-bottom:8px">${
					frm.doc.tolov_sorovi
						? __("Navbatga yuborilgan to'lov so'rovi ham bekor qilinadi.")
						: __("Tadbir qarz va panel hisobidan chiqadi.")
				} ${__("Hujjat o'chmaydi — tarixda qoladi.")}</div>`,
			},
			{
				fieldtype: "Small Text", fieldname: "sabab", reqd: 1,
				label: __("Bekor qilish sababi"),
			},
		],
		primary_action_label: __("Bekor qilish"),
		primary_action(v) {
			frappe.call({
				method: "target_zenit.target_zenit.doctype.tadbir.tadbir.bekor_qilish",
				args: { tadbir: frm.doc.name, sabab: v.sabab },
				freeze: true,
				callback: function (r) {
					if (!r.message) return;
					d.hide();
					frappe.show_alert({ message: __("Tadbir bekor qilindi"), indicator: "orange" });
					frm.reload_doc();
				},
			});
		},
	});
	d.show();
}

// === Maktab ulushi -> CEO tasdig'i ===========================================

function sorov_dialogi(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Maktab ulushini CEO tasdig'iga yuborish"),
		fields: [
			{
				fieldtype: "HTML", fieldname: "xulosa",
				options: `<div class="text-muted" style="margin-bottom:8px">
					${__("So'rovga faqat maktab zimmasidagi to'lanmagan summa boradi")}:
					<b>${format_currency(flt(frm.doc.maktab_qarzi), "UZS", 0)}</b>.
					${flt(frm.doc.ota_ona_summasi) > 0 ? __("Ota-ona ulushi kassadan o'tmaydi — so'rovga kirmaydi.") : ""}
					<br>${__("Qaysi kassadan to'lanishini kassir hal qiladi.")}
				</div>`,
			},
			{
				fieldtype: "Date", fieldname: "muddat", label: __("Qachongacha kerak"),
				default: frm.doc.sana,
			},
			{ fieldtype: "Column Break" },
			{
				fieldtype: "Select", fieldname: "muhimlik", label: __("Muhimlik"),
				options: "Majburiy\nMuddatli\nSuriladigan", default: "Muddatli",
			},
			{ fieldtype: "Section Break" },
			{
				fieldtype: "Data", fieldname: "izoh", label: __("Izoh"),
				default: `${__("Tadbir")}: ${frm.doc.tadbir_nomi}`,
			},
		],
		primary_action_label: __("Yuborish"),
		primary_action(v) {
			frappe.call({
				method: "target_zenit.target_zenit.doctype.tadbir.tadbir.sorov_yaratish",
				args: {
					tadbir: frm.doc.name,
					muddat: v.muddat,
					muhimlik: v.muhimlik,
					izoh: v.izoh,
				},
				freeze: true,
				freeze_message: __("So'rov yaratilmoqda..."),
				callback: function (r) {
					if (!r.message) return;
					d.hide();
					frappe.show_alert({
						message: __("So'rov {0} yaratildi — CEO tasdig'ini kutmoqda", [r.message.sorov]),
						indicator: "green",
					});
					frm.reload_doc();
				},
			});
		},
	});
	d.show();
}

frappe.ui.form.on("Tadbir Rasmi", {
	rasm: (frm) => rasmlarni_chizish(frm),
	rasmlar_remove: (frm) => rasmlarni_chizish(frm),
});

// Hisobot galereyasi: jadvalga yuklangan rasmlar eskiz ko'rinishida,
// bosilganda to'liq hajmda yangi oynada ochiladi.
function rasmlarni_chizish(frm) {
	const maydon = frm.get_field("rasmlar_html");
	if (!maydon) return;
	const rasmlar = (frm.doc.rasmlar || []).filter((r) => r.rasm);
	if (!rasmlar.length) {
		maydon.$wrapper.html(
			`<div class="text-muted">${__("Rasm yuklanmagan — «Rasmlar» jadvaliga qo'shing")}</div>`
		);
		return;
	}
	maydon.$wrapper.html(`
		<div class="tz-galereya">${rasmlar.map((r) => `
			<a href="${encodeURI(r.rasm)}" target="_blank" rel="noopener" title="${frappe.utils.escape_html(r.izoh || "")}">
				<img src="${encodeURI(r.rasm)}" loading="lazy">
				${r.izoh ? `<span>${frappe.utils.escape_html(r.izoh)}</span>` : ""}
			</a>`).join("")}
		</div>
		<style>
			.tz-galereya { display: flex; flex-wrap: wrap; gap: 8px; }
			.tz-galereya a { display: block; width: 132px; text-decoration: none; }
			.tz-galereya img { width: 132px; height: 96px; object-fit: cover; border-radius: 6px;
				border: 1px solid var(--border-color); display: block; }
			.tz-galereya span { display: block; font-size: 11px; color: var(--text-muted);
				margin-top: 2px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
		</style>
	`);
}

frappe.ui.form.on("Tadbir Xarajati", {
	soni: qator_hisobla,
	narx: qator_hisobla,
	xarajatlar_remove: function (frm) {
		jami_hisobla(frm);
	},
});


// === Mavjud kassa chiqimini tadbirga biriktirish ==============================
// Payment Entry'dagi "Get Outstanding Invoices" jadvalining analogi: submitted
// chiqimlar ro'yxati, checkbox bilan belgilanadi, "Tadbirga tegishli summa"
// ustuni allocated_amount vazifasini bajaradi.

function biriktirish_dialogi(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Mavjud chiqimni tadbirga biriktirish"),
		size: "extra-large",
		fields: [
			{ fieldtype: "HTML", fieldname: "xulosa" },
			{ fieldtype: "Section Break" },
			{ fieldtype: "Date", fieldname: "boshlanish", label: __("Sanadan") },
			{ fieldtype: "Column Break" },
			{ fieldtype: "Date", fieldname: "tugash", label: __("Sanagacha") },
			{ fieldtype: "Column Break" },
			{ fieldtype: "Data", fieldname: "qidiruv", label: __("Izohda qidirish") },
			{ fieldtype: "Column Break" },
			{
				fieldtype: "Check",
				fieldname: "barcha_hisoblar",
				label: __("Barcha xarajat hisoblari"),
				default: 0,
				description: __("Default — faqat \"Tadbirlar\" hisobi. Yoqilsa transport/oziq-ovqat kabi hisoblar ham qo'shiladi (ro'yxat uzayadi)"),
			},
			{ fieldtype: "Section Break" },
			{ fieldtype: "HTML", fieldname: "jadval" },
		],
		primary_action_label: __("Biriktirish"),
		primary_action: () => biriktir(frm, d),
	});

	d.show();
	yuklash(frm, d);

	["boshlanish", "tugash", "qidiruv", "barcha_hisoblar"].forEach((f) => {
		d.fields_dict[f].$input.on("change", frappe.utils.debounce(() => yuklash(frm, d, true), 300));
	});
}

function yuklash(frm, d, filtrlar_bilan) {
	const v = d.get_values(true) || {};
	const jadval = d.fields_dict.jadval.$wrapper;
	jadval.html(`<div class="text-muted">${__("Yuklanmoqda...")}</div>`);

	frappe.call({
		method: "target_zenit.target_zenit.doctype.tadbir.tadbir.biriktirish_uchun_chiqimlar",
		args: {
			tadbir: frm.doc.name,
			boshlanish: filtrlar_bilan ? v.boshlanish : null,
			tugash: filtrlar_bilan ? v.tugash : null,
			qidiruv: v.qidiruv || null,
			barcha_hisoblar: cint(v.barcha_hisoblar),
		},
	}).then((r) => {
		const m = r.message;
		if (!m) return;
		if (!filtrlar_bilan) {
			d.set_value("boshlanish", m.boshlanish);
			d.set_value("tugash", m.tugash);
		}
		d._valyuta = m.valyuta;
		render_xulosa(d, m);
		render_jadval(frm, d, m);
	}).catch((e) => {
		// Aks holda dialog "Yuklanmoqda..." holatida muzlab qoladi va sabab ko'rinmaydi
		jadval.html(
			`<div class="text-danger">${__("Ro'yxatni yuklab bo'lmadi")}: ` +
			`${frappe.utils.escape_html((e && e.message) || e || "")}</div>`
		);
		console.error("Tadbir: chiqimlar ro'yxati yuklanmadi", e);
	});
}

function render_xulosa(d, m) {
	const fmt = (x) => format_currency(x, m.valyuta);
	d.fields_dict.xulosa.$wrapper.html(`
		<div style="padding:10px 12px; background:var(--bg-light-gray,#f4f5f6); border-radius:8px;">
			${__("Umumiy")}: <strong>${fmt(m.umumiy_summa)}</strong>
			&nbsp;·&nbsp; ${__("To'langan")}: <strong>${fmt(m.tolangan_summa)}</strong>
			&nbsp;·&nbsp; ${__("Qoldiq")}: <strong>${fmt(m.qoldiq_summa)}</strong>
		</div>
	`);
}

function render_jadval(frm, d, m) {
	const esc = frappe.utils.escape_html;
	const rows = m.chiqimlar || [];
	d._rows = rows;

	if (!rows.length) {
		d.fields_dict.jadval.$wrapper.html(
			`<div class="text-muted">${__("Bu oraliqda biriktirish mumkin bo'lgan chiqim topilmadi")}</div>`
		);
		return;
	}

	const qatorlar = rows.map((r) => {
		const summa = format_currency(r.amount, r.cash_account_currency || "UZS");
		const uzs = (r.cash_account_currency || "UZS") !== "UZS"
			? `<div class="text-muted small">≈ ${format_currency(r.summa_uzs, "UZS")}</div>`
			: "";
		const qaytarma = r.transaction_type === "Приход"
			? `<span class="indicator-pill green">${__("qaytarma")}</span> ` : "";
		return `
			<tr>
				<td><input type="checkbox" data-kassa="${esc(r.name)}" ${r.biriktirilgan ? "checked" : ""}></td>
				<td><a href="/app/kassa/${encodeURIComponent(r.name)}" target="_blank">${esc(r.name)}</a></td>
				<td>${frappe.datetime.str_to_user(r.date)}</td>
				<td class="text-right">${qaytarma}${summa}${uzs}</td>
				<td>${esc(r.expense_account || "")}</td>
				<td>${esc((r.remarks || "").replace(/\s+/g, " ").slice(0, 70))}</td>
				<td class="text-right">
					<input type="number" class="form-control input-xs text-right" style="min-width:120px"
					       data-ulush="${esc(r.name)}" value="${r.tadbir_ulushi || ""}"
					       placeholder="${__("to'liq")}">
				</td>
			</tr>`;
	}).join("");

	const kesilgan = m.kesilgan
		? `<div class="text-muted small" style="margin-bottom:6px; color:var(--orange-600,#d97706)!important;">
			${__("Ro'yxat {0} qatorga kesildi — hammasi ko'rinmayapti. Sana oralig'ini toraytiring yoki izohdan qidiring.", [m.limit])}
		   </div>` : "";

	d.fields_dict.jadval.$wrapper.html(`
		${kesilgan}
		<div style="max-height:46vh; overflow:auto;">
		<table class="table table-bordered table-hover" style="margin:0; font-size:var(--text-md);">
			<thead><tr>
				<th style="width:36px"></th>
				<th>${__("Hujjat")}</th>
				<th>${__("Sana")}</th>
				<th class="text-right">${__("Summa")}</th>
				<th>${__("Xarajat hisobi")}</th>
				<th>${__("Izoh")}</th>
				<th class="text-right">${__("Tadbirga tegishli")}</th>
			</tr></thead>
			<tbody>${qatorlar}</tbody>
		</table></div>
		<div class="text-muted small" style="margin-top:6px;">
			${__("\"Tadbirga tegishli\" bo'sh qolsa — chiqimning to'liq summasi hisobga olinadi. Biriktirish provodkaga tegmaydi.")}
		</div>
	`);
}

function biriktir(frm, d) {
	const $w = d.fields_dict.jadval.$wrapper;
	const kassalar = [];
	const ulushlar = {};

	$w.find("input[type=checkbox]:checked").each(function () {
		const nomi = $(this).data("kassa");
		kassalar.push(nomi);
		const ulush = flt($w.find(`input[data-ulush="${nomi}"]`).val());
		if (ulush) ulushlar[nomi] = ulush;
	});

	// Belgisi olib tashlanganlar — tadbirdan uziladi
	const uziladi = [];
	$w.find("input[type=checkbox]:not(:checked)").each(function () {
		const nomi = $(this).data("kassa");
		const r = (d._rows || []).find((x) => x.name === nomi);
		if (r && r.biriktirilgan) uziladi.push(nomi);
	});

	if (!kassalar.length && !uziladi.length) {
		frappe.msgprint(__("Hech qanday chiqim belgilanmadi"));
		return;
	}

	frappe.call({
		method: "target_zenit.target_zenit.doctype.tadbir.tadbir.chiqimlarni_biriktir",
		args: {
			tadbir: frm.doc.name,
			kassalar: kassalar,
			ulushlar: ulushlar,
			uziladiganlar: uziladi,
		},
		freeze: true,
		freeze_message: __("Biriktirilmoqda..."),
	}).then((r) => {
		const m = r.message;
		if (!m) return;
		d.hide();
		frm.reload_doc();

		let xabar = __("Biriktirildi: {0} ta chiqim", [m.biriktirildi.length]);
		if ((m.uzildi || []).length) {
			xabar += "<br>" + __("Uzildi: {0} ta", [m.uzildi.length]);
		}
		if ((m.otkazildi || []).length) {
			xabar += "<br><br>" + __("O'tkazib yuborildi:") + "<ul>" +
				m.otkazildi.map((o) => `<li>${frappe.utils.escape_html(o.kassa)} — ${frappe.utils.escape_html(o.sabab)}</li>`).join("") +
				"</ul>";
		}
		xabar += `<br>${__("Tadbir holati")}: <strong>${frappe.utils.escape_html(m.holat)}</strong>`;
		frappe.msgprint({ title: __("Tayyor"), message: xabar, indicator: "green" });
	});
}


// === Reja (xarajat turi) vs Fakt (to'langan) =================================

function reja_faktni_chizish(frm) {
	const box = frm.get_field("tolovlar_html");
	if (!box || !box.$wrapper) return;

	frappe.call({
		method: "target_zenit.target_zenit.doctype.tadbir.tadbir.reja_fakt",
		args: { tadbir: frm.doc.name },
	}).then((r) => {
		const m = r.message;
		if (!m || frm.doc.name !== cur_frm.doc.name) return;

		const esc = frappe.utils.escape_html;
		const fmt = (v) => format_currency(v, m.valyuta);

		const kesim = (sarlavha, qatorlar, bosh_matn) => {
			if (!qatorlar.length) {
				return `<div><div class="text-muted" style="margin-bottom:6px;">${sarlavha}</div>
					<div class="text-muted small">${bosh_matn}</div></div>`;
			}
			const jami = qatorlar.reduce((a, q) => a + q.summa, 0);
			return `<div>
				<div class="text-muted" style="margin-bottom:6px;">${sarlavha}</div>
				<table class="table table-sm" style="margin:0; font-size:var(--text-sm);">
					${qatorlar.map((q) => `<tr>
						<td style="border:none; padding:3px 0;">${esc(q.nomi)}</td>
						<td style="border:none; padding:3px 0; text-align:right; white-space:nowrap;">
							<strong>${fmt(q.summa)}</strong></td>
					</tr>`).join("")}
					<tr><td style="padding:5px 0 0; border-top:1px solid var(--border-color);">${__("Jami")}</td>
						<td style="padding:5px 0 0; border-top:1px solid var(--border-color); text-align:right;">
							<strong>${fmt(jami)}</strong></td></tr>
				</table></div>`;
		};

		const tolovlar = m.tolovlar.length
			? `<div style="margin-top:14px;">
				<div class="text-muted" style="margin-bottom:6px;">${__("Biriktirilgan kassa chiqimlari")}</div>
				${m.tolovlar.map((t) => `<div style="padding:3px 0;">
					<a href="/app/kassa/${encodeURIComponent(t.kassa)}">${esc(t.kassa)}</a>
					<span class="text-muted">· ${frappe.datetime.str_to_user(t.sana)}</span>
					<strong style="margin-left:6px;">${fmt(t.summa)}</strong>
					${t.qisman ? `<span class="indicator-pill orange">${__("qisman")}</span>` : ""}
					<span class="text-muted small">${esc(t.izoh.replace(/\s+/g, " ").slice(0, 60))}</span>
				</div>`).join("")}</div>`
			: "";

		box.$wrapper.html(`
			<div style="display:grid; grid-template-columns:1fr 1fr; gap:24px;">
				${kesim(__("Reja — xarajat turi bo'yicha"), m.reja, __("Xarajat qatorlari kiritilmagan"))}
				${kesim(__("Fakt — xarajat hisobi bo'yicha"), m.fakt, __("Hali to'lov biriktirilmagan"))}
			</div>
			${tolovlar}
		`);
	});
}
