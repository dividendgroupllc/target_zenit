// Oylik budjet paneli — 3 ko'rinish: reja / reja va fakt / kunlik (to'lov kalendari).
// Hamma ma'lumot bitta API'dan: target_zenit...api.budjet.get_panel(oy).
// Reja summalari BU YERDA tahrirlanmaydi — "Tahrirlash" Oylik Budjet formasini ochadi.

frappe.pages["budjet-paneli"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Oylik budjet"),
		single_column: true,
	});

	const holat = {
		oy: frappe.datetime.get_today().slice(0, 7),
		view: "fakt", // reja | fakt | kunlik
		kun: null, // kalendar tanlangan kun
		data: null,
	};

	const $joy = $('<div class="bp-wrap"></div>').appendTo(page.main);
	const esc = (s) => frappe.utils.escape_html(String(s == null ? "" : s));
	const WD = ["Ya", "Du", "Se", "Ch", "Pa", "Ju", "Sh"];
	const OYLAR = ["Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun",
		"Iyul", "Avgust", "Sentabr", "Oktabr", "Noyabr", "Dekabr"];
	// DDS kategoriyalari — ko'rsatish tartibi
	const KATLAR = ["Operatsion", "Investitsion", "Moliyaviy"];

	// moddalarni kategoriya bo'yicha guruhlash: [{kat, rows}] (faqat bo'sh bo'lmaganlari)
	function katGuruhla(rows) {
		return KATLAR
			.map((k) => ({ kat: k, rows: rows.filter((m) => (m.kategoriya || "Operatsion") === k) }))
			.filter((g) => g.rows.length);
	}

	// mln so'mda, 1 kasr, vergul bilan: 1 531,9
	function mln(v) {
		const n = (v || 0) / 1e6;
		const s = Math.abs(n).toLocaleString("ru-RU", {
			minimumFractionDigits: 1, maximumFractionDigits: 1,
		});
		return (n < -0.049 ? "−" : "") + s;
	}
	function mlnS(v) { // ishorali (+/−)
		return (v > 0.049e6 ? "+" : "") + mln(v);
	}
	function oyNomi(oy) {
		return OYLAR[parseInt(oy.slice(5, 7), 10) - 1] + " " + oy.slice(0, 4);
	}
	function dow(oy, d) {
		return new Date(parseInt(oy.slice(0, 4)), parseInt(oy.slice(5, 7)) - 1, d).getDay();
	}

	// ---------------------------------------------------------------- yuklash

	function yukla() {
		holat.hafta_data = null; // 13 hafta keshi yangilanadi
		$joy.html('<div class="bp-empty">' + __("Yuklanmoqda…") + "</div>");
		frappe.call({
			method: "target_zenit.target_zenit.api.budjet.get_panel",
			args: { oy: holat.oy },
			callback(r) {
				holat.data = r.message || {};
				if (holat.kun == null && holat.data.bugun) {
					holat.kun = Math.min(holat.data.bugun, holat.data.kunlar || 31);
				}
				chiz();
			},
		});
	}

	// ----------------------------------------------------------------- sarlavha

	function sarlavha() {
		const d = holat.data;
		const b = d && d.budjet;
		let holatChip = "";
		if (b) {
			holatChip = b.docstatus === 1
				? `<span class="bp-chip-ok">${esc(b.holat)}</span>`
				: `<span class="bp-chip-draft">${esc(b.holat || "Qoralama")}</span>`;
		}
		const bugunChip = d && d.oy_ichida
			? `<span class="bp-chipdate">Bugun ${d.bugun}.${holat.oy.slice(5, 7)}.${holat.oy.slice(0, 4)} · ${d.bugun} / ${d.kunlar} kun</span>`
			: "";
		const qulfChip = d && d.oy_yopilgan
			? `<span class="bp-chipst c-gray" style="font-size:12px;padding:4px 10px">🔒 Oy yopilgan</span>`
			: "";

		return `
		<div class="bp-head">
			<div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap">
				<h2 class="bp-title">${esc(oyNomi(holat.oy))} — ${holat.view === "reja" ? "Budjet (reja)" : holat.view === "fakt" ? "Reja va fakt" : holat.view === "kunlik" ? "To'lov kalendari" : "13 haftalik kassa"}</h2>
				${holatChip} ${bugunChip} ${qulfChip}
			</div>
			<div class="bp-controls">
				<div class="bp-seg">
					<button data-oy="-1" title="${__("Oldingi oy")}">‹</button>
					<button data-oy="0" style="min-width:130px;font-weight:600">${esc(oyNomi(holat.oy))}</button>
					<button data-oy="1" title="${__("Keyingi oy")}">›</button>
				</div>
				<div class="bp-seg" data-views>
					<button data-v="reja" class="${holat.view === "reja" ? "on" : ""}">Reja</button>
					<button data-v="fakt" class="${holat.view === "fakt" ? "on" : ""}">Reja · Fakt</button>
					<button data-v="kunlik" class="${holat.view === "kunlik" ? "on" : ""}">Kunlik</button>
					<button data-v="hafta" class="${holat.view === "hafta" ? "on" : ""}">13 hafta</button>
				</div>
				${b && frappe.model.can_write("Oylik Budjet") ? `<button class="bp-btn" data-act="tahrir">${__("Tahrirlash")}</button>` : ""}
				${b && b.docstatus === 1 && frappe.model.can_create("Oylik Budjet") ? `<button class="bp-btn" data-act="yangi-oy">${__("Yangi oy rejasi")}</button>` : ""}
				${frappe.model.can_create("Tolov Sorovi") && !(d && d.oy_yopilgan) ? `<button class="bp-btn pri" data-act="sorov">+ ${__("To'lov so'rovi")}</button>` : ""}
			</div>
		</div>`;
	}

	function sarlavhaUla() {
		$joy.find("[data-oy]").on("click", function () {
			const k = parseInt($(this).attr("data-oy"), 10);
			if (!k) return;
			const d = new Date(parseInt(holat.oy.slice(0, 4)), parseInt(holat.oy.slice(5, 7)) - 1 + k, 1);
			holat.oy = d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0");
			holat.kun = null;
			yukla();
		});
		$joy.find("[data-views] button").on("click", function () {
			holat.view = $(this).attr("data-v");
			chiz();
		});
		$joy.find('[data-act="tahrir"]').on("click", () => {
			frappe.set_route("Form", "Oylik Budjet", holat.data.budjet.name);
		});
		$joy.find('[data-act="yangi-oy"]').on("click", () => {
			frappe.call({
				method: "target_zenit.target_zenit.api.budjet.yangi_oy_rejasi",
				args: { manba: holat.data.budjet.name },
				freeze: true,
				callback(r) {
					if (r.message) frappe.set_route("Form", "Oylik Budjet", r.message);
				},
			});
		});
		$joy.find('[data-act="sorov"]').on("click", sorovDialog);
	}

	// ------------------------------------------------------------------- chizish

	function chiz() {
		const d = holat.data;
		if (!d) return;
		if (!d.budjet) {
			$joy.html(
				sarlavha() +
				`<div class="bp-card bp-pad" style="text-align:center;padding:48px 20px">
					<div style="font-size:16px;font-weight:600">${esc(oyNomi(holat.oy))} uchun budjet hali tuzilmagan</div>
					<div class="bp-note" style="margin-top:8px">Oy boshida buxgalter rejani bir marta tuzadi va tasdiqlaydi.</div>
					<div style="margin-top:16px;display:flex;gap:8px;justify-content:center;flex-wrap:wrap">
						${d.yillik_bor ? `<button class="bp-btn pri" data-act="yillikdan">${__("Yillik budjetdan yaratish")}</button>` : ""}
						<button class="bp-btn ${d.yillik_bor ? "" : "pri"}" data-act="yangi">${__("Bo'sh Oylik Budjet")}</button>
					</div>
					${d.yillik_bor ? `<div class="bp-note" style="margin-top:10px">Yillik budjet tasdiqlangan — oylik reja limitlardan QORALAMA bo'lib yaratiladi, ko'rib to'g'rilaysiz.</div>` : ""}
					${(d.oylar || []).length ? `<div class="bp-note" style="margin-top:8px">Mavjud oylar: ${d.oylar.map(esc).join(", ")}</div>` : ""}
				</div>`
			);
			sarlavhaUla();
			$joy.find('[data-act="yangi"]').on("click", () => {
				frappe.new_doc("Oylik Budjet", { oy: holat.oy });
			});
			$joy.find('[data-act="yillikdan"]').on("click", () => {
				frappe.call({
					method: "target_zenit.target_zenit.api.budjet.oylik_rejani_yillikdan_toldir",
					args: { oy: holat.oy },
					freeze: true,
					freeze_message: __("Yillik limitlardan yaratilmoqda…"),
					callback(r) {
						if (r.message) frappe.set_route("Form", "Oylik Budjet", r.message);
					},
				});
			});
			return;
		}
		let body = "";
		if (holat.view === "reja") body = rejaView();
		else if (holat.view === "fakt") body = faktView();
		else if (holat.view === "hafta") body = haftaView();
		else body = kunlikView();
		$joy.html(sarlavha() + body);
		sarlavhaUla();
		ulaView();
	}

	// ------------------------------------------------------------- 1: reja view

	function rejaView() {
		const d = holat.data, b = d.budjet;
		const tushum = d.moddalar.filter((m) => m.turi === "Tushum");
		const chiqim = d.moddalar.filter((m) => m.turi === "Chiqim");
		const maxT = Math.max(...tushum.map((m) => m.reja), 1);
		const maxC = Math.max(...chiqim.map((m) => m.reja), 1);

		// yillik limitdan sezilarli farq bo'lsa ogohlantirish (0,5% dan katta)
		const limitFarqi = (m) =>
			m.yillik_limit != null && Math.abs(m.reja - m.yillik_limit) > Math.max(m.yillik_limit * 0.005, 10000)
				? `<div style="font-size:11px;color:#9a5b00;font-weight:600">Yillik limit: ${mln(m.yillik_limit)} mln (farq ${mlnS(m.reja - m.yillik_limit)})</div>`
				: "";

		const qator = (m, rang, mx) => `
			<div class="bp-row">
				<div>
					<div style="font-size:13px;font-weight:500${m.reja ? "" : ";color:#5f6b76"}">${esc(m.nomi)}</div>
					${m.asos ? `<div style="font-size:11px;color:#5f6b76">${esc(m.asos)}</div>` : ""}
					${m.valyuta_summa ? `<div style="font-size:11px;color:#5f6b76">${m.valyuta_summa.toLocaleString("ru-RU")} $ × kurs</div>` : ""}
					${limitFarqi(m)}
					${m.reja ? `<div class="bp-bar" style="margin-top:6px"><div style="width:${Math.min(100, m.reja / mx * 100)}%;background:${rang}"></div></div>` : ""}
				</div>
				<div class="num" style="text-align:right;font-size:14px;font-weight:600${m.reja ? "" : ";color:#5f6b76"}">${m.reja ? mln(m.reja) : "0"}</div>
			</div>`;

		// kategoriya guruhi sarlavhasi + qatorlar (bitta guruh bo'lsa sarlavhasiz)
		const guruhBlok = (rows, rang, mx) => {
			const guruhlar = katGuruhla(rows);
			if (guruhlar.length <= 1) return rows.map((m) => qator(m, rang, mx)).join("");
			return guruhlar.map((g) => `
				<div style="display:flex;justify-content:space-between;align-items:baseline;margin-top:12px;padding:7px 0 4px;border-bottom:2px solid var(--border-color,#e2e6ea)">
					<span style="font-size:11px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:#5f6b76">${esc(g.kat)}</span>
					<span class="num" style="font-size:12.5px;font-weight:700">${mln(g.rows.reduce((a, m) => a + m.reja, 0))}</span>
				</div>
				${g.rows.map((m) => qator(m, rang, mx)).join("")}`).join("");
		};

		return `
		${kpi4([
			{ l: `Boshlang'ich qoldiq${b.boshlangich_sana ? " · " + b.boshlangich_sana.slice(8, 10) + "." + b.boshlangich_sana.slice(5, 7) : ""}`, v: mln(b.boshlangich_qoldiq), s: "Hisobdagi va jarayondagi pul" },
			{ l: "Tushum rejasi", v: mln(b.tushum_jami), rang: "#1366AE", top: "#1366AE", s: tushum.filter((m) => m.reja).length + " modda" },
			{ l: "Chiqim rejasi", v: mln(b.chiqim_jami), rang: "#C2410C", top: "#C2410C", s: chiqim.filter((m) => m.reja).length + " modda" },
			{ l: "Qoldiq · oy oxiri (reja)", v: mln(b.yakuniy_qoldiq), neg: b.yakuniy_qoldiq < 0, s: b.yakuniy_qoldiq < 0 ? `Kamomad: ${mln(-(b.tushum_jami - b.chiqim_jami))} mln yopish kerak` : "Reja bo'yicha yetadi" },
		])}
		<div class="bp-card bp-pad" style="margin-bottom:20px">
			<div style="display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:8px">
				<div class="bp-h3">Pul oqimi rejasi — ${esc(oyNomi(holat.oy).toLowerCase())}</div>
				<div class="bp-note">mln so'm · boshlang'ich qoldiq → tushum → chiqim → yakuniy qoldiq</div>
			</div>
			${koprik(b)}
		</div>
		<div class="bp-cols">
			<div class="bp-card" style="padding:20px 24px">
				<div style="display:flex;justify-content:space-between;align-items:baseline">
					<div class="bp-h3" style="color:#1366AE">Tushum · ${mln(b.tushum_jami)} mln</div>
					<div class="bp-note">mln so'm</div>
				</div>
				<div style="margin-top:8px">${guruhBlok(tushum, "#1366AE", maxT)}</div>
			</div>
			<div class="bp-card" style="padding:20px 24px">
				<div style="display:flex;justify-content:space-between;align-items:baseline">
					<div class="bp-h3" style="color:#C2410C">Chiqim · ${mln(b.chiqim_jami)} mln</div>
					<div class="bp-note">mln so'm</div>
				</div>
				<div style="margin-top:8px">${guruhBlok(chiqim, "#C2410C", maxC)}</div>
			</div>
		</div>
		<div class="bp-card" style="padding:16px 24px;display:flex;flex-wrap:wrap;gap:24px;align-items:center">
			<div style="font-size:13px;font-weight:600">Ma'lumot uchun qarzlar</div>
			<div><span class="bp-lbl">Overdraft qoldig'i</span><div class="num" style="font-size:14px;font-weight:600">${mln(d.qarzlar.overdraft)} mln</div></div>
			<div><span class="bp-lbl">O'quvchilar qarzi</span><div class="num" style="font-size:14px;font-weight:600">${mln((d.qarzlar.oquvchilar_qarzi || 0) * (b.kurs || 1))} mln</div></div>
			<div style="margin-left:auto" class="bp-note">Overdraft oqimi: olindi ${mln(d.overdraft.olindi)} · qaytarildi ${mln(d.overdraft.qaytarildi)} (jamiga kirmaydi)</div>
		</div>`;
	}

	function koprik(b) {
		const open = b.boshlangich_qoldiq, t = b.tushum_jami, c = b.chiqim_jami, y = b.yakuniy_qoldiq;
		const top = Math.max(open, open + t, 0, 1);
		const bot = Math.min(y, open, 0);
		const H = 260, R = top - bot || 1;
		const Y = (v) => (v - bot) / R * H; // pastdan px
		const bar = (a, bv, rang, lbl, lblRang) => {
			const y1 = Math.min(Y(a), Y(bv)), h = Math.max(2, Math.abs(Y(a) - Y(bv)));
			return `<div style="position:relative">
				<div style="position:absolute;left:8%;right:8%;bottom:${y1}px;height:${h}px;background:${rang};border-radius:4px"></div>
				<div class="num" style="position:absolute;left:0;right:0;bottom:${y1 + h + 6}px;text-align:center;font-size:14px;font-weight:600;color:${lblRang || "inherit"}">${lbl}</div>
			</div>`;
		};
		return `
		<div style="position:relative;height:${H + 60}px;margin-top:16px">
			<div style="position:absolute;left:0;right:0;bottom:${Y(0) + 30}px;border-top:1px solid #9aa4ae"></div>
			<div style="position:absolute;left:0;right:0;bottom:30px;top:0;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:30px;padding:0 30px">
				${bar(0, open, "#5F6B76", mln(open))}
				${bar(open, open + t, "#1366AE", "+" + mln(t), "#1366AE")}
				${bar(open + t, y, "#C2410C", "−" + mln(c), "#C2410C")}
				${bar(0, y, y < 0 ? "#B42318" : "#17632F", mln(y), y < 0 ? "#B42318" : "#17632F")}
			</div>
			<div style="position:absolute;left:0;right:0;bottom:0;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:30px;padding:0 30px;text-align:center;font-size:12px;color:#5f6b76;font-weight:500">
				<div>Boshlang'ich qoldiq</div><div>Tushum</div><div>Chiqim</div><div>Yakuniy qoldiq</div>
			</div>
		</div>`;
	}

	// -------------------------------------------------------- 2: reja-fakt view

	function chipHolat(h) {
		if (!h) return "";
		const k = h === "Rejada" ? "c-ok"
			: h === "Boshlanmadi" ? "c-gray"
			: h === "Tez sarflanmoqda" || h === "Rejadan oshdi" || h === "Reja yo'q" ? "c-red"
			: "c-amb"; // Kutilmoqda
		const matn = h.startsWith("Kutilmoqda") ? h.replace(/(\d+)$/, "$1-kun") : h;
		return `<span class="bp-chipst ${k}">${esc(matn)}</span>`;
	}

	function faktView() {
		const d = holat.data, b = d.budjet;
		const prognoz = d.kpi.oy_oxiri_prognoz;
		const farqReja = prognoz - b.yakuniy_qoldiq;

		const qator = (m) => {
			const rang = m.turi === "Tushum" ? "#1366AE" : "#C2410C";
			const foiz = m.foiz == null ? null : Math.round(m.foiz * 10) / 10;
			const farqRang = m.turi === "Tushum"
				? (m.farq > 0 ? "#B42318" : "#17632F")
				: (m.farq < 0 ? "#B42318" : "#17632F");
			// commitment control: mavjud = limit(yillik) yoki reja − fakt − band
			const mavjudTd = m.mavjud == null
				? '<td class="num">—</td>'
				: `<td class="num" style="font-weight:600;color:${m.mavjud < -0.009e6 ? "#B42318" : "#17632F"}">${mln(m.mavjud)}${m.band > 0.01e6 ? `<div class="bp-note" style="font-weight:400">band ${mln(m.band)}</div>` : ""}</td>`;
			return `<tr>
				<td class="l">${esc(m.nomi)}</td>
				<td class="num">${m.reja ? mln(m.reja) : '<span style="color:#B42318">—</span>'}</td>
				<td class="num">${mln(m.fakt)}</td>
				<td class="num" style="color:${farqRang}">${m.reja ? mln(m.farq) : "—"}</td>
				${mavjudTd}
				<td class="num">${foiz == null ? "—" : foiz.toLocaleString("ru-RU") + " %"}</td>
				<td><div class="bp-pb"><div style="width:${Math.min(100, foiz || 0)}%;background:${(foiz || 0) > 100 ? "#B42318" : rang}"></div></div></td>
				<td class="l">${chipHolat(m.holat)}</td>
			</tr>`;
		};

		const secQator = (nom, reja, fakt, rang) => `<tr class="sec">
			<td class="l" style="color:${rang}">${nom}</td>
			<td class="num">${mln(reja)}</td><td class="num">${mln(fakt)}</td>
			<td class="num"></td><td></td>
			<td class="num">${reja ? Math.round(fakt / reja * 1000) / 10 + " %" : ""}</td>
			<td></td><td></td>
		</tr>`;

		const tushum = d.moddalar.filter((m) => m.turi === "Tushum");
		const chiqim = d.moddalar.filter((m) => m.turi === "Chiqim");
		const etibor = d.moddalar.filter((m) =>
			["Tez sarflanmoqda", "Rejadan oshdi", "Reja yo'q"].includes(m.holat));

		// kategoriya ostki-sarlavhali qatorlar (bitta kategoriya bo'lsa tekis ro'yxat)
		const katQatorlar = (rows) => {
			const guruhlar = katGuruhla(rows);
			if (guruhlar.length <= 1) return rows.map(qator).join("");
			return guruhlar.map((g) => {
				const reja = g.rows.reduce((a, m) => a + m.reja, 0);
				const faktJ = g.rows.reduce((a, m) => a + m.fakt, 0);
				return `<tr><td class="l" style="font-size:11px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:#5f6b76;background:var(--subtle-fg,#fbfbfc)">${esc(g.kat)}</td>
					<td class="num" style="font-size:12px;font-weight:700;background:var(--subtle-fg,#fbfbfc)">${mln(reja)}</td>
					<td class="num" style="font-size:12px;font-weight:700;background:var(--subtle-fg,#fbfbfc)">${mln(faktJ)}</td>
					<td colspan="5" style="background:var(--subtle-fg,#fbfbfc)"></td></tr>`
					+ g.rows.map(qator).join("");
			}).join("");
		};

		return `
		<div class="bp-card" style="padding:14px 20px;display:flex;align-items:center;gap:16px;flex-wrap:wrap;margin-bottom:20px">
			<div class="bp-lbl" style="white-space:nowrap">Oy o'tishi</div>
			<div style="flex:1 1 260px;height:10px;border-radius:5px;background:#e9edf0;overflow:hidden"><div style="width:${Math.round(d.oy_otishi)}%;height:100%;background:var(--text-color,#1f272e)"></div></div>
			<div class="num" style="font-size:13px;font-weight:600">${Math.round(d.oy_otishi)} %</div>
			<div class="bp-note">Fakt ERP Kassa'dan avtomatik yig'iladi</div>
		</div>
		${kpi4([
			{ l: "Tushum · fakt / reja", v: `${mln(d.tushum_fakt)} <small>/ ${mln(b.tushum_jami)} mln</small>`, rang: "#1366AE", top: "#1366AE", bar: { w: b.tushum_jami ? d.tushum_fakt / b.tushum_jami * 100 : 0, rang: "#1366AE" }, s: `<b>${b.tushum_jami ? Math.round(d.tushum_fakt / b.tushum_jami * 1000) / 10 : 0} %</b> bajarildi · oy o'tishi ${Math.round(d.oy_otishi)} %` },
			{ l: "Chiqim · fakt / reja", v: `${mln(d.chiqim_fakt)} <small>/ ${mln(b.chiqim_jami)} mln</small>`, rang: "#C2410C", top: "#C2410C", bar: { w: b.chiqim_jami ? d.chiqim_fakt / b.chiqim_jami * 100 : 0, rang: "#C2410C" }, s: `<b>${b.chiqim_jami ? Math.round(d.chiqim_fakt / b.chiqim_jami * 1000) / 10 : 0} %</b> sarflandi · ${mln(d.chiqim_qolgan)} mln qoldi` },
			{ l: "Hozirgi qoldiq", v: mln(d.kpi.hozirgi_qoldiq), s: "Kalendar hisobidan (barcha kassalar)" },
			{ l: "Oy oxiriga prognoz qoldiq", v: mln(prognoz), neg: prognoz < 0, s: `Reja: ${mln(b.yakuniy_qoldiq)} · <b style="color:${farqReja < 0 ? "#B42318" : "#17632F"}">${mlnS(farqReja)} mln ${farqReja < 0 ? "rejadan yomon" : "rejadan yaxshi"}</b>` },
		])}
		<div class="bp-g2m">
			<div class="bp-card bp-scroll">
				<table class="bp-table">
					<thead><tr><th>Modda</th><th>Reja</th><th>Fakt</th><th>Farq</th><th>Mavjud</th><th>%</th><th style="text-align:right">Bajarilish</th><th style="text-align:left">Holat</th></tr></thead>
					<tbody>
						${secQator("TUSHUM", b.tushum_jami, d.tushum_fakt, "#1366AE")}
						${katQatorlar(tushum)}
						${secQator("CHIQIM", b.chiqim_jami, d.chiqim_fakt, "#C2410C")}
						${katQatorlar(chiqim)}
						${taqsimlanmaganQator()}
						<tr class="sec"><td class="l">SOF OQIM</td>
							<td class="num" style="color:${b.tushum_jami - b.chiqim_jami < 0 ? "#B42318" : "#17632F"}">${mln(b.tushum_jami - b.chiqim_jami)}</td>
							<td class="num" style="color:${d.tushum_fakt - d.chiqim_fakt < 0 ? "#B42318" : "#17632F"}">${mlnS(d.tushum_fakt - d.chiqim_fakt)}</td>
							<td></td><td></td><td></td><td></td><td></td></tr>
					</tbody>
				</table>
			</div>
			<div style="display:flex;flex-direction:column;gap:20px">
				<div class="bp-card bp-pad">
					<div class="bp-h3">E'tibor kerak</div>
					<div style="display:flex;flex-direction:column;gap:12px;margin-top:12px;font-size:13px">
						${etibor.map((m) => `
							<div style="display:flex;gap:10px"><div class="bp-dot" style="background:#B42318"></div>
							<div><div style="font-weight:600">${esc(m.nomi)} — ${m.holat === "Reja yo'q" ? "reja kiritilmagan" : m.foiz != null ? Math.round(m.foiz) + " %" : ""}</div>
							<div class="bp-note" style="margin-top:2px">${m.holat === "Reja yo'q" ? `Fakt ${mln(m.fakt)} mln, budjetga summa qo'yish kerak.` : `Reja ${mln(m.reja)} mln, fakt ${mln(m.fakt)} mln.`}</div></div></div>`).join("")}
						${(d.alerts || []).filter((a) => a.tur === "katta_tolov").slice(0, 3).map((a) => `
							<div style="display:flex;gap:10px"><div class="bp-dot" style="background:#1366AE"></div>
							<div style="font-weight:500">${esc(a.matn)}</div></div>`).join("")}
						${!etibor.length && !(d.alerts || []).length ? '<div class="bp-note">Hammasi rejada.</div>' : ""}
					</div>
				</div>
				<div class="bp-card bp-pad">
					<div class="bp-h3">Oy oxiri hisobi</div>
					<div style="display:flex;flex-direction:column;gap:8px;margin-top:12px;font-size:13px">
						<div style="display:flex;justify-content:space-between"><span class="bp-note">Hozirgi qoldiq</span><span class="num" style="font-weight:600">${mln(d.kpi.hozirgi_qoldiq)}</span></div>
						<div style="display:flex;justify-content:space-between"><span class="bp-note">+ tushum rejasidan qolgan</span><span class="num" style="font-weight:600;color:#1366AE">+${mln(d.tushum_qolgan)}</span></div>
						<div style="display:flex;justify-content:space-between"><span class="bp-note">− chiqim rejasidan qolgan</span><span class="num" style="font-weight:600;color:#C2410C">−${mln(d.chiqim_qolgan)}</span></div>
						<div style="display:flex;justify-content:space-between;border-top:1px solid var(--border-color,#e2e6ea);padding-top:8px"><span style="font-weight:600">Prognoz oy oxiri</span><span class="num" style="font-weight:700;color:${prognoz < 0 ? "#B42318" : "#17632F"}">${mln(prognoz)}</span></div>
					</div>
					<div class="bp-note" style="margin-top:12px">Kunlik ko'rinishda shu raqam navbat bilan kun-kun hisoblanadi: ${mln(d.kpi.oy_oxiri_kalendar)} mln.</div>
				</div>
			</div>
		</div>`;
	}

	function taqsimlanmaganQator() {
		const t = holat.data.taqsimlanmagan;
		if (!t || (t.kirim < 0.01e6 && t.chiqim < 0.01e6)) return "";
		return `<tr>
			<td class="l" style="color:#9a5b00">Taqsimlanmagan yozuvlar (moddaga bog'lanmagan) <a href="#" data-act="taqsimlanmagan">ko'rish</a></td>
			<td class="num">—</td>
			<td class="num" style="color:#9a5b00">${mln(t.kirim)} / −${mln(t.chiqim)}</td>
			<td></td><td></td><td></td><td></td>
			<td class="l"><span class="bp-chipst c-amb">Tekshirish kerak</span></td>
		</tr>`;
	}

	// ----------------------------------------------------------- 3: kunlik view

	function kunlikView() {
		const d = holat.data;
		const bugunKun = Math.min(d.bugun, d.kunlar);
		const bugun = d.days.find((x) => x.d === bugunKun) || d.days[d.days.length - 1];
		const sel = holat.kun || bugunKun;
		const qizil = d.kpi.birinchi_qizil_kun;

		return `
		${tasdiqBolimi()}
		${kpi4([
			{ l: `Mavjud pul · ${bugunKun}-kun`, v: mln(bugun.open + bugun.inc), s: `Kun boshi ${mln(bugun.open)} + kirim ${mln(bugun.inc)}${d.kpi.yolda > 0.01e6 ? ` · yo'lda (Payme, Click, terminal) ${mln(d.kpi.yolda)}` : ""}` },
			{ l: "Bugun to'lanadi", v: mln(d.kpi.bugun_tolanadi), rang: "#17632F", top: "#17632F", s: `${bugun.rows.filter((r) => r.st !== "surildi").length} ta to'lov${bugun.rows.some((r) => r.st === "qisman") ? ", qismani bor" : ""}` },
			{ l: "Ertaga suriladi", v: mln(d.kpi.ertaga_suriladi), rang: d.kpi.ertaga_suriladi > 0.01e6 ? "#9A5B00" : "", top: "#D97706", s: d.kpi.ertaga_suriladi_n ? `${d.kpi.ertaga_suriladi_n} ta to'lov keyingi kunga` : "Hammasi to'lanadi" },
			qizil
				? { l: "Birinchi qizil kun", v: `${qizil}-${oyNomi(holat.oy).toLowerCase().split(" ")[0]}`, neg: true, noUnit: true, s: `${mln(d.kpi.qizil_kun_summa)} mln yetmaydi` }
				: { l: "Kun oxiri qoldiq", v: mln(bugun.bal), s: bugun.bal < (holat.data.budjet.zaxira || 0) ? "Zaxiradan past" : `Zaxira ${mln(holat.data.budjet.zaxira)} saqlandi` },
		])}
		<div class="bp-g2">
			<div class="bp-card" style="padding:20px 24px">
				<div style="display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:8px">
					<div class="bp-h3">Keyingi 7 kun · ${bugunKun}—${Math.min(bugunKun + 6, d.kunlar)}</div>
					<div class="bp-note">mln so'm · kirim prognoz, chiqim navbat va reja bo'yicha</div>
				</div>
				${chart7(bugunKun)}
				<div class="bp-legend" style="margin-top:12px">
					<span><span class="bp-sw" style="background:#1366AE"></span>kirim</span>
					<span><span class="bp-sw" style="background:#C2410C"></span>chiqim</span>
					<span>pastda: kun oxiri qoldiq</span>
				</div>
				${(d.alerts || []).slice(0, 4).map((a) => `
					<div class="bp-banner ${a.tur === "qizil_kun" || a.tur === "katta_tolov" ? "red" : "red"}">
						<div class="bp-dot" style="background:${a.tur === "muddat" ? "#9A5B00" : "#B42318"}"></div>
						<div style="font-weight:500;color:${a.tur === "muddat" ? "#9A5B00" : "#B42318"}">${esc(a.matn)}</div>
					</div>`).join("")}
				${!qizil && (d.alerts || []).length === 0 ? `<div class="bp-banner green"><div class="bp-dot" style="background:#17632F"></div><div><b style="color:#17632F">Oy oxirigacha pul yetadi</b><div class="bp-note">Oy oxiri qoldiq: ${mln(d.kpi.oy_oxiri_kalendar)} mln</div></div></div>` : ""}
			</div>
			<div class="bp-card">
				<div class="bp-pad" style="padding-bottom:4px;display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:8px">
					<div class="bp-h3">Bugungi navbat · ${bugunKun}-kun</div>
					<div class="bp-note">Zaxira ${mln(holat.data.budjet.zaxira)} mln saqlanadi</div>
				</div>
				<div class="bp-scroll">${navbatJadval(bugun)}</div>
				<div class="bp-pad" style="padding-top:12px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;border-top:1px solid var(--border-color,#eef1f3)">
					<div class="bp-note">Kun oxirida: <b class="num ${bugun.bal < 0 ? "bp-bad" : ""}">${mln(bugun.bal)} mln</b>${bugun.carried > 0.01e6 ? ` · ertaga ${mln(bugun.carried)} mln suriladi` : ""}</div>
					<div style="display:flex;gap:8px">
						<button class="bp-btn" data-act="sorovlar">${__("So'rovlar ro'yxati")}</button>
						${d.oy_ichida && !d.oy_yopilgan ? `<button class="bp-btn ok" data-act="tasdiqla">${__("Tasdiqlash")}</button>` : ""}
					</div>
				</div>
			</div>
		</div>
		<div class="bp-card bp-pad">
			<div style="display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:8px">
				<div class="bp-h3">${esc(oyNomi(holat.oy))} kalendari</div>
				<div class="bp-legend">
					<span><span class="bp-sw" style="background:#f3f5f7;border:1px solid #d5dbe0"></span>fakt</span>
					<span><span class="bp-sw" style="background:#fff;border:1px solid #d5dbe0"></span>reja / navbat</span>
					<span><span class="bp-sw" style="background:#fff1ef;border:1px solid #f3c9c0"></span>pul yetmaydi</span>
					<span>katakda: kirim / chiqim / kun oxiri qoldiq, mln</span>
				</div>
			</div>
			<div class="bp-cal" style="margin-top:14px">${["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"].map((x) => `<div class="bp-calhd">${x}</div>`).join("")}</div>
			<div class="bp-cal" style="margin-top:6px">${kalendar(sel, bugunKun)}</div>
			<div style="margin-top:16px" data-day-detail>${kunTafsilot(sel)}</div>
			<div class="bp-note" style="margin-top:12px">Kunni bossangiz tafsiloti ochiladi. Kelgusi kunlar: kirim — o'tgan oy profili va kiritilgan kirimlar; chiqim — to'lov so'rovlari navbati + reja taqsimoti. Fakt kirgan sayin reja o'rnini fakt egallaydi.</div>
		</div>`;
	}

	// «CEO tasdig'i kutilmoqda» — maker-checker bosqichi: tasdiqlanmagan so'rov
	// navbatga tushmaydi. Tugmalar faqat CEO/System Manager'ga ko'rinadi.
	function tasdiqBolimi() {
		const d = holat.data;
		const rows = d.tasdiq_kutilmoqda || [];
		if (!rows.length) return "";
		return `<div class="bp-card" style="margin-bottom:20px;border-top:3px solid #9A5B00">
			<div class="bp-pad" style="padding-bottom:4px;display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:8px">
				<div class="bp-h3">CEO tasdig'i kutilmoqda · ${rows.length} ta so'rov</div>
				<div class="bp-note">${d.ceo_mi ? "Tasdiqlangani navbatga tushadi, rad etilgani moliyachiga qaytadi" : "Tasdiqlash — CEO vakolatida"}</div>
			</div>
			<div class="bp-scroll"><table class="bp-table">
				<thead><tr><th style="text-align:left">Sana</th><th style="text-align:left">To'lov</th><th style="text-align:left">Kassa</th><th>Summa</th><th style="text-align:left">Holat</th>${d.ceo_mi ? "<th></th>" : ""}</tr></thead>
				<tbody>${rows.map((s) => `
					<tr>
						<td class="l num">${esc((s.sana || "").slice(5))}</td>
						<td class="l"><div style="font-weight:500"><a href="/app/tolov-sorovi/${encodeURIComponent(s.name)}">${esc(s.izoh || s.budjet_moddasi || s.party || s.expense_account || s.name)}</a></div>
							<div class="bp-note">${esc(s.budjet_moddasi || "")}${s.muhimlik ? " · " + esc(s.muhimlik) : ""}${s.transaction_type === "Приход" ? " · kirim" : ""}</div></td>
						<td class="l bp-note">${esc(s.mode_of_payment || "")}</td>
						<td class="num">${mln(s.summa)}</td>
						<td class="l">${s.tasdiq_holati === "Rad etildi"
							? `<span class="bp-chipst c-red">Rad etildi</span>${s.rad_sababi ? `<div class="bp-note">${esc(s.rad_sababi)}</div>` : ""}`
							: '<span class="bp-chipst c-amb">Kutilmoqda</span>'}</td>
						${d.ceo_mi ? `<td style="white-space:nowrap">
							<button class="bp-btn ok" style="min-height:28px;padding:0 10px;font-size:12px" data-ceo-ok="${esc(s.name)}">${__("Tasdiqlash")}</button>
							<button class="bp-btn" style="min-height:28px;padding:0 10px;font-size:12px;color:#b42318" data-ceo-rad="${esc(s.name)}">${__("Rad")}</button>
						</td>` : ""}
					</tr>`).join("")}
				</tbody>
			</table></div>
		</div>`;
	}

	// ------------------------------------------------------- 4: 13 hafta view

	function haftaView() {
		const hd = holat.hafta_data;
		if (!hd) {
			frappe.call({
				method: "target_zenit.target_zenit.api.budjet.kassa_13_hafta",
				callback(r) {
					holat.hafta_data = r.message || { haftalar: [] };
					if (holat.view === "hafta") chiz();
				},
			});
			return `<div class="bp-card bp-empty">${__("13 haftalik prognoz hisoblanmoqda…")}</div>`;
		}
		const haftalar = hd.haftalar || [];
		if (!haftalar.length) return `<div class="bp-card bp-empty">Ma'lumot yo'q</div>`;
		const mx = Math.max(...haftalar.map((h) => Math.max(h.kirim, h.chiqim)), 1);
		const H = 110;
		const sana = (s) => s.slice(8, 10) + "." + s.slice(5, 7);
		const qizil = hd.qizil_hafta;

		return `
		${kpi4([
			{ l: "Gorizont", v: "13 hafta", noUnit: true, s: `${sana(haftalar[0].boshi)} — ${sana(haftalar[12].tugashi)} · har dushanba yangilanadi` },
			{ l: "13 hafta kirim prognozi", v: mln(haftalar.reduce((a, h) => a + h.kirim, 0)), rang: "#1366AE", top: "#1366AE", s: "oylik reja + tasdiqlangan so'rovlar" },
			{ l: "13 hafta chiqim prognozi", v: mln(haftalar.reduce((a, h) => a + h.chiqim, 0)), rang: "#C2410C", top: "#C2410C", s: "navbat + reja taqsimoti" },
			qizil
				? { l: "Birinchi qizil hafta", v: `${qizil}-hafta`, neg: true, noUnit: true, s: `${sana(haftalar[qizil - 1].boshi)} haftasida qoldiq minusga tushadi` }
				: { l: "Gorizont oxiri qoldiq", v: mln(haftalar[12].qoldiq), rang: "#17632F", s: "13 hafta davomida kassa uzilmaydi" },
		])}
		<div class="bp-card" style="padding:20px 24px;margin-bottom:20px">
			<div style="display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:8px">
				<div class="bp-h3">Haftalik oqim</div>
				<div class="bp-legend">
					<span><span class="bp-sw" style="background:#1366AE"></span>kirim</span>
					<span><span class="bp-sw" style="background:#C2410C"></span>chiqim</span>
					<span>pastda: hafta oxiri qoldiq</span>
				</div>
			</div>
			<div style="display:grid;grid-template-columns:repeat(13,minmax(0,1fr));gap:8px;margin-top:16px;overflow-x:auto">
				${haftalar.map((h) => `
				<div class="bp-col7">
					<div style="height:${H}px;display:flex;align-items:flex-end;gap:3px">
						<div style="width:11px;height:${Math.max(h.kirim > 0 ? 2 : 1, Math.round(h.kirim / mx * H))}px;background:#1366AE;border-radius:3px 3px 0 0"></div>
						<div style="width:11px;height:${Math.max(h.chiqim > 0 ? 2 : 1, Math.round(h.chiqim / mx * H))}px;background:#C2410C;border-radius:3px 3px 0 0"></div>
					</div>
					<div style="font-weight:600;font-size:11px">${h.n}-h</div>
					<div class="num" style="font-size:10.5px;color:#5f6b76">${sana(h.boshi)}</div>
					<div class="num bp-b ${h.qoldiq < 0 ? "bp-bad" : ""}" style="font-size:11.5px">${mln(h.qoldiq)}</div>
				</div>`).join("")}
			</div>
		</div>
		<div class="bp-card bp-scroll" style="margin-bottom:20px">
			<table class="bp-table">
				<thead><tr><th style="text-align:left">Hafta</th><th style="text-align:left">Davr</th><th>Kirim</th><th>Chiqim</th><th>Sof oqim</th><th>Hafta oxiri qoldiq</th></tr></thead>
				<tbody>${haftalar.map((h) => `
					<tr${h.qoldiq < 0 ? ' style="background:#fff4f2"' : ""}>
						<td class="l num">${h.n}</td>
						<td class="l num">${sana(h.boshi)} — ${sana(h.tugashi)}</td>
						<td class="num" style="color:#1366AE">${h.kirim > 0.01e6 ? "+" + mln(h.kirim) : "0"}</td>
						<td class="num" style="color:#C2410C">${h.chiqim > 0.01e6 ? "−" + mln(h.chiqim) : "0"}</td>
						<td class="num" style="color:${h.kirim - h.chiqim < 0 ? "#B42318" : "#17632F"}">${mlnS(h.kirim - h.chiqim)}</td>
						<td class="num" style="font-weight:700;color:${h.qoldiq < 0 ? "#B42318" : "inherit"}">${mln(h.qoldiq)}</td>
					</tr>`).join("")}
				</tbody>
			</table>
		</div>
		${(hd.rejasiz_oylar || []).length ? `<div class="bp-banner red" style="margin-top:0"><div class="bp-dot" style="background:#9A5B00"></div><div style="color:#9a5b00"><b>Rejasiz oylar:</b> ${hd.rejasiz_oylar.map(esc).join(", ")} — bu oylarda qoldiq o'zgarmay turibdi. Yillik budjet tasdiqlansa yoki oylik reja tuzilsa prognoz to'ladi.</div></div>` : ""}
		<div class="bp-note" style="margin-top:12px">Manba: oylik budjet (bor oylar) yoki yillik oy limitlari; chiqim — tasdiqlangan so'rovlar navbati + reja taqsimoti. Oylar zanjirlangan: har oy oldingi oyning oxirgi qoldig'idan boshlanadi.</div>`;
	}

	function kpi4(items) {
		return `<div class="bp-g4">${items.map((k) => `
			<div class="bp-card bp-pad bp-kpi ${k.neg ? "neg" : ""}" ${k.top ? `style="border-top:3px solid ${k.top}"` : ""}>
				<div class="bp-lbl">${k.l}</div>
				<div class="v num" ${k.rang ? `style="color:${k.rang}"` : ""}>${k.v}${k.noUnit || /mln/.test(String(k.v)) ? "" : ' <small>mln</small>'}</div>
				${k.bar ? `<div class="bp-bar" style="margin-top:10px"><div style="width:${Math.min(100, k.bar.w)}%;background:${k.bar.rang}"></div></div>` : ""}
				<div class="s">${k.s || ""}</div>
			</div>`).join("")}</div>`;
	}

	function chart7(bugunKun) {
		const d = holat.data;
		const kunlar7 = d.days.filter((x) => x.d >= bugunKun && x.d < bugunKun + 7);
		const mx = Math.max(...kunlar7.map((x) => Math.max(x.inc, x.paid)), 1);
		const H = 110;
		return `<div style="display:grid;grid-template-columns:repeat(${kunlar7.length},minmax(0,1fr));gap:10px;margin-top:16px">
			${kunlar7.map((x) => `
			<div class="bp-col7">
				<div style="height:${H}px;display:flex;align-items:flex-end;gap:4px">
					<div style="width:14px;height:${Math.max(x.inc > 0 ? 2 : 1, Math.round(x.inc / mx * H))}px;background:#1366AE;border-radius:3px 3px 0 0"></div>
					<div style="width:14px;height:${Math.max(x.paid > 0 ? 2 : 1, Math.round(x.paid / mx * H))}px;background:#C2410C;border-radius:3px 3px 0 0"></div>
				</div>
				<div style="font-weight:600${x.yakshanba ? ";color:#8a949d" : ""}">${x.d} ${WD[dow(holat.oy, x.d)]}${x.bayram ? ' <span style="font-size:10px;color:#9a5b00">bayram</span>' : ""}</div>
				<div class="num" style="font-size:11px">${x.inc > 0.01e6 ? "+" + mln(x.inc) : "0"} / ${x.paid > 0.01e6 ? "−" + mln(x.paid) : "0"}</div>
				<div class="num bp-b ${x.bal < 0 ? "bp-bad" : ""}">${mln(x.bal)}</div>
			</div>`).join("")}
		</div>`;
	}

	function navbatJadval(kun) {
		if (!kun.rows.length) {
			return `<div class="bp-empty">Bu kunda to'lov so'rovi yo'q. «+ To'lov so'rovi» bilan qo'shing —
				har bir so'rov shu jadvalda tahrirlash (✎) va o'chirish tugmalari bilan chiqadi.${kun.reja_chiqim.length ? `<div class="bp-note" style="margin-top:8px">Reja bo'yicha chiqim (oylik budjetdan, «Tahrirlash» orqali o'zgaradi): ${kun.reja_chiqim.map((r) => esc(r.nomi) + " " + mln(r.summa)).join(" · ")} mln</div>` : ""}</div>`;
		}
		const chipM = (m) => m === "Majburiy" ? '<span class="bp-chipst c-red">Majburiy</span>'
			: m === "Muddatli" ? '<span class="bp-chipst c-amb">Muddatli</span>'
			: '<span class="bp-chipst c-gray">Suriladigan</span>';
		const chipSt = (r, d1) => r.st === "tolanadi" ? '<span class="bp-chipst c-ok">To\'lanadi</span>'
			: r.st === "qisman" ? `<span class="bp-chipst c-amb">Qisman ${mln(r.tolanadi)} · ${mln(r.qoladi)} → ${d1}</span>`
			: `<span class="bp-chipst c-gray">Surildi → ${d1}</span>`;
		const d1 = kun.d >= (holat.data.kunlar || 31) ? "keyingi oy" : (kun.d + 1) + "-kun";
		return `<table class="bp-table">
			<thead><tr><th>To'lov</th><th style="text-align:left">Muhimlik</th><th>Summa</th><th style="text-align:left">Qaror</th><th></th></tr></thead>
			<tbody>${kun.rows.map((r) => `
				<tr>
					<td class="l"><div style="font-weight:500"><a href="/app/tolov-sorovi/${encodeURIComponent(r.sorov)}">${esc(r.nomi)}</a></div>
						<div class="bp-note">${esc(r.modda || "")}${r.mop ? " · " + esc(r.mop) : ""}${r.asl_kun !== kun.d ? ` · ${r.asl_kun}-kundan surilgan` : ""}</div></td>
					<td class="l">${chipM(r.muhimlik)}</td>
					<td class="num">${mln(r.summa)}</td>
					<td class="l">${chipSt(r, d1)}</td>
					<td style="white-space:nowrap">${frappe.model.can_write("Tolov Sorovi") && !holat.data.oy_yopilgan ? `
						<button class="bp-btn bp-ikon" data-sorov-edit="${esc(r.sorov)}" title="${__("Tahrirlash")}"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M17 3a2.8 2.8 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5L17 3z"/></svg></button>
						<button class="bp-btn bp-ikon" data-sorov-del="${esc(r.sorov)}" data-sorov-nomi="${esc(r.nomi)}" title="${__("O'chirish")}" style="color:#b42318"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M3 6h18M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2m3 0v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/></svg></button>` : ""}
					</td>
				</tr>`).join("")}
			</tbody>
		</table>`;
	}

	function kalendar(sel, bugunKun) {
		const d = holat.data;
		let html = "";
		const lead = (dow(holat.oy, 1) + 6) % 7;
		for (let i = 0; i < lead; i++) html += "<div></div>";
		d.days.forEach((x) => {
			const cls = "bp-day" + (x.fakt ? " past" : "") + (x.d === bugunKun && d.oy_ichida ? " today" : "")
				+ (x.bal < 0 ? " negd" : "") + (x.yakshanba ? " sun" : "") + (x.d === sel ? " sel" : "");
			html += `<button class="${cls}" data-day="${x.d}">
				<div class="n">${x.d} <span class="wd">${x.fakt ? "fakt" : x.d === bugunKun && d.oy_ichida ? "bugun" : x.yakshanba ? "yakshanba" : x.bayram ? "bayram" : ""}</span></div>
				<div class="num bp-i">${x.inc > 0.01e6 ? "+" + mln(x.inc) : ""}</div>
				<div class="num bp-o">${x.paid > 0.01e6 ? "−" + mln(x.paid) : ""}</div>
				<div class="num bp-b ${x.bal < 0 ? "bp-bad" : ""}" style="margin-top:auto">${mln(x.bal)}</div>
			</button>`;
		});
		return html;
	}

	function kunTafsilot(sel) {
		const d = holat.data;
		const x = d.days.find((k) => k.d === sel);
		if (!x) return "";
		let html = `<div style="border:1px solid var(--border-color,#e2e6ea);border-radius:10px;padding:16px 18px;background:var(--subtle-fg,#f8f9fa)">
			<div style="display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:8px">
				<div style="font-size:14px;font-weight:600">${sel}-kun, ${WD[dow(holat.oy, sel)]}${x.fakt ? " · fakt" : ""}</div>
				<div class="bp-note">Kun boshi <b class="num">${mln(x.open)}</b> → kun oxiri <b class="num ${x.bal < 0 ? "bp-bad" : ""}">${mln(x.bal)}</b> mln</div>
			</div>`;
		if (x.inc > 0.01e6) {
			html += `<div style="margin-top:12px"><div class="bp-lbl">Kirim · ${mln(x.inc)} mln</div>`;
			(x.inc_rows || []).forEach((r) => {
				html += `<div style="display:flex;justify-content:space-between;gap:10px;padding:5px 0;border-bottom:1px solid var(--border-color,#eef1f3)"><span>${esc(r.nomi)} <span class="bp-note">${esc(r.mop || "")}</span></span><span class="num bp-i">+${mln(r.summa)}</span></div>`;
			});
			const baza = x.inc - (x.inc_rows || []).reduce((a, r) => a + r.summa, 0);
			if (baza > 0.01e6) html += `<div style="display:flex;justify-content:space-between;padding:5px 0"><span class="bp-note">${x.fakt ? "Kassa fakti" : "Reja bo'yicha kirim prognozi"}</span><span class="num bp-i">+${mln(baza)}</span></div>`;
			html += "</div>";
		}
		if ((x.rows || []).length || (x.reja_chiqim || []).length || x.paid > 0.01e6) {
			html += `<div style="margin-top:12px"><div class="bp-lbl">Chiqim · ${mln(x.paid)} mln</div>`;
			(x.rows || []).forEach((r) => {
				html += `<div style="display:flex;justify-content:space-between;gap:10px;padding:5px 0;border-bottom:1px solid var(--border-color,#eef1f3)">
					<span>${esc(r.nomi)} <span class="bp-note">${esc(r.modda || "")}</span></span>
					<span class="num bp-o">${r.tolanadi > 0.01e6 ? "−" + mln(r.tolanadi) : "0"}${r.qoladi > 0.01e6 ? ` <span class="bp-note">(${mln(r.qoladi)} qoldi)</span>` : ""}</span></div>`;
			});
			(x.reja_chiqim || []).forEach((r) => {
				html += `<div style="display:flex;justify-content:space-between;gap:10px;padding:5px 0;border-bottom:1px solid var(--border-color,#eef1f3)"><span class="bp-note">${esc(r.nomi)} (reja)</span><span class="num bp-o">−${mln(r.summa)}</span></div>`;
			});
			if (x.fakt && x.paid > 0.01e6) html += `<div class="bp-note" style="padding:5px 0">Kassa fakti — tafsilot Kassa ro'yxatida</div>`;
			html += "</div>";
		}
		if (x.inc < 0.01e6 && x.paid < 0.01e6) html += `<div class="bp-empty">Bu kunda hech narsa yo'q</div>`;
		return html + "</div>";
	}

	// --------------------------------------------------------------- hodisalar

	function ulaView() {
		$joy.find("[data-day]").on("click", function () {
			holat.kun = parseInt($(this).attr("data-day"), 10);
			$joy.find("[data-day]").removeClass("sel");
			$(this).addClass("sel");
			$joy.find("[data-day-detail]").html(kunTafsilot(holat.kun));
		});
		$joy.find('[data-act="tasdiqla"]').on("click", tasdiqlaDialog);
		$joy.find("[data-ceo-ok]").on("click", function () {
			frappe.call({
				method: "target_zenit.target_zenit.api.budjet.sorovni_tasdiqla",
				args: { name: $(this).attr("data-ceo-ok") },
				freeze: true,
				callback() {
					frappe.show_alert({ message: __("Tasdiqlandi — navbatga tushdi"), indicator: "green" });
					yukla();
				},
			});
		});
		$joy.find("[data-ceo-rad]").on("click", function () {
			const nom = $(this).attr("data-ceo-rad");
			frappe.prompt(
				{ fieldname: "sabab", label: __("Rad sababi"), fieldtype: "Small Text", reqd: 1 },
				(q) => {
					frappe.call({
						method: "target_zenit.target_zenit.api.budjet.sorovni_rad_et",
						args: { name: nom, sabab: q.sabab },
						freeze: true,
						callback() {
							frappe.show_alert({ message: __("Rad etildi"), indicator: "orange" });
							yukla();
						},
					});
				},
				__("So'rovni rad etish"), __("Rad etish")
			);
		});
		$joy.find("[data-sorov-edit]").on("click", function () {
			const nom = $(this).attr("data-sorov-edit");
			frappe.call({
				method: "frappe.client.get",
				args: { doctype: "Tolov Sorovi", name: nom },
				callback(r) {
					if (r.message) sorovDialog(r.message);
				},
			});
		});
		$joy.find("[data-sorov-del]").on("click", function () {
			const nom = $(this).attr("data-sorov-del");
			const sarlavha = $(this).attr("data-sorov-nomi") || nom;
			frappe.confirm(
				__("«{0}» so'rovi o'chirilsinmi? U navbatdan va kalendardan chiqadi.", [esc(sarlavha)]),
				() => {
					frappe.call({
						method: "frappe.client.delete",
						args: { doctype: "Tolov Sorovi", name: nom },
						freeze: true,
						callback() {
							frappe.show_alert({ message: __("So'rov o'chirildi"), indicator: "orange" });
							yukla();
						},
					});
				}
			);
		});
		$joy.find('[data-act="sorovlar"]').on("click", () => {
			frappe.set_route("List", "Tolov Sorovi", { holat: ["in", ["Navbatda", "Qisman", "Surildi"]] });
		});
		$joy.find('[data-act="taqsimlanmagan"]').on("click", (e) => {
			e.preventDefault();
			taqsimlanmaganDialog();
		});
	}

	function taqsimlanmaganDialog() {
		const t = holat.data.taqsimlanmagan;
		const rows = (t.yozuvlar || []).map((y) => `
			<tr><td class="l">${y.kun}</td><td class="l">${esc(y.tur)}</td>
			<td class="l"><a href="/app/kassa/${encodeURIComponent(y.kassa)}">${esc(y.kim || y.kassa)}</a></td>
			<td class="l">${esc(y.schyot)}</td><td class="num" style="text-align:right">${mln(y.summa)}</td></tr>`).join("");
		const dlg = new frappe.ui.Dialog({
			title: __("Taqsimlanmagan yozuvlar"),
			size: "large",
		});
		dlg.$body.html(`
			<div class="bp-note" style="margin-bottom:10px">Bu Kassa yozuvlari hech bir moddaga bog'lanmagan — modda qoidalarini (schyotlar, kirim turi, kontragent turi) to'ldiring. Oy oxirida bu ro'yxat bo'sh bo'lishi kerak.</div>
			<table class="bp-table"><thead><tr><th style="text-align:left">Kun</th><th style="text-align:left">Tur</th><th style="text-align:left">Kim</th><th style="text-align:left">Schyot / kategoriya</th><th>Summa, mln</th></tr></thead><tbody>${rows}</tbody></table>`);
		dlg.show();
	}

	// ------------------------------------------------------- to'lov so'rovi dialogi

	function sorovDialog(mavjud) {
		// mavjud — tahrirlash rejimi: Tolov Sorovi hujjati (frappe.client.get natijasi)
		const d = holat.data;
		const kun = holat.kun || (d ? Math.min(d.bugun, d.kunlar) : new Date().getDate());
		const sana = mavjud ? mavjud.sana : holat.oy + "-" + String(kun).padStart(2, "0");

		const dlg = new frappe.ui.Dialog({
			title: mavjud ? __("So'rovni tahrirlash — {0}", [mavjud.name]) : __("Yangi to'lov so'rovi"),
			fields: [
				{ fieldname: "transaction_type", label: "Tip operatsii", fieldtype: "Select",
					options: ["Расход", "Приход"], default: (mavjud && mavjud.transaction_type) || "Расход", reqd: 1,
					onchange() { partyTurlariniYukla(dlg); } },
				{ fieldname: "sana", label: "Sana", fieldtype: "Date", default: sana, reqd: 1 },
				{ fieldtype: "Column Break" },
				{ fieldname: "mode_of_payment", label: "Kassa (способ оплаты)", fieldtype: "Link",
					options: "Mode of Payment", reqd: 1, default: (mavjud && mavjud.mode_of_payment) || "" },
				{ fieldname: "summa", label: "Summa (so'm; USD kassada — $)", fieldtype: "Float", reqd: 1,
					default: (mavjud && mavjud.summa) || "",
					description: mavjud && flt(mavjud.tolangan_summa) > 0
						? __("Diqqat: {0} allaqachon to'langan (holat: {1})", [mavjud.tolangan_summa, mavjud.holat]) : "" },
				{ fieldtype: "Section Break" },
				{ fieldname: "party_type", label: "Tip kontragenta", fieldtype: "Select",
					options: ["", "Customer", "Supplier", "Shareholder", "Employee"],
					default: (mavjud && mavjud.party_type) || "", reqd: 1,
					onchange() {
						if (dlg.__toldirilmoqda) return; // tahrir ochilishida tozalamaymiz
						dlg.set_value("party", "");
						dlg.set_value("expense_account", "");
						dlg.refresh();
					} },
				{ fieldname: "party", label: "Kontragent", fieldtype: "Dynamic Link", options: "party_type",
					// dialogda frm yo'q — dynamic link doctype'ni shu orqali oladi
					get_options: () => dlg.get_value("party_type"),
					default: (mavjud && mavjud.party) || "",
					depends_on: "eval:['Customer','Supplier','Shareholder','Employee'].includes(doc.party_type)" },
				{ fieldtype: "Column Break" },
				{ fieldname: "expense_account", label: "Счет расходов", fieldtype: "Link", options: "Account",
					default: (mavjud && mavjud.expense_account) || "",
					depends_on: "eval:doc.transaction_type=='Расход' && doc.party_type && !['Employee','Customer'].includes(doc.party_type)",
					get_query() {
						const pt = dlg.get_value("party_type");
						const filters = { company: frappe.defaults.get_default("company") || "Target Zenit" };
						if (pt && !["Customer", "Supplier", "Shareholder", "Employee"].includes(pt)) {
							filters.expense_group = pt;
						}
						return { query: "target_zenit.target_zenit.doctype.kassa.kassa.get_expense_accounts", filters };
					} },
				{ fieldname: "payment_category", label: "Kirim turi", fieldtype: "Select",
					options: ["O'quv to'lovi", "Kitob", "Forma", "Yotoqxona"],
					default: (mavjud && mavjud.payment_category) || "O'quv to'lovi",
					depends_on: "eval:doc.transaction_type=='Приход' && doc.party_type=='Customer'" },
				{ fieldtype: "Section Break" },
				{ fieldname: "muhimlik", label: "Muhimlik", fieldtype: "Select",
					options: ["Majburiy", "Muddatli", "Suriladigan"],
					default: (mavjud && mavjud.muhimlik) || "Suriladigan",
					description: "Majburiy — zaxiradan ham o'tadi · Muddatli — zaxira saqlanadi, muddati kelsa Majburiy · Suriladigan — pul ortsa",
					depends_on: "eval:doc.transaction_type=='Расход'" },
				{ fieldname: "muddat", label: "Muddat", fieldtype: "Date",
					default: (mavjud && mavjud.muddat) || "",
					depends_on: "eval:doc.muhimlik=='Muddatli' && doc.transaction_type=='Расход'" },
				{ fieldtype: "Column Break" },
				{ fieldname: "qisman_mumkin", label: "Qisman to'lash mumkin", fieldtype: "Check",
					default: mavjud ? mavjud.qisman_mumkin : 1,
					description: "Pul yetmasa — yetgani to'lanadi, qolgani keyingi kunga o'tadi",
					depends_on: "eval:doc.transaction_type=='Расход'" },
				{ fieldname: "izoh", label: "Izoh", fieldtype: "Data",
					default: (mavjud && mavjud.izoh) || "" },
			],
			primary_action_label: mavjud ? __("Saqlash") : __("Qo'shish"),
			primary_action(qiymat) {
				if (mavjud) {
					// tahrirlash: hujjat saqlanadi (validate ishlaydi, modda qayta topiladi)
					frappe.call({
						method: "frappe.client.set_value",
						args: { doctype: "Tolov Sorovi", name: mavjud.name, fieldname: qiymat },
						freeze: true,
						callback() {
							dlg.hide();
							frappe.show_alert({ message: __("So'rov yangilandi"), indicator: "green" });
							yukla();
						},
					});
					return;
				}
				frappe.call({
					method: "frappe.client.insert",
					args: {
						doc: Object.assign(
							{
								doctype: "Tolov Sorovi",
								company: frappe.defaults.get_default("company") || "Target Zenit",
								holat: "Navbatda",
							},
							qiymat
						),
					},
					freeze: true,
					callback() {
						dlg.hide();
						frappe.show_alert({ message: __("So'rov navbatga qo'shildi"), indicator: "green" });
						holat.view = "kunlik";
						yukla();
					},
				});
			},
		});
		dlg.__toldirilmoqda = true;
		dlg.show();
		setTimeout(() => { dlg.__toldirilmoqda = false; }, 400);
		partyTurlariniYukla(dlg);
	}

	function partyTurlariniYukla(dlg) {
		frappe.call({
			method: "target_zenit.target_zenit.doctype.kassa.kassa.get_party_type_options",
			args: { company: frappe.defaults.get_default("company") || "Target Zenit" },
			callback(r) {
				if (!r.message) return;
				let options = r.message;
				if (dlg.get_value("transaction_type") === "Приход") {
					options = options.filter((o) => ["Customer", "Supplier", "Shareholder", "Employee"].includes(o));
				}
				dlg.get_field("party_type").df.options = [""].concat(options);
				dlg.get_field("party_type").refresh();
			},
		});
	}

	// ------------------------------------------------------------ tasdiqlash

	function tasdiqlaDialog() {
		const d = holat.data;
		const bugunKun = Math.min(d.bugun, d.kunlar);
		const bugun = d.days.find((x) => x.d === bugunKun);
		const tolovlar = (bugun && bugun.rows || []).filter((r) => r.tolanadi > 0.009);
		if (!tolovlar.length) {
			frappe.msgprint(__("Bugun to'lanadigan so'rov yo'q"));
			return;
		}
		const jami = tolovlar.reduce((a, r) => a + r.tolanadi, 0);
		const dlg = new frappe.ui.Dialog({
			title: __("Tasdiqlash — Kassa yozuvlari yaratiladi"),
			primary_action_label: __("Tasdiqlash"),
			primary_action() {
				dlg.hide();
				frappe.call({
					method: "target_zenit.target_zenit.api.budjet.tasdiqlash",
					args: { oy: holat.oy, kun: bugunKun },
					freeze: true,
					freeze_message: __("Kassa yozuvlari yaratilmoqda…"),
					callback(r) {
						const y = (r.message && r.message.yaratilgan) || [];
						frappe.show_alert({
							message: __("{0} ta Kassa yozuvi yaratildi va submit qilindi", [y.length]),
							indicator: "green",
						});
						yukla();
					},
				});
			},
		});
		dlg.$body.html(`
			<div class="bp-note" style="margin-bottom:10px">Quyidagi to'lovlardan <b>Kassa</b> yozuvlari yaratiladi va submit qilinadi (Payment Entry / Journal Entry Kassa'ning o'zi chiqaradi). <b style="color:#b42318">Bu qadam qaytarib bo'lmaydi.</b></div>
			<table class="bp-table"><thead><tr><th style="text-align:left">To'lov</th><th style="text-align:left">Kassa</th><th>Summa, mln</th></tr></thead>
			<tbody>${tolovlar.map((r) => `<tr><td class="l">${esc(r.nomi)}${r.st === "qisman" ? ' <span class="bp-chipst c-amb">qisman</span>' : ""}</td><td class="l">${esc(r.mop || "")}</td><td class="num" style="text-align:right">${mln(r.tolanadi)}</td></tr>`).join("")}
			<tr class="sec"><td class="l">Jami</td><td></td><td class="num" style="text-align:right">${mln(jami)}</td></tr></tbody></table>`);
		dlg.show();
	}

	// ----------------------------------------------------------------- start

	if (frappe.route_options && frappe.route_options.oy) {
		holat.oy = frappe.route_options.oy;
		frappe.route_options = null;
	}
	yukla();

	// boshqa sahifadan {oy} bilan qaytilganda qayta yuklash uchun
	wrapper.budjet_paneli_oy = (oy) => {
		if (oy) { holat.oy = oy; holat.kun = null; }
		yukla();
	};
};

frappe.pages["budjet-paneli"].on_page_show = function (wrapper) {
	if (frappe.route_options && frappe.route_options.oy && wrapper.budjet_paneli_oy) {
		const oy = frappe.route_options.oy;
		frappe.route_options = null;
		wrapper.budjet_paneli_oy(oy);
	}
};
