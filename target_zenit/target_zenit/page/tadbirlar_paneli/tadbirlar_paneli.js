// Tadbirlar paneli — rahbariyat kesimi: nechta tadbir, qancha xarajat,
// qanchasi to'langan/to'lanishi kerak, kelajakda nima kutmoqda.
// Manba: target_zenit...tadbirlar_paneli.get_data. Panel hech narsa yozmaydi.

frappe.pages["tadbirlar-paneli"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Tadbirlar paneli"),
		single_column: true,
	});

	const holat = { rejim: "oy", sana: null, data: null, yuklanmoqda: false };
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
	function karta(label, qiymat, izoh, rang) {
		return `<div class="tp-karta ${rang || ""}">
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
				`${__("o'tgan")}: ${son(j.otgan)} · ${__("kelgusi")}: ${son(j.kelgusi)}`)}
			${karta(__("Umumiy xarajat"), son(j.umumiy) + " <small>uzs</small>",
				ota > 0 ? `${__("maktab")}: ${mln(j.maktab)} · ${__("ota-ona")}: ${mln(ota)}` : "")}
			${karta(__("To'langan"), son(j.tolangan) + " <small>uzs</small>",
				`${__("yopilgan tadbir")}: ${son(j.yopilgan)}`, "yashil")}
			${karta(__("To'lanishi kerak"), son(j.qarz) + " <small>uzs</small>",
				__("maktab zimmasidagi qarz"), flt(j.qarz) > 0 ? "qizil" : "")}
			${karta(__("CEO tasdig'ida"), son(s.tasdiq_kutilmoqda) + " <small>uzs</small>",
				`${son(s.tasdiq_soni)} ${__("so'rov")}`, s.tasdiq_soni ? "sariq" : "")}
			${karta(__("Kassir navbatida"), son(s.navbatda) + " <small>uzs</small>",
				`${son(s.navbat_soni)} ${__("so'rov")}`, s.navbat_soni ? "kok" : "")}
			${ota > 0
				? karta(__("Ota-onadan yig'ilgan"), son(j.ota_ona_yigilgan) + " <small>uzs</small>",
					`${__("kutilgan")}: ${son(ota)}`)
				: ""}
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

	function royxatBlok(d) {
		const rows = d.royxat || [];
		if (!rows.length) {
			return `<div class="tp-blok"><div class="tp-sarlavha">${__("Tadbirlar")}</div>
				<div class="tp-bosh">${__("Bu davrda tadbir yo'q")}</div></div>`;
		}
		const j = d.jami;
		return `<div class="tp-blok">
			<div class="tp-sarlavha">${__("Tadbirlar")} <span class="tp-izoh">${esc(d.sarlavha)}</span></div>
			<table class="tp-jadval">
				<thead><tr>
					<th>${__("Sana")}</th><th>${__("Tadbir")}</th><th>${__("Kim to'laydi")}</th>
					<th class="num">${__("Xarajat")}</th><th class="num">${__("Ota-ona")}</th>
					<th class="num">${__("To'langan")}</th><th class="num">${__("Qarz")}</th>
					<th>${__("Holat")}</th>
				</tr></thead>
				<tbody>${rows.map((r) => `<tr class="${r.otgan ? "" : "tp-kelgusi"}">
					<td class="nowrap">${esc(r.sana)}</td>
					<td><a href="/app/tadbir/${encodeURIComponent(r.name)}">${esc(r.tadbir_nomi || r.name)}</a></td>
					<td class="tp-izoh">${esc((r.moliya_turi || "").replace(" (ota-ona + maktab)", ""))}</td>
					<td class="num">${son(r.umumiy_summa)}</td>
					<td class="num">${flt(r.ota_ona_summasi) ? son(r.ota_ona_yigilgan) + " / " + son(r.ota_ona_summasi) : "—"}</td>
					<td class="num">${son(r.tolangan_summa)}</td>
					<td class="num ${flt(r.maktab_qarzi) > 0 ? "q-qizil" : ""}">${son(r.maktab_qarzi)}</td>
					<td>${holatNishoni(r.holat)}</td>
				</tr>`).join("")}</tbody>
				<tfoot><tr>
					<td colspan="3">${__("JAMI")}</td>
					<td class="num">${son(j.umumiy)}</td>
					<td class="num">${son(j.ota_ona_yigilgan)} / ${son(j.ota_ona)}</td>
					<td class="num">${son(j.tolangan)}</td>
					<td class="num ${flt(j.qarz) > 0 ? "q-qizil" : ""}">${son(j.qarz)}</td>
					<td></td>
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
	}

	rejimniBelgila();
	yukla();
};
