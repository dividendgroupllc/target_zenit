// Kassir navbati — 4-dizayn: kassirning ijro ekrani.
// Faqat REAL pul bilan ishlaydi (kutilayotgan kirim ko'rsatiladi, hisobga olinmaydi).
// Muddati o'tganlar tepada, kelgusi kunlar KO'RINMAYDI. Har qator alohida to'lanadi.

frappe.pages["kassir-navbati"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Kassir navbati"),
		single_column: true,
	});

	const holat = { data: null };
	const $joy = $('<div class="kn-wrap"></div>').appendTo(page.main);
	const esc = (s) => frappe.utils.escape_html(String(s == null ? "" : s));
	const mln = (v) => {
		const n = (v || 0) / 1e6;
		const s = Math.abs(n).toLocaleString("ru-RU", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
		return (n < -0.049 ? "−" : "") + s;
	};
	const WDF = ["yakshanba", "dushanba", "seshanba", "chorshanba", "payshanba", "juma", "shanba"];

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
		const sana = new Date(d.bugun);
		const kechikkan = d.navbat.filter((x) => x.kechikdi > 0);
		const bugungi = d.navbat.filter((x) => !x.kechikdi);
		const tolaydi = frappe.model.can_create("Kassa");

		const chipM = (m) => m === "Majburiy" ? '<span class="kn-chip kn-cM">Majburiy</span>'
			: m === "Muddatli" ? '<span class="kn-chip kn-cS">Muddatli</span>'
			: '<span class="kn-chip kn-cI">Suriladigan</span>';

		const qator = (x) => `
			<tr${x.kechikdi ? ' style="background:#fffbfa"' : x.qaror === "qisman" ? ' style="background:#fff9f3"' : ""}>
				<td class="num" style="font-weight:700">${x.n}</td>
				<td>
					<div style="font-weight:600;font-size:13.5px"><a href="/app/tolov-sorovi/${encodeURIComponent(x.sorov)}">${esc(x.nomi)}</a></div>
					<div class="kn-sub">${x.kechikdi ? `<span class="kn-chip kn-cLate">${x.sana.slice(8, 10)}-${x.sana.slice(5, 7)} · ${x.kechikdi} kun kechikdi</span> ` : ""}${esc(x.modda || "")}${x.party ? " · " + esc(x.party) : ""} · ${esc(x.sorov)}${x.qaror === "qisman" ? ` · <span style="color:#8a5000;font-weight:600">pul ${mln(x.tolanadigan_uzs)} ga yetadi, ${mln(x.summa_uzs - x.tolanadigan_uzs)} navbatda qoladi</span>` : ""}</div>
				</td>
				<td>${chipM(x.muhimlik)}</td>
				<td style="color:#55606a;font-size:12.5px">${esc(x.mop)}${x.valyuta === "USD" ? ' <span class="kn-chip kn-cI">$</span>' : ""}</td>
				<td class="r num">${mln(x.summa_uzs)}</td>
				<td class="r num" style="font-weight:${x.qoldiq < 0.01e6 ? "700" : "600"};color:${x.qoldiq < 15e6 ? "#b4460c" : "inherit"}">${mln(x.qoldiq)}</td>
				<td style="white-space:nowrap">${!tolaydi ? "" :
					x.qaror === "tolash" ? `<button class="kn-go" data-tola="${esc(x.sorov)}">${__("To'lash")}</button>`
					: x.qaror === "qisman" ? `<button class="kn-off" data-qisman="${esc(x.sorov)}" data-max="${x.tolanadigan_uzs}" data-valyuta="${esc(x.valyuta)}" data-native="${x.summa_native}">${__("Qisman")}</button>`
					: `<span class="kn-dis">${__("Pul yetmaydi")}</span>`}</td>
			</tr>`;

		$joy.html(`
		<div style="display:flex;gap:12px;align-items:center;justify-content:space-between;flex-wrap:wrap;margin-bottom:14px">
			<div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap">
				<h2 style="margin:0;font-size:20px;font-weight:700">${__("Kassir navbati")}</h2>
				<span style="font-size:13px;font-weight:600;color:#1366ae;background:#e8f1fa;border-radius:999px;padding:5px 13px">${d.bugun.slice(8, 10)}-${d.bugun.slice(5, 7)}, ${WDF[sana.getDay()]}</span>
			</div>
			<div style="display:flex;gap:8px;align-items:center">
				<button class="kn-btn" data-panel>${__("Budjet paneli")}</button>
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
				${__("Jami")} <b class="num" style="color:var(--text-color)">${mln(d.jami)}</b> · ${__("pul bor")} <b class="num" style="color:#17632f">${mln(d.pul_bor)}</b>${d.yetmaydi > 0.01e6 ? ` · ${__("yetmaydi")} <b class="num" style="color:#b42318">${mln(d.yetmaydi)}</b>` : ""} mln · <span style="color:#8a949d">${__("tartib: muddati o'tgan → muhimlik → summa. CEO tasdiqlamagan so'rovlar bu yerda ko'rinmaydi.")}</span>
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

		$joy.find("[data-tola]").on("click", function () {
			const nom = $(this).attr("data-tola");
			const x = holat.data.navbat.find((q) => q.sorov === nom);
			frappe.confirm(
				__("«{0}» — {1} mln to'lansinmi? Kassa yozuvi yaratilib submit qilinadi (qaytarib bo'lmaydi).", [esc(x.nomi), mln(x.summa_uzs)]),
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
			freeze_message: __("Kassa yozuvi yaratilmoqda…"),
			callback(r) {
				const m = r.message || {};
				frappe.show_alert({
					message: __("To'landi: {0} (holat: {1})", [m.kassa || "", m.holat || ""]),
					indicator: "green",
				});
				yukla();
			},
		});
	}

	yukla();
	wrapper.kassir_navbati_yukla = yukla;
};

frappe.pages["kassir-navbati"].on_page_show = function (wrapper) {
	if (wrapper.kassir_navbati_yukla) wrapper.kassir_navbati_yukla();
};
