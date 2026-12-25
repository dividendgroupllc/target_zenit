
/* Kassir navbati — umumiy yadro: /app/kassir-navbati sahifasi ham,
   budjet panelining «Kassir» bo'limi ham shu funksiyani chizadi —
   ikkala page js'iga frappe'ning include direktivasi bilan ulanadi
   (DIQQAT: bu faylda o'sha direktiva matni yozilmasin — render_include
   har qanday joyda, kommentda ham, uni qayta ishlashga urinadi).
   Stillar ham shu yerdan bir marta in'ektsiya qilinadi. */

window.tz_kassir_mount = function ($joy, sozlama) {
	const panelda = !!(sozlama && sozlama.panelda);
	const holat = { data: null };
	const esc = (s) => frappe.utils.escape_html(String(s == null ? "" : s));
	const mln = (v) => {
		const n = (v || 0) / 1e6;
		const s = Math.abs(n).toLocaleString("ru-RU", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
		return (n < -0.049 ? "−" : "") + s;
	};
	const WDF = ["yakshanba", "dushanba", "seshanba", "chorshanba", "payshanba", "juma", "shanba"];
	const OYF = ["yanvar", "fevral", "mart", "aprel", "may", "iyun",
		"iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr"];
	// "YYYY-MM-DD" → "14-dekabr 2026, yakshanba" (UTC siljishisiz, qismlardan)
	const sanaMatni = (s) => {
		const dt = new Date(parseInt(s.slice(0, 4), 10), parseInt(s.slice(5, 7), 10) - 1, parseInt(s.slice(8, 10), 10));
		return `${parseInt(s.slice(8, 10), 10)}-${OYF[dt.getMonth()]} ${s.slice(0, 4)}, ${WDF[dt.getDay()]}`;
	};

	if (!document.getElementById("tz-kn-css")) {
		$("<style id='tz-kn-css'>").text(`
.kn-wrap { max-width: 1360px; margin: 0 auto; padding: 4px 0 48px;
	font-size: 14px; color: var(--text-color, #1f272e); }
.kn-wrap .num { font-variant-numeric: tabular-nums; }
.kn-card { background: var(--card-bg, #fff); border: 1px solid var(--border-color, #e2e6ea);
	border-radius: 10px; }
.kn-btn { display: inline-flex; align-items: center; justify-content: center; gap: 6px;
	min-height: 32px; padding: 0 13px; border-radius: 8px;
	border: 1px solid var(--border-color, #d5dbe0); background: var(--card-bg, #fff);
	color: var(--text-color, #1f272e); font-size: 12.5px; font-weight: 500; cursor: pointer; }
.kn-btn:hover { border-color: var(--text-muted, #5f6b76); }
.kn-go { min-height: 30px; padding: 0 14px; border-radius: 7px; border: 1px solid #17632f;
	background: #17632f; color: #fff; font-size: 12.5px; font-weight: 600; cursor: pointer; }
.kn-off { min-height: 30px; padding: 0 14px; border-radius: 7px;
	border: 1px solid var(--border-color, #d5dbe0); background: var(--subtle-fg, #f4f5f6);
	color: #55606a; font-size: 12.5px; font-weight: 600; cursor: pointer; }
.kn-dis { min-height: 30px; padding: 0 12px; border-radius: 7px; border: 1px dashed #d5dbe0;
	background: transparent; color: #9aa4ac; font-size: 12px; font-weight: 600; }
.kn-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.kn-table th { text-align: left; font-size: 10.5px; font-weight: 600;
	color: var(--text-muted, #5f6b76); text-transform: uppercase; letter-spacing: .04em;
	padding: 9px 12px; border-bottom: 1px solid var(--border-color, #e2e6ea);
	white-space: nowrap; }
.kn-table td { padding: 10px 12px; border-bottom: 1px solid var(--border-color, #eef1f3);
	vertical-align: middle; }
.kn-table .r { text-align: right; }
.kn-chip { display: inline-block; font-size: 10.5px; font-weight: 600;
	border-radius: 999px; padding: 3px 8px; white-space: nowrap; }
.kn-cM { background: #fde8e6; color: #b42318; }
.kn-cS { background: #fff4e5; color: #8a5000; }
.kn-cI { background: #eef1f3; color: #55606a; }
.kn-cLate { background: #b42318; color: #fff; }
.kn-sepL td { background: #fef4f3; padding: 7px 12px; font-size: 10.5px; font-weight: 700;
	color: #b42318; text-transform: uppercase; letter-spacing: .05em;
	border-top: 1px solid #f3c9c0; border-bottom: 1px solid #f3c9c0; }
.kn-sepT td { background: var(--subtle-fg, #f8f9fa); padding: 7px 12px; font-size: 10.5px;
	font-weight: 700; color: #55606a; text-transform: uppercase; letter-spacing: .05em;
	border-top: 1px solid var(--border-color, #e2e6ea);
	border-bottom: 1px solid var(--border-color, #e2e6ea); }
.kn-kpi { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); }
.kn-kpi > div { padding: 15px 20px; border-right: 1px solid var(--border-color, #eef1f3); }
.kn-kpi > div:last-child { border-right: 0; }
.kn-kb { font-size: 11px; color: #55606a; }
.kn-kv { font-size: 22px; font-weight: 700; margin-top: 3px; }
.kn-sub { font-size: 11.5px; color: #73808a; margin-top: 2px; }
@media (max-width: 800px) { .kn-kpi { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
`).appendTo("head");
	}

	function yukla() {
		$joy.html('<div style="padding:40px;text-align:center;color:var(--text-muted)">' + __("Yuklanmoqda…") + "</div>");
		frappe.call({
			method: "target_zenit.target_zenit.api.budjet.kassir_navbati",
			callback(r) { holat.data = r.message; chiz(); },
		});
	}

	function chiz() {
		const d = holat.data;
		if (!d) return;
		const kechikkan = d.navbat.filter((x) => x.kechikdi > 0);
		const bugungi = d.navbat.filter((x) => !x.kechikdi);
		const tolaydi = frappe.model.can_create("Kassa");

		const chipM = (m) => m === "Majburiy" ? '<span class="kn-chip kn-cM">Majburiy</span>'
			: m === "Muddatli" ? '<span class="kn-chip kn-cS">Muddatli</span>'
			: '<span class="kn-chip kn-cI">Suriladigan</span>';

		const qator = (x) => `
			<tr${x.kechikdi ? ' style="background:#fffbfa"' : x.qaror === "qisman" ? ' style="background:#fff9f3"' : ""}>
				<td class="num" style="font-weight:700">${x.n}${x.tartib > 0 ? '<div><span class="kn-chip kn-cM" title="CEO qo\'lda tartiblagan — navbat o\'rni o\'zgartirilmaydi" style="font-size:9.5px">CEO</span></div>' : ""}</td>
				<td>
					<div style="font-weight:600;font-size:13.5px"><a href="/app/tolov-sorovi/${encodeURIComponent(x.sorov)}">${esc(x.nomi)}</a></div>
					<div class="kn-sub">${x.kechikdi ? `<span class="kn-chip kn-cLate">${x.sana.slice(8, 10)}-${x.sana.slice(5, 7)} · ${x.kechikdi} kun kechikdi</span> ` : ""}${esc(x.modda || "")}${x.party ? " · " + esc(x.party) : ""}${x.tadbir ? ` · <a href="/app/tadbir/${encodeURIComponent(x.tadbir)}">tadbir ${esc(x.tadbir)}</a>` : ""} · ${esc(x.sorov)}${x.qoralama ? ` · <span class="kn-chip kn-cS">qoralama Kassa submit kutmoqda</span>` : x.qaror === "qisman" ? ` · <span style="color:#8a5000;font-weight:600">pul ${mln(x.tolanadigan_uzs)} ga yetadi, ${mln(x.summa_uzs - x.tolanadigan_uzs)} navbatda qoladi</span>` : ""}</div>
				</td>
				<td>${chipM(x.muhimlik)}</td>
				<td style="color:#55606a;font-size:12.5px">${x.mop ? esc(x.mop) : '<span style="color:#9aa4ae" title="So\'rovda kassa ko\'rsatilmaydi — to\'lovda o\'zingiz tanlaysiz">siz tanlaysiz</span>'}${x.valyuta === "USD" ? ' <span class="kn-chip kn-cI">$</span>' : ""}</td>
				<td class="r num">${mln(x.summa_uzs)}</td>
				<td class="r num" style="font-weight:${x.qoldiq < 0.01e6 ? "700" : "600"};color:${x.qoldiq < 15e6 ? "#b4460c" : "inherit"}">${mln(x.qoldiq)}</td>
				<td style="white-space:nowrap">${!tolaydi ? "" :
					x.qoralama ? `<button class="kn-off" style="border-color:#d9a24a;color:#8a5000;background:#fcf3e3" data-qoralama="${esc(x.qoralama)}">${__("Kassada ochish")}</button>`
					: x.qaror === "tolash" ? `<button class="kn-go" data-tola="${esc(x.sorov)}">${__("To'lash")}</button>`
					: x.qaror === "qisman" ? `<button class="kn-off" data-qisman="${esc(x.sorov)}" data-max="${x.tolanadigan_uzs}" data-valyuta="${esc(x.valyuta)}" data-native="${x.summa_native}">${__("Qisman")}</button>`
					: `<span class="kn-dis">${__("Pul yetmaydi")}</span>`}</td>
			</tr>`;

		$joy.html(`
		<div style="display:flex;gap:12px;align-items:center;justify-content:space-between;flex-wrap:wrap;margin-bottom:14px">
			<div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap">
				${panelda ? "" : `<h2 style="margin:0;font-size:20px;font-weight:700">${__("Kassir navbati")}</h2>`}
				<span style="font-size:13px;font-weight:600;color:#1366ae;background:#e8f1fa;border-radius:999px;padding:5px 13px">${__("Bugun")}: ${sanaMatni(d.bugun)}</span>
			</div>
			<div style="display:flex;gap:8px;align-items:center">
				${panelda ? "" : `<button class="kn-btn" data-panel>${__("Budjet paneli")}</button>`}
				<button class="kn-btn" data-yangila>↻ ${__("Yangilash")}</button>
				${frappe.model.can_create("Tolov Sorovi") ? `<button class="kn-btn" data-zayavka>+ ${__("Zayavka")}</button>` : ""}
			</div>
		</div>

		<div class="kn-card" style="overflow:hidden;margin-bottom:16px">
			<div class="kn-kpi">
				<div><div class="kn-kb">${__("Pul bor (haqiqiy)")}</div>
					<div class="kn-kv num">${mln(d.pul_bor)} <span style="font-size:12px;font-weight:500;color:#55606a">mln</span></div>
					<div class="kn-sub">kun boshi ${mln(d.kun_boshi)}${d.tolangan_bugun.length ? ` · ${d.tolangan_bugun.length} ta to'landi` : ""}</div></div>
				<div><div class="kn-kb">${__("Kutilayotgan kirim")}</div>
					<div class="kn-kv num" style="color:#1366ae">+${mln(d.kutilayotgan_kirim)}</div>
					<div class="kn-sub">${__("hali kelmagan — hisobga olinmaydi")}</div></div>
				<div><div class="kn-kb">${__("Navbatda")}</div>
					<div class="kn-kv num">${mln(d.jami)}</div>
					<div class="kn-sub">${d.navbat.length} ta to'lov${d.kechikkan_soni ? ` · <b style="color:#b42318">${d.kechikkan_soni} tasi muddati o'tgan</b>` : ""}</div></div>
				<div style="${d.yetmaydi > 0.01e6 ? "background:#fef4f3" : ""}"><div class="kn-kb">${d.yetmaydi > 0.01e6 ? __("Yetmaydi") : __("Qoldiq (hammasi to'lansa)")}</div>
					<div class="kn-kv num" style="color:${d.yetmaydi > 0.01e6 ? "#b42318" : "#17632f"}">${d.yetmaydi > 0.01e6 ? mln(d.yetmaydi) : mln(d.pul_bor - d.jami)}</div>
					<div class="kn-sub">${d.yetmaydi > 0.01e6 ? __("oxirgi to'lovlar qisman/kutadi") : __("navbat to'liq yopiladi")}</div></div>
			</div>
		</div>

		<div class="kn-card" style="margin-bottom:16px">
			${d.navbat.length ? `<div style="overflow-x:auto"><table class="kn-table">
				<thead><tr><th style="width:34px">№</th><th>${__("To'lov")}</th><th style="width:130px">${__("Muhimlik")}</th><th style="width:130px">${__("Kassa")}</th><th class="r" style="width:84px">${__("Summa")}</th><th class="r" style="width:90px">${__("Qoldiq")}</th><th style="width:120px"></th></tr></thead>
				<tbody>
					${kechikkan.length ? `<tr class="kn-sepL"><td colspan="7">${__("Muddati o'tgan")} · ${kechikkan.length} ta · ${mln(d.kechikkan_summa)} mln</td></tr>` + kechikkan.map(qator).join("") : ""}
					${bugungi.length ? `<tr class="kn-sepT"><td colspan="7">${__("Bugun")} · ${d.bugun.slice(8, 10)}-${d.bugun.slice(5, 7)} · ${bugungi.length} ta · ${mln(bugungi.reduce((a, x) => a + x.summa_uzs, 0))} mln</td></tr>` + bugungi.map(qator).join("") : ""}
				</tbody>
			</table></div>
			<div style="padding:11px 18px;border-top:1px solid var(--border-color,#e2e6ea);background:var(--subtle-fg,#fafbfc);font-size:12.5px;color:#55606a">
				${__("Jami")} <b class="num" style="color:var(--text-color)">${mln(d.jami)}</b> · ${__("pul bor")} <b class="num" style="color:#17632f">${mln(d.pul_bor)}</b>${d.yetmaydi > 0.01e6 ? ` · ${__("yetmaydi")} <b class="num" style="color:#b42318">${mln(d.yetmaydi)}</b>` : ""} mln · <span style="color:#8a949d">${__("tartib: CEO qo'lda qo'ygan navbat → muddati o'tgan → muhimlik → summa. CEO tasdiqlamagan so'rovlar bu yerda ko'rinmaydi.")}</span>
			</div>` : `<div style="padding:36px;text-align:center;color:var(--text-muted)">${__("Navbat bo'sh — to'lanadigan tasdiqlangan so'rov yo'q")} ✓</div>`}
		</div>

		<div style="display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.6fr);gap:16px;align-items:start">
			<div class="kn-card" style="padding:13px 18px 6px">
				<div style="font-size:13.5px;font-weight:600;margin-bottom:4px">${__("Kassalar bo'yicha")}</div>
				${d.kassalar.length ? `<table class="kn-table" style="font-size:12.5px"><tbody>
					${d.kassalar.map((k) => `<tr>
						<td style="padding:9px 0">${esc(k.mop)}<div class="kn-sub">navbatda ${mln(k.navbatda)}</div></td>
						<td class="r num" style="padding:9px 0;font-weight:600">${mln(k.bor)}</td>
						<td class="r num" style="padding:9px 0;width:76px;font-weight:600;color:${k.qoladi < -0.009 ? "#b42318" : "#55606a"}">→ ${mln(k.qoladi)}</td>
					</tr>`).join("")}
				</tbody></table>` : `<div class="kn-sub" style="padding:8px 0 12px">${__("Navbat bo'sh")}</div>`}
			</div>
			<div class="kn-card" style="padding:13px 18px 6px">
				<div style="font-size:13.5px;font-weight:600;margin-bottom:4px">${__("Bugun to'langan")} · ${mln(d.tolangan_jami)} mln</div>
				${d.tolangan_bugun.length ? `<table class="kn-table" style="font-size:12.5px"><tbody>
					${d.tolangan_bugun.map((t) => `<tr>
						<td style="padding:9px 0;width:20px;color:#17632f">✓</td>
						<td style="padding:9px 0">${esc(t.nomi)}<div class="kn-sub">${esc(t.vaqt)} · ${esc(t.mode_of_payment)} · <a href="/app/kassa/${encodeURIComponent(t.kassa)}">${esc(t.kassa)}</a></div></td>
						<td class="r num" style="padding:9px 0;font-weight:600;width:76px">${mln(t.summa_uzs)}</td>
					</tr>`).join("")}
				</tbody></table>` : `<div class="kn-sub" style="padding:8px 0 12px">${__("Bugun hali to'lov qilinmadi")}</div>`}
			</div>
		</div>`);
		ula();
	}

	function ula() {
		$joy.find("[data-yangila]").on("click", yukla);
		$joy.find("[data-panel]").on("click", () => frappe.set_route("budjet-paneli"));
		$joy.find("[data-zayavka]").on("click", () =>
			frappe.new_doc("Tolov Sorovi", { sana: holat.data.bugun }));

		// qoralama Kassa allaqachon ochilgan — kassir uni hujjatda yakunlaydi
		$joy.find("[data-qoralama]").on("click", function () {
			frappe.set_route("Form", "Kassa", $(this).attr("data-qoralama"));
		});

		$joy.find("[data-tola]").on("click", function () {
			const nom = $(this).attr("data-tola");
			const x = holat.data.navbat.find((q) => q.sorov === nom);
			frappe.confirm(
				__("«{0}» — {1} mln: QORALAMA Kassa yaratilsinmi? Schyot va kassani Kassa hujjatida tekshirib, submit'ni o'zingiz bosasiz — so'rov shunda to'langan bo'ladi.", [esc(x.nomi), mln(x.summa_uzs)]),
				() => tola(nom, null)
			);
		});

		$joy.find("[data-qisman]").on("click", function () {
			const nom = $(this).attr("data-qisman");
			const x = holat.data.navbat.find((q) => q.sorov === nom);
			// max — pul yetadigan qism (kassa valyutasida)
			const maxNative = x.valyuta === "USD"
				? x.tolanadigan_uzs / (holat.data.kurs || 1)
				: x.tolanadigan_uzs;
			frappe.prompt(
				{
					fieldname: "summa",
					label: __("To'lov summasi ({0}; maksimal {1})", [x.valyuta === "USD" ? "$" : "so'm",
						maxNative.toLocaleString("ru-RU", { maximumFractionDigits: 0 })]),
					fieldtype: "Float", reqd: 1, "default": Math.floor(maxNative),
				},
				(q) => tola(nom, q.summa),
				__("Qisman to'lash"), __("To'lash")
			);
		});
	}

	function tola(nom, summa) {
		frappe.call({
			method: "target_zenit.target_zenit.api.budjet.sorovni_tola",
			args: { name: nom, summa },
			freeze: true,
			freeze_message: __("Qoralama Kassa yaratilmoqda…"),
			callback(r) {
				const m = r.message || {};
				frappe.show_alert({
					message: m.mavjud
						? __("Ochiq qoralama bor edi — o'sha ochilmoqda: {0}", [m.kassa || ""])
						: __("Qoralama Kassa yaratildi: {0} — schyotni tekshirib submit qiling", [m.kassa || ""]),
					indicator: m.mavjud ? "orange" : "blue",
				});
				if (m.kassa) frappe.set_route("Form", "Kassa", m.kassa);
			},
		});
	}

	yukla();
	return { yukla };
};
