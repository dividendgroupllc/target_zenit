// Tadbirlar paneli — rahbariyat kesimi: nechta tadbir, qancha xarajat,
// qanchasi to'langan/to'lanishi kerak, kelajakda nima kutmoqda.
// Manba: target_zenit...tadbirlar_paneli.get_data. Panel hech narsa yozmaydi.

frappe.pages["tadbirlar-paneli"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Tadbirlar paneli"),
		single_column: true,
	});

	// filtr: KPI kartasi bosilganda jadval shu kesimga qisqaradi
	const holat = { rejim: "oy", sana: null, data: null, yuklanmoqda: false, filtr: "" };

	// Har bir KPI kartasining jadvalga qo'yadigan sharti
	const FILTRLAR = {
		yopilgan: { label: __("To'langan tadbirlar"), fn: (r) => r.holat === "To'langan" },
		qarz: { label: __("To'lanishi kerak"), fn: (r) => flt(r.maktab_qarzi) > 0.5 },
		tasdiq: { label: __("CEO tasdig'ida"), fn: (r) => r.sorov_tasdiq === "Kutilmoqda" },
		navbat: { label: __("Kassir navbatida"), fn: (r) => r.sorov_tasdiq === "Tasdiqlandi" },
		ota_ona: { label: __("Ota-ona ulushi bor"), fn: (r) => flt(r.ota_ona_summasi) > 0.5 },
		kelgusi: { label: __("Kelgusi tadbirlar"), fn: (r) => !r.otgan },
		hisobotsiz: {
			label: __("Hisobotsiz (rasm yo'q)"),
			fn: (r) => r.otgan && !cint(r.rasm_soni),
		},
	};
	const $joy = $('<div class="tp-wrap"></div>').appendTo(page.main);

	const nf = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 0 });
	const son = (n) => nf.format(Math.round(flt(n)));
	const esc = (s) => frappe.utils.escape_html(String(s == null ? "" : s));
	const mln = (n) => (Math.abs(flt(n)) >= 1e6 ? (flt(n) / 1e6).toFixed(1) + " mln" : son(n));

	// --- boshqaruv paneli -----------------------------------------------------
	page.set_primary_action(__("Yangilash"), () => yukla(), "refresh");
	const tugmalar = {};
	[["hafta", __("Hafta")], ["oy", __("Oy")], ["yil", __("Yil")]].forEach(([k, label]) => {
		tugmalar[k] = page.add_button(label, () => {
			holat.rejim = k;
			holat.sana = null;
			yukla();
		});
	});

	function rejimniBelgila() {
		Object.keys(tugmalar).forEach((k) => {
			tugmalar[k].toggleClass("btn-primary", k === holat.rejim);
		});
	}

	function yukla(surish = 0) {
		if (holat.yuklanmoqda) return;
		holat.yuklanmoqda = true;
		frappe.call({
			method:
				"target_zenit.target_zenit.page.tadbirlar_paneli.tadbirlar_paneli.get_data",
			args: { rejim: holat.rejim, sana: holat.sana, surish: surish },
			callback: (r) => {
				holat.yuklanmoqda = false;
				if (!r.message) return;
				holat.data = r.message;
				holat.filtr = "";
				holat.rejim = r.message.rejim;
				holat.sana = r.message.sana;
				rejimniBelgila();
				chiz();
			},
			error: () => {
				holat.yuklanmoqda = false;
			},
		});
	}

	// --- chizish --------------------------------------------------------------
	function karta(label, qiymat, izoh, rang, filtr) {
		const bosiladi = filtr ? " bosiladi" : "";
		const aktiv = filtr && holat.filtr === filtr ? " aktiv" : "";
		return `<div class="tp-karta ${rang || ""}${bosiladi}${aktiv}"${filtr ? ` data-filtr="${filtr}"` : ""}>
			<div class="tp-karta-l">${esc(label)}</div>
			<div class="tp-karta-v">${qiymat}</div>
			<div class="tp-karta-i">${izoh || "&nbsp;"}</div>
		</div>`;
	}

	function kpiBlok(d) {
		const j = d.jami;
		const s = d.sorovlar;
		const ota = flt(j.ota_ona);
		return `<div class="tp-kpi">
			${karta(__("Tadbirlar"), son(j.soni),
				`${__("o'tgan")}: ${son(j.otgan)} · ${__("kelgusi")}: ${son(j.kelgusi)}`,
				"", j.kelgusi ? "kelgusi" : "")}
			${karta(__("Umumiy xarajat"), son(j.umumiy) + " <small>uzs</small>",
				ota > 0 ? `${__("maktab")}: ${mln(j.maktab)} · ${__("ota-ona")}: ${mln(ota)}` : "")}
			${karta(__("To'langan"), son(j.tolangan) + " <small>uzs</small>",
				`${__("yopilgan tadbir")}: ${son(j.yopilgan)}`, "yashil", "yopilgan")}
			${karta(__("To'lanishi kerak"), son(j.qarz) + " <small>uzs</small>",
				__("maktab zimmasidagi qarz"), flt(j.qarz) > 0 ? "qizil" : "", "qarz")}
			${karta(__("CEO tasdig'ida"), son(s.tasdiq_kutilmoqda) + " <small>uzs</small>",
				`${son(s.tasdiq_soni)} ${__("so'rov")}`, s.tasdiq_soni ? "sariq" : "", "tasdiq")}
			${karta(__("Kassir navbatida"), son(s.navbatda) + " <small>uzs</small>",
				`${son(s.navbat_soni)} ${__("so'rov")}`, s.navbat_soni ? "kok" : "", "navbat")}
			${ota > 0
				? karta(__("Ota-onadan yig'ilgan"), son(j.ota_ona_yigilgan) + " <small>uzs</small>",
					`${__("kutilgan")}: ${son(ota)}`, "", "ota_ona")
				: ""}
			${karta(__("Hisobot"), `${son(j.rasmli)} / ${son(j.otgan)}`,
				cint(j.hisobotsiz)
					? `${son(j.hisobotsiz)} ${__("tadbir rasmsiz")}`
					: __("hammasi topshirilgan"),
				cint(j.hisobotsiz) ? "sariq" : "yashil",
				cint(j.hisobotsiz) ? "hisobotsiz" : "")}
		</div>`;
	}

	function dinamikaBlok(d) {
		const rows = d.dinamika || [];
		if (!rows.length) {
			return `<div class="tp-blok"><div class="tp-sarlavha">${__("Sarf dinamikasi")}</div>
				<div class="tp-bosh">${__("Bu davrda tadbir yo'q")}</div></div>`;
		}
		const max = Math.max(...rows.map((x) => flt(x.reja)), 1);
		const nom = d.rejim === "yil" ? __("oylar bo'yicha") : __("kunlar bo'yicha");
		return `<div class="tp-blok">
			<div class="tp-sarlavha">${__("Sarf dinamikasi")} <span class="tp-izoh">${nom}</span>
				<span class="tp-legend"><i class="l-reja"></i>${__("reja")} <i class="l-fakt"></i>${__("to'langan")}</span>
			</div>
			<div class="tp-chart">${rows.map((x) => {
				const h1 = Math.round((flt(x.reja) / max) * 100);
				const h2 = Math.round((flt(x.tolangan) / max) * 100);
				const sarlavha = `${esc(x.label)}: ${__("reja")} ${son(x.reja)}, ${__("to'langan")} ${son(x.tolangan)}`;
				return `<div class="tp-ustun" title="${sarlavha}">
					<div class="tp-bar">
						<div class="tp-b1" style="height:${h1}%"></div>
						<div class="tp-b2" style="height:${h2}%"></div>
					</div>
					<div class="tp-x">${esc(x.label)}</div>
					<div class="tp-x2">${x.soni ? mln(x.reja) : ""}</div>
				</div>`;
			}).join("")}</div>
		</div>`;
	}

	function kelgusiBlok(d) {
		const k = d.kelgusi;
		if (!k.soni) {
			return `<div class="tp-blok"><div class="tp-sarlavha">${__("Bizni nima kutmoqda")}</div>
				<div class="tp-bosh">${__("Rejalashtirilgan tadbir yo'q")}</div></div>`;
		}
		return `<div class="tp-blok">
			<div class="tp-sarlavha">${__("Bizni nima kutmoqda")}
				<span class="tp-izoh">${__("bugundan keyingi barcha tadbirlar")}</span></div>
			<div class="tp-kelgusi-jami">
				<span>${__("Tadbir")}: <b>${son(k.soni)}</b></span>
				<span>${__("Xarajat")}: <b>${son(k.umumiy)}</b> uzs</span>
				<span class="${flt(k.qarz) > 0 ? "q-qizil" : ""}">${__("To'lanishi kerak")}: <b>${son(k.qarz)}</b> uzs</span>
			</div>
			<table class="tp-jadval">
				<thead><tr><th>${__("Sana")}</th><th>${__("Tadbir")}</th>
					<th class="num">${__("Xarajat")}</th><th class="num">${__("Qarz")}</th>
					<th>${__("Holat")}</th></tr></thead>
				<tbody>${k.royxat.map((r) => `<tr>
					<td class="nowrap">${esc(r.sana)}</td>
					<td><a href="/app/tadbir/${encodeURIComponent(r.name)}">${esc(r.tadbir_nomi || r.name)}</a></td>
					<td class="num">${son(r.umumiy_summa)}</td>
					<td class="num ${flt(r.maktab_qarzi) > 0 ? "q-qizil" : ""}">${son(r.maktab_qarzi)}</td>
					<td>${holatNishoni(r.holat)}</td>
				</tr>`).join("")}</tbody>
			</table>
		</div>`;
	}

	function holatNishoni(holat) {
		const rang = { "To'langan": "yashil", "Qisman to'langan": "sariq" }[holat] || "qizil";
		return `<span class="tp-chip ${rang}">${esc(holat || "—")}</span>`;
	}

	function sorovNishoni(r) {
		if (!r.sorov) return '<span class="tp-izoh">—</span>';
		const rang = { Tasdiqlandi: "yashil", Kutilmoqda: "sariq", "Rad etildi": "qizil" }[
			r.sorov_tasdiq
		] || "sariq";
		const izoh = r.sorov_tasdiq === "Tasdiqlandi" ? __("navbatda") : r.sorov_tasdiq;
		return `<span class="tp-chip ${rang}" title="${esc(r.sorov)}: ${son(r.sorov_qolgan)} uzs">${esc(izoh)}</span>`;
	}

	function royxatBlok(d) {
		const hammasi = d.royxat || [];
		const f = FILTRLAR[holat.filtr];
		const rows = f ? hammasi.filter(f.fn) : hammasi;

		const j = rows.reduce(
			(a, r) => ({
				umumiy: a.umumiy + flt(r.umumiy_summa),
				tolangan: a.tolangan + flt(r.tolangan_summa),
				qarz: a.qarz + flt(r.maktab_qarzi),
				ota_ona: a.ota_ona + flt(r.ota_ona_summasi),
				yigilgan: a.yigilgan + flt(r.ota_ona_yigilgan),
			}),
			{ umumiy: 0, tolangan: 0, qarz: 0, ota_ona: 0, yigilgan: 0 }
		);

		const sarlavha = `<div class="tp-sarlavha">${__("Tadbirlar")}
			<span class="tp-izoh">${esc(d.sarlavha)}</span>
			${f ? `<span class="tp-filtr-chip">${esc(f.label)}: ${son(rows.length)}
				<a href="#" class="tp-filtr-ochir">&times;</a></span>` : ""}
			${!f && hammasi.length ? `<span class="tp-izoh">${__("kartani bosib filtrlang")}</span>` : ""}
		</div>`;

		if (!rows.length) {
			return `<div class="tp-blok">${sarlavha}
				<div class="tp-bosh">${f ? __("Bu kesimda tadbir yo'q") : __("Bu davrda tadbir yo'q")}</div></div>`;
		}

		return `<div class="tp-blok">${sarlavha}
			<table class="tp-jadval">
				<thead><tr>
					<th>${__("Sana")}</th><th>${__("Tadbir")}</th><th>${__("Kim to'laydi")}</th>
					<th class="num">${__("Xarajat")}</th><th class="num">${__("Ota-ona")}</th>
					<th class="num">${__("To'langan")}</th><th class="num">${__("Qarz")}</th>
					<th>${__("CEO tasdig'i")}</th><th>${__("Holat")}</th>
				</tr></thead>
				<tbody>${rows.map((r) => `<tr class="${r.otgan ? "" : "tp-kelgusi"}">
					<td class="nowrap">${esc(r.sana)}</td>
					<td><a href="/app/tadbir/${encodeURIComponent(r.name)}">${esc(r.tadbir_nomi || r.name)}</a>
						${cint(r.rasm_soni) ? `<span class="tp-rasm" title="${__("hisobot rasmlari")}">🖼 ${cint(r.rasm_soni)}</span>` : ""}</td>
					<td class="tp-izoh">${esc((r.moliya_turi || "").replace(" (ota-ona + maktab)", ""))}</td>
					<td class="num">${son(r.umumiy_summa)}</td>
					<td class="num">${flt(r.ota_ona_summasi) ? son(r.ota_ona_yigilgan) + " / " + son(r.ota_ona_summasi) : "—"}</td>
					<td class="num">${son(r.tolangan_summa)}</td>
					<td class="num ${flt(r.maktab_qarzi) > 0 ? "q-qizil" : ""}">${son(r.maktab_qarzi)}</td>
					<td>${sorovNishoni(r)}</td>
					<td>${holatNishoni(r.holat)}</td>
				</tr>`).join("")}</tbody>
				<tfoot><tr>
					<td colspan="3">${__("JAMI")}${f ? ` <span class="tp-izoh">(${esc(f.label)})</span>` : ""}</td>
					<td class="num">${son(j.umumiy)}</td>
					<td class="num">${son(j.yigilgan)} / ${son(j.ota_ona)}</td>
					<td class="num">${son(j.tolangan)}</td>
					<td class="num ${j.qarz > 0 ? "q-qizil" : ""}">${son(j.qarz)}</td>
					<td colspan="2"></td>
				</tr></tfoot>
			</table>
		</div>`;
	}

	function chiz() {
		const d = holat.data;
		$joy.html(`
			<div class="tp-bosh-qator">
				<button class="btn btn-default btn-xs tp-nav" data-surish="-1">‹</button>
				<div class="tp-davr">${esc(d.sarlavha)}</div>
				<button class="btn btn-default btn-xs tp-nav" data-surish="1">›</button>
				<button class="btn btn-default btn-xs tp-bugun">${__("Bugun")}</button>
				<div class="tp-oraliq">${esc(d.boshlanish)} — ${esc(d.tugash)}</div>
			</div>
			${kpiBlok(d)}
			${dinamikaBlok(d)}
			${royxatBlok(d)}
			${kelgusiBlok(d)}
		`);

		$joy.find(".tp-nav").on("click", function () {
			yukla(cint($(this).data("surish")));
		});
		$joy.find(".tp-bugun").on("click", function () {
			holat.sana = null;
			yukla();
		});
		$joy.find(".tp-karta.bosiladi").on("click", function () {
			const f = $(this).data("filtr");
			holat.filtr = holat.filtr === f ? "" : f;   // qayta bosilsa — filtr olinadi
			chiz();
		});
		$joy.find(".tp-filtr-ochir").on("click", function (e) {
			e.preventDefault();
			holat.filtr = "";
			chiz();
		});
	}

	rejimniBelgila();
	yukla();
};
