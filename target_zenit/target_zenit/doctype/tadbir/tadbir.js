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

		// Qoldiq bor va foydalanuvchi kassa yoza oladi — to'lovga yo'naltiramiz.
		// Kassa formasi tadbir linkidan hisob/papka/summani o'zi to'ldiradi.
		if (flt(frm.doc.qoldiq_summa) > 0 && frappe.model.can_create("Kassa")) {
			frm.add_custom_button(__("Kassadan to'lash"), function () {
				frappe.route_options = { tadbir: frm.doc.name };
				frappe.new_doc("Kassa");
			}).addClass("btn-primary");
		}

		// Pul allaqachon chiqib ketgan tadbirlar uchun: mavjud submitted chiqimni
		// biriktirish (hujjat cancel qilinmaydi, provodkaga tegilmaydi)
		if (frm.perm[0] && frm.perm[0].write) {
			frm.add_custom_button(__("Mavjud chiqimni biriktirish"), function () {
				biriktirish_dialogi(frm);
			});
		}

		reja_faktni_chizish(frm);
	},
});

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
