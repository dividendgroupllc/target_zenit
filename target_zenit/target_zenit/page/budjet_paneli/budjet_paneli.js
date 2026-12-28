// Oylik budjet paneli — 5 ko'rinish: reja / reja va fakt / kunlik (to'lov
// kalendari) / kassir (ijro) / yil (12 oylik kalendar). Oy ma'lumoti bitta
// API'dan: target_zenit...api.budjet.get_panel(oy); kassir bo'limi
// kassir_navbati()dan, yillik bo'lim yillik_panel(yil)dan.
// Reja summalari BU YERDA tahrirlanmaydi — "Tahrirlash" Oylik Budjet formasini ochadi.
// Kassir bo'limi uchun umumiy yadro (window.tz_kassir_mount):
// {% include "target_zenit/target_zenit/page/kassir_navbati/kassir_core.js" %}

frappe.pages["budjet-paneli"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Oylik budjet"),
		single_column: true,
	});

	const holat = {
		oy: frappe.datetime.get_today().slice(0, 7),
		view: "fakt", // reja | fakt | kunlik | kassir | yil
		batafsil: false, // reja-fakt: kengaytirilgan ustunlar
		gOchiq: {}, // chiqim guruhlari ochiq/yopiq
		srOchiq: false, // yil: surilganlar bloki ochiqmi
		srG: {}, // yil: surilgan guruhlar ochiq/yopiq
		bnOchiq: {}, // kalendar: bugungi navbat guruhlari ochiq/yopiq
		kun: null, // kalendar tanlangan kun
		data: null,
		yil: null, // moliya yili boshi (serverdan keladi)
		yil_data: null,
		yil_oy: null, // yil ko'rinishida tanlangan oy (YYYY-MM)
	};

	const $joy = $('<div class="bp-wrap"></div>').appendTo(page.main);
	const esc = (s) => frappe.utils.escape_html(String(s == null ? "" : s));
	const WD = ["Ya", "Du", "Se", "Ch", "Pa", "Ju", "Sh"];
	const OYLAR = ["Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun",
		"Iyul", "Avgust", "Sentabr", "Oktabr", "Noyabr", "Dekabr"];
	// DDS kategoriyalari — ko'rsatish tartibi
	const KATLAR = ["Operatsion", "Investitsion", "Moliyaviy"];

	// moddalarni kategoriya bo'yicha guruhlash: [{kat, rows}] (faqat bo'sh bo'lmaganlari)
	// chiqim moddalarining funksional guruhlari (reja va fakt ko'rinishlari baham ko'radi)
	const GURUH = [
		{ nom: "Ish haqi va soliqlar", kodlar: ["X1", "X2", "X3", "X4"] },
		{ nom: "Bino: ijara, kommunal, aloqa", kodlar: ["X5", "X6", "X7", "X8"] },
		{ nom: "Oshxona", kodlar: ["X9"] },
		{ nom: "O'quv jarayoni", kodlar: ["X10"] },
		{ nom: "Marketing va tadbirlar", kodlar: ["X13", "X14"] },
		{ nom: "Xorijiy xodimlar", kodlar: ["X15"] },
		{ nom: "Ma'muriy-xo'jalik", kodlar: ["X11", "X12", "X16", "X17", "X20", "X21", "X22", "X23"] },
		{ nom: "Bank va moliyaviy", kodlar: ["X18", "X19", "M1", "M2", "M4"] },
		{ nom: "Investitsiya", kodlar: ["K1", "K2"] },
	];
	const kodGuruh = {};
	GURUH.forEach((g, i) => g.kodlar.forEach((k) => { kodGuruh[k] = i; }));
	const TABEL_KOD = { X1: 1, X2: 1, X3: 1 }; // reja tabelga bo'ysunadi

	function katGuruhla(rows) {
		return KATLAR
			.map((k) => ({ kat: k, rows: rows.filter((m) => (m.kategoriya || "Operatsion") === k) }))
			.filter((g) => g.rows.length);
	}

	// mln so'mda, 1 kasr, vergul bilan: 1 531,9
	function cint(v) { return parseInt(v, 10) || 0; }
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
		// konvert (zero-based) nazorati: moddaga bog'lanmagan fakt 0 bo'lishi kerak
		const tq = d && d.taqsimlanmagan;
		const tqJami = tq ? (tq.kirim || 0) + (tq.chiqim || 0) : 0;
		const bogChip = tqJami > 0.01e6
			? `<span class="bp-chipst c-red" data-act="bog-fakt" role="button" tabindex="0" style="font-size:12px;padding:4px 10px;cursor:pointer">⛓ Bog'lanmagan fakt: ${mln(tqJami)} mln — bog'lash</span>`
			: "";

		// yil ko'rinishi oyga emas, moliya yiliga bog'langan
		const yilRejim = holat.view === "yil";
		const yd = holat.yil_data;
		const yilChip = yilRejim && yd
			? (yd.yillik
				? `<span class="bp-chip-ok">${esc(yd.yillik.holat)} · ${esc(yd.yillik.name)}</span>`
				: '<span class="bp-chip-draft">Yillik budjet tasdiqlanmagan</span>')
			: "";

		return `
		<div class="bp-head">
			<div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap">
				<h2 class="bp-title">${yilRejim ? esc(yilNomi()) + " — Yillik budjet (oyma-oy)" : esc(oyNomi(holat.oy)) + " — " + (holat.view === "reja" ? "Byudjet (oy rejasi)" : holat.view === "fakt" ? "Reja–Fakt (Budget vs Actuals)" : holat.view === "kunlik" ? "To'lov kalendari" : holat.view === "kassir" ? "Kassir navbati (ijro)" : "Kunlarga joylashtirish (taqsimot)")}</h2>
				${yilRejim ? yilChip : `${holatChip} ${bugunChip} ${qulfChip} ${bogChip}`}
			</div>
			<div class="bp-controls">
				<div class="bp-seg">
					${yilRejim
						? `<button data-yil="-1" title="${__("Oldingi moliya yili")}">‹</button>
						   <button data-yil="0" style="min-width:150px;font-weight:600">${esc(yilNomi())}</button>
						   <button data-yil="1" title="${__("Keyingi moliya yili")}">›</button>`
						: `<button data-oy="-1" title="${__("Oldingi oy")}">‹</button>
						   <button data-oy="0" style="min-width:130px;font-weight:600">${esc(oyNomi(holat.oy))}</button>
						   <button data-oy="1" title="${__("Keyingi oy")}">›</button>`}
				</div>
				<div class="bp-seg" data-views>
					<!-- tartib = ish oqimi: reja → joylash → kalendar → ijro → nazorat → prognoz -->
					<button data-v="yil" class="${yilRejim ? "on" : ""}">Yil</button>
					<button data-v="reja" class="${holat.view === "reja" ? "on" : ""}">Oylik</button>
					<button data-v="kunlik" class="${holat.view === "kunlik" ? "on" : ""}">Kalendar</button>
					<button data-v="kassir" class="${holat.view === "kassir" ? "on" : ""}">Kassir</button>
					<button data-v="fakt" class="${holat.view === "fakt" ? "on" : ""}">Reja–Fakt</button>
				</div>
				${yilRejim
					? (yd && yd.yillik
						? `<button class="bp-btn" data-act="yillik-och">${__("Yillik budjet")}</button>`
						: `<button class="bp-btn" data-act="yillik-yangi">${__("Yillik budjet tuzish")}</button>`)
					: ""}
				${!yilRejim && b && frappe.model.can_write("Oylik Budjet") ? `<button class="bp-btn" data-act="tahrir">${__("Tahrirlash")}</button>` : ""}
				${frappe.model.can_create("Tolov Sorovi") && !(d && d.oy_yopilgan) ? `<button class="bp-btn pri" data-act="sorov">+ ${__("To'lov so'rovi")}</button>` : ""}
			</div>
		</div>`;
	}

	function sarlavhaUla() {
		// joylash tabida saqlanmagan o'zgarish bo'lsa, chiqishdan oldin so'raladi
		const jlHimoya = (otish) => {
			if (holat.view === "joylash" && holat.jl && holat.jl.ozgardi) {
				frappe.confirm(__("Saqlanmagan joylashtirish bekor qilinsinmi?"), otish);
				return;
			}
			otish();
		};
		$joy.find("[data-oy]").on("click", function () {
			const k = parseInt($(this).attr("data-oy"), 10);
			if (!k) return;
			jlHimoya(() => {
				const d = new Date(parseInt(holat.oy.slice(0, 4)), parseInt(holat.oy.slice(5, 7)) - 1 + k, 1);
				holat.oy = d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0");
				holat.kun = null;
				holat.jl = null;
				yukla();
			});
		});
		$joy.find("[data-yil]").on("click", function () {
			const k = parseInt($(this).attr("data-yil"), 10);
			if (!k || holat.yil == null) return;
			holat.yil += k;
			holat.yil_oy = null;
			yilYukla();
		});
		$joy.find("[data-views] button").on("click", function () {
			const v = $(this).attr("data-v");
			jlHimoya(() => {
				holat.view = v;
				holat.jl = null;
				if (v === "yil" && !holat.yil_data) yilYukla();
				else chiz();
			});
		});
		$joy.find('[data-act="yillik-och"]').on("click", () => {
			frappe.set_route("Form", "Yillik Budjet", holat.yil_data.yillik.name);
		});
		$joy.find('[data-act="yillik-yangi"]').on("click", () => {
			frappe.new_doc("Yillik Budjet", { yil: holat.yil });
		});
		$joy.find('[data-act="tahrir"]').on("click", () => {
			frappe.set_route("Form", "Oylik Budjet", holat.data.budjet.name);
		});
		$joy.find('[data-act="bog-fakt"]').on("click", taqsimlanmaganDialog);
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
		// DIQQAT: to'g'ridan-to'g'ri sorovDialog berilsa jQuery event obyektini
		// uzatadi — dialog uni "tahrirlash rejimi" deb o'ylab name'siz saqlaydi
		$joy.find('[data-act="sorov"]').on("click", () => sorovDialog());
	}

	// ------------------------------------------------------------------- chizish

	function chiz() {
		const d = holat.data;
		if (!d) return;
		if (holat.view === "kassir") {
			// ijro bo'limi oyga bog'liq emas (faqat bugun + kechikkanlar),
			// shuning uchun budjet tuzilmagan oyda ham ishlayveradi
			$joy.html(sarlavha() + '<div class="bp-kassir-joy"></div>');
			sarlavhaUla();
			window.tz_kassir_mount($joy.find(".bp-kassir-joy"), { panelda: true });
			return;
		}
		if (holat.view === "yil") {
			$joy.html(sarlavha() + yilView());
			sarlavhaUla();
			yilUla();
			return;
		}
		if (holat.view === "joylash") {
			// tugma olib tashlangan (2026-12-26, Abdulloh): bo'lim panelda ko'rinmaydi,
			// eski saqlangan holatdan kelib qolsa Oylik rejaga qaytariladi
			holat.view = "reja";
			chiz();
			return;
		}
		if (false) {
			if (!holat.jl) jlYangi();
			$joy.html(sarlavha() + jlView());
			sarlavhaUla();
			jlUla();
			return;
		}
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
					<div style="font-size:13px;font-weight:500${m.reja ? "" : ";color:#5f6b76"}">${esc(m.nomi)}${TABEL_KOD[m.katalog] ? ' <span class="bp-chipst c-gray" style="font-size:10px;padding:1px 7px">tabel bo\'yicha</span>' : ""}</div>
					${m.asos ? `<div style="font-size:11px;color:#5f6b76">${esc(m.asos)}</div>` : ""}
					${m.valyuta_summa ? `<div style="font-size:11px;color:#5f6b76">${m.valyuta_summa.toLocaleString("ru-RU")} $ × kurs</div>` : ""}
					${limitFarqi(m)}
					${m.reja ? `<div class="bp-bar" style="margin-top:6px"><div style="width:${Math.min(100, m.reja / mx * 100)}%;background:${rang}"></div></div>` : ""}
				</div>
				<div style="text-align:right">
					<div class="num" style="font-size:14px;font-weight:600${m.reja ? "" : ";color:#5f6b76"}">${m.reja ? mln(m.reja) : "0"}</div>
					${m.otgan_oy_fakt > 0.009e6 ? `<div class="bp-note num" style="font-size:10.5px">o'tgan oy: ${mln(m.otgan_oy_fakt)}</div>` : ""}
				</div>
			</div>`;

		// chiqim: funksional guruhlar (fakt ko'rinishi bilan bir xil, yig'iladigan)
		const chiqimGuruh = (rows, rang, mx) => {
			const bloklar = GURUH.map((g, gi) => ({ gi, nom: g.nom, rows: rows.filter((m) => kodGuruh[m.katalog] === gi) }))
				.filter((x) => x.rows.length);
			const qolgan = rows.filter((m) => kodGuruh[m.katalog] === undefined);
			if (qolgan.length) bloklar.push({ gi: 90, nom: "Boshqa", rows: qolgan });
			return bloklar.map((blok) => {
				const jami = blok.rows.reduce((a, m) => a + m.reja, 0);
				const ochiq = holat.gOchiq[blok.gi] !== undefined ? holat.gOchiq[blok.gi] : false;
				return `<div class="bp-rgrp" data-grp="${blok.gi}" style="display:flex;justify-content:space-between;align-items:baseline;margin-top:12px;padding:7px 2px 5px;border-bottom:2px solid var(--border-color,#e2e6ea);cursor:pointer">
					<span style="font-size:11.5px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:#5f6b76"><span class="bp-chev${ochiq ? " ochiq" : ""}">▸</span>${esc(blok.nom)}<span class="bp-note" style="margin-left:6px;text-transform:none;letter-spacing:0">${blok.rows.length} modda</span></span>
					<span class="num" style="font-size:12.5px;font-weight:700">${mln(jami)}</span>
				</div>` + (ochiq ? blok.rows.map((m) => qator(m, rang, mx)).join("") : "");
			}).join("");
		};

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
			{ l: `Boshlang'ich qoldiq${b.boshlangich_sana ? " · " + b.boshlangich_sana.slice(8, 10) + "." + b.boshlangich_sana.slice(5, 7) : ""}`, v: mln(b.boshlangich_qoldiq),
			  s: (d.zanjir && d.zanjir.qoldiq_ishlatildi) ? `${esc(oyNomi(d.zanjir.oy))} oxiridan surildi` : "Hisobdagi va jarayondagi pul" },
			{ l: "Tushum rejasi", v: mln(b.tushum_jami), rang: "#1366AE", top: "#1366AE", s: tushum.filter((m) => m.reja).length + " modda" },
			{ l: "Chiqim rejasi", v: mln(b.chiqim_jami), rang: "#C2410C", top: "#C2410C", s: chiqim.filter((m) => m.reja).length + " modda" },
			{ l: "Qoldiq · oy oxiri (reja)", v: mln(b.yakuniy_qoldiq), neg: b.yakuniy_qoldiq < 0, s: b.yakuniy_qoldiq < 0 ? `Kamomad: ${mln(-(b.tushum_jami - b.chiqim_jami))} mln yopish kerak` : "Reja bo'yicha yetadi" },
		])}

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
				<div style="margin-top:8px">${chiqimGuruh(chiqim, "#C2410C", maxC)}</div>
			</div>
		</div>
		<div class="bp-card" style="padding:16px 24px;display:flex;flex-wrap:wrap;gap:24px;align-items:center">
			<div style="font-size:13px;font-weight:600">Ma'lumot uchun qarzlar</div>
			<div><span class="bp-lbl">Overdraft qoldig'i</span><div class="num" style="font-size:14px;font-weight:600">${mln(d.qarzlar.overdraft)} mln</div></div>
			<div><span class="bp-lbl">O'quvchilar qarzi</span><div class="num" style="font-size:14px;font-weight:600">${mln((d.qarzlar.oquvchilar_qarzi || 0) * (b.kurs || 1))} mln</div></div>
			<div style="margin-left:auto" class="bp-note">Overdraft oqimi: olindi ${mln(d.overdraft.olindi)} · qaytarildi ${mln(d.overdraft.qaytarildi)} (jamiga kirmaydi)</div>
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
		const V = d.variance || { foiz: 10, summa: 5e6 };

		// --- materiallik: og'ish jiddiymi? (Budjet Sozlamalari chegaralari) ---
		const muhimmi = (m, disp) => {
			if (Math.abs(disp) >= V.summa) return true;
			if (m.reja && Math.abs(disp) / m.reja * 100 >= V.foiz) return true;
			return false;
		};

		// --- bog'lam izohi: oddiy rejimda FAQAT muammo, batafsilda to'liq ---
		const bogIzoh = (m) => {
			if (m.bog_yoq) return `<div class="bp-note" style="margin-top:1px;font-size:10.5px;color:#b42318">⛓ schyotga BOG'LANMAGAN — fakt tushmaydi</div>`;
			if (m.bog_takror) return `<div class="bp-note" style="margin-top:1px;font-size:10.5px;color:#9a5b00">⛓ TAKROR bog'lam (fakt birinchi moddada)</div>`;
			if (!holat.batafsil) return "";
			const bog = m.bog || {};
			let matn = "";
			if (m.turi === "Chiqim") {
				if ((bog.schyotlar || []).length) matn = bog.schyotlar[0] + (bog.schyotlar.length > 1 ? ` +${bog.schyotlar.length - 1}` : "");
				else if (bog.party_turi) matn = "kontragent: " + bog.party_turi;
				else if (bog.kalit) matn = "kalit: " + bog.kalit;
			} else if (bog.kirim_turi) matn = "kirim turi: " + bog.kirim_turi;
			else if (bog.kalit) matn = "kalit: " + bog.kalit;
			return matn ? `<div class="bp-note" style="margin-top:1px;font-size:10.5px;color:#8a949d">⛓ ${esc(matn)}</div>` : "";
		};

		// --- holat belgisi: bitta ustun, bitta javob ---
		const holatV3 = (m, muhim, aMi, disp) => {
			if (m.bog_yoq) return '<span class="bp-chipst c-red">bog\'lam yo\'q</span>';
			if (!m.reja && m.fakt > 0.009e6) return '<span class="bp-chipst c-amb">reja yo\'q</span>';
			if (muhim && aMi) return '<span class="bp-chipst c-red">izoh kerak</span>';
			if (m.holat === "Tez sarflanmoqda") return '<span class="bp-chipst c-amb">tez sur\'at</span>';
			if (m.holat === "Rejadan oshdi") return '<span class="bp-chipst c-amb">oshdi</span>';
			if (m.fakt <= 0.009e6) return `<span class="bp-chipst c-gray">${esc(m.holat && m.holat.startsWith("Kutilmoqda") ? m.holat.replace(/(\d+)$/, "$1-kun") : "boshlanmadi")}</span>`;
			return '<span class="bp-chipst c-ok">✓</span>';
		};

		// --- yashirin qator: fakt qaysi schyot/kassadan (qator bosilganda) ---
		const cols = holat.batafsil ? 6 : 5;
		const kesimQator = (m) => {
			const sch = Object.entries(m.fakt_schyot || {}).sort((a, b) => b[1] - a[1]);
			const mop = Object.entries(m.fakt_mop || {}).sort((a, b) => b[1] - a[1]);
			if (!sch.length && !mop.length) return "";
			const royxat = (juft) => juft.map(([a, s]) =>
				`<div style="display:flex;justify-content:space-between;gap:18px"><span>${esc(a)}</span><b class="num">${mln(s)}</b></div>`).join("");
			return `<tr data-accrow="${esc(m.name)}" hidden><td colspan="${cols}" style="background:var(--subtle-fg,#fafbfc);padding:8px 16px 10px">
				<div style="display:flex;gap:34px;flex-wrap:wrap;font-size:11.5px">
					${sch.length ? `<div style="min-width:220px"><div style="font-weight:700;font-size:10px;text-transform:uppercase;color:#8a949d;margin-bottom:4px">${__("Schyot kesimida")}</div>${royxat(sch)}</div>` : ""}
					${mop.length ? `<div style="min-width:180px"><div style="font-weight:700;font-size:10px;text-transform:uppercase;color:#8a949d;margin-bottom:4px">${__("Kassa kesimida")}</div>${royxat(mop)}</div>` : ""}
				</div></td></tr>`;
		};

		// --- modda qatori ---
		// eski qarzga ketgan to'lov JORIY oy faktiga yozilmaydi (Abdulloh qoidasi):
		// bu oyning fakti = faqat shu oy rejasiga ketgan pul
		const effFakt = (m) => m.fakt - ((holat.data.eski_qarzga || {})[m.nomi] || 0);
		const qator = (m) => {
			const qarzYopildi = (holat.data.eski_qarzga || {})[m.nomi] || 0;
			const faktE = m.fakt - qarzYopildi;
			const disp = faktE - m.reja; // Variance = shu oyga ketgan Actual − Budget
			// shartnomaviy (surilsin) moddada kam to'lov — tejamkorlik EMAS, qarz
			const qarzModda = holat.data.surilsin_map && holat.data.surilsin_map[m.nomi];
			const aMi = m.turi === "Tushum" ? disp < 0 : (disp > 0 || (qarzModda && disp < -0.01e6));
			const muhim = (m.reja ? muhimmi(m, disp) : false) || (qarzModda && disp < -0.01e6);
			const nol = Math.abs(disp) < 0.01e6;
			let farqHtml;
			if (!m.reja) farqHtml = '<span style="color:#8a949d">—</span>';
			else if (nol) farqHtml = '<span style="color:#8a949d">0</span>';
			else {
				const rang = muhim ? (aMi ? "#B42318" : "#17632F") : "#8a949d";
				const vazn = muhim ? 700 : 400;
				const harf = aMi ? "A" : "F";
				const foiz = (Math.round(disp / m.reja * 1000) / 10).toLocaleString("ru-RU");
				farqHtml = `<span style="color:${rang};font-weight:${vazn}">${mlnS(disp)} ${harf}</span><div class="bp-note num" style="font-size:10.5px;color:${rang}">${foiz} %</div>`;
			}
			const mavjudTd = !holat.batafsil ? "" : (m.mavjud == null
				? '<td class="num">—</td>'
				: `<td class="num" style="font-weight:600;color:${m.mavjud < -0.009e6 ? "#B42318" : "#17632F"}">${mln(m.mavjud)}${m.band > 0.01e6 ? `<div class="bp-note" style="font-weight:400">band ${mln(m.band)}</div>` : ""}</td>`);
			const ochiladi = Object.keys(m.fakt_schyot || {}).length;
			return `<tr${ochiladi ? ` data-acc="${esc(m.name)}" style="cursor:pointer"` : ""}>
				<td class="l">${esc(m.nomi)}${bogIzoh(m)}</td>
				<td class="num">${m.reja ? mln(m.reja) : '<span style="color:#B42318">—</span>'}</td>
				<td class="num">${mln(faktE)}${qarzYopildi ? `<div class="bp-note" style="font-size:10px;color:#17632F">+ eski qarzga: ${mln(qarzYopildi)}</div>` : ""}</td>
				<td class="num">${farqHtml}</td>
				${mavjudTd}
				<td class="l">${qarzModda && disp < -0.01e6 ? '<span class="bp-chipst c-red">qarzga o\'tdi</span>' : holatV3(m, muhim, aMi, disp)}</td>
			</tr>${kesimQator(m)}`;
		};

		// --- kategoriya ostki-sarlavhalari ---
		const katQatorlar = (rows) => {
			const guruhlar = katGuruhla(rows);
			if (guruhlar.length <= 1) return rows.map(qator).join("");
			return guruhlar.map((g) => {
				const reja = g.rows.reduce((a, m) => a + m.reja, 0);
				const faktJ = g.rows.reduce((a, m) => a + m.fakt, 0);
				return `<tr><td class="l" style="font-size:11px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:#5f6b76;background:var(--subtle-fg,#fbfbfc)">${esc(g.kat)}</td>
					<td class="num" style="font-size:12px;font-weight:700;background:var(--subtle-fg,#fbfbfc)">${mln(reja)}</td>
					<td class="num" style="font-size:12px;font-weight:700;background:var(--subtle-fg,#fbfbfc)">${mln(faktJ)}</td>
					<td colspan="${cols - 3}" style="background:var(--subtle-fg,#fbfbfc)"></td></tr>`
					+ g.rows.map(qator).join("");
			}).join("");
		};

		// --- taqsimlanmagan (tomonga qarab) ---
		const taqsQator = (tomon) => {
			const t = d.taqsimlanmagan;
			if (!t) return "";
			const s = tomon === "Tushum" ? t.kirim : t.chiqim;
			if (s < 0.01e6) return "";
			return `<tr>
				<td class="l" style="color:#9a5b00">Taqsimlanmagan <a href="#" data-act="taqsimlanmagan">ko'rish</a></td>
				<td class="num">—</td>
				<td class="num" style="color:#9a5b00;font-weight:600">${mln(s)}</td>
				<td></td>${holat.batafsil ? "<td></td>" : ""}
				<td class="l"><span class="bp-chipst c-amb">tekshirish</span></td>
			</tr>`;
		};

		// (GURUH/kodGuruh modul darajasida e'lon qilingan)
		const guruhQatorlar = (rows) => {
			const bloklar = GURUH.map((g, gi) => ({ gi, nom: g.nom, rows: rows.filter((m) => kodGuruh[m.katalog] === gi) }))
				.filter((x) => x.rows.length);
			const qolgan = rows.filter((m) => kodGuruh[m.katalog] === undefined);
			if (qolgan.length) bloklar.push({ gi: 90, nom: "Boshqa", rows: qolgan });
			return bloklar.map((blok) => {
				const EQ = holat.data.eski_qarzga || {};
				const SM = holat.data.surilsin_map || {};
				const reja = blok.rows.reduce((a, m) => a + m.reja, 0);
				// guruh fakti ham EFFEKTIV: eski qarzga ketgani chiqariladi
				const faktJ = blok.rows.reduce((a, m) => a + (m.fakt - (EQ[m.nomi] || 0)), 0);
				const eqJ = blok.rows.reduce((a, m) => a + (EQ[m.nomi] || 0), 0);
				const disp = faktJ - reja;
				const qizil = blok.rows.filter((m) => {
					const fe = m.fakt - (EQ[m.nomi] || 0);
					const dd = fe - m.reja;
					const aMi = m.turi === "Tushum" ? dd < 0 : (dd > 0 || (SM[m.nomi] && dd < -0.01e6));
					const mh = (m.reja && muhimmi(m, dd)) || (SM[m.nomi] && dd < -0.01e6);
					return (mh && aMi) || m.bog_yoq || (!m.reja && fe > 0.009e6);
				}).length;
				const ochiq = holat.gOchiq[blok.gi] !== undefined ? holat.gOchiq[blok.gi] : false;
				const foiz = reja ? Math.round(faktJ / reja * 100) : 0;
				// guruhda shartnomaviy kamomad bo'lsa — bu qarz (qizil, A)
				const guruhQarz = blok.rows.some((m) => SM[m.nomi] && (m.fakt - (EQ[m.nomi] || 0)) < m.reja - 0.01e6);
				const farqR = Math.abs(disp) < 0.01e6 ? "#8a949d" : ((disp > 0 || guruhQarz) ? "#B42318" : "#17632F");
				const harf = disp > 0 ? " A" : (guruhQarz ? " A" : " F");
				return `<tr class="bp-grp" data-grp="${blok.gi}">
					<td class="l"><span class="bp-chev${ochiq ? " ochiq" : ""}">▸</span><b>${esc(blok.nom)}</b><span class="bp-note" style="margin-left:6px">${blok.rows.length}</span>${qizil ? `<span class="bp-chipst c-red" style="margin-left:7px">${qizil}</span>` : ""}</td>
					<td class="num" style="font-weight:700">${mln(reja)}</td>
					<td class="num" style="font-weight:700">${mln(faktJ)}${eqJ > 0.01e6 ? `<div class="bp-note" style="font-size:10px;color:#17632F;font-weight:400">+ eski qarzga: ${mln(eqJ)}</div>` : ""}</td>
					<td class="num" style="font-weight:600;color:${farqR}">${Math.abs(disp) < 0.01e6 ? "0" : mlnS(disp) + harf}</td>
					${holat.batafsil ? "<td></td>" : ""}
					<td class="l"><span class="num" style="font-size:11.5px;font-weight:600">${foiz}%</span></td>
				</tr>` + (ochiq ? blok.rows.map(qator).join("") : "");
			}).join("");
		};

		// --- bitta tomon jadvali (chap: Tushum, o'ng: Chiqim) ---
		const tomonJadval = (tomon) => {
			const rang = tomon === "Tushum" ? "#1366AE" : "#C2410C";
			const rows = d.moddalar.filter((m) => m.turi === tomon);
			const reja = tomon === "Tushum" ? b.tushum_jami : b.chiqim_jami;
			const fakt = tomon === "Tushum" ? d.tushum_fakt : d.chiqim_fakt;
			const foiz = reja ? Math.round(fakt / reja * 1000) / 10 : 0;
			return `<div class="bp-card bp-scroll">
				<div style="display:flex;justify-content:space-between;align-items:baseline;padding:12px 16px 8px;border-bottom:2px solid ${rang}">
					<div style="font-weight:700;letter-spacing:.04em;color:${rang}">${tomon === "Tushum" ? "TUSHUM" : "CHIQIM"}</div>
					<div class="num" style="font-size:12.5px"><b>${mln(fakt)}</b> / ${mln(reja)} mln · <b style="color:${rang}">${foiz.toLocaleString("ru-RU")} %</b></div>
				</div>
				<table class="bp-table">
					<thead><tr><th style="text-align:left">Modda</th><th>Reja</th><th>Fakt</th><th>Farq</th>${holat.batafsil ? "<th>Mavjud</th>" : ""}<th style="text-align:left">Holat</th></tr></thead>
					<tbody>${tomon === "Chiqim" ? guruhQatorlar(rows) : katQatorlar(rows)}${taqsQator(tomon)}${tomon === "Chiqim" ? (() => {
						const eq = Object.values(holat.data.eski_qarzga || {}).reduce((t, v) => t + v, 0);
						return eq > 0.01e6 ? `<tr><td class="l" style="color:#17632F;font-weight:600">↩ O'tgan oylar qarzlari yopildi (FIFO)</td><td class="num">—</td><td class="num" style="font-weight:700;color:#17632F">${mln(eq)}</td><td></td>${holat.batafsil ? "<td></td>" : ""}<td class="l"><span class="bp-chipst c-ok">qarz yopildi</span></td></tr>` : "";
					})() : ""}</tbody>
				</table>
			</div>`;
		};

		const sofReja = b.tushum_jami - b.chiqim_jami;
		const sofFakt = d.tushum_fakt - d.chiqim_fakt;

		const etibor = d.moddalar.filter((m) =>
			["Tez sarflanmoqda", "Rejadan oshdi", "Reja yo'q"].includes(m.holat));

		return `
		<div class="bp-card" style="padding:12px 20px;display:flex;align-items:center;gap:16px;flex-wrap:wrap;margin-bottom:16px">
			<div class="bp-lbl" style="white-space:nowrap">Oy o'tishi</div>
			<div style="flex:1 1 220px;height:10px;border-radius:5px;background:#e9edf0;overflow:hidden"><div style="width:${Math.round(d.oy_otishi)}%;height:100%;background:var(--text-color,#1f272e)"></div></div>
			<div class="num" style="font-size:13px;font-weight:600">${Math.round(d.oy_otishi)} %</div>
			<div class="bp-note" style="flex:1">Fakt ERP Kassa'dan avtomatik · og'ish chegarasi: ${V.foiz}% yoki ${mln(V.summa)} mln</div>
			<button class="bp-btn${holat.batafsil ? " pri" : ""}" data-batafsil style="font-size:12px">${holat.batafsil ? "Oddiy ko'rinish" : "Batafsil"}</button>
		</div>
		${kpi4([
			{ l: "Tushum · fakt / reja", v: `${mln(d.tushum_fakt)} <small>/ ${mln(b.tushum_jami)} mln</small>`, rang: "#1366AE", top: "#1366AE", bar: { w: b.tushum_jami ? d.tushum_fakt / b.tushum_jami * 100 : 0, rang: "#1366AE" }, s: `<b>${b.tushum_jami ? Math.round(d.tushum_fakt / b.tushum_jami * 1000) / 10 : 0} %</b> bajarildi · oy o'tishi ${Math.round(d.oy_otishi)} %` },
			{ l: "Chiqim · fakt / reja", v: `${mln(d.chiqim_fakt)} <small>/ ${mln(b.chiqim_jami)} mln</small>`, rang: "#C2410C", top: "#C2410C", bar: { w: b.chiqim_jami ? d.chiqim_fakt / b.chiqim_jami * 100 : 0, rang: "#C2410C" }, s: `<b>${b.chiqim_jami ? Math.round(d.chiqim_fakt / b.chiqim_jami * 1000) / 10 : 0} %</b> sarflandi · ${mln(d.chiqim_qolgan)} mln qoldi` },
			{ l: "Hozirgi qoldiq", v: mln(d.kpi.hozirgi_qoldiq), s: "Kalendar hisobidan (barcha kassalar)" },
			{ l: "Oy oxiriga prognoz qoldiq", v: mln(prognoz), neg: prognoz < 0, s: `Reja: ${mln(b.yakuniy_qoldiq)} · <b style="color:${farqReja < 0 ? "#B42318" : "#17632F"}">${mlnS(farqReja)} mln ${farqReja < 0 ? "rejadan yomon" : "rejadan yaxshi"}</b>` },
		])}
		<div class="bp-fx">
			${tomonJadval("Tushum")}
			${tomonJadval("Chiqim")}
		</div>
		<div class="bp-card" style="margin-top:16px;padding:12px 20px;display:flex;gap:28px;flex-wrap:wrap;align-items:baseline">
			<div style="font-weight:700">SOF OQIM (Net)</div>
			<div class="num">Reja: <b style="color:${sofReja < 0 ? "#B42318" : "#17632F"}">${mlnS(sofReja)} mln</b></div>
			<div class="num">Fakt: <b style="color:${sofFakt < 0 ? "#B42318" : "#17632F"}">${mlnS(sofFakt)} mln</b></div>
			${holat.batafsil ? `<div class="bp-note" style="flex:1;min-width:260px;text-align:right">${__("Reja = Budget · Fakt = Actual · Farq = Actual − Budget (F foydaga, A zararga) · Mavjud = limit − band − fakt")}</div>` : ""}
		</div>
		<div class="bp-fx" style="margin-top:16px">
			<div class="bp-card bp-pad">
				<div class="bp-h3">E'tibor kerak</div>
				<div style="display:flex;flex-direction:column;gap:12px;margin-top:12px;font-size:13px">
					${etibor.map((m) => `
						<div style="display:flex;gap:10px"><div class="bp-dot" style="background:#B42318"></div>
						<div><div style="font-weight:600">${esc(m.nomi)} — ${m.holat === "Reja yo'q" ? "reja kiritilmagan" : m.foiz != null ? Math.round(m.foiz) + " %" : ""}</div>
						<div class="bp-note" style="margin-top:2px">${m.holat === "Reja yo'q" ? `Fakt ${mln(m.fakt)} mln, budjetga summa qo'yish kerak.` : `Reja ${mln(m.reja)} mln, fakt ${mln(m.fakt)} mln.`}</div></div></div>`).join("")}
					${(d.bog_ogohlar || []).slice(0, 5).map((a) => `
						<div style="display:flex;gap:10px"><div class="bp-dot" style="background:#D97706"></div>
						<div style="font-size:12.5px">${esc(a.matn)}</div></div>`).join("")}
					${(d.alerts || []).filter((a) => a.tur === "katta_tolov").slice(0, 3).map((a) => `
						<div style="display:flex;gap:10px"><div class="bp-dot" style="background:#1366AE"></div>
						<div style="font-weight:500">${esc(a.matn)}</div></div>`).join("")}
					${!etibor.length && !(d.alerts || []).length && !(d.bog_ogohlar || []).length ? '<div class="bp-note">Hammasi rejada.</div>' : ""}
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
		</div>`;
	}

	// ----------------------------------------------------------- 3: kunlik view

	function kunlikView() {
		const d = holat.data;
		const bugunKun = Math.min(d.bugun, d.kunlar);
		const bugun = d.days.find((x) => x.d === bugunKun) || d.days[d.days.length - 1];
		const sel = holat.kun || bugunKun;
		const qizil = d.kpi.birinchi_qizil_kun;

		const z = d.zanjir || {};
		const zanjirBanner = (z.surilgan_n || z.qoldiq_ishlatildi) ? `
			<div class="bp-banner" style="background:#fff4e5;border:1px solid #f0d9b5;margin:0 0 20px">
				<div class="bp-dot" style="background:#9A5B00"></div>
				<div>
					<b style="color:#9a5b00">O'tgan oydan surildi</b>
					<div class="bp-note" style="margin-top:2px">
						${z.surilgan_n ? `${z.surilgan_n} ta to'lanmagan xarajat — jami <b class="num">${mln(z.surilgan_jami)} mln</b> navbat boshida turibdi${z.surilgan_reja > 0.01e6 && z.surilgan_sorov > 0.01e6 ? ` (so'rov ${mln(z.surilgan_sorov)} + bajarilmagan reja ${mln(z.surilgan_reja)})` : z.surilgan_reja > 0.01e6 ? " (o'tgan oy rejasidan bajarilmagani)" : ""}.` : ""}
						${z.qoldiq_ishlatildi ? `Oy boshi qoldiq ${esc(oyNomi(z.oy))} oxiridan olindi: <b class="num">${mln(z.qoldiq)} mln</b> (hujjatda boshlang'ich qoldiq kiritilmagan).` : ""}
					</div>
				</div>
			</div>` : "";

		return `
		${tasdiqBolimi()}
		${zanjirBanner}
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
					<div class="bp-banner ${a.tur === "muddat" ? "amb" : "red"}">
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
					<span><span class="bp-sw" style="background:#fffaf0;border:1px solid #f0d9b5"></span>zaxiradan past</span>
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
				<div class="bp-h3">To'lovlar navbati · ${rows.length} ta so'rov${rows.some((r) => r.tasdiq_holati === "Kutilmoqda") ? ` · <span style="color:#9a5b00">${rows.filter((r) => r.tasdiq_holati === "Kutilmoqda").length} ta tasdiq kutmoqda</span>` : ""}</div>
				<div class="bp-note">${d.ceo_mi ? "Tartibni sudrab o'zgartiring — kassir aynan shu ketma-ketlikda to'laydi (tasdiqlanganini ham surish mumkin)" : "Tartib va tasdiq — CEO vakolatida"}</div>
			</div>
			<div class="bp-scroll"><table class="bp-table">
				<thead><tr>${d.ceo_mi ? '<th title="Navbat tartibi — sudrab yoki strelkalar bilan">⇅</th>' : ""}<th style="text-align:left">Sana</th><th style="text-align:left">To'lov</th><th>Summa</th><th style="text-align:left">Holat</th>${d.ceo_mi ? "<th></th>" : ""}</tr></thead>
				<tbody data-tartib-royxat>${rows.map((s, si) => `
					<tr data-sorov="${esc(s.name)}"${d.ceo_mi ? ' draggable="true"' : ""}>
						${d.ceo_mi ? `<td style="white-space:nowrap;width:1%" class="bp-drag">
							<span style="cursor:grab;color:#9aa4ae" title="Sudrab joyini o'zgartiring">⠿</span>
							<button class="bp-mini" data-up title="Tepaga">↑</button><button class="bp-mini" data-down title="Pastga">↓</button>
							${cint(s.tartib) > 0 ? `<span class="bp-chipst c-gray" style="margin-left:4px" title="CEO qo'lda tartiblagan">${si + 1}</span>` : ""}
						</td>` : ""}
						<td class="l num">${esc((s.sana || "").slice(5))}</td>
						<td class="l"><div style="font-weight:500"><a href="/app/tolov-sorovi/${encodeURIComponent(s.name)}">${esc(s.izoh || s.budjet_moddasi || s.party || s.expense_account || s.name)}</a></div>
							<div class="bp-note">${esc(s.budjet_moddasi || "")}${s.tadbir ? ` · <a href="/app/tadbir/${encodeURIComponent(s.tadbir)}">tadbir ${esc(s.tadbir)}</a>` : ""}${s.transaction_type === "Приход" ? " · kirim" : ""}</div>
							${d.ceo_mi ? `<div class="bp-muhseg" data-sorov="${esc(s.name)}" style="margin-top:4px">
								${["Majburiy", "Muddatli", "Suriladigan"].map((m) => `<button data-muh="${m}" class="${(s.muhimlik || "Muddatli") === m ? "on" : ""}" title="${m === "Majburiy" ? "Tepaga chiqarish — birinchi to'lanadi" : m === "Muddatli" ? "O'rtacha — zaxira saqlangan holda" : "Pul ortsa to'lanadi"}">${m}</button>`).join("")}
							</div>` : `<div class="bp-note">${s.muhimlik ? esc(s.muhimlik) : ""}</div>`}</td>
						<td class="num">${mln(s.summa)}</td>
						<td class="l">${s.tasdiq_holati === "Rad etildi"
							? `<span class="bp-chipst c-red">Rad etildi</span>${s.rad_sababi ? `<div class="bp-note">${esc(s.rad_sababi)}</div>` : ""}`
							: s.tasdiq_holati === "Tasdiqlandi"
							? '<span class="bp-chipst c-ok">Tasdiqlangan · navbatda</span>'
							: '<span class="bp-chipst c-amb">Kutilmoqda</span>'}</td>
						${d.ceo_mi ? `<td style="white-space:nowrap">${s.tasdiq_holati === "Tasdiqlandi" ? "" : `
							<button class="bp-btn ok" style="min-height:28px;padding:0 10px;font-size:12px" data-ceo-ok="${esc(s.name)}">${__("Tasdiqlash")}</button>
							<button class="bp-btn" style="min-height:28px;padding:0 10px;font-size:12px;color:#b42318" data-ceo-rad="${esc(s.name)}">${__("Rad")}</button>`}
						</td>` : ""}
					</tr>`).join("")}
				</tbody>
			</table></div>
		</div>`;
	}

	// --------------------------------------------- 6: yil view (12 oy kalendar)
	// Kunlik kalendarning oylik darajadagi aynisi: har katak — bitta oy
	// (kirim / chiqim / oy oxiri qoldiq). Qoldiq keyingi oyga O'TADI, oy
	// oxirida to'lanmay qolgan xarajat ham keyingi oy navbatiga suriladi.
	// Ekran faqat o'qiydi: o'zgarish To'lov So'rovi / Oylik Budjet / Virement
	// orqali kiritiladi, bu yerda oyma-oy natijasi ko'rinadi.

	function yilNomi() {
		if (holat.yil == null) return "Moliya yili";
		const d = holat.yil_data;
		if (d && d.davr && d.davr.slice(0, 4) !== d.davr.slice(-7, -3)) {
			return `${holat.yil}/${String(holat.yil + 1).slice(2)} moliya yili`;
		}
		return `${holat.yil} yil`;
	}

	function yilYukla() {
		holat.yil_data = null;
		$joy.html(sarlavha() + `<div class="bp-card bp-empty">${__("12 oylik ko'rinish hisoblanmoqda…")}</div>`);
		frappe.call({
			method: "target_zenit.target_zenit.api.budjet.yillik_panel",
			args: { yil: holat.yil },
			callback(r) {
				holat.yil_data = r.message || null;
				if (holat.yil_data) {
					holat.yil = holat.yil_data.yil;
					if (!holat.yil_oy || !holat.yil_data.oylar.some((x) => x.oy === holat.yil_oy)) {
						const joriy = holat.yil_data.oylar.find((x) => x.holat === "joriy");
						holat.yil_oy = (joriy || holat.yil_data.oylar[0]).oy;
					}
				}
				if (holat.view === "yil") chiz();
			},
		});
	}

	function yilView() {
		const y = holat.yil_data;
		if (!y) return `<div class="bp-card bp-empty">${__("12 oylik ko'rinish hisoblanmoqda…")}</div>`;
		const j = y.jami;
		const qizil = j.qizil_oy ? y.oylar.find((x) => x.oy === j.qizil_oy) : null;

		return `
		${kpi4([
			{ l: "Yillik chiqim rejasi", v: mln(j.reja_chiqim), rang: "#C2410C", top: "#C2410C",
			  s: y.yillik ? `${esc(y.yillik.name)} · kurs ${(y.yillik.kurs || 0).toLocaleString("ru-RU")}` : "Yillik budjet yo'q — oylik rejalardan yig'ildi" },
			{ l: "Yillik kirim rejasi", v: mln(j.reja_kirim), rang: "#1366AE", top: "#1366AE",
			  s: `Fakt + prognoz: ${mln(j.kirim)} mln` },
			{ l: "Yil oxiri qoldiq", v: mln(j.yil_oxiri), neg: j.yil_oxiri < 0,
			  s: j.yil_oxiri < 0 ? "12 oy zanjirida pul yetmaydi" : "Oylar zanjiri bo'yicha" },
			qizil
				? { l: "Birinchi minus oy", v: qizil.nomi, neg: true, noUnit: true,
					s: `${mln(qizil.qoldiq)} mln — shu oyda kassa uziladi` }
				: { l: "Kutilmagan xarajatlar", v: String(j.kutilmagan_n), noUnit: true,
					s: `Rejada yo'q edi · bekor qilingan so'rovlar: ${j.bekor_n} ta` },
		])}
		<div class="bp-card bp-pad" style="margin-bottom:20px">
			<div style="display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:8px">
				<div class="bp-h3">${esc(y.davr)} — 12 oy kalendari</div>
				<div class="bp-legend">
					<span><span class="bp-sw" style="background:#f3f5f7;border:1px solid #d5dbe0"></span>fakt</span>
					<span><span class="bp-sw" style="background:#fff;border:1px solid #d5dbe0"></span>reja</span>
					<span><span class="bp-sw" style="background:#fffaf0;border:1px solid #f0d9b5"></span>zaxiradan past</span>
					<span><span class="bp-sw" style="background:#fff1ef;border:1px solid #f3c9c0"></span>pul yetmaydi</span>
					<span>katakda: kirim / chiqim / oy oxiri qoldiq, mln</span>
				</div>
			</div>
			<div class="bp-cal12" style="margin-top:14px">${yilKalendar()}</div>
			<div style="margin-top:16px">${yilOyTafsilot()}</div>
			<div class="bp-note" style="margin-top:12px">${__("Oyni bossangiz tafsiloti ochiladi. Qoldiq avtomat keyingi oyga o'tadi; oy oxirida pul yetmay to'lanmay qolgan xarajat ham keyingi oy navbatining boshiga suriladi.")}</div>
		</div>
		${yilJadval()}`;
	}

	function yilKalendar() {
		return holat.yil_data.oylar.map((x) => {
			const zax = (holat.data && holat.data.budjet && holat.data.budjet.zaxira) || 15e6;
			const cls = "bp-mon" + (x.holat === "fakt" ? " past" : "") + (x.holat === "joriy" ? " today" : "")
				+ (x.qoldiq < -0.009 ? " negd" : (x.qoldiq < zax ? " zax" : "")) + (x.oy === holat.yil_oy ? " sel" : "");
			const belgi = x.holat === "fakt" ? "fakt" : x.holat === "joriy" ? "joriy oy"
				: x.manba === "budjet" ? "oylik reja" : x.manba === "limit" ? "yillik limit" : "reja yo'q";
			return `<button class="${cls}" data-ym="${esc(x.oy)}">
				<div class="n">${esc(x.nomi)} <span class="wd">${belgi}</span></div>
				<div class="num bp-i">${x.kirim > 0.01e6 ? "+" + mln(x.kirim) : ""}</div>
				<div class="num bp-o">${x.chiqim > 0.01e6 ? "−" + mln(x.chiqim) : ""}</div>
				${x.surilgan_kirdi_jami > 0.01e6 ? `<div class="bp-note" style="font-size:10px;color:#9a5b00">↳ o'tgan oydan ${mln(x.surilgan_kirdi_jami)}</div>` : ""}
				${x.surilgan_chiqdi_jami > 0.01e6 ? `<div class="bp-note" style="font-size:10px;color:#9a5b00">⤳ keyingi oyga ${mln(x.surilgan_chiqdi_jami)}</div>` : ""}
				<div class="num bp-b ${x.qoldiq < 0 ? "bp-bad" : ""}" style="margin-top:auto">${mln(x.qoldiq)}</div>
			</button>`;
		}).join("");
	}

	function yilOyTafsilot() {
		const y = holat.yil_data;
		const i = y.oylar.findIndex((x) => x.oy === holat.yil_oy);
		if (i < 0) return "";
		const x = y.oylar[i];
		const sof = x.kirim - x.chiqim;

		const nav = `<div style="display:flex;gap:8px;align-items:center;justify-content:center;margin-bottom:12px">
			${i > 0 ? `<button class="bp-btn" data-ym-nav="${esc(y.oylar[i - 1].oy)}">‹ ${esc(y.oylar[i - 1].nomi)}</button>` : ""}
			<span class="bp-chipdate" style="font-size:13px;padding:6px 14px">${esc(x.nomi)} ${esc(x.oy.slice(0, 4))}${x.holat === "fakt" ? " · fakt" : x.holat === "joriy" ? " · joriy oy" : " · reja"}</span>
			${i < y.oylar.length - 1 ? `<button class="bp-btn" data-ym-nav="${esc(y.oylar[i + 1].oy)}">${esc(y.oylar[i + 1].nomi)} ›</button>` : ""}
		</div>`;

		const kpi = `<div class="bp-card" style="overflow:hidden;margin-bottom:14px">
			<div style="display:grid;grid-template-columns:repeat(5,minmax(0,1fr))">
				${[["Oy boshi qoldiq", mln(x.ochilish), "", x.surilgan_kirdi_jami > 0.01e6 ? `+ surilgan xarajat ${mln(x.surilgan_kirdi_jami)}` : ""],
				   ["Kirim", "+" + mln(x.kirim), "#1366AE", `reja ${mln(x.reja_kirim)}`],
				   ["Chiqim", "−" + mln(x.chiqim), "#C2410C", `reja ${mln(x.reja_chiqim)}`],
				   ["Keyingi oyga suriladi", mln(x.surilgan_chiqdi_jami), x.surilgan_chiqdi_jami > 0.01e6 ? "#9A5B00" : "",
					x.surilgan_chiqdi_n ? `${x.surilgan_chiqdi_n} ta to'lov` : "hammasi to'lanadi"],
				   ["Oy oxiri qoldiq", mln(x.qoldiq), x.qoldiq < 0 ? "#B42318" : "", `sof oqim ${mlnS(sof)}`]]
				.map(([l, v, c, sub], k) => `
				<div style="padding:13px 16px;${k < 4 ? "border-right:1px solid var(--border-color,#eef1f3);" : ""}${k === 3 && x.surilgan_chiqdi_jami > 0.01e6 ? "background:#fff4e5;" : ""}">
					<div style="font-size:11px;color:#5f6b76">${l}</div>
					<div class="num" style="font-size:19px;font-weight:700;margin-top:2px${c ? ";color:" + c : ""}">${v}</div>
					${sub ? `<div style="font-size:10.5px;color:#8a949d;margin-top:1px">${sub}</div>` : ""}
				</div>`).join("")}
			</div>
		</div>`;

		// o'zgarishlar: surilgan / kutilmagan / oshgan / bajarilmagan / bekor / virement
		const blok = (sarlavha, rang, rows) => rows.length ? `
			<div style="margin-bottom:14px">
				<div style="font-size:11px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:${rang};margin-bottom:6px">${sarlavha} · ${rows.length}</div>
				<div style="display:flex;flex-direction:column;gap:5px">${rows.map((r) => `
					<div style="display:flex;justify-content:space-between;gap:16px;font-size:12.5px;border-bottom:1px solid var(--border-color,#f1f3f5);padding-bottom:4px">
						<span>${r.l}</span><b class="num" style="color:${rang};white-space:nowrap">${r.v}</b>
					</div>`).join("")}</div>
			</div>` : "";

		// surilganlar: JAMI -> guruhlar -> elementlar (uch qavatli akkordeon)
		const surilganY = () => {
			const items = x.surilgan_kirdi || [];
			if (!items.length) return "";
			const jami = items.reduce((t, r) => t + r.summa, 0);
			const mk = holat.yil_data.modda_kod || {};
			const guruhlar = GURUH.map((g, gi) => ({ gi, nom: g.nom, rows: items.filter((r) => kodGuruh[mk[r.modda]] === gi) }))
				.filter((g) => g.rows.length);
			const qolgan = items.filter((r) => kodGuruh[mk[r.modda]] === undefined);
			if (qolgan.length) guruhlar.push({ gi: 90, nom: "Boshqa", rows: qolgan });
			const ichki = guruhlar.map((g) => {
				const gs = g.rows.reduce((t, r) => t + r.summa, 0);
				const ochiq = !!holat.srG[g.gi];
				const jam = {};
				g.rows.forEach((r) => {
					const kk = (r.modda || r.nomi) + "|" + r.tur;
					if (!jam[kk]) jam[kk] = { nomi: r.modda || r.nomi, tur: r.tur, summa: 0, oylar: {} };
					jam[kk].summa += r.summa;
					if (r.otgan_oy) jam[kk].oylar[r.otgan_oy] = 1;
				});
				const jqat = Object.values(jam);
				return `<div data-srg="${g.gi}" style="display:flex;justify-content:space-between;gap:12px;font-size:12.5px;padding:6px 2px;border-bottom:1px solid var(--border-color,#f1f3f5);cursor:pointer">
					<span><span class="bp-chev${ochiq ? " ochiq" : ""}">▸</span><b>${esc(g.nom)}</b> <span class="bp-note">${g.rows.length} ta</span></span>
					<b class="num" style="color:#9A5B00;white-space:nowrap">${mln(gs)}</b>
				</div>` + (ochiq ? jqat.map((r) => `
					<div style="display:flex;justify-content:space-between;gap:12px;font-size:12px;padding:4px 2px 4px 26px;border-bottom:1px dashed var(--border-color,#f4f6f8)">
						<span>${esc(r.nomi)}${Object.keys(r.oylar).length > 1 ? ` <span class="bp-note">· ${Object.keys(r.oylar).length} oy</span>` : ""}${r.tur === "reja" ? ' <span class="bp-chipst c-gray">reja</span>' : ' <span class="bp-chipst" style="background:#e8f1fa;color:#1366ae">so&#39;rov</span>'}</span>
						<span class="num" style="white-space:nowrap">${mln(r.summa)}</span>
					</div>`).join("") : "");
			}).join("");
			return `<div style="margin-bottom:14px">
				<div data-sr style="display:flex;justify-content:space-between;gap:12px;cursor:pointer;padding:6px 2px;border-bottom:2px solid #e9d9b8">
					<span style="font-size:11px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:#9A5B00"><span class="bp-chev${holat.srOchiq ? " ochiq" : ""}">▸</span>O'tgan oydan surilgan · ${items.length} ta</span>
					<b class="num" style="color:#9A5B00">${mln(jami)}</b>
				</div>
				${holat.srOchiq ? `<div style="margin-top:4px">${ichki}</div>` : ""}
			</div>`;
		};
		const ozgarishlar =
			surilganY()
			+ blok("Kutilmagan — rejada yo'q edi", "#B42318", x.kutilmagan.map((m) => ({
				l: esc(m.nomi), v: mln(m.fakt),
			})).concat(x.boglanmagan_chiqim > 0.01e6
				? [{ l: "Moddaga bog'lanmagan chiqim", v: mln(x.boglanmagan_chiqim) }] : []))
			+ blok("Rejadan oshdi", "#B42318", x.oshgan.map((m) => ({
				l: `${esc(m.nomi)} <span class="bp-note">(reja ${mln(m.reja)})</span>`, v: "+" + mln(m.oshdi),
			})))
			+ blok("Bajarilmadi — reja bor edi, pul ketmadi", "#5F6B76", x.bajarilmagan.map((m) => ({
				l: esc(m.nomi), v: mln(m.reja),
			})))
			+ blok("Bekor qilingan to'lov so'rovlari", "#5F6B76", x.bekor.map((r) => ({
				l: `<a href="/app/tolov-sorovi/${encodeURIComponent(r.name)}">${esc(r.nomi)}</a> <span class="bp-note">${esc(r.sana.slice(5))}</span>`,
				v: mln(r.summa),
			})))
			+ blok("Virement — moddadan moddaga ko'chirildi", "#1366AE", x.virement.map((v) => ({
				l: `<a href="/app/virement/${encodeURIComponent(v.name)}">${esc(v.manba)} → ${esc(v.maqsad)}</a>${v.sabab ? ` <span class="bp-note">${esc(v.sabab)}</span>` : ""}`,
				v: mln(v.summa),
			})));

		const eqY = x.eski_qarzga || {};
		const smY = (holat.yil_data && holat.yil_data.surilsin_map) || {};
		const moddaQator = (m) => {
			const fe = m.fakt - (eqY[m.nomi] || 0);
			const farq = m.reja - fe;
			const qarz = smY[m.nomi] && fe < m.reja - 0.01e6;
			const yomon = m.turi === "Tushum" ? farq > 0 : (farq < 0 || qarz);
			return `<tr>
				<td class="l">${esc(m.nomi)}${m.reja < 0.009 && fe > 0.009 ? ' <span class="bp-chipst c-red">rejada yo\'q</span>' : ""}${qarz ? ' <span class="bp-chipst c-red">qarzga o\'tdi</span>' : ""}</td>
				<td class="num">${m.reja ? mln(m.reja) : "—"}</td>
				<td class="num">${mln(fe)}${eqY[m.nomi] ? `<div class="bp-note" style="font-size:10px;color:#17632F">+ eski qarzga: ${mln(eqY[m.nomi])}</div>` : ""}</td>
				<td class="num" style="color:${m.reja ? (yomon ? "#B42318" : "#17632F") : "inherit"}">${m.reja ? mln(farq) : "—"}</td>
			</tr>`;
		};
		const tushum = x.moddalar.filter((m) => m.turi === "Tushum");
		const chiqim = x.moddalar.filter((m) => m.turi === "Chiqim");
		// tushum chapda, chiqim o'ngda — Reja-Fakt ekrani bilan bir xil til
		const tomonCard = (tomon, rows, reja, fakt, renderer) => {
			const rang = tomon === "Tushum" ? "#1366AE" : "#C2410C";
			return `<div class="bp-card bp-scroll">
				<div style="display:flex;justify-content:space-between;align-items:baseline;padding:11px 16px 8px;border-bottom:2px solid ${rang}">
					<div style="font-weight:700;letter-spacing:.04em;color:${rang}">${tomon === "Tushum" ? "TUSHUM" : "CHIQIM"}</div>
					<div class="num" style="font-size:12px"><b>${mln(fakt)}</b> / ${mln(reja)} mln</div>
				</div>
				<table class="bp-table">
					<thead><tr><th style="text-align:left">Modda</th><th>Reja${x.manba === "limit" ? " (limit)" : ""}</th><th>Fakt</th><th>Farq</th></tr></thead>
					<tbody>${renderer ? renderer(rows) : rows.map(moddaQator).join("")}</tbody>
				</table>
			</div>`;
		};
		// chiqim — boshqa ekranlar bilan bir xil 9 guruh (ochish-yopish xotirasi umumiy)
		const guruhChiqimY = (rows) => {
			const bloklar = GURUH.map((g, gi) => ({ gi, nom: g.nom, rows: rows.filter((m) => kodGuruh[m.katalog] === gi) }))
				.filter((b) => b.rows.length);
			const qolgan = rows.filter((m) => kodGuruh[m.katalog] === undefined);
			if (qolgan.length) bloklar.push({ gi: 90, nom: "Boshqa", rows: qolgan });
			return bloklar.map((blok) => {
				const reja = blok.rows.reduce((t, m) => t + m.reja, 0);
				const faktJ = blok.rows.reduce((t, m) => t + (m.fakt - (eqY[m.nomi] || 0)), 0);
				const muammo = blok.rows.filter((m) => {
					const fe = m.fakt - (eqY[m.nomi] || 0);
					return (m.reja && fe > m.reja + 0.009e6) || (!m.reja && fe > 0.009e6) || (smY[m.nomi] && fe < m.reja - 0.01e6);
				}).length;
				const ochiq = holat.gOchiq[blok.gi] !== undefined ? holat.gOchiq[blok.gi] : false;
				return `<tr class="bp-grp" data-grp="${blok.gi}">
					<td class="l"><span class="bp-chev${ochiq ? " ochiq" : ""}">▸</span><b>${esc(blok.nom)}</b><span class="bp-note" style="margin-left:6px">${blok.rows.length}</span>${muammo ? `<span class="bp-chipst c-red" style="margin-left:7px">${muammo}</span>` : ""}</td>
					<td class="num" style="font-weight:700">${mln(reja)}</td>
					<td class="num" style="font-weight:700">${mln(faktJ)}</td>
					<td class="num" style="font-weight:600;color:${reja - faktJ < 0 ? "#B42318" : "#17632F"}">${reja ? mln(reja - faktJ) : ""}</td>
				</tr>` + (ochiq ? blok.rows.map(moddaQator).join("") : "");
			}).join("");
		};
		const jadval = x.moddalar.length ? `
			<div class="bp-fx" style="margin-bottom:16px">
				${tomonCard("Tushum", tushum, x.reja_kirim, x.fakt_kirim)}
				${tomonCard("Chiqim", chiqim, x.reja_chiqim, x.fakt_chiqim, guruhChiqimY)}
			</div>`
			: `<div class="bp-card bp-pad bp-note" style="margin-bottom:16px">${__("Bu oyga reja yo'q — faqat fakt ko'rsatilgan. Yillik budjet tasdiqlansa yoki oylik reja tuzilsa, reja ustuni to'ladi.")}</div>`;

		return `${nav}${kpi}
		${jadval}
		<div class="bp-g2m" style="grid-template-columns:1fr">
			<div class="bp-card bp-pad">
				<div class="bp-h3" style="margin-bottom:12px">Oy davomidagi o'zgarishlar</div>
				${ozgarishlar || `<div class="bp-note">${__("Bu oyda rejadan chetlanish yo'q.")}</div>`}
				<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:14px;border-top:1px solid var(--border-color,#eef1f3);padding-top:12px">
					<button class="bp-btn" data-ym-och="${esc(x.oy)}">${__("Oylik panelda ochish")}</button>
					${frappe.model.can_create("Tolov Sorovi") ? `<button class="bp-btn pri" data-yil-sorov>+ ${__("To'lov so'rovi")}</button>` : ""}
				</div>
			</div>
		</div>`;
	}

	function yilJadval() {
		const y = holat.yil_data;
		return `<div class="bp-card bp-scroll" style="margin-bottom:20px">
			<table class="bp-table">
				<thead><tr><th style="text-align:left">Oy</th><th>Oy boshi</th><th>Kirim</th><th>Chiqim</th><th>Sof oqim</th><th>Surilgan</th><th>Oy oxiri qoldiq</th><th style="text-align:left">Reja manbasi</th></tr></thead>
				<tbody>${y.oylar.map((x) => `
					<tr${x.qoldiq < 0 ? ' style="background:#fff4f2"' : ""}${x.oy === holat.yil_oy ? ' class="sec"' : ""}>
						<td class="l"><a href="#" data-ym-nav="${esc(x.oy)}">${esc(x.nomi)}</a></td>
						<td class="num">${mln(x.ochilish)}</td>
						<td class="num" style="color:#1366AE">${x.kirim > 0.01e6 ? "+" + mln(x.kirim) : "0"}</td>
						<td class="num" style="color:#C2410C">${x.chiqim > 0.01e6 ? "−" + mln(x.chiqim) : "0"}</td>
						<td class="num" style="color:${x.kirim - x.chiqim < 0 ? "#B42318" : "#17632F"}">${mlnS(x.kirim - x.chiqim)}</td>
						<td class="num" style="color:${x.surilgan_chiqdi_jami > 0.01e6 ? "#9A5B00" : "inherit"}">${x.surilgan_chiqdi_jami > 0.01e6 ? mln(x.surilgan_chiqdi_jami) : "—"}</td>
						<td class="num" style="font-weight:700;color:${x.qoldiq < 0 ? "#B42318" : "inherit"}">${mln(x.qoldiq)}</td>
						<td class="l bp-note">${x.manba === "budjet" ? "Oylik budjet" : x.manba === "limit" ? "Yillik oy limiti" : "reja yo'q"}</td>
					</tr>`).join("")}
				</tbody>
			</table>
			<div style="padding:9px 16px;border-top:1px solid var(--border-color,#eef1f3);font-size:11.5px;color:#8a949d">
				${__("Oy oxiri qoldiq keyingi oyning «oy boshi» ustuniga o'tadi. «Surilgan» — oy oxirida pul yetmay to'lanmay qolgan va keyingi oy navbatiga o'tgan xarajat.")}
			</div>
		</div>`;
	}

	function yilUla() {
		$joy.find("[data-sr]").on("click", function () {
			holat.srOchiq = !holat.srOchiq;
			chiz();
		});
		$joy.find("[data-srg]").on("click", function (e) {
			e.stopPropagation();
			const g = $(this).attr("data-srg");
			holat.srG[g] = !holat.srG[g];
			chiz();
		});
		$joy.find(".bp-grp[data-grp]").on("click", function (e) {
			if ($(e.target).closest("a").length) return;
			holat.gOchiq[$(this).attr("data-grp")] = !$(this).find(".bp-chev").hasClass("ochiq");
			chiz();
		});
		$joy.find("[data-bn-grp]").on("click", function (e) {
			if ($(e.target).closest("a,button").length) return;
			const g = $(this).attr("data-bn-grp");
			holat.bnOchiq[g] = !holat.bnOchiq[g];
			chiz();
		});
		$joy.find("[data-ym]").on("click", function () {
			holat.yil_oy = $(this).attr("data-ym");
			chiz();
		});
		$joy.find("[data-ym-nav]").on("click", function (e) {
			e.preventDefault();
			holat.yil_oy = $(this).attr("data-ym-nav");
			chiz();
		});
		$joy.find("[data-ym-och]").on("click", function () {
			holat.oy = $(this).attr("data-ym-och");
			holat.view = "fakt";
			holat.kun = null;
			yukla();
		});
		$joy.find("[data-yil-sorov]").on("click", () => sorovDialog());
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
		// modda nomi -> kod (guruhlash uchun) — oylik hujjat qatorlaridan
		const nomiKod = {};
		(holat.data.moddalar || []).forEach((m) => { nomiKod[m.nomi] = m.katalog; });
		const qatorHtml = (r) => `
				<tr${r.tur === "reja" ? ' style="background:var(--subtle-fg,#fafbfc)"' : ""}>
					<td class="l"><div style="font-weight:500">${r.sorov ? `<a href="/app/tolov-sorovi/${encodeURIComponent(r.sorov)}">${esc(r.nomi)}</a>` : esc(r.nomi)}
						${r.tur === "reja" ? '<span class="bp-chipst c-gray" style="margin-left:5px">Reja</span>' : '<span class="bp-chipst" style="margin-left:5px;background:#e8f1fa;color:#1366ae">So\'rov</span>'}</div>
						<div class="bp-note">${esc(r.modda || "")}${r.mop ? " · " + esc(r.mop) : ""}${r.otgan_oy ? ` · <b style="color:#9a5b00">${esc(oyNomi(r.otgan_oy))}dan surilgan</b>` : r.asl_kun !== kun.d ? ` · ${r.asl_kun}-kundan surilgan` : ""}</div></td>
					<td class="l">${chipM(r.muhimlik)}</td>
					<td class="num">${mln(r.summa)}</td>
					<td class="l">${chipSt(r, d1)}</td>
					<td style="white-space:nowrap">${r.sorov && frappe.model.can_write("Tolov Sorovi") && !holat.data.oy_yopilgan ? `
						<button class="bp-btn bp-ikon" data-sorov-edit="${esc(r.sorov)}" title="${__("Tahrirlash")}"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M17 3a2.8 2.8 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5L17 3z"/></svg></button>
						<button class="bp-btn bp-ikon" data-sorov-del="${esc(r.sorov)}" data-sorov-nomi="${esc(r.nomi)}" title="${__("O'chirish")}" style="color:#b42318"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M3 6h18M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2m3 0v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/></svg></button>` : ""}
					</td>
				</tr>`;
		// 9 guruhga yig'ish — default yopiq, bosilsa ochiladi (ro'yxat uzun bo'lmasin)
		const bloklar = GURUH.map((g, gi) => ({ gi, nom: g.nom,
			rows: kun.rows.filter((r) => kodGuruh[nomiKod[r.modda]] === gi) })).filter((x) => x.rows.length);
		const qolgan = kun.rows.filter((r) => kodGuruh[nomiKod[r.modda]] === undefined);
		if (qolgan.length) bloklar.push({ gi: 90, nom: "Boshqa", rows: qolgan });
		const guruhRow = (blok) => {
			const jami = blok.rows.reduce((t, r) => t + r.summa, 0);
			const tol = blok.rows.filter((r) => r.st === "tolanadi").length;
			const sur = blok.rows.length - tol;
			const ochiq = !!holat.bnOchiq[blok.gi];
			return `<tr class="bp-grp" data-bn-grp="${blok.gi}">
				<td class="l"><span class="bp-chev${ochiq ? " ochiq" : ""}">▸</span><b>${esc(blok.nom)}</b><span class="bp-note" style="margin-left:6px">${blok.rows.length} ta</span></td>
				<td class="l">${tol ? `<span class="bp-chipst c-ok">${tol} to'lanadi</span>` : ""}${sur ? ` <span class="bp-chipst c-gray">${sur} suriladi</span>` : ""}</td>
				<td class="num" style="font-weight:700">${mln(jami)}</td>
				<td></td><td></td>
			</tr>` + (ochiq ? blok.rows.map(qatorHtml).join("") : "");
		};
		return `<table class="bp-table">
			<thead><tr><th style="text-align:left">To'lov</th><th style="text-align:left">Muhimlik / holat</th><th>Summa</th><th style="text-align:left">Qaror</th><th></th></tr></thead>
			<tbody>${bloklar.map(guruhRow).join("")}</tbody>
		</table>`;
	}

	function kalendar(sel, bugunKun) {
		const d = holat.data;
		let html = "";
		const lead = (dow(holat.oy, 1) + 6) % 7;
		for (let i = 0; i < lead; i++) html += "<div></div>";
		d.days.forEach((x) => {
			const zax = holat.data.budjet.zaxira || 0;
			const cls = "bp-day" + (x.fakt ? " past" : "") + (x.d === bugunKun && d.oy_ichida ? " today" : "")
				+ (x.bal < 0 ? " negd" : (x.bal < zax ? " zax" : "")) + (x.yakshanba ? " sun" : "") + (x.d === sel ? " sel" : "");
			html += `<button class="${cls}" data-day="${x.d}">
				<div class="n">${x.d} <span class="wd">${x.fakt ? "fakt" : x.d === bugunKun && d.oy_ichida ? "bugun" : x.yakshanba ? "yakshanba" : x.bayram ? "bayram" : ""}</span></div>
				<div class="num bp-i">${x.inc > 0.01e6 ? "+" + mln(x.inc) : ""}</div>
				<div class="num bp-o">${x.paid > 0.01e6 ? "−" + mln(x.paid) : ""}</div>
				<div class="num bp-b ${x.bal < 0 ? "bp-bad" : ""}" style="margin-top:auto">${mln(x.bal)}</div>
			</button>`;
		});
		return html;
	}

	// 2b dizayn: kun tafsiloti — KPI panel + waterfall + muhimlik bo'yicha
	// guruhlangan YAGONA navbat (so'rov + reja ulushlari) + almashtirilgan reja
	function kunTafsilot(sel) {
		const d = holat.data;
		const x = d.days.find((k) => k.d === sel);
		if (!x) return "";
		const WDF = ["yakshanba", "dushanba", "seshanba", "chorshanba", "payshanba", "juma", "shanba"];
		const kunNomi = `${sel}-${oyNomi(holat.oy).toLowerCase().split(" ")[0]}, ${WDF[dow(holat.oy, sel)]}`;
		const zaxira = d.budjet.zaxira || 0;
		const faktOut = x.bugun ? Math.max(0, x.paid - x.rows.reduce((a, r) => a + r.tolanadi, 0)) : 0;

		const nav = `<div style="display:flex;gap:8px;align-items:center;justify-content:center;margin-bottom:12px">
			${sel > 1 ? `<button class="bp-btn" data-day-nav="${sel - 1}">‹ ${sel - 1}-kun</button>` : ""}
			<span class="bp-chipdate" style="font-size:13px;padding:6px 14px">${esc(kunNomi)}${x.fakt ? " · fakt" : x.bugun ? " · bugun" : ""}</span>
			${sel < d.kunlar ? `<button class="bp-btn" data-day-nav="${sel + 1}">${sel + 1}-kun ›</button>` : ""}
		</div>`;

		// --- o'tgan kun: fakt xulosasi ---
		if (x.fakt) {
			return `${nav}<div class="bp-card" style="padding:16px 18px">
				<div style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px">
					${[["Kun boshi", mln(x.open), ""], ["Kirim (fakt)", "+" + mln(x.inc), "#1366AE"],
					   ["Chiqim (fakt)", "−" + mln(x.paid), "#C2410C"],
					   ["Kun oxiri", mln(x.bal), x.bal < 0 ? "#B42318" : ""]].map(([l, v, c]) => `
					<div><div class="bp-lbl">${l}</div><div class="num" style="font-size:20px;font-weight:700${c ? ";color:" + c : ""}">${v}</div></div>`).join("")}
				</div>
				<div class="bp-note" style="margin-top:10px">Fakt kuni — tafsilot Kassa ro'yxatida. Reja o'rnini fakt egallagan.</div>
			</div>`;
		}

		// --- bugungi/kelgusi kun ---
		const tolanganlar = x.rows.filter((r) => r.tolanadi > 0.009);
		const tolanadiJami = x.rows.reduce((a, r) => a + r.tolanadi, 0);
		const kerakJami = x.rows.reduce((a, r) => a + r.summa, 0);

		// KPI panel (5 ta)
		const kpi = `<div class="bp-card" style="overflow:hidden;margin-bottom:14px">
			<div style="display:grid;grid-template-columns:repeat(5,minmax(0,1fr))">
				${[["Kun boshi qoldiq", mln(x.open), "", ""],
				   ["Kirim", "+" + mln(x.inc), "#1366AE", x.inc_rows.length ? x.inc_rows.length + " manba + prognoz" : "prognoz"],
				   ["To'lanadi", "−" + mln(tolanadiJami + faktOut), "#C2410C", `${x.rows.length} tadan ${tolanganlar.length} tasi`],
				   ["Keyingi kunga", mln(x.carried), x.carried > 0.01e6 ? "#9A5B00" : "", x.carry_n ? x.carry_n + " ta" : "hammasi to'lanadi"],
				   ["Kun oxiri qoldiq", mln(x.bal), x.bal < 0 ? "#B42318" : "", x.bal < zaxira && x.bal >= 0 ? "zaxira " + mln(zaxira) + " saqlanmadi" : ""]]
				.map(([l, v, c, sub], i) => `
				<div style="padding:13px 16px;${i < 4 ? "border-right:1px solid var(--border-color,#eef1f3);" : ""}${i === 3 && x.carried > 0.01e6 ? "background:#fff4e5;" : ""}">
					<div style="font-size:11px;color:#5f6b76">${l}</div>
					<div class="num" style="font-size:19px;font-weight:700;margin-top:2px${c ? ";color:" + c : ""}">${v}</div>
					${sub ? `<div style="font-size:10.5px;color:${c === "#B42318" || (l.startsWith("Kun oxiri") && x.bal < zaxira) ? "#B42318" : "#8a949d"};margin-top:1px">${sub}</div>` : ""}
				</div>`).join("")}
			</div>
			${waterfall(x, faktOut)}
		</div>`;

		// navbat jadvali — muhimlik seksiyalari bilan
		const guruhlar = ["Majburiy", "Muddatli", "Suriladigan"];
		const sarlavha = { Majburiy: "Majburiy — zaxiradan ham o'tadi", Muddatli: "Muddatli — zaxira saqlanib to'lanadi", Suriladigan: "Suriladigan — pul ortsa to'lanadi" };
		let yugurik = x.open + x.inc - faktOut;
		let n = 0;
		const d1 = sel >= d.kunlar ? "keyingi oy" : (sel + 1) + ".kun";
		let jadval = "";
		guruhlar.forEach((g) => {
			const rows = x.rows.filter((r) => r.muhimlik === g);
			if (!rows.length) return;
			jadval += `<tr><td colspan="9" style="background:var(--subtle-fg,#f8f9fa);padding:5px 12px;font-size:10.5px;font-weight:700;color:#8a949d;text-transform:uppercase;letter-spacing:.05em">${sarlavha[g]}</td></tr>`;
			rows.forEach((r) => {
				n++;
				yugurik -= r.tolanadi;
				const st = r.st === "tolanadi" ? '<span class="bp-chipst c-ok">To\'lanadi</span>'
					: r.st === "qisman" ? `<span class="bp-chipst c-amb">Qisman · ${mln(r.qoladi)} → ${d1}</span>`
					: `<span class="bp-chipst c-gray">Surildi → ${d1}</span>`;
				jadval += `<tr${r.st !== "tolanadi" ? ' style="background:var(--subtle-fg,#fafbfc)"' : ""}>
					<td class="num" style="color:#8a949d">${n}</td>
					<td class="l"><div style="font-weight:600;font-size:13px">${r.sorov ? `<a href="/app/tolov-sorovi/${encodeURIComponent(r.sorov)}">${esc(r.nomi)}</a>` : esc(r.nomi)}${r.otgan_oy ? ` <span class="bp-chipst c-amb">⟵ ${esc(oyNomi(r.otgan_oy))}</span>` : r.asl_kun !== sel ? ` <span class="bp-chipst c-gray">⟵ ${r.asl_kun}-kundan</span>` : ""}</div>
						<div class="bp-note">${esc(r.modda || "")}${r.mop ? " · " + esc(r.mop) : ""}</div></td>
					<td class="l">${r.tur === "reja" ? '<span class="bp-chipst c-gray">Reja</span>' : '<span class="bp-chipst" style="background:#e8f1fa;color:#1366ae">So\'rov</span>'}</td>
					<td class="num">${mln(r.summa)}</td>
					<td class="num" style="color:${r.tolanadi > 0.009 ? "#17632F" : "#8a949d"};font-weight:${r.tolanadi > 0.009 ? "600" : "400"}">${r.tolanadi > 0.009 ? mln(r.tolanadi) : "0"}</td>
					<td class="num" style="color:#9A5B00">${r.qoladi > 0.009 ? mln(r.qoladi) : "—"}</td>
					<td class="num" style="font-weight:600;color:${yugurik < 0 ? "#B42318" : "inherit"}">${mln(yugurik)}</td>
					<td class="l">${st}</td>
				</tr>`;
			});
		});

		const navbat = `<div class="bp-card" style="margin-bottom:14px">
			<div class="bp-pad" style="padding-bottom:6px;display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:8px">
				<div class="bp-h3">To'lov navbati · ${sel}-kun</div>
				<div class="bp-note">Muhimlik bo'yicha tartiblangan · zaxira ${mln(zaxira)} mln</div>
			</div>
			<div class="bp-scroll"><table class="bp-table">
				<thead><tr><th>#</th><th style="text-align:left">To'lov</th><th style="text-align:left">Tur</th><th>Kerak</th><th>To'lanadi</th><th>Qolgan</th><th>Qoldiq</th><th style="text-align:left">Qaror</th></tr></thead>
				<tbody>${jadval || '<tr><td colspan="9" class="bp-empty">Bu kunda chiqim yo\'q</td></tr>'}</tbody>
			</table></div>
			<div class="bp-pad" style="padding-top:10px;border-top:1px solid var(--border-color,#eef1f3);display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px">
				<div class="bp-note">Jami kerak <b class="num" style="color:var(--text-color,#1f272e)">${mln(kerakJami)}</b> · to'lanadi <b class="num" style="color:#17632F">${mln(tolanadiJami)}</b> · suriladi <b class="num" style="color:#9A5B00">${mln(x.carried)}</b> mln${faktOut > 0.01e6 ? ` · bugungi fakt chiqim ${mln(faktOut)}` : ""}</div>
			</div>
		</div>`;

		// almashtirilgan reja + kirim
		const almashgan = x.rows.filter((r) => r.tur === "sorov" && r.modda);
		const pastki = `<div style="display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr);gap:14px;align-items:start">
			<div class="bp-card bp-pad">
				<div class="bp-h3" style="font-size:14px">So'rov bilan almashtirilgan reja</div>
				<div class="bp-note" style="margin:4px 0 10px">So'rov kiritilgan moddaning shu kungi reja ulushi navbatga ikkinchi marta qo'shilmaydi.</div>
				${almashgan.length ? almashgan.map((r) => `
					<div style="display:flex;justify-content:space-between;gap:10px;padding:6px 0;border-bottom:1px solid var(--border-color,#eef1f3);font-size:13px">
						<span>${esc(r.modda)}</span>
						<span class="num">→ so'rov <b>${mln(r.summa)}</b></span>
					</div>`).join("") : '<div class="bp-note">Bu kunda so\'rov bilan qoplangan modda yo\'q — hammasi reja taqsimoti bo\'yicha.</div>'}
				${x.bal < zaxira && x.bal >= -0.009 ? `<div style="margin-top:10px;background:#fff1ef;border:1px solid #f3c9c0;border-radius:8px;padding:9px 12px;font-size:12.5px;color:#b42318"><b>Zaxira buzildi.</b> Majburiy to'lovlar qoldiqni ${mln(zaxira)} mln chegarasidan pastga tushirdi — qolganlari surildi.</div>` : ""}
			</div>
			<div class="bp-card bp-pad">
				<div class="bp-h3" style="font-size:14px">Kirim · ${mln(x.inc)} mln</div>
				<div style="margin-top:8px">
					${(x.inc_rows || []).map((r) => `
					<div style="display:flex;justify-content:space-between;gap:10px;padding:6px 0;border-bottom:1px solid var(--border-color,#eef1f3);font-size:13px">
						<span>${esc(r.nomi)}<span class="bp-note"> · ${esc(r.mop || "")}</span></span>
						<span class="num" style="color:#1366AE">+${mln(r.summa)}</span>
					</div>`).join("")}
					${(() => { const baza = x.inc - (x.inc_rows || []).reduce((a, r) => a + r.summa, 0);
						return baza > 0.01e6 ? `<div style="display:flex;justify-content:space-between;padding:6px 0;font-size:13px"><span class="bp-note">${x.bugun ? "Bugungi fakt + reja prognozi" : "Reja bo'yicha kirim prognozi"}</span><span class="num" style="color:#1366AE">+${mln(baza)}</span></div>` : ""; })()}
				</div>
				<div class="bp-note" style="margin-top:10px;padding-top:9px;border-top:1px solid var(--border-color,#eef1f3)">Fakt kirgan sayin prognoz o'rnini fakt egallaydi.</div>
			</div>
		</div>`;

		return nav + kpi + navbat + pastki;
	}

	// kun ichida pul qanday kamayadi — mini waterfall
	function waterfall(x, faktOut) {
		const bosh = x.open + x.inc;
		const qadamlar = [];
		if (faktOut > 0.01e6) qadamlar.push({ nomi: "bugungi fakt", summa: faktOut });
		x.rows.filter((r) => r.tolanadi > 0.009).forEach((r) =>
			qadamlar.push({ nomi: r.nomi, summa: r.tolanadi }));
		if (!qadamlar.length) return "";
		const mx = Math.max(bosh, 1);
		const H = 46;
		let qoldiq = bosh;
		const tugadi = x.rows.some((r) => r.st !== "tolanadi");
		return `<div style="padding:12px 16px 14px;border-top:1px solid var(--border-color,#eef1f3);background:var(--subtle-fg,#fafbfc)">
			<div class="bp-lbl" style="margin-bottom:8px">Kun ichida pul qanday kamayadi</div>
			<div style="display:flex;align-items:flex-end;gap:10px;overflow-x:auto">
				<div style="flex:0 0 86px;text-align:center">
					<div style="height:${H}px;display:flex;align-items:flex-end"><div style="width:100%;height:${Math.max(3, Math.round(bosh / mx * H))}px;background:#1366AE;border-radius:3px 3px 0 0"></div></div>
					<div style="font-size:10.5px;color:#8a949d;margin-top:3px">boshi+kirim<br><b class="num" style="color:var(--text-color,#1f272e)">${mln(bosh)}</b></div>
				</div>
				${qadamlar.slice(0, 6).map((q) => { qoldiq -= q.summa; return `
				<div style="flex:0 0 86px;text-align:center">
					<div style="height:${H}px;display:flex;align-items:flex-end"><div style="width:100%;height:${Math.max(2, Math.round(q.summa / mx * H))}px;background:#C2410C;border-radius:3px"></div></div>
					<div style="font-size:10.5px;color:#8a949d;margin-top:3px">${esc(q.nomi.length > 14 ? q.nomi.slice(0, 13) + "…" : q.nomi)}<br><b class="num" style="color:#C2410C">−${mln(q.summa)}</b></div>
				</div>`; }).join("")}
				<div style="flex:0 0 86px;text-align:center">
					<div style="height:${H}px;display:flex;align-items:flex-end"><div style="width:100%;height:${Math.max(2, Math.round(Math.max(x.bal, 0) / mx * H))}px;background:#8A949D;border-radius:3px 3px 0 0"></div></div>
					<div style="font-size:10.5px;color:#8a949d;margin-top:3px">kun oxiri<br><b class="num" style="color:${x.bal < 0 ? "#B42318" : "var(--text-color,#1f272e)"}">${mln(x.bal)}</b></div>
				</div>
				${tugadi ? `<div style="flex:1;min-width:150px;border-left:1px dashed var(--border-color,#d5dbe0);padding-left:12px;align-self:center">
					<div style="font-size:12px;color:#B42318;font-weight:600">Pul hammaga yetmadi</div>
					<div class="bp-note">${mln(x.carried)} mln (${x.carry_n} ta) keyingi kunga surildi.</div>
				</div>` : ""}
			</div>
		</div>`;
	}

	// ------------------------------- 5: joylash view (1d kalendar / 1c jadval)
	// Avval alohida /app/kunlarga-joylash sahifasi edi — endi panel tabi.
	// Oylik summa O'ZGARMAYDI — faqat kunlarga bo'linadi; har o'zgarishda
	// keyingi kunlar qoldig'i jonli qayta hisoblanadi, minus kunlar qizil.
	// Saqlanganda engine qoidaviy taqsimot o'rniga shu joylashuvni ishlatadi.

	const mlnQisqa = (v) => {
		const n = (v || 0) / 1e6;
		return Math.abs(n) < 0.05 ? "" : n.toLocaleString("ru-RU", { maximumFractionDigits: 1 });
	};

	function jlYangi() {
		holat.jl = { data: null, taq: {}, tanlangan: null, rejim: "kalendar", ozgardi: false, xato: null };
		frappe.call({
			method: "target_zenit.target_zenit.api.budjet.joylash_malumot",
			args: { oy: holat.oy },
			callback(r) {
				if (holat.view !== "joylash" || !holat.jl) return;
				const J = holat.jl;
				J.data = r.message;
				J.taq = {};
				(J.data.moddalar || []).forEach((m) => {
					J.taq[m.katalog] = {};
					Object.keys(m.joylashuv || {}).forEach((k) => {
						J.taq[m.katalog][Number(k)] = m.joylashuv[k];
					});
				});
				chiz();
			},
			error() {
				if (holat.jl) {
					holat.jl.xato = __("{0} uchun oylik budjet topilmadi — avval reja tuziladi", [oyNomi(holat.oy)]);
					chiz();
				}
			},
		});
	}

	function jlModdaJami(kod) {
		return Object.values(holat.jl.taq[kod] || {}).reduce((a, v) => a + (v || 0), 0);
	}
	function jlKunChiqim(d) {
		let j = 0;
		Object.values(holat.jl.taq).forEach((kunlar) => { j += kunlar[d] || 0; });
		return j;
	}
	// kunlik balanslar: boshlanish kunidan oldin fakt (orqaga), keyin reja zanjiri
	function jlBalanslar() {
		const d = holat.jl.data;
		const natija = {};
		let bal = d.boshlangich_qoldiq;
		for (let k = d.boshlanish_kuni; k <= d.kunlar; k++) {
			const otgan = k < d.bugun;
			const inc = otgan ? (d.fakt_kunlik.kirim[k] || 0) : (d.kirim_kunlik[k] || 0);
			const out = otgan ? (d.fakt_kunlik.chiqim[k] || 0) : jlKunChiqim(k);
			natija[k] = { boshi: bal, inc, out, oxiri: bal + inc - out, fakt: otgan };
			bal = bal + inc - out;
		}
		let open = natija[d.boshlanish_kuni] ? natija[d.boshlanish_kuni].boshi : d.boshlangich_qoldiq;
		for (let k = d.boshlanish_kuni - 1; k >= 1; k--) {
			const inc = d.fakt_kunlik.kirim[k] || 0;
			const out = d.fakt_kunlik.chiqim[k] || 0;
			natija[k] = { boshi: open - inc + out, inc, out, oxiri: open, fakt: true };
			open = open - inc + out;
		}
		return natija;
	}
	function jlTanlanganKunlar(kod) {
		return Object.keys(holat.jl.taq[kod] || {}).map(Number)
			.filter((k) => (holat.jl.taq[kod][k] || 0) > 0).sort((a, b) => a - b);
	}
	function jlTengBolish(kod, kunlar) {
		const m = holat.jl.data.moddalar.find((x) => x.katalog === kod);
		if (!m) return;
		holat.jl.taq[kod] = {};
		if (!kunlar.length) return;
		const ulush = m.oylik / kunlar.length;
		kunlar.forEach((k) => { holat.jl.taq[kod][k] = ulush; });
	}
	const jlAmallar = {
		teng(kod) {
			const bor = jlTanlanganKunlar(kod);
			jlTengBolish(kod, bor.length ? bor : holat.jl.data.ish_kunlari.slice());
		},
		profil(kod) {
			const m = holat.jl.data.moddalar.find((x) => x.katalog === kod);
			const profil = m.profil || {};
			const jami = Object.values(profil).reduce((a, v) => a + v, 0);
			holat.jl.taq[kod] = {};
			if (jami > 0) {
				Object.entries(profil).forEach(([k, v]) => {
					if (v > 0) holat.jl.taq[kod][Number(k)] = m.oylik * v / jami;
				});
			} else {
				frappe.show_alert({ message: __("O'tgan oyda bu moddada fakt yo'q — ish kunlariga teng bo'lindi"), indicator: "orange" });
				jlTengBolish(kod, holat.jl.data.ish_kunlari.slice());
			}
		},
		aniq(kod) {
			frappe.prompt(
				{ fieldname: "s", label: __("Kunlar (vergul bilan, masalan 14,16)"), fieldtype: "Data", reqd: 1 },
				(q) => {
					const kunlar = q.s.split(",").map((x) => parseInt(x.trim(), 10))
						.filter((x) => x >= 1 && x <= holat.jl.data.kunlar);
					if (kunlar.length) { jlTengBolish(kod, kunlar); holat.jl.ozgardi = true; chiz(); }
				},
				__("Aniq sana"), __("Qo'llash")
			);
			return "async";
		},
		tozalash(kod) { holat.jl.taq[kod] = {}; },
	};
	function jlAmal(nomi) {
		if (!holat.jl.tanlangan) {
			frappe.show_alert({ message: __("Avval moddani tanlang"), indicator: "orange" });
			return;
		}
		if (jlAmallar[nomi](holat.jl.tanlangan) !== "async") { holat.jl.ozgardi = true; chiz(); }
	}

	function jlView() {
		const J = holat.jl;
		if (J.xato) return `<div class="bp-card bp-pad" style="text-align:center;padding:40px 20px">${esc(J.xato)}</div>`;
		if (!J.data) return `<div class="bp-card bp-empty">${__("Yuklanmoqda…")}</div>`;
		const d = J.data;
		const ballar = jlBalanslar();
		const qizilSoni = Object.values(ballar).filter((b) => b.oxiri < -0.009).length;
		const jamiOylik = d.moddalar.reduce((a, m) => a + m.oylik, 0);
		const jamiJoy = d.moddalar.reduce((a, m) => a + Math.min(jlModdaJami(m.katalog), m.oylik), 0);
		const qoldi = jamiOylik - jamiJoy;

		return `
		<div class="bp-card" style="padding:10px 14px;display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:13px">
			${qizilSoni ? `<span class="kj-chip" style="background:#fde8e6;color:#b42318">${qizilSoni} kun minusda</span>` : '<span class="kj-chip" style="background:#e6f4ea;color:#17632f">minus kun yo\'q</span>'}
			${d.oy_yopilgan ? '<span class="kj-chip" style="background:#eef1f3;color:#5f6b76">🔒 oy yopilgan</span>' : ""}
			<span class="kj-lbl">jami <b class="num" style="color:var(--text-color)">${mln(jamiOylik)}</b> · joylashtirildi <b class="num" style="color:#17632f">${mln(jamiJoy)}</b>${qoldi > 0.05e6 ? ` · <b class="num" style="color:#b42318">${mln(qoldi)} mln qoldi</b>` : ' · <b style="color:#17632f">hammasi joylashtirildi ✓</b>'}</span>
			<div style="margin-left:auto;display:flex;gap:6px;align-items:center;flex-wrap:wrap">
				<div style="display:inline-flex;border:1px solid var(--border-color,#d5dbe0);border-radius:7px;overflow:hidden">
					<button class="kj-btn" style="border:0;border-radius:0;${J.rejim === "kalendar" ? "background:var(--text-color,#1f272e);color:var(--card-bg,#fff)" : ""}" data-rejim="kalendar">Kalendar</button>
					<button class="kj-btn" style="border:0;border-radius:0;${J.rejim === "jadval" ? "background:var(--text-color,#1f272e);color:var(--card-bg,#fff)" : ""}" data-rejim="jadval">Jadval</button>
				</div>
				<span class="kj-lbl">${__("Tanlangan qatorga")}:</span>
				<button class="kj-btn" data-amal="profil">${__("O'tgan oy profili")}</button>
				<button class="kj-btn" data-amal="teng">${__("Ish kunlariga teng")}</button>
				<button class="kj-btn" data-amal="aniq">${__("Aniq sana…")}</button>
				<button class="kj-btn" data-amal="tozalash">${__("Tozalash")}</button>
				<button class="kj-btn" data-bekor ${J.ozgardi ? "" : "disabled"}>${__("Bekor")}</button>
				<button class="kj-btn pri" data-saqla ${d.oy_yopilgan ? "disabled" : ""}>${__("Saqlash")}${J.ozgardi ? " •" : ""}</button>
			</div>
		</div>
		${jlModdalarJadvali()}
		${J.tanlangan ? jlYoriq() : ""}
		${J.rejim === "kalendar" ? jlKirimProfili() + jlKalendar(ballar) : jlMatritsa(ballar)}`;
	}

	function jlModdalarJadvali() {
		const J = holat.jl, d = J.data;
		if (J.rejim === "jadval") return ""; // jadval rejimida moddalar matritsaning o'zida
		return `<div class="bp-card" style="padding:0;overflow:hidden;margin-bottom:13px">
			<table class="kj-moddalar">
				<thead><tr><th>Modda</th><th style="text-align:right;width:90px">Oylik summa</th>
					<th style="width:148px">Joylashtirildi</th><th style="text-align:right;width:76px">Qoldi</th>
					<th style="width:170px">Qaysi kunlarga</th></tr></thead>
				<tbody>${d.moddalar.map((m) => {
					const joy = jlModdaJami(m.katalog);
					const qoldi = m.oylik - joy;
					const kunlar = jlTanlanganKunlar(m.katalog);
					const foiz = m.oylik ? Math.min(100, joy / m.oylik * 100) : 0;
					return `<tr data-modda="${esc(m.katalog)}" class="${J.tanlangan === m.katalog ? "sel" : ""}">
						<td><span style="font-weight:500">${J.tanlangan === m.katalog ? '<span style="display:inline-block;width:7px;height:7px;border-radius:4px;background:#c2410c;margin-right:6px;vertical-align:1px"></span>' : ""}${esc(m.nomi)}</span></td>
						<td class="num" style="text-align:right;font-weight:700">${mln(m.oylik)}</td>
						<td><div class="kj-bar"><i style="width:${foiz}%;background:${Math.abs(qoldi) < 0.05e6 ? "#17632f" : "#c2410c"}"></i></div></td>
						<td class="num" style="text-align:right">${Math.abs(qoldi) < 0.05e6 ? '<span class="kj-ok">✓</span>' : `<span class="kj-lf num">${mln(qoldi)}</span>`}</td>
						<td style="font-size:11px;color:#8a949d" class="num">${kunlar.length > 9 ? kunlar.slice(0, 9).join(", ") + ",…" : kunlar.join(", ") || "—"}</td>
					</tr>`;
				}).join("")}</tbody>
			</table>
		</div>`;
	}

	function jlYoriq() {
		const J = holat.jl;
		const m = J.data.moddalar.find((x) => x.katalog === J.tanlangan);
		if (!m) return "";
		const joy = jlModdaJami(m.katalog);
		const qoldi = m.oylik - joy;
		return `<div class="bp-card" style="padding:9px 14px;display:flex;align-items:center;gap:12px;flex-wrap:wrap;background:#fff9f5;border-color:#f0c4b2;margin-bottom:13px">
			<span class="kj-chip" style="background:#c2410c;color:#fff">${__("Tanlandi")}</span>
			<span style="font-size:13px"><b>${esc(m.nomi)}</b> · <span class="num">${mln(m.oylik)} mln</span> · ${Math.abs(qoldi) < 0.05e6 ? '<span style="color:#17632f">hammasi joylashtirildi</span>' : `<span class="num" style="color:#b42318">${mln(qoldi)} mln qoldi</span>`}</span>
			<span style="font-size:12px;color:#5f6b76">→ ${__("Kalendardan kun bosing — summa bosilgan kunlarga TENG bo'linadi; katakdagi raqamni qo'lda o'zgartirsa bo'ladi; qayta bossangiz kun olib tashlanadi.")}</span>
		</div>`;
	}

	function jlKirimProfili() {
		const b = holat.jl.data.kirim_bolaklar || [];
		if (!b.length) return "";
		const mx = Math.max(...b.map((x) => x.foiz), 1);
		return `<div class="bp-card" style="padding:12px 16px;margin-bottom:13px">
			<div style="display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:8px;margin-bottom:8px">
				<div style="font-size:14px;font-weight:600">${__("Kirim prognozi — o'tgan oy profili bo'yicha")}</div>
				<span class="kj-lbl">${__("yakshanba va bayram 0")}</span>
			</div>
			${b.map((x) => `
			<div style="display:grid;grid-template-columns:76px 1fr 130px 110px;align-items:center;gap:9px;padding:3px 0">
				<div style="font-size:11px;color:#5f6b76;font-weight:500${x.foiz >= mx ? ";color:#17632f;font-weight:700" : ""}">${x.boshi}–${x.oxiri} sana</div>
				<div style="height:9px;border-radius:5px;background:var(--subtle-fg,#f1f3f5);overflow:hidden"><i style="display:block;height:100%;border-radius:5px;width:${x.foiz / mx * 100}%;background:${x.foiz >= mx ? "#17632f" : "#8fcca8"}"></i></div>
				<div class="num" style="font-size:11px;color:#5f6b76;text-align:right"><b style="color:${x.foiz >= mx ? "#17632f" : "var(--text-color)"}">${x.foiz.toLocaleString("ru-RU")}%</b> · ${mln(x.summa)} mln</div>
				<div class="num" style="font-size:10.5px;color:#8a949d;text-align:right">${x.ish_kunlari} ish kuni${x.ish_kunlari ? ` × <b style="color:#1366ae">${mln(x.summa / x.ish_kunlari)}</b>` : ""}</div>
			</div>`).join("")}
		</div>`;
	}

	function jlQisqaNom() {
		const J = holat.jl;
		const m = J.data.moddalar.find((x) => x.katalog === J.tanlangan);
		const n = (m && m.nomi) || "";
		return n.length > 11 ? n.slice(0, 10) + "…" : n;
	}

	function jlKalendar(ballar) {
		const J = holat.jl, d = J.data;
		const yaksh = new Set(d.yakshanbalar);
		const bayram = new Set(d.bayramlar);
		const lead = (dow(holat.oy, 1) + 6) % 7;
		let cells = "";
		for (let i = 0; i < lead; i++) cells += '<div class="kj-cell empty"></div>';
		for (let k = 1; k <= d.kunlar; k++) {
			const b = ballar[k] || { boshi: 0, inc: 0, out: 0, oxiri: 0 };
			const off = yaksh.has(k) || bayram.has(k);
			const otgan = k < d.bugun;
			const chunk = J.tanlangan ? (J.taq[J.tanlangan] || {})[k] : null;
			const bosiladi = J.tanlangan && !off && !otgan && !d.oy_yopilgan;
			cells += `<div class="kj-cell ${off ? "off" : ""} ${b.oxiri < -0.009 ? "neg" : ""} ${otgan ? "past" : ""} ${bosiladi ? "tanlanadi" : ""}" ${bosiladi ? `data-kun="${k}"` : ""}>
				<div class="kj-dh"><span class="kj-dn">${k}</span><span class="kj-dw">${WD[dow(holat.oy, k)]}${otgan ? " · fakt" : ""}</span></div>
				${off ? `<span style="font-size:9.5px;color:#9aa4ac">${yaksh.has(k) ? "yakshanba" : "bayram"}</span>` : ""}
				${chunk > 0.009 ? `<span class="kj-tag" data-tag="${k}">${esc(jlQisqaNom())} <input type="text" inputmode="decimal" data-chunk="${k}" value="${mlnQisqa(chunk)}"></span>` : ""}
				${off ? `<div class="kj-ln end"><span>qoldiq</span><b class="num">${mln(b.oxiri)}</b></div>` : `
				<div class="kj-ln"><span>boshi</span><b class="num">${mln(b.boshi)}</b></div>
				<div class="kj-ln i"><span>kirim</span><b class="num">${b.inc > 0.01e6 ? "+" + mln(b.inc) : "0"}</b></div>
				<div class="kj-ln o"><span>chiqim</span><b class="num">${b.out > 0.01e6 ? "−" + mln(b.out) : "0"}</b></div>
				<div class="kj-ln end ${b.oxiri < -0.009 ? "bad" : ""}"><span>oxiri</span><b class="num">${mln(b.oxiri)}</b></div>`}
			</div>`;
		}
		return `<div class="bp-card" style="padding:13px 15px 15px">
			<div style="display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:8px;margin-bottom:9px">
				<div style="font-size:14px;font-weight:600">${esc(oyNomi(holat.oy))} kalendari</div>
				<span class="kj-lbl">${__("katakda: kun boshi · kirim · chiqim · kun oxiri — mln so'm. Kirim o'tgan oy profilidan.")}</span>
			</div>
			<div class="kj-cal" style="margin-bottom:5px"><div class="kj-wh">Du</div><div class="kj-wh">Se</div><div class="kj-wh">Ch</div><div class="kj-wh">Pa</div><div class="kj-wh">Ju</div><div class="kj-wh">Sh</div><div class="kj-wh">Ya</div></div>
			<div class="kj-cal">${cells}</div>
		</div>`;
	}

	function jlMatritsa(ballar) {
		const J = holat.jl, d = J.data;
		const yaksh = new Set(d.yakshanbalar);
		const bayram = new Set(d.bayramlar);
		const kunlarRoy = [];
		for (let k = 1; k <= d.kunlar; k++) kunlarRoy.push(k);
		const off = (k) => yaksh.has(k) || bayram.has(k);

		const head = `<tr><th class="kj-mn" style="text-align:left;padding:5px 9px !important">Modda</th>
			<th class="r kj-w1">Oylik</th><th class="r kj-w1">Taqsim.</th><th class="r kj-w1">Qoldi</th>
			${kunlarRoy.map((k) => `<th style="width:34px;${off(k) ? "background:var(--subtle-fg,#f1f3f5);color:#a7b0b8" : ""}"><span style="display:block;font-size:10.5px;font-weight:700">${k}</span><span style="display:block;font-size:8px">${WD[dow(holat.oy, k)]}</span></th>`).join("")}</tr>`;

		const satrlar = d.moddalar.map((m) => {
			const joy = jlModdaJami(m.katalog);
			const qoldi = m.oylik - joy;
			return `<tr data-modda-row="${esc(m.katalog)}" class="${J.tanlangan === m.katalog ? "sel" : ""}">
				<td class="kj-mn"><div style="font-size:11.5px;font-weight:600;line-height:1.25">${esc(m.nomi)}</div>
					<div style="font-size:9.5px;color:${Math.abs(qoldi) < 0.05e6 ? "#8a949d" : "#b42318"}">${Math.abs(qoldi) < 0.05e6 ? esc(m.taqsimot || "") : "TUGALLANMAGAN"}</div></td>
				<td class="r num" style="font-weight:700">${mln(m.oylik)}</td>
				<td class="r num">${mln(joy)}</td>
				<td class="r num">${Math.abs(qoldi) < 0.05e6 ? '<span class="kj-ok">✓</span>' : `<span style="color:#b42318;font-weight:700;background:#fde8e6;border-radius:4px;padding:1px 5px">${mln(qoldi)}</span>`}</td>
				${kunlarRoy.map((k) => {
					const v = (J.taq[m.katalog] || {})[k] || 0;
					const kulf = off(k) || k < d.bugun || d.oy_yopilgan;
					return `<td class="c ${off(k) ? "off" : ""}"><input type="text" inputmode="decimal" data-mat="${esc(m.katalog)}:${k}" value="${mlnQisqa(v)}" ${kulf ? "disabled" : ""}></td>`;
				}).join("")}
			</tr>`;
		}).join("");

		const jamiOylik = d.moddalar.reduce((a, m) => a + m.oylik, 0);
		const jamiJoy = d.moddalar.reduce((a, m) => a + jlModdaJami(m.katalog), 0);
		const sumRow = `<tr class="kj-sum"><td class="kj-mn" style="cursor:default"><b>KUNLIK CHIQIM</b></td>
			<td class="r num">${mln(jamiOylik)}</td><td class="r num">${mln(jamiJoy)}</td>
			<td class="r num">${jamiOylik - jamiJoy > 0.05e6 ? `<span style="color:#b42318">${mln(jamiOylik - jamiJoy)}</span>` : "✓"}</td>
			${kunlarRoy.map((k) => `<td class="tot num">${mlnQisqa(jlKunChiqim(k)) || ""}</td>`).join("")}</tr>`;
		const incRow = `<tr class="kj-inc"><td class="kj-mn" style="cursor:default">Kirim prognozi</td>
			<td class="r num" colspan="3">${mln(Object.values(d.kirim_kunlik).reduce((a, v) => a + v, 0))}</td>
			${kunlarRoy.map((k) => `<td class="tot num">${mlnQisqa(d.kirim_kunlik[k] || 0) || ""}</td>`).join("")}</tr>`;
		const balRow = `<tr class="kj-bal"><td class="kj-mn" style="cursor:default"><b>KUN OXIRI QOLDIQ</b><div style="font-size:9.5px;color:#8a949d;font-weight:400">boshi ${mln(d.boshlangich_qoldiq)} mln</div></td>
			<td class="r num" colspan="3">oy oxiri <b style="color:${(ballar[d.kunlar] || {}).oxiri < 0 ? "#b42318" : "#17632f"}">${mln((ballar[d.kunlar] || {}).oxiri)}</b></td>
			${kunlarRoy.map((k) => { const b = ballar[k]; return `<td class="tot num ${b && b.oxiri < -0.009 ? "negc" : ""}">${b ? mln(b.oxiri) : ""}</td>`; }).join("")}</tr>`;

		return `<div class="bp-card" style="padding:0;overflow:hidden">
			<div style="overflow:auto;max-height:70vh">
				<table class="kj-mat"><thead>${head}</thead><tbody>${satrlar}${sumRow}${incRow}${balRow}</tbody></table>
			</div>
			<div style="padding:9px 14px;border-top:1px solid var(--border-color,#e2e6ea);font-size:11.5px;color:#5f6b76">
				${__("Kataklar mln so'mda. Qator nomini bosib tanlang, tepadagi tugmalar bilan taqsimlang yoki katakka to'g'ridan-to'g'ri yozing. O'tgan kunlar va yakshanba/bayram qulflangan.")}
			</div>
		</div>`;
	}

	function jlUla() {
		const J = holat.jl;
		if (!J || !J.data) return;
		$joy.find("[data-rejim]").on("click", function () {
			J.rejim = $(this).attr("data-rejim");
			chiz();
		});
		$joy.find("[data-amal]").on("click", function () { jlAmal($(this).attr("data-amal")); });

		$joy.find("[data-modda]").on("click", function () {
			const kod = $(this).attr("data-modda");
			J.tanlangan = J.tanlangan === kod ? null : kod;
			chiz();
		});
		$joy.find("[data-modda-row] .kj-mn").on("click", function () {
			const kod = $(this).closest("tr").attr("data-modda-row");
			J.tanlangan = J.tanlangan === kod ? null : kod;
			chiz();
		});

		// kalendar: kun bosish — teng bo'lish toggle
		$joy.find(".kj-cell[data-kun]").on("click", function (e) {
			if ($(e.target).is("input")) return;
			const k = parseInt($(this).attr("data-kun"), 10);
			const kod = J.tanlangan;
			const bor = jlTanlanganKunlar(kod);
			const idx = bor.indexOf(k);
			if (idx >= 0) bor.splice(idx, 1); else bor.push(k);
			jlTengBolish(kod, bor.sort((a, b) => a - b));
			J.ozgardi = true;
			chiz();
		});

		// kalendar katak ichidagi qiymat tahriri (mln)
		$joy.find("input[data-chunk]").on("click", (e) => e.stopPropagation())
			.on("change", function () {
				const k = parseInt($(this).attr("data-chunk"), 10);
				const v = parseFloat(String($(this).val()).replace(",", ".")) || 0;
				if (!J.taq[J.tanlangan]) J.taq[J.tanlangan] = {};
				if (v > 0) J.taq[J.tanlangan][k] = v * 1e6;
				else delete J.taq[J.tanlangan][k];
				J.ozgardi = true;
				chiz();
			});

		// matritsa kataklari
		$joy.find("input[data-mat]").on("change", function () {
			const [kod, kun] = $(this).attr("data-mat").split(":");
			const v = parseFloat(String($(this).val()).replace(",", ".")) || 0;
			if (!J.taq[kod]) J.taq[kod] = {};
			if (v > 0) J.taq[kod][Number(kun)] = v * 1e6;
			else delete J.taq[kod][Number(kun)];
			J.ozgardi = true;
			chiz();
		});

		$joy.find("[data-saqla]").on("click", () => {
			frappe.call({
				method: "target_zenit.target_zenit.api.budjet.joylashni_saqla",
				args: { oy: holat.oy, taqsimot: J.taq },
				freeze: true,
				freeze_message: __("Saqlanmoqda…"),
				callback(r) {
					J.ozgardi = false;
					frappe.show_alert({
						message: __("Joylashtirish saqlandi ({0} yozuv) — Kunlik endi shu taqsimot bilan ishlaydi",
							[(r.message || {}).yozuvlar || 0]),
						indicator: "green",
					});
					yukla(); // panel zanjiri (kunlik) ham yangilansin
				},
			});
		});
		$joy.find("[data-bekor]").on("click", () => {
			frappe.confirm(__("Saqlanmagan o'zgarishlar bekor qilinsinmi?"), () => {
				holat.jl = null;
				chiz();
			});
		});
	}

	// --------------------------------------------------------------- hodisalar

	function ulaView() {
		// reja-fakt: modda qatori bosilganda fakt schyot/kassa kesimi ochiladi
		$joy.find("[data-acc]").on("click", function (e) {
			if ($(e.target).closest("a").length) return;
			const n = $(this).attr("data-acc");
			$joy.find("[data-accrow]").each(function () {
				if (this.getAttribute("data-accrow") === n) this.hidden = !this.hidden;
			});
		});
		$joy.find("[data-batafsil]").on("click", function () {
			holat.batafsil = !holat.batafsil;
			chiz();
		});
		$joy.find(".bp-rgrp").on("click", function () {
			holat.gOchiq[$(this).attr("data-grp")] = !$(this).find(".bp-chev").hasClass("ochiq");
			chiz();
		});
		$joy.find(".bp-grp[data-grp]").on("click", function (e) {
			if ($(e.target).closest("a").length) return;
			holat.gOchiq[$(this).attr("data-grp")] = !$(this).find(".bp-chev").hasClass("ochiq");
			chiz();
		});
		$joy.find("[data-bn-grp]").on("click", function (e) {
			if ($(e.target).closest("a,button").length) return;
			const g = $(this).attr("data-bn-grp");
			holat.bnOchiq[g] = !holat.bnOchiq[g];
			chiz();
		});
		function kunniTanla(kun) {
			holat.kun = kun;
			$joy.find("[data-day]").removeClass("sel");
			$joy.find(`[data-day="${kun}"]`).addClass("sel");
			const $det = $joy.find("[data-day-detail]");
			$det.html(kunTafsilot(kun));
			if ($det.length && $det[0].scrollIntoView) $det[0].scrollIntoView({ block: "nearest", behavior: "smooth" });
		}
		$joy.find("[data-day]").on("click", function () {
			kunniTanla(parseInt($(this).attr("data-day"), 10));
		});
		// tafsilot qayta chizilganda ham ishlashi uchun delegat ulanish
		$joy.off("click.bpkun")
			.on("click.bpkun", "[data-day-nav]", function () {
				kunniTanla(parseInt($(this).attr("data-day-nav"), 10));
			});
		function tartibniSaqla() {
			const names = $joy.find("[data-tartib-royxat] tr[data-sorov]").map(function () {
				return $(this).attr("data-sorov");
			}).get();
			if (!names.length) return;
			frappe.call({
				method: "target_zenit.target_zenit.api.budjet.sorov_tartibini_saqla",
				args: { names: JSON.stringify(names) },
				freeze: true,
				callback() {
					frappe.show_alert({ message: __("Navbat tartibi saqlandi — kassir aynan shu ketma-ketlikni ko'radi"), indicator: "green" });
					yukla();
				},
			});
		}
		$joy.find("[data-up],[data-down]").on("click", function () {
			const $tr = $(this).closest("tr");
			if ($(this).is("[data-up]")) $tr.insertBefore($tr.prev("tr[data-sorov]"));
			else $tr.insertAfter($tr.next("tr[data-sorov]"));
			tartibniSaqla();
		});
		let $surilayotgan = null;
		$joy.find("tr[data-sorov][draggable]").on("dragstart", function () { $surilayotgan = $(this); $(this).css("opacity", .4); })
			.on("dragend", function () { $(this).css("opacity", 1); })
			.on("dragover", function (e) { e.preventDefault(); })
			.on("drop", function (e) {
				e.preventDefault();
				if (!$surilayotgan || $surilayotgan.is(this)) return;
				if (this.rowIndex < $surilayotgan[0].rowIndex) $surilayotgan.insertBefore(this);
				else $surilayotgan.insertAfter(this);
				tartibniSaqla();
			});
		$joy.find(".bp-muhseg [data-muh]").on("click", function () {
			const $seg = $(this).closest(".bp-muhseg");
			frappe.call({
				method: "target_zenit.target_zenit.api.budjet.sorov_muhimligini_ozgartir",
				args: { name: $seg.attr("data-sorov"), muhimlik: $(this).attr("data-muh") },
				freeze: true,
				callback() {
					frappe.show_alert({ message: __("Muhimlik o'zgardi — navbat qayta tartiblandi"), indicator: "green" });
					yukla();
				},
			});
		});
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
		// qaysi CoA schyotlari hech bir moddaga bog'lanmagan — bog'lash ro'yxati
		const yozadi = frappe.model.can_write("Oylik Budjet");
		const kesim = Object.entries(t.schyot_kesim || {}).sort((a, b) => b[1].summa - a[1].summa);
		const kesimJadval = kesim.length ? `
			<div style="font-weight:700;font-size:11px;text-transform:uppercase;color:#8a949d;margin-bottom:5px">${__("Schyotlar kesimida — shu schyotlarni moddaga bog'lang")}</div>
			<table class="bp-table" style="margin-bottom:14px"><thead><tr><th style="text-align:left">Schyot / kategoriya</th><th style="text-align:left">Tur</th><th>Yozuv</th><th>Summa, mln</th>${yozadi ? "<th></th>" : ""}</tr></thead><tbody>
				${kesim.map(([nom, k], i) => `<tr><td class="l" style="font-weight:600">${esc(nom)}</td><td class="l">${k.tur === "kirim" ? "Kirim" : "Chiqim"}</td><td class="num" style="text-align:right">${k.soni}</td><td class="num" style="text-align:right;color:#9a5b00;font-weight:600">${mln(k.summa)}</td>${yozadi ? `<td style="text-align:right"><button class="bp-btn" data-bogla="${i}" style="min-height:26px;padding:0 10px;font-size:11.5px">${__("Bog'lash")}</button></td>` : ""}</tr>`).join("")}
			</tbody></table>` : "";
		dlg.$body.html(`
			<div class="bp-note" style="margin-bottom:10px">Bu Kassa yozuvlari hech bir moddaga bog'lanmagan — modda qoidalarini (schyotlar, kirim turi, kontragent turi) to'ldiring. Oy oxirida bu ro'yxat bo'sh bo'lishi kerak.</div>
			${kesimJadval}
			<div style="font-weight:700;font-size:11px;text-transform:uppercase;color:#8a949d;margin-bottom:5px">${__("Oxirgi yozuvlar")}</div>
			<table class="bp-table"><thead><tr><th style="text-align:left">Kun</th><th style="text-align:left">Tur</th><th style="text-align:left">Kim</th><th style="text-align:left">Schyot / kategoriya</th><th>Summa, mln</th></tr></thead><tbody>${rows}</tbody></table>`);

		// «Bog'lash»: tanlangan manba (schyot/kirim turi) moddaga qoida bo'lib yoziladi
		dlg.$body.find("[data-bogla]").on("click", function () {
			const [nom, k] = kesim[parseInt($(this).attr("data-bogla"), 10)];
			const moddalar = (holat.data.moddalar || [])
				.filter((m) => m.turi === (k.tur === "kirim" ? "Tushum" : "Chiqim"));
			if (!moddalar.length) return;
			frappe.prompt(
				{
					fieldname: "modda", label: __("Qaysi moddaga"), fieldtype: "Select",
					options: moddalar.map((m) => m.nomi), reqd: 1,
				},
				(q) => {
					const m = moddalar.find((x) => x.nomi === q.modda);
					frappe.call({
						method: "target_zenit.target_zenit.api.budjet.taqsimlanmagan_bogla",
						args: { oy: holat.oy, tur: k.tur, label: nom, modda: m.name },
						freeze: true,
						callback(r) {
							dlg.hide();
							frappe.show_alert({
								message: __("«{0}» → «{1}» moddasiga bog'landi — fakt qayta hisoblanadi", [nom, (r.message || {}).modda || q.modda]),
								indicator: "green",
							});
							yukla();
						},
					});
				},
				__("«{0}» ni moddaga bog'lash", [nom]), __("Bog'lash")
			);
		});
		dlg.show();
	}

	// ------------------------------------------------------- to'lov so'rovi dialogi

	function sorovDialog(mavjud) {
		// himoya: hujjat bo'lmagan narsa (masalan, event) kelsa — yangi rejim
		if (mavjud && !mavjud.name) mavjud = null;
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
				{ fieldname: "summa", label: "Summa (so'm)", fieldtype: "Float", reqd: 1,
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
						dlg.refresh();
					} },
				{ fieldname: "party", label: "Kontragent", fieldtype: "Dynamic Link", options: "party_type",
					// dialogda frm yo'q — dynamic link doctype'ni shu orqali oladi
					get_options: () => dlg.get_value("party_type"),
					default: (mavjud && mavjud.party) || "",
					depends_on: "eval:['Customer','Supplier','Shareholder','Employee'].includes(doc.party_type)" },
				{ fieldtype: "Column Break" },
				// Schyot (CoA) so'rovda YOZILMAYDI — so'rov yozuvchi (CEO, ta'minotchi)
				// faqat «nima uchun»ni tanlaydi; schyotni to'lov paytida kassir oladi:
				// modda katalogidagi birinchi schyot Kassa'ga avto qo'yiladi.
				{ fieldname: "katalog", label: "Xarajat moddasi (nima uchun)", fieldtype: "Link",
					options: "Budjet Modda Katalogi",
					default: (mavjud && mavjud.katalog) || "",
					depends_on: "eval:doc.transaction_type=='Расход'",
					description: "Bo'sh qoldirilsa qoidalardan avto topiladi. Schyot (CoA) to'lov paytida shu moddaning katalogidan avtomatik olinadi.",
					get_query: () => ({ filters: { turi: "Chiqim", faol: 1 } }) },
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
