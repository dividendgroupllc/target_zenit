// Copyright (c) 2026, Target Zenit — Investor paneli (professional, bo'limli)
frappe.pages["investor-dashboard"].on_page_load = function (wrapper) {
	new TZInvestorDashboard(wrapper);
};

class TZInvestorDashboard {
	constructor(wrapper) {
		this.wrapper = $(wrapper);
		this.page = frappe.ui.make_app_page({ parent: wrapper, title: __("Investor paneli"), single_column: true });
		this.data = null;
		this.active = "overview";
		this.state = { from_date: frappe.datetime.month_start(), to_date: frappe.datetime.get_today() };
		// kassa/pul oqimi interaktiv holati
		this.cfMetric = "kirim";     // opening | kirim | chiqim | closing
		this.cfCcy = null;           // valyuta filtri (USD/UZS...)
		this.cfFlow = null;          // batafsil jadval: null | 'kirim' | 'chiqim'
		this.budgetView = null;      // budjet breakdown: null | 'budget' | 'normal'
		// kontragent jadvali holati
		this.ktFilter = { party_type: "Supplier", party: "", currency: "", party_group: "" };
		this.kontragent = null;
		// Balans (balance sheet) holati
		this.bs = null;
		this.bsCat = null;          // Umumiy tabdagi to'liq ro'yxat — toifa kesimida (group_by=category)
		this.bsOpen = new Set();                 // ochilgan daraxt tugunlari
		this.bsOpt = { acc: 1, fb: 1, per: "" }; // yig'ilgan qiymat / default finance book / davr ustunlari
		// Umumiy tab — karta batafsili: null | 'students' | 'debitorka' | 'kreditorka' | 'cash'
		this.ovDetail = null;
		this.ovStudents = null;     // o'quvchilar to'liq ro'yxati (kesh)
		this.ovStudOpen = new Set(); // ochilgan sinflar (o'quvchilar paneli)
		this.ovStudQ = "";           // o'quvchi qidiruv matni
		// o'quvchilar paneli ko'rinish rejimi (tepadagi chiplar bilan almashadi):
		// 'all' — hammasi | 'contracted' — faqat shartnomalilar | 'classes' — faqat sinflar
		// ro'yxati (yig'ilgan) | 'nogroup' — faqat sinfga biriktirilmaganlar
		this.ovStudMode = "all";
		this.ovCash = null;         // kassa batafsil (kesh)
		this.ovCashGroup = null;    // batafsil panel guruhi: 'cash' | 'transit' (server shunga ko'ra cheklaydi)
		this.ovCashAccs = [];       // kassa batafsilda tanlangan hisoblar (bo'sh = guruhning hammasi)
		this.ovCashOps = [];        // Kassa operatsiya turi filtri (bo'sh = hammasi)
		this.mselOpen = null;       // ochiq turgan ko'p tanlovli menyu kaliti (sahifada bittasi)
		this.cfAcc = null;          // kassa/pul oqimida bosilgan hisob (harakatlari pastda ochiladi)
		this.personal = null;       // Personal bo'limi ma'lumoti (kesh)
		this.personalCats = [];     // kategoriya filtri (bo'sh = hammasi)
		this.personalQ = "";        // ism bo'yicha qidiruv
		this.personalMonths = []; this.personalNach = [];   // "qaysi oy uchun" filtri (bo'sh = davr oylari)
		this.personalNach = [];     // nachisleniya holati: "qilingan" / "qilinmagan"
		this.persMonths = {};       // kontragent oy-kesimi keshi (pt|party -> months)
		this.cfAccTx = null;        // o'sha hisob harakatlari (kesh)
		this.months_uz = ["Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun", "Iyul", "Avgust", "Sentyabr", "Oktyabr", "Noyabr", "Dekabr"];
		this.tabs = [
			{ key: "overview", label: "Umumiy" },
			{ key: "cashflow", label: "Kassa va pul oqimi" },
			{ key: "qarz", label: "Debitorka" },
			{ key: "tushum", label: "Kassaga tushum" },
			{ key: "debts", label: "Qarzdorlik" },
			{ key: "personal", label: "Personal" },
			{ key: "balance", label: "Balans" },
			{ key: "oqit", label: "O'qituvchilar" },
		];
		this.oqit = null;           // o'qituvchilar samaradorligi (kesh)
		this.oqitSort = "soat";     // tartib: soat | davomat | oyna
		// O'quvchi qarz/tushum ma'lumot qatlami (hozircha faqat Kassaga tushum tabi ishlatadi)
		this.qt = null;             // get_qarz_tushum natijasi (kesh)
		this.qtPeriod = null;       // null = birinchi yuklashda joriy oy | "all" | "YYYY-MM"
		this.quHover = null;        // Kassaga tushum grafigi hover indeksi
		// Debitorka (Tolov Rejasi manbasi) holati
		this.qd = null;             // get_debitorka natijasi (kesh)
		this.qdCat = "all";         // sinflar kesimi kategoriya filtri
		this.qdOpen = new Set();    // ochilgan sinflar ("kim qarz" ro'yxati)
		this.qdHover = null;        // grafik hover indeksi (oylik/kunlik)
		this.qdView = "oy";         // grafik rejimi: "oy" | "kun"
		this.qdOyCat = "all";       // kategoriya filtri (tepadagi karta bosiladi): "all" | KATLAR
		this.qdOylar = [];          // oy filtri (ko'p tanlov, label'lar; bo'sh = hammasi)
		this.qdAvOpen = false;      // avanslar ro'yxati ochiq/yopiq
		this.qdJeCats = new Set();  // investorlarga chiqqanlar: ochilgan kategoriyalar
		// kassa hisob kartalari uchun rang palitrasi (har shot alohida rang)
		this.acctColors = ["var(--c1)", "var(--c2)", "var(--c3)", "var(--c4)", "var(--c6)", "var(--good)", "var(--warn)", "var(--c5)"];
		this.make_skeleton();
		this.load_data();
	}

	// ================= helpers =================
	ccyLabel(c) { return c === "UZS" ? "so'm" : (c || ""); }
	esc(s) { return frappe.utils.escape_html(String(s == null ? "" : s)); }
	acctName(a) { return String(a || "").replace(/\s*-\s*[A-Z]{1,4}\s*$/, ""); } // " - TZ" suffiksni olib tashlash
	dmy(s) { const p = String(s || "").slice(0, 10).split("-"); return p.length === 3 ? `${p[2]}.${p[1]}.${p[0]}` : String(s || ""); }

	fmt(n) { // to'liq, bo'shliqli
		n = Math.round(Number(n) || 0);
		const s = Math.abs(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, " ");
		return (n < 0 ? "−" : "") + s;
	}
	kc(n) { // kompakt (mlrd/mln/ming) — vergul kasr
		const v = Number(n) || 0, a = Math.abs(v), sg = v < 0 ? "−" : "";
		if (a >= 1e9) return sg + (a / 1e9).toFixed(2).replace(".", ",") + " mlrd";
		if (a >= 1e6) return sg + (a / 1e6).toFixed(1).replace(".", ",") + " mln";
		if (a >= 1e3) return sg + Math.round(a / 1e3) + " ming";
		return sg + Math.round(a);
	}
	m1(n) { return ((Number(n) || 0) / 1e6).toFixed(1).replace(".", ","); } // mln son (chartlar)
	kcT(n) { // juda ixcham (kalendar katagi uchun): 1,2M · 450k · 3B
		const v = Math.abs(Number(n) || 0);
		if (v >= 1e9) return (v / 1e9).toFixed(1).replace(".", ",") + "B";
		if (v >= 1e6) return (v / 1e6).toFixed(v >= 1e7 ? 0 : 1).replace(".", ",") + "M";
		if (v >= 1e3) return Math.round(v / 1e3) + "k";
		return Math.round(v);
	}
	m2(n) { // 2 kasrli to'liq son (USD kabi valyutalar uchun): 1 733,33
		n = Number(n) || 0;
		const neg = n < 0 ? "−" : "";
		const a = Math.abs(n).toFixed(2).split(".");
		return neg + a[0].replace(/\B(?=(\d{3})+(?!\d))/g, " ") + "," + a[1];
	}
	mAmt(n, c) { return c === "UZS" ? this.fmt(n) : this.m2(n); } // so'm butun, boshqa valyuta 2 kasr

	badge(cmp, opt) {
		opt = opt || {};
		if (!cmp) return "";
		const invert = !!opt.invert, label = opt.label || "oldingi davr", p = cmp.delta_pct;
		if (p === null || p === undefined) {
			if (Math.abs(cmp.value) < 0.5 && Math.abs(cmp.prev) < 0.5) return "";
			return `<span class="delta up">yangi <span class="dl">${label}</span></span>`;
		}
		if (Math.abs(p) < 0.05) return `<span class="delta flat">≈0% <span class="dl">${label}</span></span>`;
		const good = invert ? p < 0 : p > 0;
		return `<span class="delta ${good ? "up" : "down"}">${p > 0 ? "▲" : "▼"} ${Math.abs(p).toFixed(1)}% <span class="dl">${label}</span></span>`;
	}

	// ================= skeleton =================
	make_skeleton() {
		this.page.main.addClass("tz-inv");
		this.wrapper.find(".layout-main-section-wrapper").addClass("tz-fullbleed-wrap");
		this.wrapper.find(".container").addClass("tz-container-fluid");
		this.page.main.removeClass("frappe-card");
		this.page.main.html(`
			<div class="topbar">
				<div><h1>Investor paneli</h1><div class="sub tz-ctx"></div></div>
				<div class="spacer"></div>
				<div class="daterange">
					<label>dan</label><input type="date" class="form-control tz-from" value="${this.state.from_date}">
					<label>gacha</label><input type="date" class="form-control tz-to" value="${this.state.to_date}">
					<div class="presets tz-presets">
						<button data-preset="month">Bu oy</button>
						<button data-preset="quarter">Chorak</button>
						<button data-preset="year">Bu yil</button>
					</div>
				</div>
				<button class="refresh tz-refresh"><span class="dot"></span> Yangilash</button>
				<a class="refresh tz-sn-link" href="/app/sotuv-nazorati"
					title="Sotuv bo'limi nazorati — alohida sahifa">Sotuv nazorati ↗</a>
			</div>
			<div class="tabnav tz-tabs"></div>
			<div class="tz-future" style="display:none"></div>
			<div class="tz-body"><div class="tz-loader">Ma'lumot yuklanyapti…</div></div>
		`);
		this.page.main.find(".tz-from").on("change", (e) => { this.state.from_date = e.target.value; this.load_data(); });
		this.page.main.find(".tz-to").on("change", (e) => { this.state.to_date = e.target.value; this.load_data(); });
		this.page.main.find(".tz-refresh").on("click", () => this.load_data());
		this.page.main.find(".tz-presets").on("click", "button", (e) => this.applyPreset($(e.currentTarget).data("preset")));

		const nav = this.page.main.find(".tz-tabs");
		this.tabs.forEach((t) => nav.append(`<button data-k="${t.key}" class="${t.key === this.active ? "on" : ""}">${t.label}</button>`));
		nav.on("click", "button", (e) => {
			this.active = $(e.currentTarget).data("k");
			nav.find("button").removeClass("on");
			$(e.currentTarget).addClass("on");
			this.renderTab();
		});

		// kassa/pul oqimi — bitta jadval: tanlovlar o'zaro istisno (birini bossa boshqasi o'chadi)
		const body = this.page.main.find(".tz-body");
		// valyuta va kirim/chiqim BIRGA ishlaydi (USD + davriy kirim = USD kirimlar ro'yxati)
		body.on("click", "[data-cf-ccy]", (e) => {
			const c = String($(e.currentTarget).data("cf-ccy"));
			this.cfCcy = (this.cfCcy === c) ? null : c;
			this.budgetView = null;   // budjet bilan esa birga emas
			this.renderTab();
		});
		// Hisoblar kesimi — hisobni bosib uning harakatlarini ochish/yopish
		body.on("click", "[data-cfacc]", (e) => {
			const a = String($(e.currentTarget).attr("data-cfacc"));
			this.cfAcc = (this.cfAcc === a) ? null : a;
			this.renderTab();
		});
		body.on("click", "[data-cf-flow]", (e) => {
			const f = String($(e.currentTarget).data("cf-flow"));
			this.cfFlow = (this.cfFlow === f) ? null : f;
			this.budgetView = null;
			this.renderTab();
		});
		body.on("click", "[data-budget]", (e) => {
			const k = String($(e.currentTarget).data("budget"));
			this.budgetView = (this.budgetView === k) ? null : k;
			this.cfCcy = null; this.cfFlow = null;
			this.renderTab();
		});
		// Umumiy tab — asosiy ko'rsatkich kartalari: bosilganda to'liq ma'lumot pastda ochiladi.
		// "Balance" kartasi esa to'g'ridan-to'g'ri Balans bo'limini ochadi.
		body.on("click", "[data-ov]", (e) => {
			const k = String($(e.currentTarget).data("ov"));
			if (k === "balance") { this.gotoTab("balance"); return; }
			const opening = this.ovDetail !== k;
			// Pul kartalari: batafsil panel FAQAT kartaning o'z guruhini ko'radi — server
			// (get_cash_detail group param) boshqa guruh hisoblarini umuman qaytarmaydi.
			if (opening && (k === "cash" || k === "cash_transit")) {
				this.ovCashGroup = k === "cash_transit" ? "transit" : "cash";
				this.ovCashAccs = [];
				this.ovCash = null; // guruh o'zgardi — keshni tashlab qayta yuklaymiz
			}
			this.ovDetail = opening ? k : null;
			this.renderTab();
			if (this.ovDetail) {
				const el = this.page.main.find(".tz-ov-detail")[0];
				if (el && el.scrollIntoView) el.scrollIntoView({ behavior: "smooth", block: "start" });
			}
		});
		// Umumiy tab — kassa batafsil: hisob chipini bosib faqat o'sha hisob harakatini ko'rish
		body.on("click", "[data-ovcash-acc]", (e) => {
			const a = String($(e.currentTarget).attr("data-ovcash-acc"));
			const i = this.ovCashAccs.indexOf(a);
			if (i === -1) this.ovCashAccs.push(a); else this.ovCashAccs.splice(i, 1);
			this.loadOvCash(true);
		});
		// Personal — qatorni bosib kontragentning oy kesimini ochish/yopish
		body.on("click", "tr.pers-row", (e) => this.togglePersMonths($(e.currentTarget)));
		// Kassa filtrlari — ko'p tanlovli menyular (hisoblar / operatsiya turi)
		body.on("click", "[data-mselbtn]", (e) => {
			e.stopPropagation();
			const k = String($(e.currentTarget).attr("data-mselbtn"));
			this.mselOpen = (this.mselOpen === k) ? null : k;
			if (k === "acc" || k === "op") this.paintCashFilter();
			else if (k === "qdoy") this.paintQdOyFilter();
			else this.paintPersonalFilter();
		});
		body.on("click", ".tz-msel-menu", (e) => e.stopPropagation());
		body.on("change", "[data-mselopt]", (e) => {
			const k = String($(e.currentTarget).attr("data-mselopt"));
			const v = String($(e.currentTarget).val());
			const list = this.mselList(k);
			const i = list.indexOf(v);
			if (i === -1) list.push(v); else list.splice(i, 1);
			this.mselApply(k);
		});
		body.on("click", "[data-mselclear]", (e) => {
			e.stopPropagation();
			const k = String($(e.currentTarget).attr("data-mselclear"));
			this[this.MSEL[k]] = [];
			this.mselApply(k);
		});
		// menyudan tashqariga bosilsa — yopiladi
		$(document).off("click.tzmsel").on("click.tzmsel", () => {
			if (this.mselOpen) { this.mselOpen = null; this.repaintMsel(); }
		});
		// Umumiy tab — o'quvchilar paneli: sinfni bosib ochish/yopish, qidiruv
		body.on("click", "[data-ovsg]", (e) => {
			const g = String($(e.currentTarget).attr("data-ovsg"));
			if (this.ovStudMode === "classes") {
				// sinflar ro'yxati rejimida sinf bosilsa — to'liq rejimga o'tib, shu sinf ochiladi
				this.ovStudMode = "all";
				this.ovStudOpen = new Set([g]);
			} else if (this.ovStudOpen.has(g)) this.ovStudOpen.delete(g);
			else this.ovStudOpen.add(g);
			this.paintOvStudents();
		});
		body.on("input", ".tz-ovstud-filter", (e) => {
			this.ovStudQ = String(e.target.value || "").trim().toLowerCase();
			this.paintOvStudents();
		});
		// o'quvchilar paneli — tepadagi chiplar (faol/shartnoma/sinf/sinfsiz) rejimni almashtiradi
		body.on("click", "[data-ovsm]", (e) => {
			const m = String($(e.currentTarget).attr("data-ovsm"));
			this.ovStudMode = (this.ovStudMode === m) ? "all" : m;   // qayta bosilsa — hammasi
			if (this.ovStudMode === "classes") this.ovStudOpen.clear();
			this.paintOvStudents();
		});
		// kontragent filtrlari
		body.on("change", ".tz-kt-type", (e) => {
			this.ktFilter.party_type = e.target.value; this.ktFilter.party = ""; this.ktFilter.party_group = "";
			this.loadKontragentParties(); this.loadKontragentGroups(); this.loadKontragent();
		});
		body.on("change", ".tz-kt-party", (e) => { this.ktFilter.party = e.target.value; this.loadKontragent(); });
		body.on("change", ".tz-kt-group", (e) => { this.ktFilter.party_group = e.target.value; this.loadKontragent(); });
		body.on("change", ".tz-kt-ccy", (e) => { this.ktFilter.currency = e.target.value; this.loadKontragent(); });
		// Qarz/tushum — davr tugmalari va tushum grafigi hover
		body.on("click", "[data-qtp]", (e) => {
			this.qtPeriod = String($(e.currentTarget).attr("data-qtp"));
			this.renderTab();
		});
		body.on("mouseenter focus", "[data-qui]", (e) => {
			this.quHover = parseInt($(e.currentTarget).attr("data-qui"), 10);
			this.paintQuTip();
		});
		body.on("mouseleave", ".qu-plot", () => { this.quHover = null; this.paintQuTip(); });
		// Debitorka — kategoriya filtri, sinf ochish/yopish, oylik grafik hover, qidiruv
		body.on("click", "[data-qdc]", (e) => {
			this.qdCat = String($(e.currentTarget).attr("data-qdc"));
			this.renderTab();
		});
		body.on("click", "[data-qdsinf]", (e) => {
			const s = String($(e.currentTarget).attr("data-qdsinf"));
			if (this.qdOpen.has(s)) this.qdOpen.delete(s); else this.qdOpen.add(s);
			this.renderTab();
			const el = this.page.main.find(`[data-qdblock="${CSS.escape(s)}"]`)[0];
			if (el && this.qdOpen.has(s) && el.scrollIntoView) el.scrollIntoView({ behavior: "smooth", block: "nearest" });
		});
		body.on("mouseenter focus", "[data-qdi]", (e) => {
			this.qdHover = parseInt($(e.currentTarget).attr("data-qdi"), 10);
			this.paintQdTip();
		});
		body.on("mouseleave", ".qd-chartbox", () => { this.qdHover = null; this.paintQdTip(); });
		body.on("input", ".qd-search", (e) => this.qdFilter(String(e.target.value || "")));
		body.on("click", "[data-qdv]", (e) => {
			this.qdView = String($(e.currentTarget).attr("data-qdv"));
			this.qdHover = null;
			this.renderTab();
		});
		// kategoriya filtri — tepadagi guruh kartasi bosiladi (toggle)
		body.on("click", "[data-qdkat]", (e) => {
			const k = String($(e.currentTarget).attr("data-qdkat"));
			this.qdOyCat = this.qdOyCat === k ? "all" : k;
			this.qdHover = null;
			this.renderTab();
		});
		body.on("click", "[data-qdjec]", (e) => {
			const n = String($(e.currentTarget).attr("data-qdjec"));
			if (this.qdJeCats.has(n)) this.qdJeCats.delete(n); else this.qdJeCats.add(n);
			this.renderTab();
		});
		body.on("click", "[data-qdav]", (e) => {
			this.qdAvOpen = !this.qdAvOpen;
			this.renderTab();
			if (this.qdAvOpen) {
				const el = this.page.main.find(".qd-avlist")[0];
				if (el && el.scrollIntoView) el.scrollIntoView({ behavior: "smooth", block: "nearest" });
			}
		});
		// Balans (balance sheet) — davr/checkbox'lar va daraxtni ochish/yopish
		body.on("change", ".tz-bs-per", (e) => { this.bsOpt.per = e.target.value || ""; this.bs = null; this.bsCat = null; this.loadBs(); });
		body.on("change", ".tz-bs-acc", (e) => { this.bsOpt.acc = e.target.checked ? 1 : 0; this.bs = null; this.bsCat = null; this.loadBs(); });
		body.on("change", ".tz-bs-fb", (e) => { this.bsOpt.fb = e.target.checked ? 1 : 0; this.bs = null; this.bsCat = null; this.loadBs(); });
		body.on("click", "[data-bs-k]", (e) => {
			const k = String($(e.currentTarget).attr("data-bs-k"));
			if (this.bsOpen.has(k)) this.bsOpen.delete(k); else this.bsOpen.add(k);
			// daraxt Umumiy tabdagi debitorka/kreditorka panelida ham ishlatiladi
			if (this.active === "overview") this.paintOvBs(); else this.paintBs();
		});
		body.on("input", ".tz-pers-search", (e) => {
			this.personalQ = String(e.target.value || "").trim().toLowerCase();
			this.paintPersonal(true);
		});
	}

	gotoTab(key) {
		this.active = key;
		const nav = this.page.main.find(".tz-tabs");
		nav.find("button").removeClass("on");
		nav.find(`button[data-k="${key}"]`).addClass("on");
		this.renderTab();
	}

	applyPreset(p) {
		const t = frappe.datetime.get_today();
		const d = frappe.datetime.str_to_obj(t);
		let from;
		if (p === "month") from = frappe.datetime.month_start();
		else if (p === "year") from = d.getFullYear() + "-01-01";
		else if (p === "quarter") {
			const qm = Math.floor(d.getMonth() / 3) * 3 + 1;
			from = d.getFullYear() + "-" + String(qm).padStart(2, "0") + "-01";
		}
		this.state.from_date = from; this.state.to_date = t;
		this.page.main.find(".tz-from").val(from);
		this.page.main.find(".tz-to").val(t);
		this.load_data();
	}

	load_data() {
		this.kontragent = null;
		this.bs = null;
		this.bsCat = null;
		this.ovStudents = null;
		this.ovCash = null;
		this.cfAcc = null; this.cfAccTx = null;
		this.personal = null; this.personalCats = []; this.personalQ = "";
		this.personalMonths = []; this.personalNach = [];
		this.persMonths = {};
		this._ovBsAuto = null;
		this.qt = null; this._qtS = null; this.quHover = null;
		this.qd = null; this.qdHover = null; this.qdOpen = new Set(); this.qdAvOpen = false; this.qdJeCats = new Set();
		this.page.main.find(".tz-body").html(`<div class="tz-loader">Ma'lumot yuklanyapti…</div>`);
		frappe.call({
			method: "target_zenit.target_zenit.page.investor_dashboard.investor_dashboard.get_dashboard_data",
			args: { from_date: this.state.from_date, to_date: this.state.to_date },
		}).then((r) => { this.data = r.message || {}; this.afterLoad(); })
			.catch(() => this.page.main.find(".tz-body").html(`<div class="empty-hint">Ma'lumotni yuklab bo'lmadi.</div>`));
	}

	afterLoad() {
		const m = this.data.meta || {};
		this.page.main.find(".tz-ctx").text(
			`${m.company || ""} · ${m.period ? m.period.label : ""} · taqqoslash: ${m.prev_label || ""}`);
		const fb = this.page.main.find(".tz-future");
		if (m.is_future) fb.show().html(`⚠️ Tanlangan oraliq kelajakda — ba'zi ko'rsatkichlar hali to'lmagan.`);
		else fb.hide();
		this.renderTab();
	}

	renderTab() {
		if (!this.data || !this.data.meta) return;
		const body = this.page.main.find(".tz-body");
		const fn = { overview: "renderOverview", cashflow: "renderCashflow", qarz: "renderQarz", tushum: "renderTushum", debts: "renderDebts", personal: "renderPersonal", balance: "renderBalance", oqit: "renderOqit" }[this.active];
		body.html(this[fn]());
		if (this.active === "tushum") this.paintQuTip();
		if (this.active === "qarz") this.paintQdTip();
		body.find("[data-tt]").each((i, el) => { $(el).attr("title", $(el).data("tt")); });
	}

	// ================= UI atoms =================
	card(inner, cls) { return `<div class="card ${cls || ""}">${inner}</div>`; }
	sec(title, sub) { return `<div class="sec-h"><h2>${this.esc(title)}</h2>${sub ? `<span>${this.esc(sub)}</span>` : ""}</div>`; }

	kpi(o) {
		const badges = [this.badge(o.cmp, { invert: o.invert }), o.cmpYoy ? this.badge(o.cmpYoy, { invert: o.invert, label: (this.data.meta.yoy_label || "") + "ga" }) : ""].filter(Boolean).join("");
		const clickAttr = o.click ? o.click : "";
		return `<div class="card kpi ${o.cls || ""}" ${clickAttr}>
			<div class="lab"><span class="pin" style="background:${o.pin || "var(--brand)"}"></span> ${this.esc(o.label)}</div>
			<div class="val num" ${o.valColor ? `style="color:${o.valColor}"` : ""} ${o.tt ? `data-tt="${this.esc(o.tt)}"` : ""}>${o.value}${o.unit ? ` <span class="cur">${o.unit}</span>` : ""}</div>
			${o.sub ? `<div class="sub num">${o.sub}</div>` : ""}
			${o.noBadge ? "" : `<div class="badges">${badges || "<span class='muted-s'>taqqoslash yo'q</span>"}</div>`}
		</div>`;
	}

	moneyKpi(o) { // pul KPI — kompakt + to'liq tooltip. o.ccy — valyutani majburlash
		const cur = o.ccy || this.data.meta.currency;
		o.value = this.kc(o.raw);
		o.unit = o.unit || this.ccyLabel(cur);
		o.tt = this.fmt(o.raw) + " " + this.ccyLabel(cur);
		return this.kpi(o);
	}

	hbars(items, color) {
		if (!items || !items.length) return `<div class="empty-hint">Ma'lumot yo'q.</div>`;
		const max = Math.max(1, ...items.map((i) => Math.abs(i.amount)));
		return `<div class="hbars">` + items.map((it) => `
			<div class="hb">
				<div class="hb-t"><span>${this.esc(it.label)}</span><b class="num" data-tt="${this.fmt(it.amount)}">${this.kc(it.amount)}${it.currency && it.currency !== this.data.meta.currency ? " " + this.esc(it.currency) : ""}</b></div>
				<div class="hb-track"><span style="width:${Math.max(2, Math.abs(it.amount) / max * 100)}%;background:${color}"></span></div>
			</div>`).join("") + `</div>`;
	}

	donutSvg(segs, colors, big, cap) {
		let off = 0, c = "";
		segs.forEach((s, i) => {
			const pct = Math.max(0, s.pct || 0), seg = Math.max(0, pct - 1.2);
			c += `<circle cx="70" cy="70" r="54" fill="none" stroke="${colors[i % colors.length]}" stroke-width="18" pathLength="100" stroke-dasharray="${seg.toFixed(1)} ${(100 - seg).toFixed(1)}" stroke-dashoffset="${(-off).toFixed(1)}"/>`;
			off += pct;
		});
		return `<div class="donut"><svg width="140" height="140" viewBox="0 0 140 140" style="transform:rotate(-90deg)" aria-hidden="true">
			<circle cx="70" cy="70" r="54" fill="none" stroke="var(--line)" stroke-width="18"/>${c}</svg>
			<div class="center"><div class="big num">${big}</div><div class="cap">${cap}</div></div></div>`;
	}

	lineChart(labels, series) {
		if (!labels || !labels.length) return `<div class="empty-hint">Ma'lumot yo'q.</div>`;
		const W = 760, H = 240, pL = 54, pR = 16, pT = 18, pB = 30, n = labels.length;
		let max = 1; series.forEach((s) => s.data.forEach((v) => { if (v > max) max = v; }));
		const xat = (i) => pL + (n === 1 ? 0 : i * (W - pL - pR) / (n - 1));
		const yat = (v) => (H - pB) - (Math.max(0, v) / max) * (H - pT - pB);
		const line = (a) => a.map((v, i) => `${xat(i).toFixed(1)},${yat(v).toFixed(1)}`).join(" ");
		const grid = [0, .5, 1].map((f) => { const y = (H - pB) - f * (H - pT - pB); return `<line x1="${pL}" y1="${y}" x2="${W - pR}" y2="${y}" stroke="var(--line)"/><text x="${pL - 8}" y="${y + 4}" fill="var(--muted)" font-size="11" text-anchor="end">${this.m1(max * f)}</text>`; }).join("");
		const labs = labels.map((m, i) => (n <= 12) ? `<text x="${xat(i)}" y="${H - 8}" fill="var(--muted)" font-size="10.5" text-anchor="middle">${this.esc(m)}</text>` : "").join("");
		const paths = series.map((s) => {
			const area = s.fill ? `<polygon points="${line(s.data)} ${xat(n - 1).toFixed(1)},${H - pB} ${xat(0).toFixed(1)},${H - pB}" fill="${s.color}" opacity="0.09"/>` : "";
			return `${area}<polyline points="${line(s.data)}" fill="none" stroke="${s.color}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/><circle cx="${xat(n - 1)}" cy="${yat(s.data[n - 1])}" r="4" fill="${s.color}" stroke="var(--card)" stroke-width="2"/>`;
		}).join("");
		return `<svg width="100%" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img"><g>${grid}</g>${paths}<g>${labs}</g></svg>`;
	}

	barChart(labels, values, opt) {
		opt = opt || {};
		if (!labels || !labels.length) return `<div class="empty-hint">Ma'lumot yo'q.</div>`;
		const max = Math.max(1, ...values.map((v) => Math.abs(v)));
		return `<div class="vbars">` + labels.map((l, i) => {
			const v = values[i], h = Math.max(3, Math.abs(v) / max * 100), neg = v < 0;
			return `<div class="col"><span class="vl num" data-tt="${this.fmt(v)}">${v ? this.m1(v) : ""}</span>
				<div class="bwrap"><div class="bar ${neg ? "neg" : "pos"}" style="height:${h}%;background:${neg ? "var(--bad)" : (opt.color || "var(--good)")}"></div></div>
				<span class="lb">${this.esc(l)}</span></div>`;
		}).join("") + `</div>`;
	}

	// ================= TAB: Overview =================
	renderOverview() {
		const o = this.data.overview;
		const c = o.cards || {};
		let h = this.sec("Asosiy ko'rsatkichlar", `${this.dmy(c.as_of || this.state.to_date)} holatiga · kartani bosing — to'liq ma'lumot pastda ochiladi`);
		h += `<div class="grid cols-6 mb">
			${this.ovStudentsCard(o, c.students_by_group || [])}
			${this.ovDebtCard("Debitorka (bizga qarz)", c.debitorka, "var(--good)", "var(--good-ink)", "debitorka")}
			${this.ovDebtCard("Kreditorka (biz qarz)", c.kreditorka, "var(--bad)", "var(--bad-ink)", "kreditorka")}
			${this.ovCashCard(c.cash || [], "cash", "Hisobdagi pullar", "var(--brand)", "var(--brand-ink)",
				"Hisoblar kesimida", "Qoldiq yo'q.")}
			${this.ovCashCard(c.cash_transit || [], "cash_transit", "Jarayondagi pullar", "var(--warn)", "var(--warn-ink)",
				"Bankdagi tranzit hisoblar — asosiy hisobga o'tkazilguncha", "Jarayonda pul yo'q.")}
			${this.ovBalanceCard(c.balance)}
		</div>`;
		h += `<div class="tz-ov-detail">${this.ovDetailPanel()}</div>`;
		return h + this.note();
	}

	// ---- Umumiy tab: taqsimotli kartalar (mockup dizayni) ----
	// DIQQAT: Umumiy tabda raqamlar YAXLITLANMAYDI (investor talabi) — bsFmt to'liq son,
	// kasri bo'lsa u ham ko'rsatiladi. Ixcham kc() bu tabda ishlatilmaydi.
	ovAmount(v, cur, color) {
		return `<span class="num" style="color:${color}" data-tt="${this.bsFmt(v)} ${this.esc(cur)}">${this.bsFmt(v)} <small>${this.esc(cur)}</small></span>`;
	}

	ovRow(label, right) {
		return `<div class="ov-row"><span class="ov-lab ell" data-tt="${label}">${label}</span>${right}</div>`;
	}

	ovTotals(list, ink) {
		return (list || []).length
			? list.map((cc) => `<div class="ov-total num" style="color:${ink}" data-tt="${this.bsFmt(cc.total)} ${this.esc(cc.currency)}">${this.bsFmt(cc.total)} <span class="cur">${this.ccyLabel(cc.currency)}</span></div>`).join("")
			: `<div class="ov-total num muted-s">0</div>`;
	}

	ovOpenHint(key, label) {
		const on = this.ovDetail === key;
		return `<div class="ov-open">${on ? "▴ Yopish" : `▾ ${label || "Batafsil"}`}</div>`;
	}

	ovDebtCard(title, list, pin, ink, key) {
		list = list || [];
		const rows = list.map((cc) => (cc.items || []).map((it) =>
			this.ovRow(this.esc(it.label), this.ovAmount(it.amount, cc.currency, ink))).join("")).join("");
		return `<div class="card kpi ov-card clickable${this.ovDetail === key ? " active" : ""}" data-ov="${key}" style="border-top:3px solid ${pin}">
			<div class="lab"><span class="pin" style="background:${pin}"></span> ${title}</div>
			<div class="ov-totals">${this.ovTotals(list, ink)}</div>
			<div class="ov-cap">Toifalar kesimida</div>
			<div class="ov-list">${rows || `<div class="empty-hint">Qarzdorlik yo'q.</div>`}</div>
			${this.ovOpenHint(key, "Kontragentlar kesimida to'liq")}
		</div>`;
	}

	ovStudentsCard(o, groups) {
		const act = o.active_students || 0, con = o.contracted_students || 0;
		const pct = act ? Math.round(con / act * 100) : 0;
		const rows = groups.map((g) => this.ovRow(this.esc(g.label), `<span class="num">${g.students}</span>`)).join("");
		return `<div class="card kpi ov-card clickable${this.ovDetail === "students" ? " active" : ""}" data-ov="students" style="border-top:3px solid var(--c2)">
			<div class="lab"><span class="pin" style="background:var(--c2)"></span> O'quvchilar</div>
			<div class="ov-totals">
				<div class="ov-total num">${this.fmt(act)} <span class="cur">faol</span></div>
				<div class="ov-sub num">Shartnoma qilingan: <b style="color:var(--good-ink)">${this.fmt(con)}</b> · ${pct}%</div>
			</div>
			<div class="ov-cap">Sinflar kesimida</div>
			<div class="ov-list ov-2col">${rows || `<div class="empty-hint">Sinf (Student Group) ma'lumoti yo'q.</div>`}</div>
			${this.ovOpenHint("students", "To'liq ro'yxat (kim qaysi sinfda)")}
		</div>`;
	}

	// Pul kartasi — "Hisobdagi pullar" (key="cash") va "Jarayondagi pullar" (key="cash_transit")
	// bitta shaklda chiziladi; farqi faqat sarlavha/rang/izoh va bosilganda ochiladigan
	// batafsil panel qaysi hisoblar bilan filtrlashi.
	ovCashCard(list, key, title, pin, ink, cap, empty) {
		list = list || [];
		const rows = list.map((cc) => (cc.items || []).map((it) =>
			this.ovRow(this.esc(this.acctName(it.label)),
				this.ovAmount(it.amount, cc.currency, it.amount < 0 ? "var(--bad-ink)" : "var(--ink)"))).join("")).join("");
		return `<div class="card kpi ov-card clickable${this.ovDetail === key ? " active" : ""}" data-ov="${key}" style="border-top:3px solid ${pin}">
			<div class="lab"><span class="pin" style="background:${pin}"></span> ${title}</div>
			<div class="ov-totals">${this.ovTotals(list, ink)}</div>
			<div class="ov-cap">${cap}</div>
			<div class="ov-list">${rows || `<div class="empty-hint">${empty}</div>`}</div>
			${this.ovOpenHint(key, "Oxirgi harakatlar (tranzaksiyalar)")}
		</div>`;
	}

	ovBalanceCard(b) {
		if (!b) return `<div class="card kpi ov-card clickable" data-ov="balance" style="border-top:3px solid var(--c5)"><div class="lab"><span class="pin" style="background:var(--c5)"></span> Balance</div><div class="empty-hint">Balans ma'lumoti yo'q.</div>${this.ovOpenHint("balance", "Balans bo'limini ochish")}</div>`;
		const cur = b.currency, wc = b.working_capital;
		const de = b.debt_to_equity;
		return `<div class="card kpi ov-card clickable" data-ov="balance" style="border-top:3px solid var(--c5)">
			<div class="lab"><span class="pin" style="background:var(--c5)"></span> Balance</div>
			<div class="ov-totals">
				<div class="ov-sub">Working Capital (aylanma kapital)</div>
				<div class="ov-total num" style="color:${(wc || 0) < 0 ? "var(--bad-ink)" : "var(--good-ink)"}" data-tt="${wc == null ? "" : this.bsFmt(wc) + " " + this.esc(cur)}">${wc == null ? "—" : this.bsFmt(wc)} <span class="cur">${this.ccyLabel(cur)}</span></div>
				<div class="ov-sub num">Debt-to-Equity: <b>${de == null ? "—" : String(de).replace(".", ",")}</b></div>
			</div>
			<div class="ov-cap">Jami (uzoq muddatli ham kiradi)</div>
			<div class="ov-list">
				${this.ovRow("Total Assets", this.ovAmount(b.assets, cur, "var(--good-ink)"))}
				${this.ovRow("Total Liabilities", this.ovAmount(-b.liabilities, cur, "var(--bad-ink)"))}
				${this.ovRow("Total Equity", this.ovAmount(b.equity, cur, b.equity < 0 ? "var(--bad-ink)" : "var(--good-ink)"))}
			</div>
			${this.ovOpenHint("balance", "Balans bo'limini ochish (to'liq)")}
		</div>`;
	}

	// ---- Umumiy tab: karta bosilganda ochiladigan batafsil panel ----
	ovDetailPanel() {
		const k = this.ovDetail;
		if (!k) return "";
		const c = (this.data.overview || {}).cards || {};
		const asOf = this.dmy(c.as_of || this.state.to_date);
		if (k === "students") {
			setTimeout(() => { this.ovStudMode = "all"; this.loadOvStudents(); }, 0);
			return this.card(`
				<div class="hd tz-tuition-hd"><div><h3>O'quvchilar — sinflar kesimida</h3><div class="meta">sinfni bosing — ichidagi o'quvchilar ochiladi · shartnoma holati bilan</div></div>
					<div class="tz-tuition-tools"><input type="text" class="tz-ovstud-filter" placeholder="O'quvchi yoki sinf qidirish…" autocomplete="off"></div></div>
				<div class="tz-ovstud-body"><div class="tz-loader">O'quvchilar yuklanyapti…</div></div>`, "mb ov-detail-card");
		}
		if (k === "debitorka" || k === "kreditorka") {
			setTimeout(() => this.loadOvBs(), 0);
			const isDeb = k === "debitorka";
			return this.card(`
				<div class="hd"><div><h3>${isDeb ? "Debitorka — bizga qarzdorlar (to'liq)" : "Kreditorka — biz qarzdormiz (to'liq)"}</h3>
					<div class="meta">${asOf} holatiga · ${this.ccyLabel(this.data.meta.currency)} (kompaniya valyutasi) · tepadagi karta bilan bir xil toifalar — qatorni bosib ichini oching: toifa → guruh → kontragent</div></div>
					<button class="tz-mini-btn" data-ov="balance">To'liq balans →</button></div>
				<div class="tz-ovbs-body"><div class="tz-loader">Yuklanyapti…</div></div>`, "mb ov-detail-card");
		}
		if (k === "cash" || k === "cash_transit") {
			setTimeout(() => this.loadOvCash(), 0);
			const transit = k === "cash_transit";
			return this.card(`
				<div class="hd"><div><h3>${transit ? "Jarayondagi pullar" : "Hisobdagi pullar"} — oxirgi harakatlar</h3>
					<div class="meta">${asOf} holatiga · eng yangi harakat tepada · ${transit
						? "terminal/provayder hisoblari — pul asosiy hisobga o'tkazilguncha shu yerda turadi"
						: "hisoblarni va operatsiya turini filtrdan tanlang"}</div></div>
					<div class="kt-filter tz-cash-filter">${this.cashFilterHtml()}</div></div>
				<div class="tz-ovcash-body"><div class="tz-loader">Yuklanyapti…</div></div>`, "mb ov-detail-card");
		}
		return "";
	}

	// -- o'quvchilar batafsil: sinf kesimida yig'ma-ochilma ro'yxat --
	loadOvStudents() {
		const body = this.page.main.find(".tz-ovstud-body");
		if (!body.length) return;
		if (this.ovStudents) { this.paintOvStudents(); return; }
		frappe.call({
			method: "target_zenit.target_zenit.page.investor_dashboard.investor_dashboard.get_students_detail",
		}).then((r) => { this.ovStudents = r.message || {}; this.paintOvStudents(); })
			.catch(() => body.html(`<div class="empty-hint">O'quvchilar ro'yxatini yuklab bo'lmadi.</div>`));
	}

	paintOvStudents() {
		const body = this.page.main.find(".tz-ovstud-body");
		if (!body.length) return;
		body.html(this.renderOvStudents(this.ovStudents || {}));
		body.find("[data-tt]").each((i, el) => { $(el).attr("title", $(el).data("tt")); });
	}

	renderOvStudents(d) {
		const q = this.ovStudQ || "";
		const mode = this.ovStudMode || "all";
		const onlyC = mode === "contracted";         // faqat shartnoma qilinganlar
		const onlyNG = mode === "nogroup";           // faqat sinfga biriktirilmaganlar
		const classesOnly = mode === "classes";      // faqat sinflar ro'yxati (yig'ilgan)
		const groups = d.groups || [];
		// tepadagi chiplar — BOSILADIGAN rejim filtrlari (qayta bosilsa hammasiga qaytadi)
		const chip = (m, v, cap, color) => `<span class="ccy-chip tz-ovsm${mode === m ? " active" : ""}" data-ovsm="${m}"><b class="num"${color ? ` style="color:${color}"` : ""}>${this.fmt(v)}</b> <span class="muted-s">${cap}</span></span>`;
		const chips = `<div class="ov-chips">
			${chip("all", d.total || 0, "faol o'quvchi")}
			${chip("contracted", d.contracted || 0, "shartnoma qilingan", "var(--good-ink)")}
			${chip("classes", d.group_count || 0, "sinf")}
			${d.no_group ? chip("nogroup", d.no_group, "sinfga biriktirilmagan", "var(--warn-ink)") : ""}
		</div>`;
		// to'lov summasi katakchasi: valyuta kesimida, to'liq raqam tooltip'da
		const paidCell = (paid, bold) => {
			if (!paid || !paid.length) return `<span class="muted-s">to'lov yo'q</span>`;
			return paid.map((p) =>
				`<div class="num" style="color:var(--good-ink);${bold ? "font-weight:750" : "font-weight:600"};white-space:nowrap" data-tt="${this.fmt(p.total)} ${this.esc(p.currency)}">${this.fmt(p.total)} <small>${this.esc(this.ccyLabel(p.currency))}</small></div>`).join("");
		};
		// sinf jamlari — ko'rsatilayotgan (filtrlangan) o'quvchilardan yig'iladi
		const aggBy = (list, key) => {
			const a = {};
			list.forEach((s) => (s[key] || []).forEach((p) => { a[p.currency] = (a[p.currency] || 0) + p.total; }));
			return Object.keys(a).map((c) => ({ currency: c, total: a[c] })).sort((x, y) => y.total - x.total);
		};
		const aggPaid = (list) => aggBy(list, "paid");
		// qarzdorlik katakchasi: qarz — qizil, avans (peredoplata) — yashil
		const debtCell = (debt, adv, bold) => {
			const w = bold ? "font-weight:750" : "font-weight:600";
			let h = (debt || []).map((p) =>
				`<div class="num" style="color:var(--bad-ink);${w};white-space:nowrap" data-tt="Qarz: ${this.fmt(p.total)} ${this.esc(p.currency)}">${this.mAmt(p.total, p.currency)} <small>${this.esc(this.ccyLabel(p.currency))}</small></div>`).join("");
			h += (adv || []).map((p) =>
				`<div class="num" style="color:var(--good-ink);font-weight:600;white-space:nowrap" data-tt="Avans (peredoplata): ${this.fmt(p.total)} ${this.esc(p.currency)}"><small>avans</small> ${this.mAmt(p.total, p.currency)} <small>${this.esc(this.ccyLabel(p.currency))}</small></div>`).join("");
			return h || `<span class="muted-s">—</span>`;
		};
		// oxirgi to'lov summasi katakchasi
		const lastAmtCell = (la) => la && la.amount
			? `<div class="num" style="font-weight:600;white-space:nowrap" data-tt="${this.fmt(la.amount)} ${this.esc(la.currency)}">${this.mAmt(la.amount, la.currency)} <small>${this.esc(this.ccyLabel(la.currency))}</small></div>`
			: `<span class="muted-s">—</span>`;
		// tarif: sinf qatorida — kategoriya kesimida nechtadan, o'quvchida — o'zi
		const tariffAgg = (list) => {
			const a = {};
			list.forEach((s) => { if (s.tariff) a[s.tariff] = (a[s.tariff] || 0) + 1; });
			const parts = Object.keys(a).sort().map((k) => `${a[k]} ${this.esc(k.toLowerCase())}`);
			return parts.length ? `<span class="num">${parts.join(" · ")}</span>` : `<span class="muted-s">—</span>`;
		};
		// summa katakchasi (so'm) — sinf qatorida jami, o'quvchida o'ziniki
		const tariffAmtCell = (v, bold) => (Number(v) > 0
			? `<div class="num" style="${bold ? "font-weight:750" : "font-weight:600"};white-space:nowrap" data-tt="${this.fmt(v)} so'm">${this.fmt(v)} <small>so'm</small></div>`
			: `<span class="muted-s">—</span>`);
		const finalSum = (list) => list.reduce((n, s) => n + (Number(s.final_amount) || 0), 0);
		const monthlySum = (list) => list.reduce((n, s) => n + (Number(s.monthly) || 0), 0);
		// shartnoma turi: sinf qatorida — nechta oylik/yillik, o'quvchida — o'zi
		const ctypeAgg = (list) => {
			const a = {};
			list.forEach((s) => { if (s.ctype) a[s.ctype] = (a[s.ctype] || 0) + 1; });
			const parts = Object.keys(a).sort().map((k) => `${a[k]} ${this.esc(k.toLowerCase())}`);
			return parts.length ? `<span class="num">${parts.join(" · ")}</span>` : `<span class="muted-s">—</span>`;
		};
		let rows = "", shown = 0;
		groups.forEach((g) => {
			const glab = String(g.label || "").toLowerCase();
			if (onlyNG && !g.no_group) return;                    // "sinfsiz" rejimi — faqat o'sha guruh
			let all = g.students || [];
			if (onlyC) all = all.filter((s) => s.contracted);
			if (onlyC && !all.length) return;                     // shartnomasiz sinf — ko'rsatilmaydi
			// qidiruvda: o'quvchi ismi YOKI sinf nomi mos kelsa ko'rsatamiz
			const studs = q
				? all.filter((s) => (String(s.name || "").toLowerCase() + " " + glab).indexOf(q) !== -1)
				: all;
			if (q && !studs.length) return;                       // qidiruvga mos emas — sinf yashirinadi
			// sinflar rejimida hammasi yig'iq; sinfsiz rejimida ochiq; qidiruvda ochiq
			const open = classesOnly ? false : (onlyNG || q) ? true : this.ovStudOpen.has(g.label);
			shown += studs.length;
			const gpaid = aggPaid(studs);
			const gdebt = aggBy(studs, "debt"), gadv = aggBy(studs, "advance");
			const payers = studs.filter((s) => s.pay_count).length;
			const contr = studs.filter((s) => s.contracted).length;
			// sinfdagi ENG SO'NGGI to'lov — sanasi eng katta o'quvchidan olinadi
			let glast = null;
			studs.forEach((s) => { if (s.last_pay && (!glast || s.last_pay > glast.last_pay)) glast = s; });
			rows += `<tr class="ovsg-h" data-ovsg="${this.esc(g.label)}">
				<td><span class="dds-arrow">${open ? "▼" : "▶"}</span> <b>${this.esc(g.label)}</b>${g.no_group ? ` <span class="muted-s">(Student Group biriktirilmagan)</span>` : ""}</td>
				<td class="r num"><b>${studs.length}</b> <span class="muted-s">o'quvchi</span></td>
				<td>${ctypeAgg(studs)}</td>
				<td>${tariffAgg(studs)}</td>
				<td class="r">${tariffAmtCell(finalSum(studs), true)}</td>
				<td class="r">${tariffAmtCell(monthlySum(studs), true)}</td>
				<td class="r">${paidCell(gpaid, true)}${payers ? `<div class="muted-s">${payers}/${studs.length} o'quvchi to'lagan</div>` : ""}</td>
				<td class="r">${glast ? lastAmtCell(glast.last_amt) : `<span class="muted-s">—</span>`}</td>
				<td class="r num" style="white-space:nowrap">${glast ? this.dmy(glast.last_pay) : `<span class="muted-s">—</span>`}</td>
				<td class="r">${debtCell(gdebt, gadv, true)}</td>
				<td class="num">${contr ? `<span class="tz-yes">${contr} faol</span>` : ""}${contr && studs.length - contr ? ` <span class="muted-s">·</span> ` : ""}${studs.length - contr ? `<span class="muted-s">${studs.length - contr} nofaol</span>` : ""}</td>
			</tr>`;
			if (open) rows += studs.map((s, i) => `
				<tr class="ovsg-s">
					<td class="ovsg-name ell" data-tt="${this.esc(s.name)}">${i + 1}. ${this.esc(s.name)}</td>
					<td></td>
					<td>${s.ctype ? `<span class="num">${this.esc(s.ctype)}</span>` : `<span class="muted-s">—</span>`}</td>
					<td>${s.tariff ? `<span class="num">${this.esc(s.tariff)}</span>` : `<span class="muted-s">—</span>`}</td>
					<td class="r">${tariffAmtCell(s.final_amount)}</td>
					<td class="r">${tariffAmtCell(s.monthly)}</td>
					<td class="r">${paidCell(s.paid)}${s.pay_count ? `<div class="muted-s">${s.pay_count} marta</div>` : ""}</td>
					<td class="r">${lastAmtCell(s.last_amt)}</td>
					<td class="r num" style="white-space:nowrap">${s.last_pay ? this.dmy(s.last_pay) : `<span class="muted-s">—</span>`}</td>
					<td class="r">${debtCell(s.debt, s.advance)}</td>
					<td>${s.contracted ? `<span class="tz-yes">Faol</span>` : `<span style="color:var(--warn-ink);font-weight:650">Nofaol</span>`}</td>
				</tr>`).join("");
		});
		if (!rows) rows = `<tr><td colspan="11" class="empty-hint">${q ? "Qidiruvga mos o'quvchi topilmadi."
			: onlyC ? "Shartnoma qilingan o'quvchi topilmadi."
			: onlyNG ? "Sinfga biriktirilmagan o'quvchi yo'q."
			: "O'quvchi topilmadi."}</td></tr>`;
		const cnt = q ? `Qidiruv: <b>${shown}</b> ta o'quvchi topildi.`
			: onlyC ? `${this.fmt(d.contracted || 0)} ta shartnoma qilingan o'quvchi ko'rsatilmoqda.`
			: onlyNG ? `${this.fmt(d.no_group || 0)} ta sinfga biriktirilmagan o'quvchi — ularni Student Group'ga qo'shish kerak.`
			: classesOnly ? `${this.fmt(d.group_count || 0)} ta sinf — sinfni bosib ichini oching.`
			: `${this.fmt(d.total || 0)} ta faol o'quvchi · ${this.fmt(d.group_count || 0)} ta sinf.`;
		return `${chips}
			<div class="tbl-wrap"><table>
				<thead><tr><th>Sinf / O'quvchi</th><th class="r">O'quvchilar</th><th>Sh. turi</th><th>Tarif</th><th class="r">Yakuniy summa</th><th class="r">Oylik to'lov</th><th class="r">Jami to'lagan</th><th class="r">Oxirgi to'lov</th><th class="r">Oxirgi sana</th><th class="r">Qarzdorlik</th><th>Faolligi</th></tr></thead>
				<tbody>${rows}</tbody>
			</table></div>
			<div class="kt-count">${cnt} To'lovlar — butun tarix bo'yicha, kassaga tushgan real pul. Qarzdorlik — buxgalteriya qoldig'i (nachisleniya − to'lov); manfiy qoldiq <b>avans</b> (peredoplata) deb ko'rsatiladi.</div>`;
	}

	// -- debitorka/kreditorka batafsil (balans daraxtining o'sha bo'lagi) --
	ovBsNode() {
		if (!this.bsCat) return null;
		return this.ovDetail === "debitorka"
			? ((this.bsCat.assets || []).find((n) => n.key === "deb") || null)
			: ((this.bsCat.liabilities || []).find((n) => n.key === "cred") || null);
	}

	// Umumiy tab paneli TOIFA kesimida yuklanadi (group_by=category) — tepadagi
	// karta bilan nomma-nom va raqamma-raqam mos bo'lishi uchun; Balans tabi (this.bs)
	// esa hisob kesimida qoladi.
	fetchBsCat(cb) {
		frappe.call({
			method: "target_zenit.target_zenit.page.investor_dashboard.investor_dashboard.get_balance_sheet",
			args: {
				from_date: this.state.from_date, to_date: this.state.to_date,
				accumulated: this.bsOpt.acc, include_default_fb: this.bsOpt.fb,
				periodicity: this.bsOpt.per || null, group_by: "category",
			},
		}).then((r) => { this.bsCat = r.message || null; cb && cb(); })
			.catch(() => { this.bsCat = null; cb && cb(true); });
	}

	loadOvBs() {
		const body = this.page.main.find(".tz-ovbs-body");
		if (!body.length) return;
		const paint = () => {
			const node = this.ovBsNode();
			// birinchi ochilishda daraxtning yuqori qatlamlarini avtomatik ochamiz
			if (node && this._ovBsAuto !== this.ovDetail) {
				this._ovBsAuto = this.ovDetail;
				this.bsOpen.add(node.key);
				(node.children || []).forEach((ch) => this.bsOpen.add(ch.key));
			}
			this.paintOvBs();
		};
		if (this.bsCat) { paint(); return; }
		body.html(`<div class="tz-loader">Yuklanyapti…</div>`);
		this.fetchBsCat((err) => {
			if (err) this.page.main.find(".tz-ovbs-body").html(`<div class="empty-hint">Ma'lumotni yuklab bo'lmadi.</div>`);
			else paint();
		});
	}

	paintOvBs() {
		const body = this.page.main.find(".tz-ovbs-body");
		if (!body.length) return;
		const node = this.ovBsNode();
		if (!node) { body.html(`<div class="empty-hint">Ma'lumot topilmadi.</div>`); return; }
		const multi = this.bsMulti();
		const head = multi
			? `<div class="bs-row bs-head"><span class="bs-lab"></span>${(this.bsCat.periods || []).map((p) => `<span class="bs-amt" data-tt="${this.esc(p.end)}">${this.esc(p.label)}</span>`).join("")}</div>`
			: "";
		body.html(`<div class="bs-scroll"><div class="bs-wrap${multi ? " bs-multi" : ""}">${head}${this.bsNode(node, 0)}</div></div>`);
		body.find("[data-tt]").each((i, el) => { $(el).attr("title", $(el).data("tt")); });
	}

	// -- kassa batafsil: ikkita ko'p tanlovli filtr (hisoblar + Kassa operatsiya turi) --
	// Bo'sh tanlov = "hammasi". Menyu ochiq turganda ham qayta chizilaveradi, shuning uchun
	// ochiq menyu kaliti (ovCashMenu) alohida saqlanadi va chizishda tiklanadi.
	// Ko'p tanlovli filtrlar reestri: kalit -> holat massivi nomi va qayta chizish
	MSEL = { acc: "ovCashAccs", op: "ovCashOps", qdoy: "qdOylar",
		perscat: "personalCats", persmonth: "personalMonths", persnach: "personalNach" };

	mselList(key) { return this[this.MSEL[key]] || []; }

	mselApply(key) {
		if (key === "acc" || key === "op") { this.paintCashFilter(); this.loadOvCash(true); }
		else if (key === "qdoy") { this.qdHover = null; this.renderTab(); }
		else if (key === "perscat") { this.paintPersonal(); }
		else { this.loadPersonal(); }
	}

	repaintMsel() {
		this.paintCashFilter();
		this.paintPersonalFilter();
		this.paintQdOyFilter();
	}

	mselHtml(key, label, options, selected) {
		const sel = selected || [];
		const cap = !sel.length ? `${label}: hammasi`
			: sel.length === 1 ? `${label}: ${this.esc(this.acctName(sel[0]))}`
			: `${label}: ${sel.length} ta tanlandi`;
		const items = options.length
			? options.map((o) => `<label class="tz-msel-item"><input type="checkbox" data-mselopt="${this.esc(key)}" value="${this.esc(o.value)}"${sel.indexOf(o.value) !== -1 ? " checked" : ""}><span>${this.esc(o.label)}</span></label>`).join("")
			: `<div class="tz-msel-empty">Yuklanyapti…</div>`;
		return `<div class="tz-msel${this.mselOpen === key ? " open" : ""}" data-msel="${this.esc(key)}">
			<button type="button" class="tz-msel-btn${sel.length ? " on" : ""}" data-mselbtn="${this.esc(key)}">${cap} <span class="tz-msel-car">▾</span></button>
			<div class="tz-msel-menu">
				<div class="tz-msel-list">${items}</div>
				<button type="button" class="tz-msel-clear" data-mselclear="${this.esc(key)}">Tanlovni tozalash</button>
			</div>
		</div>`;
	}

	cashFilterHtml() {
		const accs = ((this.ovCash || {}).accounts || [])
			.map((a) => ({ value: a.account, label: this.acctName(a.account) }));
		const ops = (((this.ovCash || {}).all_op_types) || ["Приход", "Расход", "Перемещения", "Конвертация"])
			.map((o) => ({ value: o, label: o }));
		return this.mselHtml("acc", "Hisoblar", accs, this.ovCashAccs)
			+ this.mselHtml("op", "Operatsiya", ops, this.ovCashOps);
	}

	paintCashFilter() {
		const box = this.page.main.find(".tz-cash-filter");
		if (box.length) box.html(this.cashFilterHtml());
	}

	// -- kassa batafsil (hisoblar + oxirgi harakatlar) --
	loadOvCash(force) {
		const body = this.page.main.find(".tz-ovcash-body");
		if (!body.length) return;
		const paint = () => {
			const b = this.page.main.find(".tz-ovcash-body");
			if (!b.length) return;
			b.html(this.renderOvCash(this.ovCash || {}));
			b.find("[data-tt]").each((i, el) => { $(el).attr("title", $(el).data("tt")); });
			this.paintCashFilter();
		};
		if (this.ovCash && !force) { paint(); return; }
		body.html(`<div class="tz-loader">Harakatlar yuklanyapti…</div>`);
		frappe.call({
			method: "target_zenit.target_zenit.page.investor_dashboard.investor_dashboard.get_cash_detail",
			args: {
				to_date: this.state.to_date,
				accounts: JSON.stringify(this.ovCashAccs || []),
				op_types: JSON.stringify(this.ovCashOps || []),
				group: this.ovCashGroup || "",
			},
		}).then((r) => { this.ovCash = r.message || {}; paint(); })
			.catch(() => body.html(`<div class="empty-hint">Kassa harakatlarini yuklab bo'lmadi.</div>`));
	}

	renderOvCash(d) {
		const accounts = d.accounts || [];
		const picked = this.ovCashAccs || [];
		// Guruh tanlangan panelda (hisobdagi/jarayondagi) hamma chip o'z guruhidan — teg ortiqcha;
		// teg faqat aralash ro'yxatda (guruhsiz chaqiruv) tranzitlarni ajratib turadi.
		const tagOn = !this.ovCashGroup;
		const chips = accounts.map((a) => `
			<button class="tz-acc-chip${picked.indexOf(a.account) !== -1 ? " active" : ""}" data-ovcash-acc="${this.esc(a.account)}" title="${this.bsFmt(a.balance)} ${this.esc(a.currency)} · ${this.esc(a.mode || "")}${a.transit ? " · jarayondagi (tranzit) hisob" : ""}">
				<span class="t">${this.esc(this.acctName(a.account))}${a.transit && tagOn ? ` <span class="tz-transit-tag">jarayonda</span>` : ""}</span>
				<b class="num" style="color:${a.balance < 0 ? "var(--bad-ink)" : "var(--ink)"}">${this.bsFmt(a.balance)} <small>${this.ccyLabel(a.currency)}</small></b>
			</button>`).join("");
		const single = !!d.account;
		const tx = d.transactions || [];
		const cols = single ? 7 : 7;
		const body = tx.length ? tx.map((x) => {
			const slug = String(x.voucher_type || "").toLowerCase().replace(/ /g, "-");
			const who = this.acctName(x.who || "");
			return `<tr>
				<td class="num" style="white-space:nowrap">${this.dmy(x.date)}</td>
				${single ? "" : `<td class="ell" data-tt="${this.esc(x.account)}">${this.esc(this.acctName(x.account))}</td>`}
				<td class="ell" data-tt="${this.esc(who)}">${who ? this.esc(who) : `<span class="muted-s">—</span>`}</td>
				<td class="r num" style="color:var(--good-ink)">${x.kirim ? this.bsFmt(x.kirim) : ""}</td>
				<td class="r num" style="color:var(--bad-ink)">${x.chiqim ? this.bsFmt(x.chiqim) : ""}</td>
				${single ? `<td class="r num" style="font-weight:700">${this.bsFmt(x.balance)}</td>` : ""}
				<td class="ell" style="max-width:260px;color:var(--muted);font-size:12px" data-tt="${this.esc(x.remarks)}">${x.remarks ? this.esc(x.remarks) : `<span class="muted-s">—</span>`}</td>
				<td>${x.voucher_no ? `<a class="tz-kassa-link" href="/app/${slug}/${encodeURIComponent(x.voucher_no)}" target="_blank" rel="noopener">${this.esc(x.voucher_no)}</a>` : "—"}</td>
			</tr>`;
		}).join("") : `<tr><td colspan="${cols}" class="empty-hint">Harakat topilmadi.</td></tr>`;
		const cur = d.currency;
		const thead = `<tr><th>Sana</th>${single ? "" : "<th>Hisob</th>"}<th>Kimdan / kimga</th><th class="r">Kirim</th><th class="r">Chiqim</th>${single ? `<th class="r">Qoldiq${cur ? " (" + this.esc(cur) + ")" : ""}</th>` : ""}<th>Izoh</th><th>Hujjat</th></tr>`;
		const opsOn = (this.ovCashOps || []);
		const opTxt = opsOn.length ? ` · operatsiya turi: <b>${opsOn.map((o) => this.esc(o)).join(", ")}</b>` : "";
		return `<div class="ov-chips">${chips}</div>
			<div class="kt-legend">${single
				? `<b>${this.esc(this.acctName(d.account))}</b> — oxirgi harakatlar, har qatorda o'sha kundan keyingi qoldiq. Chipni yana bosib filtrni olib tashlang.`
				: picked.length
					? `Tanlangan <b>${picked.length}</b> ta hisob birga${opTxt}. Yurish qoldig'i faqat bitta hisob tanlanganda (operatsiya filtrisiz) ko'rsatiladi.`
					: `Barcha ${this.ovCashGroup === "transit" ? "jarayondagi (tranzit)" : this.ovCashGroup === "cash" ? "hisobdagi" : "kassa/bank"} hisoblar birga${opTxt} — hisob chipini yoki tepadagi filtrni ishlating.`}</div>
			<div class="tbl-wrap"><table><thead>${thead}</thead><tbody>${body}</tbody></table></div>
			<div class="kt-count">Oxirgi ${tx.length} ta harakat ko'rsatildi${tx.length >= (d.limit || 300) ? " (limitga yetdi — oraliqni qisqartiring)" : ""}.</div>`;
	}

	// ================= TAB: Cashflow =================
	cfMetricMeta() {
		return {
			opening: { label: "Boshlang'ich qoldiq", color: "var(--muted)" },
			kirim: { label: "Davr kirimi", color: "var(--good)" },
			chiqim: { label: "Davr chiqimi", color: "var(--bad)" },
			closing: { label: "Yakuniy qoldiq", color: "var(--brand)" },
		};
	}

	renderCashflow() {
		const cf = this.data.cashflow;
		const mm = this.cfMetricMeta();
		// Tanlangan valyutaga qarab KPI qiymatlari (USD tanlansa USD, UZS tanlansa UZS)
		let kt = cf.total, kpiCcy = this.data.meta.currency;
		if (this.cfCcy) {
			const bc = (cf.by_currency || []).find((b) => b.currency === this.cfCcy);
			if (bc) { kt = bc; kpiCcy = this.cfCcy; }
		}

		// TOP: valyuta jami (chap) | chiziq | budjet xarajati (o'ng) — tanlash tugmalari
		let h = this.sec("Valyuta kesimida va budjet xarajati", this.data.meta.period.label);
		h += this.topCombined(cf);

		// Kassa harakati KPI — tanlangan valyuta bo'yicha
		h += this.sec("Kassa harakati", `boshlang'ich → kirim → chiqim → yakuniy · kirim/chiqim ichki o'tkazmasiz (konvertatsiya/ko'chirma)${this.cfCcy ? " · " + this.esc(this.cfCcy) : ""}`);
		const kpi = (metric, raw, pin, valColor) => {
			const clickable = metric === "kirim" || metric === "chiqim";
			return this.moneyKpi({
				label: mm[metric].label, raw, pin, valColor, ccy: kpiCcy, noBadge: true,
				cls: clickable ? ("clickable" + (this.cfFlow === metric ? " active" : "")) : "",
				click: clickable ? `data-cf-flow="${metric}"` : "",
			});
		};
		h += `<div class="grid cols-4 mb">
			${kpi("opening", kt.opening, "var(--muted)")}
			${kpi("kirim", kt.kirim, "var(--good)", "var(--good-ink)")}
			${kpi("chiqim", kt.chiqim, "var(--bad)", "var(--bad-ink)")}
			${kpi("closing", kt.closing, "var(--brand)")}
		</div>`;

		// BITTA JADVAL — tanlovga qarab bittasi ko'rinadi (kirim/chiqim/valyuta/budjet)
		if (this.cfFlow) {
			h += this.flowDetailTable(cf, this.cfFlow);
		} else if (this.budgetView) {
			h += this.budgetBreakdown(cf);
		} else {
			h += this.accountsTable(cf);   // cfCcy bo'lsa shu valyuta bo'yicha, aks holda hammasi
		}

		// Hisob ustiga bosilganda — o'sha hisobni tashkil qilgan harakatlar
		if (!this.cfFlow && !this.budgetView && this.cfAcc) {
			h += `<div class="tz-cfacc-wrap"><div class="tz-loader">Harakatlar yuklanyapti…</div></div>`;
			setTimeout(() => this.loadCfAcc(), 0);
		}
		return h + this.note();
	}

	ccyCards(list) {
		const base = this.data.meta.currency;
		if (!list || !list.length) return `<div class="empty-hint">Valyuta ma'lumoti yo'q.</div>`;
		const cards = list.map((c) => {
			const isBase = c.currency === base, active = this.cfCcy === c.currency;
			return `<div class="ccy-card${isBase ? " base" : ""}${active ? " active" : ""}" data-cf-ccy="${this.esc(c.currency)}">
				<div class="ccy-top"><span class="ccy-code">${this.esc(c.currency)}</span>${isBase ? `<span class="ccy-tag">asosiy</span>` : ""}</div>
				<div class="ccy-close num" data-tt="${this.fmt(c.closing)} ${this.esc(c.currency)}">${this.fmt(c.closing)} <span class="cur">${this.ccyLabel(c.currency)}</span></div>
				<div class="ccy-flow">
					<span class="in num" data-tt="Kirim: ${this.fmt(c.kirim)}">▲ ${this.kc(c.kirim)}</span>
					<span class="out num" data-tt="Chiqim: ${this.fmt(c.chiqim)}">▼ ${this.kc(c.chiqim)}</span>
				</div>
				<div class="ccy-open num">Boshi: ${this.kc(c.opening)}</div>
			</div>`;
		}).join("");
		return `<div class="ccy-grid">${cards}</div>`;
	}

	budgetCells(b) {
		if (!b || !b.available) {
			return `<div class="empty-hint">Budjet guruhi topilmadi (Chart of Accounts'da "Budget/Budjet" nomli guruh yo'q).</div>`;
		}
		const ccy = this.ccyLabel(this.data.meta.currency);
		const bud = Math.max(0, b.budget), nor = Math.max(0, b.normal), tot = bud + nor || 1;
		const cell = (key, label, amount, color) => `
			<div class="bud-cell clickable${this.budgetView === key ? " active" : ""}" data-budget="${key}">
				<div class="bud-lab"><span class="sw" style="background:${color}"></span> ${this.esc(label)}</div>
				<div class="bud-val num" data-tt="${this.fmt(amount)} ${ccy}">${this.kc(amount)} <span class="cur">${ccy}</span></div>
				<div class="bud-pct num">${(amount / tot * 100).toFixed(1)}% · bosing ▾</div>
			</div>`;
		return `<div class="bud-grid">
			${cell("budget", b.budget_label, bud, "var(--c1)")}
			${cell("normal", b.normal_label, nor, "var(--c3)")}
		</div>`;
	}

	// TOP blok: chapda valyuta jami, o'ngda budjet xarajati — o'rtada chiziq
	topCombined(cf) {
		const ccy = this.ccyLabel(this.data.meta.currency), b = cf.budget;
		const budTotal = (b && b.available) ? Math.max(0, b.budget) + Math.max(0, b.normal) : 0;
		return this.card(`
			<div class="topsplit">
				<div class="topsplit-col">
					<div class="hd"><div><h3>Valyutalar kesimida jami</h3><div class="meta">Bosib jadvalni filtrlang · har valyuta o'z birligida</div></div></div>
					${this.ccyCards(cf.by_currency)}
				</div>
				<div class="topsplit-div"></div>
				<div class="topsplit-col">
					<div class="hd"><div><h3>Xarajat — budjet bo'yicha</h3><div class="meta">${this.data.meta.period.label} · budjetga kirgan / kirmagan</div></div>
						${(b && b.available) ? `<div class="focus-total num">Jami: ${this.fmt(budTotal)} ${ccy}</div>` : ""}</div>
					${this.budgetCells(b)}
				</div>
			</div>`, "mb");
	}

	// hisoblar kesimi jadvali (default; cfCcy bo'lsa shu valyuta bo'yicha filtr)
	// Hisob ustiga bosilganda — o'sha hisobning shu DAVRDAGI harakatlari
	// (kimdan/kimga, qaysi hujjat, kirim/chiqim, yurish qoldig'i bilan).
	loadCfAcc() {
		const wrap = this.page.main.find(".tz-cfacc-wrap");
		if (!wrap.length || !this.cfAcc) return;
		const paint = () => {
			const w = this.page.main.find(".tz-cfacc-wrap");
			if (!w.length) return;
			w.html(this.cfAccTable());
			w.find("[data-tt]").each((i, el) => { $(el).attr("title", $(el).data("tt")); });
		};
		if (this.cfAccTx && this.cfAccTx.account === this.cfAcc
			&& this.cfAccTx.from === this.state.from_date && this.cfAccTx.to === this.state.to_date) {
			paint(); return;
		}
		wrap.html(`<div class="tz-loader">Harakatlar yuklanyapti…</div>`);
		frappe.call({
			method: "target_zenit.target_zenit.page.investor_dashboard.investor_dashboard.get_cash_detail",
			args: {
				from_date: this.state.from_date, to_date: this.state.to_date,
				accounts: JSON.stringify([this.cfAcc]), limit: 500,
			},
		}).then((r) => {
			this.cfAccTx = Object.assign({ account: this.cfAcc, from: this.state.from_date, to: this.state.to_date },
				r.message || {});
			paint();
		}).catch(() => wrap.html(`<div class="empty-hint">Harakatlarni yuklab bo'lmadi.</div>`));
	}

	cfAccTable() {
		const d = this.cfAccTx || {};
		const tx = d.transactions || [];
		const cur = d.currency || this.data.meta.currency;
		const tin = tx.reduce((n, x) => n + (x.kirim || 0), 0);
		const tout = tx.reduce((n, x) => n + (x.chiqim || 0), 0);
		const body = tx.length ? tx.map((x) => {
			const slug = String(x.voucher_type || "").toLowerCase().replace(/ /g, "-");
			const who = this.acctName(x.who || "");
			return `<tr>
				<td class="num" style="white-space:nowrap">${this.dmy(x.date)}</td>
				<td class="ell" data-tt="${this.esc(who)}">${who ? this.esc(who) : `<span class="muted-s">—</span>`}</td>
				<td class="ell" data-tt="${this.esc(x.op_type || "")}">${x.op_type ? this.esc(x.op_type) : `<span class="muted-s">—</span>`}</td>
				<td class="r num" style="color:var(--good-ink)">${x.kirim ? this.mAmt(x.kirim, cur) : ""}</td>
				<td class="r num" style="color:var(--bad-ink)">${x.chiqim ? this.mAmt(x.chiqim, cur) : ""}</td>
				<td class="r num" style="font-weight:700">${x.balance !== undefined ? this.mAmt(x.balance, cur) : ""}</td>
				<td class="ell" style="max-width:260px;color:var(--muted);font-size:12px" data-tt="${this.esc(x.remarks)}">${x.remarks ? this.esc(x.remarks) : `<span class="muted-s">—</span>`}</td>
				<td style="white-space:nowrap">${x.voucher_no ? `<a class="tz-kassa-link" href="/app/${slug}/${encodeURIComponent(x.voucher_no)}" target="_blank" rel="noopener">${this.esc(x.voucher_no)}</a>` : "—"}</td>
			</tr>`;
		}).join("") : `<tr><td colspan="8" class="empty-hint">Bu davrda harakat topilmadi.</td></tr>`;
		return this.card(`
			<div class="hd"><div><h3>${this.esc(this.acctName(this.cfAcc))} — harakatlar</h3>
				<div class="meta">${this.data.meta.period.label} · eng yangisi tepada · qatorni bosib hujjatga o'ting · yana bosib yoping</div></div>
				<div class="focus-total num">Kirim: <b style="color:var(--good-ink)">${this.mAmt(tin, cur)}</b> · Chiqim: <b style="color:var(--bad-ink)">${this.mAmt(tout, cur)}</b> · ${tx.length} ta</div></div>
			<div class="tbl-wrap"><table>
				<thead><tr><th>Sana</th><th>Kimdan / kimga</th><th>Operatsiya</th><th class="r">Kirim</th><th class="r">Chiqim</th><th class="r">Qoldiq</th><th>Izoh</th><th>Hujjat</th></tr></thead>
				<tbody>${body}</tbody>
			</table></div>
			<div class="kt-count">${tx.length >= (d.limit || 500) ? "Limitga yetdi — davrni qisqartiring." : ""}</div>`, "mb");
	}

	accountsTable(cf) {
		let accts = cf.accounts || [];
		if (this.cfCcy) accts = accts.filter((a) => a.currency === this.cfCcy);
		const rows = accts.length ? accts.map((a) => `
			<tr class="cf-acc-row${this.cfAcc === a.account ? " active" : ""}" data-cfacc="${this.esc(a.account)}">
			<td class="ell" data-tt="${this.esc(a.account)}"><span class="dds-arrow">${this.cfAcc === a.account ? "▼" : "▶"}</span> ${this.esc(this.acctName(a.account))}</td>
			<td class="ell">${this.esc(a.mode || "")}</td>
			<td class="r num">${this.fmt(a.opening)}${a.currency !== this.data.meta.currency ? " " + this.esc(a.currency) : ""}</td>
			<td class="r num" style="color:var(--good-ink)">${this.fmt(a.kirim)}</td>
			<td class="r num" style="color:var(--bad-ink)">${this.fmt(a.chiqim)}</td>
			<td class="r num" style="font-weight:700">${this.fmt(a.closing)}</td></tr>`).join("")
			: `<tr><td colspan="6" class="empty-hint">Hisob topilmadi.</td></tr>`;
		return this.card(`
			<div class="hd"><div><h3>Hisoblar kesimida${this.cfCcy ? ` · ${this.esc(this.cfCcy)}` : ""}</h3><div class="meta">Hisob ustiga bosing — o'sha davrda uni tashkil qilgan harakatlar pastda ochiladi · yakun — haqiqiy qoldiq</div></div></div>
			<div class="tbl-wrap"><table>
				<thead><tr><th>Hisob</th><th>Usul</th><th class="r">Boshi</th><th class="r">Kirim</th><th class="r">Chiqim</th><th class="r">Yakun</th></tr></thead>
				<tbody>${rows}</tbody>
			</table></div>`, "mb");
	}

	// kirim/chiqim bosilganda — batafsil jadval: har bir to'lov KIM · QANCHA · QACHON (tanlangan valyuta bo'yicha)
	flowDetailTable(cf, dir) {
		const inflow = dir === "kirim";
		const curCode = this.cfCcy || this.data.meta.currency;   // valyuta tanlansa o'sha, aks holda asosiy
		const all = (inflow ? cf.categories.in_tx : cf.categories.out_tx) || [];
		const tx = all.filter((x) => (x.currency || this.data.meta.currency) === curCode);
		const ccy = this.ccyLabel(curCode);
		const color = inflow ? "var(--good-ink)" : "var(--bad-ink)";
		const title = inflow ? `Kirim — kimdan, qancha, qachon${this.cfCcy ? " · " + this.esc(curCode) : ""}` : `Chiqim — kimga, qancha, qachon${this.cfCcy ? " · " + this.esc(curCode) : ""}`;
		const whoHead = inflow ? "Kimdan" : "Kimga";
		const total = tx.reduce((s, x) => s + x.amount, 0);
		const body = tx.length ? tx.map((x) => `
			<tr>
				<td class="num" style="white-space:nowrap">${this.dmy(x.date)}</td>
				<td class="ell" data-tt="${this.esc(x.name)}">${this.esc(x.name)}</td>
				<td><span class="cat-badge">${this.esc(x.category_label)}</span></td>
				<td class="r num" style="color:${color};font-weight:600">${this.fmt(x.amount)}</td>
			</tr>`).join("")
			: `<tr><td colspan="4" class="empty-hint">Bu davrda ${inflow ? "kirim" : "chiqim"} harakati topilmadi.</td></tr>`;
		return this.card(`
			<div class="hd"><div><h3>${title}</h3><div class="meta">${this.data.meta.period.label} · ${ccy} · sana bo'yicha (eng yangisi tepada)</div></div>
				<div class="focus-total num">Jami: ${this.fmt(total)} ${ccy} · ${tx.length} ta</div></div>
			<div class="tbl-wrap"><table>
				<thead><tr><th>Sana</th><th>${whoHead}</th><th>Kategoriya</th><th class="r">Summa (${ccy})</th></tr></thead>
				<tbody>${body}</tbody>
			</table></div>
			${tx.length >= 300 ? `<div class="kt-count">Eng yangi 300 ta harakat ko'rsatildi.</div>` : ""}`, "mb budget-breakdown");
	}

	// budjet karta bosilganda — o'sha guruh tarkibi JADVALda: hisob (xarajat) va sarflangan summa
	budgetBreakdown(cf) {
		if (!this.budgetView) return "";
		const b = cf.budget;
		if (!b || !b.available) return "";
		const isBud = this.budgetView === "budget";
		const list = (isBud ? b.budget_accounts : b.normal_accounts) || [];
		const label = isBud ? b.budget_label : b.normal_label;
		const color = isBud ? "var(--c1)" : "var(--c3)";
		const ccy = this.ccyLabel(this.data.meta.currency);
		const total = list.reduce((s, x) => s + x.amount, 0) || 1;
		const body = list.length ? list.map((x, i) => `
			<tr>
				<td class="num muted-s" style="width:34px">${i + 1}</td>
				<td class="ell" data-tt="${this.esc(x.label)}"><span class="pin" style="display:inline-block;width:8px;height:8px;border-radius:3px;background:${color};margin-right:7px"></span>${this.esc(x.label)}</td>
				<td class="r num" style="font-weight:600">${this.fmt(x.amount)}</td>
				<td class="r num muted-s">${(x.amount / total * 100).toFixed(1)}%</td>
			</tr>`).join("")
			: `<tr><td colspan="4" class="empty-hint">Bu davrda bu guruhda xarajat topilmadi.</td></tr>`;
		return this.card(`
			<div class="hd"><div><h3>${this.esc(label)} — tarkibi</h3><div class="meta">Qaysi xarajatga qancha sarflandi · ${this.data.meta.period.label}</div></div>
				<div class="focus-total num">Jami: ${this.fmt(total)} ${ccy}</div></div>
			<div class="tbl-wrap"><table>
				<thead><tr><th>#</th><th>Xarajat hisobi</th><th class="r">Summa (${ccy})</th><th class="r">Ulush</th></tr></thead>
				<tbody>${body}</tbody>
				<tfoot><tr class="b"><td></td><td>Jami</td><td class="r num">${this.fmt(total)}</td><td class="r num">100%</td></tr></tfoot>
			</table></div>`, "mb budget-breakdown");
	}

	calendarCard(cal) {
		if (!cal || !cal.days_in_month) return this.card(`<div class="empty-hint">Kunlik ma'lumot yo'q.</div>`);
		const days = cal.days || {}, dim = cal.days_in_month, off = cal.first_weekday || 0;
		const vals = Object.values(days).filter((v) => v > 0), max = vals.length ? Math.max(...vals) : 0;
		const lvl = (v) => !v ? 0 : (!max ? 1 : (v / max > .66 ? 3 : (v / max > .33 ? 2 : 1)));
		let cells = "";
		for (let e = 0; e < off; e++) cells += `<div class="cell empty"></div>`;
		for (let dd = 1; dd <= dim; dd++) {
			const v = days[dd] || 0;
			cells += `<div class="cell h${lvl(v)}" data-tt="${dd}-${this.esc(cal.month_label)}: ${v ? this.fmt(v) : "yig'im yo'q"}"><span class="d">${dd}</span><span class="m">${v ? this.kcT(v) : ""}</span></div>`;
		}
		return this.card(`
			<div class="hd"><div><h3>Kunlik kassa kirimi</h3><div class="meta">${this.esc(cal.month_label)} ${cal.year} (oraliq oxirgi oyi)</div></div>
				<div class="legend"><div class="it"><span class="sw" style="background:var(--card-2);border:1px solid var(--line)"></span> Yo'q</div><div class="it"><span class="sw" style="background:var(--h1)"></span> Kam</div><div class="it"><span class="sw" style="background:var(--h2)"></span> O'rta</div><div class="it"><span class="sw" style="background:var(--h3)"></span> Ko'p</div></div></div>
			<div class="cal-head"><span>Du</span><span>Se</span><span>Ch</span><span>Pa</span><span>Ju</span><span>Sh</span><span>Ya</span></div>
			<div class="cal">${cells}</div>`);
	}

	// ================= TAB: Debts (kontragent) =================
	renderDebts() {
		const d = this.data.debts;
		let h = this.sec("Qarzdorlik holati", `${this.data.meta.period.label} oxiriga`);
		h += `<div class="grid cols-4 mb tz-debts-top">
			${this.moneyKpi({ label: "Jami debitorka (bizga qarz)", raw: d.receivable_total, cmp: d.receivable_cmp, invert: true, pin: "var(--good)", valColor: "var(--good-ink)" })}
			${this.moneyKpi({ label: "Jami kreditorka (biz qarz)", raw: -d.payable_total, cmp: d.payable_cmp, invert: true, pin: "var(--bad)", valColor: "var(--bad-ink)" })}
			${this.ktTotPlaceholder()}
		</div>`;

		// kontragent otchot jadvali (filtr + jadval)
		const types = ["Customer", "Supplier", "Employee", "Shareholder", "Student"];
		const typeOpts = types.map((t) => `<option value="${t}"${this.ktFilter.party_type === t ? " selected" : ""}>${t}</option>`).join("");
		const ccyOpts = ["", "UZS", "USD"].map((c) => `<option value="${c}"${this.ktFilter.currency === c ? " selected" : ""}>${c || "Barcha valyuta"}</option>`).join("");
		h += this.card(`
			<div class="hd"><div><h3>Kontragent otchot</h3><div class="meta">Boshlang'ich qoldiq → davr harakati → yakuniy qoldiq · ${this.data.meta.period.label}</div></div>
				<div class="kt-filter">
					<select class="form-control tz-kt-type">${typeOpts}</select>
					<select class="form-control tz-kt-party"><option value="">Barcha kontragent</option></select>
					<select class="form-control tz-kt-group"><option value="">Barcha guruh</option></select>
					<select class="form-control tz-kt-ccy">${ccyOpts}</select>
				</div>
			</div>
			<div class="tz-kt-body"><div class="tz-loader">Kontragentlar yuklanyapti…</div></div>
		`);
		// jadval + party/guruh ro'yxatini yuklash
		setTimeout(() => { this.loadKontragentParties(); this.loadKontragentGroups(); this.loadKontragent(); }, 0);
		return h + this.note();
	}

	loadKontragentParties() {
		frappe.call({
			method: "target_zenit.target_zenit.page.investor_dashboard.investor_dashboard.get_kontragent_parties",
			args: { party_type: this.ktFilter.party_type },
		}).then((r) => {
			const list = r.message || [];
			const sel = this.page.main.find(".tz-kt-party");
			if (!sel.length) return;
			sel.html(`<option value="">Barcha kontragent (${list.length})</option>` +
				list.map((p) => `<option value="${this.esc(p.value)}"${this.ktFilter.party === p.value ? " selected" : ""}>${this.esc(p.label)}</option>`).join(""));
		});
	}

	loadKontragentGroups() {
		const sel = this.page.main.find(".tz-kt-group");
		if (!sel.length) return;
		frappe.call({
			method: "target_zenit.target_zenit.page.investor_dashboard.investor_dashboard.get_kontragent_groups",
			args: { party_type: this.ktFilter.party_type },
		}).then((r) => {
			const list = r.message || [];
			const sel2 = this.page.main.find(".tz-kt-group");
			if (!sel2.length) return;
			// tanlangan guruh yangi ro'yxatda bo'lmasa — tozalash
			if (this.ktFilter.party_group && list.indexOf(this.ktFilter.party_group) === -1) this.ktFilter.party_group = "";
			sel2.html(`<option value="">Barcha guruh</option>` +
				list.map((g) => `<option value="${this.esc(g)}"${this.ktFilter.party_group === g ? " selected" : ""}>${this.esc(g)}</option>`).join(""));
		});
	}

	loadKontragent() {
		const body = this.page.main.find(".tz-kt-body");
		if (!body.length) return;
		body.html(`<div class="tz-loader">Jadval yuklanyapti…</div>`);
		frappe.call({
			method: "target_zenit.target_zenit.page.investor_dashboard.investor_dashboard.get_kontragent",
			args: {
				from_date: this.state.from_date, to_date: this.state.to_date,
				party_type: this.ktFilter.party_type, party: this.ktFilter.party || null,
				currency: this.ktFilter.currency || null,
				party_group: this.ktFilter.party_group || null,
			},
		}).then((r) => {
			this.kontragent = r.message || { rows: [], totals: [] };
			this.page.main.find(".tz-kt-body").html(this.renderKontragentTable(this.kontragent));
			this.page.main.find(".tz-kt-body [data-tt]").each((i, el) => { $(el).attr("title", $(el).data("tt")); });
			this.renderKtTotals(this.kontragent.totals || []);
		}).catch(() => body.html(`<div class="empty-hint">Kontragent ma'lumotini yuklab bo'lmadi.</div>`));
	}

	// Kontragent JAMI kartalari — tepadagi KPI qatorida, filtrga mos yangilanadi
	ktTotPlaceholder() {
		return `<div class="card kpi tz-kt-tot"><div class="lab"><span class="pin" style="background:var(--brand)"></span> Kontragent jami</div><div class="empty-hint" style="padding:10px 0">Yuklanyapti…</div></div>`;
	}

	ktBal(cr, dr, big) {
		// Кт = biz qarzmiz (qarzdorlik) — qizil va MINUS; Дт = bizga qarzdor (haqdorlik) — yashil musbat
		const cls = "num" + (big ? " ktt-big" : "");
		const kt = `<span class="${cls}" style="color:var(--bad-ink);font-weight:700">${this.fmt(-cr)} <small>Kт</small></span>`;
		const dt = `<span class="${cls}" style="color:var(--good-ink)">${this.fmt(dr)} <small>Дт</small></span>`;
		if (cr > 0.5 && dr > 0.5) return `<span class="ktt-two">${kt}${dt}</span>`;
		if (cr > 0.5) return kt;
		if (dr > 0.5) return dt;
		return `<span class="${cls} muted-s">0</span>`;
	}

	ktTotCard(t) {
		return `<div class="card kpi tz-kt-tot">
			<div class="lab"><span class="pin" style="background:var(--brand)"></span> Kontragent jami <span class="ktt-ccy">${this.esc(t.currency)}</span></div>
			<div class="ktt-rows">
				<div class="ktt-row"><span>Boshi (qoldiq)</span>${this.ktBal(t.opening_credit, t.opening_debit)}</div>
				<div class="ktt-row"><span>Davr Kт (kirim)</span><span class="num" style="color:var(--c5)">${this.fmt(t.period_credit)}</span></div>
				<div class="ktt-row"><span>Davr Дт (chiqim)</span><span class="num" style="color:var(--warn-ink)">${this.fmt(t.period_debit)}</span></div>
				<div class="ktt-row ktt-final"><span>Oxiri (qoldiq)</span>${this.ktBal(t.final_credit, t.final_debit, true)}</div>
			</div>
		</div>`;
	}

	renderKtTotals(totals) {
		const top = this.page.main.find(".tz-debts-top");
		if (!top.length) return;
		// UZS birinchi, keyin qolgan valyutalar
		const sorted = (totals || []).slice().sort((a, b) => (a.currency === "UZS" ? -1 : b.currency === "UZS" ? 1 : a.currency.localeCompare(b.currency)));
		const html = sorted.length
			? sorted.map((t) => this.ktTotCard(t)).join("")
			: `<div class="card kpi tz-kt-tot"><div class="lab"><span class="pin" style="background:var(--brand)"></span> Kontragent jami</div><div class="empty-hint" style="padding:10px 0">Filtr bo'yicha harakat yo'q.</div></div>`;
		top.find(".tz-kt-tot").remove();
		top.append(html);
	}

	renderKontragentTable(k) {
		const rows = k.rows || [];
		if (!rows.length) return `<div class="empty-hint" style="padding:22px 8px">Tanlangan filtr bo'yicha harakat topilmadi.</div>`;
		// Кт (biz qarzmiz) — qizil va minus · Дт (bizga qarzdor) — yashil musbat
		const bal = (cr, dr) => {
			if (cr > 0.5) return `<span class="num" style="color:var(--bad-ink);font-weight:700">${this.fmt(-cr)} <small>Kт</small></span>`;
			if (dr > 0.5) return `<span class="num" style="color:var(--good-ink)">${this.fmt(dr)} <small>Дт</small></span>`;
			return `<span class="num muted-s">0</span>`;
		};
		const body = rows.map((r) => `
			<tr>
				<td class="ell" data-tt="${this.esc(r.name)}">${this.esc(r.name)}</td>
				<td class="ell">${r.party_group ? this.esc(r.party_group) : `<span class="muted-s">—</span>`}</td>
				<td>${this.esc(r.currency)}</td>
				<td class="r">${bal(r.opening_credit, r.opening_debit)}</td>
				<td class="r num" style="color:var(--c5)">${this.fmt(r.period_credit)}</td>
				<td class="r num" style="color:var(--warn-ink)">${this.fmt(r.period_debit)}</td>
				<td class="r">${bal(r.final_credit, r.final_debit)}</td>
			</tr>`).join("");
		const tot = (k.totals || []).map((t) => `
			<tr class="b">
				<td>JAMI</td><td></td><td>${this.esc(t.currency)}</td>
				<td class="r">${this.ktBal(t.opening_credit, t.opening_debit)}</td>
				<td class="r num" style="color:var(--c5)">${this.fmt(t.period_credit)}</td>
				<td class="r num" style="color:var(--warn-ink)">${this.fmt(t.period_debit)}</td>
				<td class="r">${this.ktBal(t.final_credit, t.final_debit)}</td>
			</tr>`).join("");
		return `
			<div class="kt-legend"><b style="color:var(--bad-ink)">Kт (minus, qizil)</b> — biz qarzmiz (kreditor, bizning qarzdorligimiz) · <b style="color:var(--good-ink)">Дт (musbat)</b> — bizga qarzdor (debitor, haqdorligimiz)</div>
			<div class="tbl-wrap"><table>
				<thead><tr><th>Kontragent</th><th>Guruh</th><th>Valyuta</th><th class="r">Boshi (qoldiq)</th><th class="r">Davr Kт (kirim)</th><th class="r">Davr Дт (chiqim)</th><th class="r">Oxiri (qoldiq)</th></tr></thead>
				<tbody>${body}</tbody>
				<tfoot>${tot}</tfoot>
			</table></div>
			<div class="kt-count">${rows.length} ta kontragent ko'rsatildi${rows.length >= 500 ? " (500 ta bilan cheklangan)" : ""}.</div>`;
	}

	// ============ O'quvchi qarz/tushum — umumiy ma'lumot qatlami ============
	// Manba: qarz_tushum.get_qarz_tushum (kunlik replay). Debitorka ko'rinishi
	// 2026-12-05 da foydalanuvchi talabi bilan O'CHIRILDI — boshqatdan quriladi.
	QT_CATS = [["oquv", "O'quv to'lovi", "var(--qt-oquv)"], ["forma", "Forma", "var(--qt-forma)"],
		["kitob", "Kitob", "var(--qt-kitob)"], ["yotoq", "Yotoqxona", "var(--qt-yotoq)"]];
	QT_WD = ["Yakshanba", "Dushanba", "Seshanba", "Chorshanba", "Payshanba", "Juma", "Shanba"];

	qtMln(v) { // mln so'mda, 1 kasr: 1 408,4
		const s = (Number(v) || 0) / 1e6, a = Math.abs(s).toFixed(1).split(".");
		return (s < 0 ? "−" : "") + a[0].replace(/\B(?=(\d{3})+(?!\d))/g, " ") + "," + a[1];
	}
	qtPct(x) { return (Math.round((x || 0) * 1000) / 10).toFixed(1).replace(".", ",") + "%"; }
	qtOy(oy) { return this.months_uz[+oy.slice(5, 7) - 1]; }

	loadQarz() {
		frappe.call({
			method: "target_zenit.target_zenit.page.investor_dashboard.qarz_tushum.get_qarz_tushum",
		}).then((r) => {
			this.qt = r.message || null;
			this._qtS = null;
			if (this.qt && !this.qtPeriod) {
				const months = [...new Set((this.qt.kunlik || []).map((x) => x.s.slice(0, 7)))];
				const cur = String(this.qt.meta.asof || "").slice(0, 7);
				this.qtPeriod = months.includes(cur) ? cur : "all";
			}
			if (this.active === "tushum") this.renderTab();
		}).catch(() => {
			if (this.active === "tushum")
				this.page.main.find(".tz-body").html(`<div class="empty-hint">O'quvchi qarz/tushum ma'lumotini yuklab bo'lmadi.</div>`);
		});
	}

	// Seriyani tayyorlash: jami/to'lov yig'indilari + joriy oy oxirigacha prognoz
	// (o'tgan oy oxirgi 5 kunidagi pasayish sur'ati, yakshanbada o'zgarishsiz).
	qtSeries() {
		if (this._qtS && this._qtS.src === this.qt) return this._qtS;
		const days = (this.qt.kunlik || []).map((r) => {
			const tot = r.q.oquv + r.q.forma + r.q.kitob + r.q.yotoq;
			const qo = r.qo || r.q;   // shu oy hisobidan qolgan qarz (eski payload'da fallback)
			const oTot = qo.oquv + qo.forma + qo.kitob + qo.yotoq;
			const pay = r.p.oquv + r.p.forma + r.p.kitob + r.p.yotoq;
			return { s: r.s, oy: r.s.slice(0, 7), d: +r.s.slice(8), q: r.q, tot, qo, oTot, p: r.p, pay,
				pc: r.pc, n: r.n, ch: r.ch || null, bridge: r.bridge || null, fc: false };
		});
		const curOy = String(this.qt.meta.asof || "").slice(0, 7);
		const months = [...new Set(days.map((x) => x.oy))];
		const last = days[days.length - 1];
		if (last) {
			const dim = new Date(+curOy.slice(0, 4), +curOy.slice(5, 7), 0).getDate();
			const pi = months.indexOf(curOy) - 1;
			if (last.oy === curOy && last.d < dim && pi >= 0) {
				const pm = days.filter((x) => x.oy === months[pi]);
				const a = pm[pm.length - 1], b = pm[Math.max(0, pm.length - 6)];
				const factor = a && b && a.tot > 0 && b.tot > 0 ? Math.pow(a.tot / b.tot, 1 / 5) : 1;
				let p = last;
				for (let dd = last.d + 1; dd <= dim; dd++) {
					const fx = new Date(+curOy.slice(0, 4), +curOy.slice(5, 7) - 1, dd).getDay() === 0 ? 1 : factor;
					const q = { oquv: p.q.oquv * fx, forma: p.q.forma * fx, kitob: p.q.kitob * fx, yotoq: p.q.yotoq * fx };
					const qo = { oquv: p.qo.oquv * fx, forma: p.qo.forma * fx, kitob: p.qo.kitob * fx, yotoq: p.qo.yotoq * fx };
					const tot = q.oquv + q.forma + q.kitob + q.yotoq;
					const nx = { s: `${curOy}-${String(dd).padStart(2, "0")}`, oy: curOy, d: dd, q, tot,
						qo, oTot: qo.oquv + qo.forma + qo.kitob + qo.yotoq,
						p: { oquv: 0, forma: 0, kitob: 0, yotoq: 0 }, pay: Math.max(0, p.tot - tot),
						pc: 0, n: p.n, ch: null, bridge: null, fc: true };
					days.push(nx);
					p = nx;
				}
			}
		}
		this._qtS = { src: this.qt, days, months, curOy };
		return this._qtS;
	}

	// ================= TAB: Debitorka (Tolov Rejasi manbasi) =================
	// "Оплаты учеников" bilan BIR MANBA (qarzdorlik engine Tolov Rejasi) —
	// raqamlar report bilan tiyinigacha mos. 4 guruh: o'quv/kitob/forma/yotoqxona,
	// o'quv oyma-oy (har oy O'Z nachisleniyasi), kim qarz — sinflar kesimida.
	QD_CATS = [["oquv", "O'quv to'lovi", "var(--qt-oquv)"], ["kitob", "Kitob", "var(--qt-kitob)"],
		["forma", "Forma", "var(--qt-forma)"], ["yotoqxona", "Yotoqxona", "var(--qt-yotoq)"]];

	loadQd() {
		frappe.call({
			method: "target_zenit.target_zenit.page.investor_dashboard.debitorka.get_debitorka",
		}).then((r) => {
			this.qd = r.message || null;
			if (this.active === "qarz") this.renderTab();
		}).catch(() => {
			if (this.active === "qarz")
				this.page.main.find(".tz-body").html(`<div class="empty-hint">Debitorka ma'lumotini yuklab bo'lmadi.</div>`);
		});
	}

	qdOyNomi(label, yillar) { // "Sentabr 2026" -> "Sentabr" (bitta yil bo'lsa)
		const p = String(label || "").split(" ");
		return yillar && yillar.size > 1 ? label : p[0];
	}

	renderQarz() {
		if (!this.qd) {
			this.loadQd();
			return `<div class="tz-loader">Debitorka hisoblanyapti…</div>`;
		}
		const d = this.qd;
		if (!d.meta || !d.meta.faol)
			return `<div class="empty-hint">Faol to'lov rejalari topilmadi — avval Qarzdorlik CRM ishga tushgan bo'lishi kerak.</div>`;
		// Oy tanlovi (ko'p tanlovli) — KARTALARGA HAM, grafikka ham ta'sir qiladi
		const OKm = d.oylar_kat || {};
		const aktiv = (OKm.all || []).filter((o) => o.nach > 0.005);
		const oyLabels = new Set(aktiv.map((o) => o.label));
		this.qdOylar = (this.qdOylar || []).filter((l) => oyLabels.has(l));
		const selOy = this.qdOylar;
		const selKalit = new Set(aktiv.filter((o) => selOy.indexOf(o.label) !== -1).map((o) => o.kalit));
		this._qdOyOpts = aktiv.map((o) => ({ value: o.label, label: o.label }));
		// tanlov "SHU OYGACHA" ma'nosida: eng kattasi as-of chegara bo'ladi
		const selMax = selKalit.size ? Array.from(selKalit).sort().pop() : null;
		const selMaxLabel = selMax ? ((aktiv.find((o) => o.kalit === selMax) || {}).label || selMax) : null;
		this._qdSel = { selOy, selKalit, selMax, selMaxLabel };
		let h = `<div class="qt-head">
			<div>
				<div class="qt-title">Debitorka — o'quvchilar qarzi
					<span class="qt-badge">«Оплаты учеников» bilan bir manba · jonli</span></div>
				<div class="qt-sub">Nachisleniya (SI) va kassa to'lovlari asosida · ${this.esc(d.meta.asof)} holatiga${selMax ? ` · <b>filtr: ${this.esc(selMaxLabel)} gacha</b>` : ""}</div>
			</div>
			<span class="qd-oymsel">${this.mselHtml("qdoy", "Oylar", this._qdOyOpts, selOy)}</span>
		</div>`;
		h += this.qdHero(d, this._qdSel);
		if (this.qdAvOpen) h += this.qdAvansList(d);
		h += this.qdChartSec(d);
		h += this.qdJeSec(d);
		h += `<div class="qt-grid2">${this.qdSinflar(d)}${this.qdTop(d)}</div>`;
		h += this.qdStudents(d);
		return `<div class="qt-wrap">${h}</div>
			<div class="note">Manba: qarzdorlik tizimining to'lov rejalari («Оплаты учеников» reporti bilan bir xil) —
			nachisleniya Sales Invoice'dan, to'lovlar kassadan; har to'lovda avtomatik yangilanadi.
			Qarz = yopilmagan hisob qoldig'i; avans alohida ko'rsatiladi, qarzga aralashmaydi.</div>`;
	}

	// ---- yuqori blok: jami + donut + 4 guruh kartasi + avans ----
	qdDonut(vals) {
		const total = vals.total || 1;
		const R = 52, C = 2 * Math.PI * R;
		let off = 0, segs = "";
		for (const [k, , color] of this.QD_CATS) {
			const len = (vals.cats[k].ost / total) * C;
			if (len > 0.5)
				segs += `<circle r="${R}" cx="70" cy="70" fill="none" stroke="${color}" stroke-width="22"
					stroke-dasharray="${len.toFixed(1)} ${(C - len).toFixed(1)}" stroke-dashoffset="${(-off).toFixed(1)}"
					transform="rotate(-90 70 70)"></circle>`;
			off += len;
		}
		return `<svg viewBox="0 0 140 140" class="qd-donut" aria-hidden="true">${segs}
			<text x="70" y="66" text-anchor="middle" class="qd-donut-t">${this.qtMln(vals.total)}</text>
			<text x="70" y="83" text-anchor="middle" class="qd-donut-s">mln qarz</text></svg>`;
	}

	// tanlangan oylar bo'yicha hero qiymatlari (tanlov bo'sh = umumiy holat)
	qdHeroVals(d, sel) {
		if (!sel || !sel.selMax) {
			const cats = {};
			for (const [k] of this.QD_CATS) cats[k] = { nach: d.jami[k].nach, ost: d.jami[k].ost };
			return { cats, total: d.meta.jami_ost || 0, qarzdor: d.meta.qarzdor_soni, filtered: false };
		}
		// KUMULYATIV: tanlangan oyGACHA (shu jumladan) barcha hisoblarning hali
		// yopilmagan qoldig'i — noyabr to'lanmagani dekabrda ham debitorka
		const cats = {};
		let total = 0;
		for (const [k] of this.QD_CATS) {
			let nach = 0, ost = 0;
			for (const o of ((d.oylar_kat || {})[k] || []))
				if (o.kalit <= sel.selMax) { nach += o.nach; ost += o.ost; }
			cats[k] = { nach, ost };
			total += ost;
		}
		const ids = new Set();
		for (const [kal, lst] of Object.entries(d.oy_qarzdor || {}))
			if (kal <= sel.selMax)
				for (const id of lst) ids.add(id);
		return { cats, total, qarzdor: ids.size, filtered: true };
	}

	qdHero(d, sel) {
		const V = this.qdHeroVals(d, sel);
		const total = V.total;
		// kategoriya bo'yicha qarzdor o'quvchilar soni (umumiy holat uchun)
		const soni = {};
		for (const [k] of this.QD_CATS)
			soni[k] = (d.guruhlar || []).reduce((a, g) => a + g.qarzdorlar.filter((q) => q[k] > 0.01).length, 0);
		const legend = this.QD_CATS.map(([k, label, color]) => `<div class="qd-leg">
			<span><i style="background:${color}"></i>${label}</span>
			<b class="num">${this.qtMln(V.cats[k].ost)} <small>mln · ${total > 0 ? this.qtPct(V.cats[k].ost / total) : "—"}</small></b>
		</div>`).join("");
		const cats = this.QD_CATS.map(([k, label, color]) => {
			const j = V.cats[k];
			const pct = j.nach > 0 ? (j.nach - j.ost) / j.nach : 0;
			const on = this.qdOyCat === k;
			return `<div class="card qd-cat qd-click${on ? " active" : ""}" data-qdkat="${k}" role="button" tabindex="0" style="border-top:3px solid ${color}">
				<div class="qt-kl"><span class="qt-dot" style="background:${color}"></span>${label}</div>
				<div class="qt-kv num">${this.qtMln(j.ost)} <span class="qt-mln">mln qarz</span></div>
				<div class="qd-prog"><div style="width:${Math.min(100, pct * 100).toFixed(1)}%;background:${color}"></div></div>
				<div class="qt-ks">Hisoblandi ${this.qtMln(j.nach)} · to'landi ${this.qtMln(j.nach - j.ost)} (${j.nach > 0 ? this.qtPct(pct) : "—"})</div>
				<div class="qt-ks">${V.filtered ? `${this.esc(sel.selMaxLabel)} gacha jami` : `${soni[k]} o'quvchida qarz bor`}</div>
				<div class="qd-avhint">${on ? "Grafik filtri faol ✓ — yana bosing: bekor" : "Bosing — grafikda shu guruh"}</div>
			</div>`;
		}).join("");
		const avansSel = this.qdAvansSel(d, sel);
		const avans = `<div class="card qd-cat qd-click${this.qdAvOpen ? " active" : ""}" data-qdav="1" role="button" tabindex="0" style="border-top:3px solid var(--good)">
			<div class="qt-kl"><span class="qt-dot" style="background:var(--good)"></span>${avansSel ? "Avvaldan to'langan · tanlangan oylar" : "Avansda turgan pul"}</div>
			<div class="qt-kv num" style="color:var(--good-ink)">${this.qtMln(avansSel ? avansSel.jami : d.meta.avans)} <span class="qt-mln">mln</span></div>
			<div class="qt-ks" style="margin-top:10px">${avansSel
				? `${avansSel.soni} o'quvchi — tanlangan oy(lar) hisobining shu qismi OLDINGI oylarda to'lab qo'yilgan edi${avansSel.inv > 0.01 ? ` · shundan investor mablag'i ${this.qtMln(avansSel.inv)} mln` : ""}`
				: `${d.meta.avans_soni} o'quvchi — faqat ota-onaning real oldindan to'lovlari (investor mablag'lari kirmaydi)`}</div>
			<div class="qd-avhint">${this.qdAvOpen ? "Ro'yxatni yopish ▴" : "Kim to'lagan — ro'yxatni ochish ▾"}</div>
		</div>`;
		return `<div class="qd-hero">
			<div class="card qd-main qd-click${this.qdOyCat === "all" ? " active" : ""}" data-qdkat="all" role="button" tabindex="0">
				<div class="qt-kl">Jami debitorka${V.filtered ? ` · ${this.esc(sel.selMaxLabel)} gacha` : ""}</div>
				<div class="qd-big num">${this.qtMln(total)} <span class="qt-mln">mln so'm</span></div>
				<div class="qt-ks">${V.qarzdor} qarzdor o'quvchi${V.filtered ? " — shu oygacha hali yopilmaganlar" : ` · ${d.meta.faol} faol o'quvchidan`}</div>
				<div class="qd-donutrow">${this.qdDonut(V)}<div class="qd-legs">${legend}</div></div>
				<div class="qd-avhint">${this.qdOyCat === "all" ? "Grafikda barcha kategoriyalar ✓" : "Bosing — barcha kategoriyalar grafikda"}</div>
			</div>
			<div class="qd-cats">${cats}${avans}</div>
		</div>`;
	}

	// ---- grafik: Oy (ko'p tanlovli dropdown) × Kategoriya (tepadagi kartalar) × Rejim ----
	qdChartSec(d) {
		const OK = d.oylar_kat || {};
		const kun = this.qdView === "kun";
		const kat = this.qdOyCat || "all";
		// oy tanlovi renderQarz'da hisoblangan (tepadagi dropdown — kartalarga ham ta'sir qiladi)
		const { selOy, selKalit, selMax, selMaxLabel } = this._qdSel || { selOy: [], selKalit: new Set(), selMax: null, selMaxLabel: null };
		const vbtn = (key, label) => `<button class="tz-seg-opt${this.qdView === key ? " on" : ""}" data-qdv="${key}">${label}</button>`;
		const segView = `<div class="tz-seg">${vbtn("oy", "Oylik")}${vbtn("kun", "Kunlik")}</div>`;

		const katNomi = kat === "all" ? "Barcha kategoriyalar" : this.QD_CATS.find((c) => c[0] === kat)[1];
		const oyNomi = selMax ? ` · ${selMaxLabel} gacha` : "";
		let title, sub, legend, body, foot;
		if (!kun) {
			let oys = OK[kat] || [];
			if (selMax) oys = oys.filter((o) => o.kalit <= selMax);   // shu oygacha hammasi
			title = `${katNomi} — oyma-oy${oyNomi}`;
			sub = `Har oy faqat O'Z nachisleniyasi: <b style="color:var(--good-ink)">yashil — to'langan</b>, <b style="color:var(--bad-ink)">qizil — qoldiq</b>. Kategoriya — tepadagi kartani bosib tanlanadi.`;
			legend = `<span><i style="background:var(--good)"></i>To'langan</span><span><i style="background:var(--bad)"></i>Qoldiq (qarz)</span>`;
			body = oys.length ? this.qdMonthsBody(oys) : `<div class="empty-hint">Bu tanlov bo'yicha nachisleniya yo'q.</div>`;
			foot = `<span>Mln so'mda${!selMax && (kat === "oquv" || kat === "all") ? " · butun o'quv yili (shtrixli oylar — nachisleniya hali qilinmagan)" : ""}</span><span>Qoldiq = o'sha oy hisobidan hali to'lanmagani («Оплаты учеников» ostatkasi)</span>`;
		} else {
			const rows = selMax ? (d.kunlik || []).filter((x) => x.s <= selMax + "-31") : (d.kunlik || []);
			title = `${kat === "all" ? "Jami qarz" : katNomi} — kunlik${oyNomi}`;
			sub = !selMax
				? `Har kun oxiridagi qarz qoldig'i${kat === "all" ? ", 4 guruh rangida ustma-ust" : ""}. Kategoriya — tepadagi kartani bosib tanlanadi.`
				: `Tanlangan oy oxirigacha har kun oxiridagi JAMI qarz (oldingi oylar qoldig'i ham ichida).`;
			legend = kat === "all"
				? this.QD_CATS.map(([k, label, color]) => `<span><i style="background:${color}"></i>${label}</span>`).join("")
				: `<span><i style="background:${this.QD_CATS.find((c) => c[0] === kat)[2]}"></i>${katNomi}</span>`;
			body = rows.length ? this.qdDailyBody(rows, kat) : `<div class="empty-hint">Bu tanlov bo'yicha kunlik seriya yo'q.</div>`;
			foot = `<span>Mln so'mda</span><span>Bugungi qiymat «Оплаты учеников» bilan aynan mos; kun ichidagi taqsimot to'lov sanalari bo'yicha</span>`;
		}
		return `<div class="card qt-chartcard">
			<div class="qt-chart-hd">
				<div><h3>${title}</h3><div class="qt-ks">${sub}</div></div>
				<div class="qd-segs"><div class="qt-legend">${legend}</div>${segView}</div>
			</div>
			${body}
			<div class="qt-foot">${foot}</div>
		</div>`;
	}

	// tanlangan oylarning kunlik seriyalarini birlashtirish (sana bo'yicha yig'indi)
	qdKunlikMerge(d, selKalit) {
		const map = new Map();
		for (const oy of selKalit) {
			for (const r of (d.kunlik_oy || {})[oy] || []) {
				let m = map.get(r.s);
				if (!m) { m = { s: r.s, oquv: 0, kitob: 0, forma: 0, yotoqxona: 0 }; map.set(r.s, m); }
				m.oquv += r.oquv; m.kitob += r.kitob; m.forma += r.forma; m.yotoqxona += r.yotoqxona;
			}
		}
		return Array.from(map.values()).sort((a, b) => (a.s < b.s ? -1 : 1));
	}

	paintQdOyFilter() { // oy dropdown'ini joyida qayta chizish (menyu ochiq holati bilan)
		const box = this.page.main.find(".qd-oymsel");
		if (box.length) box.html(this.mselHtml("qdoy", "Oylar", this._qdOyOpts || [], this.qdOylar || []));
	}

	qdMonthsBody(oys) {
		const H = 230;
		const max = Math.max(1, ...oys.map((o) => o.nach));
		const step = ([5, 10, 25, 50, 100, 250, 500, 1000, 2000].map((s) => s * 1e6)
			.find((s) => s * 4 >= max * 1.05)) || 4000e6;
		const top = step * 4;
		const yillar = new Set(oys.map((o) => String(o.label).split(" ")[1]));
		this._qdMode = "oy";
		this._qdOys = oys;
		// default tooltip — nachisleniyasi bor OXIRGI oy (bo'sh kelgusi oylar emas)
		this._qdDefIdx = oys.reduce((a, o, i) => (o.nach > 0.005 ? i : a), oys.length - 1);
		let ticks = "", grid = "";
		for (let i = 0; i <= 4; i++) {
			const b = Math.round(i / 4 * H);
			ticks += `<div class="qt-tick" style="bottom:${b}px">${this.fmt(step * i / 1e6)}</div>`;
			grid += `<div class="qt-grid${i === 0 ? " qt-grid0" : ""}" style="bottom:${b}px"></div>`;
		}
		const cols = oys.map((o, i) => {
			if (o.nach <= 0.005) {
				// nachisleniya hali qilinmagan oy — bo'sh shtrixli ustun
				return `<div class="qd-col" data-qdi="${i}" tabindex="0" role="button"
						aria-label="${this.esc(o.label)}: nachisleniya hali qilinmagan">
					<div class="qd-barzone" style="height:${H}px"><div class="qd-bar qd-bar-bosh" style="height:26px"></div></div>
					<div class="qd-mon" style="color:var(--muted)">${this.qdOyNomi(o.label, yillar)}</div>
					<div class="qd-pct num" style="color:var(--muted)">hali hisoblanmagan</div>
					<div class="qd-ostlab num" style="visibility:hidden">.</div>
				</div>`;
			}
			const hT = Math.max(6, Math.round(o.nach / top * H));
			const paidNet = Math.max(0, o.nach - o.ost);
			const hP = Math.min(hT, Math.round(hT * (o.nach > 0 ? paidNet / o.nach : 0)));
			const pct = o.nach > 0 ? paidNet / o.nach : 0;
			return `<div class="qd-col" data-qdi="${i}" tabindex="0" role="button"
					aria-label="${this.esc(o.label)}: hisoblandi ${this.qtMln(o.nach)} mln, qoldiq ${this.qtMln(o.ost)} mln">
				<div class="qd-barzone" style="height:${H}px">
					<div class="qd-val num">${this.qtMln(o.nach)}</div>
					<div class="qd-bar" style="height:${hT}px">
						${hT - hP > 1 ? `<div class="qd-bar-ost" style="height:${hT - hP}px"></div>` : ""}
						${hP > 1 ? `<div class="qd-bar-paid" style="height:${hP}px"></div>` : ""}
					</div>
				</div>
				<div class="qd-mon">${this.qdOyNomi(o.label, yillar)}</div>
				<div class="qd-pct num" style="color:${pct >= 0.85 ? "var(--good-ink)" : "var(--warn-ink)"}">${this.qtPct(pct)} to'landi</div>
				<div class="qd-ostlab num" style="${o.ost > 0.01 ? "" : "visibility:hidden"}">qoldiq ${this.qtMln(o.ost)}</div>
			</div>`;
		}).join("");
		return `<div class="qd-chartbox">
			<div class="qt-ylab" style="height:${H}px">${ticks}</div>
			<div class="qd-gridarea">
				<div class="qd-gridlines" style="height:${H}px">${grid}</div>
				<div class="qd-cols">${cols}</div>
				<div class="qt-tip qd-tip" hidden></div>
			</div>
		</div>`;
	}

	qdDailyBody(rows, kat) {
		const days = rows, n = days.length, H = 240;
		const val = (x) => (kat === "all" ? x.oquv + x.kitob + x.forma + x.yotoqxona : x[kat]);
		const max = Math.max(1, ...days.map(val));
		const step = ([10, 25, 50, 100, 250, 500, 1000, 2000].map((s) => s * 1e6)
			.find((s) => s * 4 >= max * 1.02)) || 4000e6;
		const top = step * 4;
		this._qdMode = "kun";
		this._qdDays = days;
		let ticks = "", grid = "";
		for (let i = 0; i <= 4; i++) {
			const b = Math.round(i / 4 * H);
			ticks += `<div class="qt-tick" style="bottom:${b}px">${this.fmt(step * i / 1e6)}</div>`;
			grid += `<div class="qt-grid${i === 0 ? " qt-grid0" : ""}" style="bottom:${b}px"></div>`;
		}
		let seps = "", xlab = "";
		days.forEach((x, i) => {
			if (x.s.slice(8) === "01" || i === 0) {
				if (i > 0) seps += `<div class="qt-sep" style="left:${(i / n * 100).toFixed(2)}%"></div>`;
				xlab += `<div class="qt-xl qt-xlm" style="left:calc(${(i / n * 100).toFixed(2)}% + 4px)">${this.months_uz[+x.s.slice(5, 7) - 1]}</div>`;
			}
		});
		// ustma-ust segmentlar: o'quv pastda; bitta kategoriya tanlansa — yakka rang
		const bars = days.map((x, i) => {
			const t = val(x);
			const hh = t > 0 ? Math.max(1, Math.round(Math.min(t, top) / top * H)) : 0;
			const seg = (v, color) => {
				const h2 = Math.round(v / top * H);
				return h2 >= 1 ? `<i style="height:${h2}px;background:${color}"></i>` : "";
			};
			const ich = kat === "all"
				? seg(x.yotoqxona, "var(--qt-yotoq)") + seg(x.forma, "var(--qt-forma)")
					+ seg(x.kitob, "var(--qt-kitob)") + seg(x.oquv, "var(--qt-oquv)")
				: seg(t, this.QD_CATS.find((c) => c[0] === kat)[2]);
			return `<button type="button" class="qdk-bar" data-qdi="${i}" style="height:${hh}px"
				aria-label="${this.dmy(x.s)}: ${this.qtMln(t)} mln">${ich}</button>`;
		}).join("");
		return `<div class="qd-chartbox">
			<div class="qt-ylab" style="height:${H}px">${ticks}</div>
			<div class="qd-gridarea">
				<div class="qd-gridlines" style="height:${H}px">${grid}${seps}</div>
				<div class="qdk-bars" style="height:${H}px">${bars}</div>
				<div class="qt-x">${xlab}</div>
				<div class="qt-tip qd-tip" hidden></div>
			</div>
		</div>`;
	}

	paintQdTip() {
		if (this.active !== "qarz") return;
		const mode = this._qdMode;
		const list = mode === "kun" ? this._qdDays : this._qdOys;
		if (!list || !list.length) return;
		const main = this.page.main;
		const def = mode === "oy" && this._qdDefIdx != null ? this._qdDefIdx : list.length - 1;
		const hi = this.qdHover == null || this.qdHover >= list.length ? def : this.qdHover;
		main.find("[data-qdi]").removeClass("on");
		main.find(`[data-qdi="${hi}"]`).addClass("on");
		const tip = main.find(".qd-tip");
		if (!tip.length || hi < 0) return;
		if (mode === "kun") {
			const x = list[hi];
			const t = x.oquv + x.kitob + x.forma + x.yotoqxona;
			const rows = this.QD_CATS.map(([k, label, color]) =>
				`<div class="qt-tr"><span><i style="background:${color}"></i>${label}</span><b class="num">${this.qtMln(x[k])} mln</b></div>`).join("");
			tip.html(`<div class="qt-tip-t">${this.dmy(x.s)}</div>
				<div class="qt-tip-rows">${rows}
					<div class="qt-tr qt-tr-sum"><span>Jami qarz</span><b class="num">${this.qtMln(t)} mln</b></div>
				</div>`);
		} else if (list[hi].nach <= 0.005) {
			tip.html(`<div class="qt-tip-t">${this.esc(list[hi].label)}</div>
				<div class="qt-tip-s">Nachisleniya hali qilinmagan — oy kelganda bu yerda hisoblandi/to'landi/qoldiq ko'rinadi</div>`);
		} else {
			const o = list[hi];
			const paidNet = Math.max(0, o.nach - o.ost);
			tip.html(`<div class="qt-tip-t">${this.esc(o.label)}</div>
				<div class="qt-tip-s">${o.qarzdor} o'quvchida qoldiq bor</div>
				<div class="qt-tip-rows">
					<div class="qt-tr"><span>Hisoblandi (nachisleniya)</span><b class="num">${this.qtMln(o.nach)} mln</b></div>
					<div class="qt-tr" style="color:var(--good-ink)"><span>To'landi</span><b class="num">${this.qtMln(paidNet)} mln</b></div>
					${(() => { const c = ((this.qd || {}).avans_oy || {})[o.kalit]; return c && c.jami > 0.01 ? `<div class="qt-tr"><span>shundan avvaldan to'langani</span><b class="num">${this.qtMln(c.jami)} mln</b></div>` : ""; })()}
					${o.qaytim > 0.01 ? `<div class="qt-tr"><span>shundan qaytim</span><b class="num">${this.qtMln(o.qaytim)} mln</b></div>` : ""}
					<div class="qt-tr qt-tr-sum" style="color:var(--bad-ink)"><span>Qoldiq (qarz)</span><b class="num">${this.qtMln(o.ost)} mln</b></div>
					<div class="qt-tr"><span>Undirilgani</span><b class="num">${o.nach > 0 ? this.qtPct(paidNet / o.nach) : "—"}</b></div>
					${o.cats ? this.QD_CATS.filter(([k]) => o.cats[k]).map(([k, label, color]) =>
						`<div class="qt-tr"><span><i style="background:${color}"></i>${label} qoldig'i</span><b class="num">${this.qtMln(o.cats[k].ost)} mln</b></div>`).join("") : ""}
				</div>`);
		}
		const xp = (hi + 0.5) / list.length * 100;
		tip.css(xp < 58 ? { left: `calc(${xp.toFixed(2)}% + 10px)`, right: "auto" }
			: { right: `calc(${(100 - xp).toFixed(2)}% + 10px)`, left: "auto" });
		tip.prop("hidden", false);
	}

	// ---- investorlarga chiqqan to'lovlar (kassasiz, JE) — 4 guruh akkordeon ----
	qdJeSec(d) {
		const je = d.je_chiqim || { jami: 0, soni: 0, kategoriyalar: [], royxat: [] };
		if (!je.kategoriyalar.length) return "";
		// Oy filtri bu bo'limda FAQAT TANLANGAN OY(LAR)ning o'zini ko'rsatadi:
		// Noyabr tanlansa — aynan noyabrda chiqarilganlar; Hammasi — umumiy
		const sel = this._qdSel || {};
		const selKalit = sel.selKalit || new Set();
		const selMax = selKalit.size ? 1 : null;
		let kats = je.kategoriyalar, royxat = je.royxat, jami = je.jami;
		if (selMax) {
			royxat = (je.royxat || []).filter((r) => selKalit.has(r.sana.slice(0, 7)));
			const agg = new Map();
			for (const r of royxat) {
				const a = agg.get(r.kategoriya) || { nom: r.kategoriya, jami: 0, soni: 0 };
				a.jami += r.summa;
				a.soni++;
				agg.set(r.kategoriya, a);
			}
			kats = Array.from(agg.values()).sort((a, b) => b.jami - a.jami);
			jami = royxat.reduce((a, r) => a + r.summa, 0);
		}
		const max = Math.max(1, ...kats.map((y) => y.jami), 1);
		const blocks = kats.map((y) => {
			const open = this.qdJeCats.has(y.nom);
			const rows = !open ? "" : `<div class="table-wrap qd-jetable"><table class="qt-table">
				<thead><tr><th>Sana</th><th>O'quvchi</th><th>Sinf</th><th>Izoh</th><th class="r">Summa (so'm)</th></tr></thead>
				<tbody>${royxat.filter((r) => r.kategoriya === y.nom).map((r) => `<tr>
					<td class="num" style="white-space:nowrap">${this.dmy(r.sana)}</td>
					<td style="font-weight:600">${this.esc(r.oquvchi)}</td>
					<td style="white-space:nowrap">${this.esc(r.sinf)}</td>
					<td class="qd-jeizoh">${this.esc(r.izoh)}</td>
					<td class="num r"><b>${this.fmt(r.summa)}</b></td>
				</tr>`).join("")}</tbody>
			</table></div>`;
			return `<div class="qd-jeblok${open ? " open" : ""}">
				<button type="button" class="qd-jerow2" data-qdjec="${this.esc(y.nom)}" title="${this.fmt(y.jami)} so'm — bosing, ro'yxat ochiladi">
					<span class="qd-chev">${open ? "▾" : "▸"}</span>
					<span class="qd-jelab">${this.esc(y.nom)}</span>
					<span class="qd-jebar"><i style="width:${(y.jami / max * 100).toFixed(1)}%"></i></span>
					<span class="qt-aval num"><b>${this.qtMln(y.jami)}</b> mln · ${y.soni} ta</span>
				</button>
				${rows}
			</div>`;
		}).join("");
		return `<div class="card">
			<div class="qt-chart-hd">
				<div><h3>Investorlarga chiqqan to'lovlar${selMax ? ` · ${this.esc(sel.selOy.length <= 2 ? sel.selOy.join(", ") : sel.selOy.length + " oy")}` : ""} <span class="qt-badge qd-jebadge">kassasiz · Journal Entry</span></h3>
				<div class="qt-ks">Nachisleniyadan keyin JE bilan investor hisobiga o'tkazilganlar — guruhlar aynan investor hisoblari (akkauntlari) nomi bilan. Guruhni bosing — ichidagi yozuvlar (o'quvchi, sana, izoh) ochiladi.</div></div>
				<div class="qd-jetot"><div class="qt-kv num" title="${this.fmt(jami)} so'm">${this.qtMln(jami)} <span class="qt-mln">mln</span></div></div>
			</div>
			<div class="qd-jebloks">${blocks || `<div class="empty-hint">Tanlangan oy(lar)da investorlarga chiqim yo'q.</div>`}</div>
		</div>`;
	}

	// ---- avanslar ro'yxati (oy tanlovi bo'lsa — o'sha oylarda tushganlar) ----
	qdAvansSel(d, sel) {
		if (!sel || !sel.selKalit.size) return null;
		let jami = 0, inv = 0;
		const kishi = new Map();
		for (const kal of sel.selKalit) {
			const o = (d.avans_oy || {})[kal];
			if (o) { jami += o.jami; inv += o.inv || 0; }
			for (const a of ((d.avanslar_oy || {})[kal] || [])) {
				const key = a.ism + "|" + a.sinf;
				const cur = kishi.get(key) || { ism: a.ism, sinf: a.sinf, summa: 0 };
				cur.summa += a.summa;
				kishi.set(key, cur);
			}
		}
		return { jami, inv, soni: kishi.size,
			royxat: Array.from(kishi.values()).sort((a, b) => b.summa - a.summa) };
	}

	qdAvansList(d) {
		const avansSel = this.qdAvansSel(d, this._qdSel);
		const list = avansSel ? avansSel.royxat : (d.avanslar || []);
		const jami = avansSel ? avansSel.jami : d.meta.avans;
		const rows = list.map((a, i) => `<div class="qd-avrow">
			<span class="qd-avn num">${i + 1}</span>
			<span class="qd-avism">${this.esc(a.ism)}</span>
			<span class="qd-avsinf">${this.esc(a.sinf)}</span>
			<span class="qd-avsum num"><b>${this.qtMln(a.summa)}</b> mln</span>
		</div>`).join("");
		return `<div class="card qd-avlist">
			<div class="qt-chart-hd">
				<div><h3>${avansSel ? "Avvaldan to'langanlar — tanlangan oy(lar) uchun" : "Avansda turganlar (hozirgi holat)"}</h3>
				<div class="qt-ks">${list.length} o'quvchi · jami <b class="num">${this.qtMln(jami)} mln so'm</b>. ${avansSel
					? "Tanlangan oy(lar) nachisleniyasining OLDINGI oylarda to'lab qo'yilgan qismi — masalan noyabr hisobi uchun sentabrda to'langan pul shu yerda ko'rinadi."
					: "Faqat ota-onaning real oldindan to'lovlari (investor o'tkazmalari kirmaydi); kelgusi nachisleniyani avtomatik yopadi."}</div></div>
			</div>
			<div class="qd-avrows">${rows || `<div class="empty-hint">Avans yo'q.</div>`}</div>
		</div>`;
	}

	// ---- sinflar kesimida qarz (stacked, kategoriya filtri) ----
	qdSinflar(d) {
		const cat = this.qdCat || "all";
		const cbtn = (key, label) => `<button class="tz-seg-opt${cat === key ? " on" : ""}" data-qdc="${key}">${label}</button>`;
		const seg = [cbtn("all", "Hammasi")].concat(this.QD_CATS.map(([k, l]) => cbtn(k, l.split(" ")[0]))).join("");
		const val = (s) => (cat === "all" ? s.jami : s[cat]);
		const rows = (d.sinflar || []).filter((s) => val(s) > 0.01);
		const max = Math.max(1, ...rows.map(val));
		const body = rows.map((s) => {
			const segs = cat === "all"
				? this.QD_CATS.map(([k, , color]) =>
					`<div style="width:${(s[k] / max * 100).toFixed(2)}%;background:${color}"></div>`).join("")
				: `<div style="width:${(s[cat] / max * 100).toFixed(2)}%;background:${this.QD_CATS.find((c) => c[0] === cat)[2]}"></div>`;
			return `<button type="button" class="qd-srow" data-qdsinf="${this.esc(s.sinf)}" title="Bosing — o'quvchilar ro'yxati ochiladi">
				<span class="qd-slab">${this.esc(s.sinf)}</span>
				<span class="qd-sbar">${segs}</span>
				<span class="qd-sval num"><b>${this.qtMln(val(s))}</b> mln · ${s.soni} o'q.</span>
			</button>`;
		}).join("") || `<div class="empty-hint">Qarz yo'q.</div>`;
		return `<div class="card">
			<div class="qt-chart-hd"><h3>Sinflar bo'yicha qarz</h3><div class="tz-seg">${seg}</div></div>
			<div class="qt-ks qt-mb">Sinfni bosing — pastda o'sha sinf o'quvchilari ochiladi</div>
			<div class="qd-srows">${body}</div>
		</div>`;
	}

	// ---- eng katta qarzdorlar ----
	qdTop(d) {
		const rows = (d.top || []).map((r) => `<tr>
			<td><div class="qd-tname">${this.esc(r.ism)}</div><div class="qt-ks" style="margin:1px 0 0">${this.esc(r.sinf)}</div></td>
			<td class="num r">${r.oquv > 0.01 ? this.qtMln(r.oquv) : "—"}</td>
			<td class="num r">${r.kitob > 0.01 ? this.qtMln(r.kitob) : "—"}</td>
			<td class="num r">${r.forma > 0.01 ? this.qtMln(r.forma) : "—"}</td>
			<td class="num r">${r.yotoqxona > 0.01 ? this.qtMln(r.yotoqxona) : "—"}</td>
			<td class="num r"><b>${this.qtMln(r.jami)}</b></td>
		</tr>`).join("");
		return `<div class="card">
			<div class="qt-chart-hd"><h3>Eng katta 10 qarzdor</h3>
				<a href="/app/qarzdorlik" target="_blank" rel="noopener" class="qd-link">Qarzdorlik CRM →</a></div>
			<div class="table-wrap"><table class="qt-table">
				<thead><tr><th>O'quvchi</th><th class="r">O'quv</th><th class="r">Kitob</th><th class="r">Forma</th><th class="r">Yotoq.</th><th class="r">Jami</th></tr></thead>
				<tbody>${rows || `<tr><td colspan="6" class="empty-hint">Qarzdor yo'q.</td></tr>`}</tbody>
			</table></div>
			<div class="qt-ks qt-mt">Mln so'mda.</div>
		</div>`;
	}

	// ---- kim qarz — sinflar kesimida, qidiruv bilan ----
	qdStudents(d) {
		const yillar = new Set((d.oylar || []).map((o) => String(o.label).split(" ")[1]));
		const blocks = (d.guruhlar || []).filter((g) => g.qarzdorlar.length).map((g) => {
			const s = (d.sinflar || []).find((x) => x.sinf === g.sinf) || { jami: 0, soni: 0 };
			const open = this.qdOpen.has(g.sinf);
			const rows = g.qarzdorlar.map((q) => {
				const chips = q.oylar.map((o) =>
					`<span class="qd-chip" style="border-color:var(--qt-oquv)">${this.qdOyNomi(o.label, yillar)} <b class="num">${this.qtMln(o.ost)}</b></span>`)
					.concat(this.QD_CATS.slice(1).filter(([k]) => q[k] > 0.01).map(([k, label, color]) =>
						`<span class="qd-chip" style="border-color:${color}">${label} <b class="num">${this.qtMln(q[k])}</b></span>`))
					.join("");
				return `<div class="qd-stud" data-qdname="${this.esc(String(q.ism).toLowerCase())}">
					<span class="qd-stname">${this.esc(q.ism)}</span>
					<span class="qd-chips">${chips}</span>
					<span class="qd-stsum num"><b>${this.qtMln(q.jami)}</b> mln</span>
				</div>`;
			}).join("");
			return `<div class="qd-block" data-qdblock="${this.esc(g.sinf)}">
				<button type="button" class="qd-bhead" data-qdsinf="${this.esc(g.sinf)}">
					<span class="qd-chev">${open ? "▾" : "▸"}</span>
					<span class="qd-bsinf">${this.esc(g.sinf)}</span>
					<span class="qt-ks" style="margin:0">${s.soni} qarzdor</span>
					<span class="qd-bsum num"><b>${this.qtMln(s.jami)}</b> mln</span>
				</button>
				<div class="qd-brows"${open ? "" : " hidden"}>${rows}</div>
			</div>`;
		}).join("");
		return `<div class="card">
			<div class="qt-chart-hd">
				<div><h3>Bizga kim qarz — sinflar kesimida</h3>
				<div class="qt-ks">Chiplar: qaysi oy/tur bo'yicha qancha qoldiq. Qidiruv barcha sinflar bo'ylab ishlaydi.</div></div>
				<input type="search" class="qd-search" placeholder="O'quvchi qidirish…" autocomplete="off">
			</div>
			<div class="qd-blocks">${blocks || `<div class="empty-hint">Qarzdor o'quvchi yo'q.</div>`}</div>
		</div>`;
	}

	qdFilter(q) { // qidiruv — qayta chizmasdan, DOM ustida (fokus saqlanadi)
		q = q.trim().toLowerCase();
		const main = this.page.main;
		main.find(".qd-block").each((i, blk) => {
			const $blk = $(blk);
			let shown = 0;
			$blk.find(".qd-stud").each((j, el) => {
				const ok = !q || (el.getAttribute("data-qdname") || "").indexOf(q) !== -1;
				el.style.display = ok ? "" : "none";
				if (ok) shown++;
			});
			if (q) {
				$blk.toggle(shown > 0);
				$blk.find(".qd-brows").prop("hidden", false);
			} else {
				$blk.show();
				$blk.find(".qd-brows").prop("hidden", !this.qdOpen.has($blk.attr("data-qdblock")));
			}
		});
	}

	// ================= TAB: Kassaga tushum =================
	// Dizayn: "Kassaga tushum" canvas (2026-11-29) birebir. Debitorka bilan BITTA
	// ma'lumot (get_qarz_tushum) — alohida so'rov yo'q, davr tanlovi ham umumiy.
	// Joriy oy bahosi: o'tgan oyning qolgan kunlar ulushi bo'yicha (dizayn formulasi).
	quEst(S) {
		const days = S.days.filter((x) => !x.fc);
		const cur = S.curOy, curD = days.filter((x) => x.oy === cur);
		const mi = S.months.indexOf(cur) - 1;
		if (mi < 0 || !curD.length) return null;
		const prev = days.filter((x) => x.oy === S.months[mi]);
		const prevT = prev.reduce((a, x) => a + x.pay, 0);
		if (prevT <= 0) return null;
		const lastD = curD[curD.length - 1].d;
		const tailShare = prev.filter((x) => x.d > lastD).reduce((a, x) => a + x.pay, 0) / prevT;
		const curT = curD.reduce((a, x) => a + x.pay, 0);
		const dim = new Date(+cur.slice(0, 4), +cur.slice(5, 7), 0).getDate();
		if (tailShare >= 0.9) return { est: null, curT, lastD, dim, complete: lastD >= dim };
		return { est: curT / (1 - tailShare), curT, lastD, dim, complete: lastD >= dim };
	}

	renderTushum() {
		if (!this.qt) {
			this.loadQarz();
			return `<div class="tz-loader">Kassaga tushum hisoblanyapti…</div>`;
		}
		const S = this.qtSeries();
		const days = S.days.filter((x) => !x.fc);
		if (!days.length) return `<div class="empty-hint">O'quvchi to'lovlari topilmadi.</div>`;
		const period = S.months.includes(this.qtPeriod) || this.qtPeriod === "all" ? this.qtPeriod : "all";
		let cum = 0, pmo = "";
		const all = days.map((x) => {
			if (x.oy !== pmo) { cum = 0; pmo = x.oy; }
			cum += x.pay;
			return Object.assign({}, x, { cum });
		});
		const list = period === "all" ? all : all.filter((x) => x.oy === period);
		const pn = period === "all" ? `${this.dmy(all[0].s)} – ${this.dmy(all[all.length - 1].s)}`
			: (period === S.curOy ? `${this.qtOy(period)} (${list[list.length - 1].d}-gacha)` : this.qtOy(period));

		const pbtn = (key, label) => `<button class="tz-seg-opt${period === key ? " on" : ""}" data-qtp="${key}">${label}</button>`;
		const periodBtns = [pbtn("all", "Hammasi")].concat(S.months.map((m) => pbtn(m, this.qtOy(m)))).join("");

		let h = `<div class="qt-head">
			<div>
				<div class="qt-title">O'quvchilardan kassaga tushum <span class="qt-badge">ERP fakt · ${this.dmy(this.qt.meta.asof)}</span></div>
				<div class="qt-sub">Naqd, terminal, Payme, Click, bank — barcha kassalarga o'quvchilardan kelgan pul</div>
			</div>
			<div class="tz-seg qt-seg">${periodBtns}</div>
		</div>`;
		h += this.quKpis(list, S, pn);
		h += this.quChart(list, period);
		h += `<div class="qt-grid2">${this.quBuckets(list, pn)}${this.quFlow(S, period, pn)}</div>`;
		h += `<div class="qt-grid2">${this.quMonths(S, all)}${this.quNext(S, all)}</div>`;
		return `<div class="qt-wrap">${h}</div>${this.note()}`;
	}

	quKpis(list, S, pn) {
		const sum = (f) => list.reduce((a, x) => a + f(x), 0);
		const inc = sum((x) => x.pay), cnt = sum((x) => x.pc);
		const cs = { oquv: sum((x) => x.p.oquv), forma: sum((x) => x.p.forma),
			kitob: sum((x) => x.p.kitob), yotoq: sum((x) => x.p.yotoq) };
		const share = (v) => (inc > 0 ? this.qtPct(v / inc) : "—");
		const card = (lab, val, sub, opt) => `<div class="card qt-kpi${opt && opt.dash ? " qt-dash" : ""}">
			<div class="qt-kl">${lab}</div>
			<div class="qt-kv num"${opt && opt.color ? ` style="color:${opt.color}"` : ""}>${val}</div>
			<div class="qt-ks">${sub}</div></div>`;
		let h = `<div class="qt-kpis">`;
		h += card(`Jami tushum · ${pn}`, `${this.qtMln(inc)} <span class="qt-mln">mln</span>`, `${this.fmt(cnt)} ta to'lov`, { color: "var(--good-ink)" });
		h += card(`<span class="qt-dot" style="background:var(--qt-oquv)"></span>O'quv to'lovi`, `${this.qtMln(cs.oquv)} <span class="qt-mln">mln</span>`, `Jamining ${share(cs.oquv)}`);
		h += card(`<span class="qt-dot" style="background:var(--qt-forma)"></span>Forma`, `${this.qtMln(cs.forma)} <span class="qt-mln">mln</span>`, `Jamining ${share(cs.forma)}`);
		h += card(`<span class="qt-dot" style="background:var(--qt-kitob)"></span>Kitob`, `${this.qtMln(cs.kitob)} <span class="qt-mln">mln</span>`, `Jamining ${share(cs.kitob)} · Yotoqxona ${this.qtMln(cs.yotoq)} mln`);
		const est = this.quEst(S);
		if (est && !est.complete && est.est !== null)
			h += card(`${this.qtOy(S.curOy)} oxirigacha prognoz`, `≈ ${this.qtMln(est.est)} <span class="qt-mln">mln</span>`, "O'tgan oy sur'ati bo'yicha", { dash: true });
		return h + `</div>`;
	}

	quChart(list, period) {
		const n = list.length, H = 280;
		const sorted = list.map((x) => x.pay).sort((a, b) => b - a);
		const base = sorted[1] && sorted[0] > sorted[1] * 1.8 ? sorted[1] : sorted[0] || 1e6;
		const step = ([5, 10, 20, 25, 50, 75, 100, 150, 200, 250, 500, 1000]
			.find((s) => s * 4e6 >= base * 1.08) || 1000) * 1e6;
		const top = step * 4;
		const cmax = Math.max(1, ...list.map((x) => x.cum));
		const cstep = ([50, 100, 150, 200, 250, 300, 400, 500, 600, 750, 1000, 1500, 2000, 3000]
			.find((s) => s * 4e6 >= cmax * 1.04) || 3000) * 1e6;
		const ctop = cstep * 4;
		const maxIdx = list.reduce((bi, x, i) => (x.pay > list[bi].pay ? i : bi), 0);
		this._quView = { list, n, top, ctop, maxIdx };

		const bars = list.map((x, i) => {
			const hh = x.pay > 0 ? Math.max(2, Math.round(Math.min(x.pay, top) / top * H)) : 0;
			const clip = x.pay > top;
			return `<button type="button" class="qu-bar" data-qui="${i}" style="height:${hh}px" aria-label="${this.dmy(x.s)}: tushum ${this.qtMln(x.pay)} mln">${clip ? `<span class="qu-clip">▲</span>` : ""}</button>`;
		}).join("");
		const pts = list.map((x, i) =>
			`${((i + 0.5) / n * 1000).toFixed(1)},${(H - x.cum / ctop * H).toFixed(1)}`).join(" ");

		let lt = "", rt = "", grid = "";
		for (let i = 0; i <= 4; i++) {
			const b = Math.round(i / 4 * H);
			lt += `<div class="qt-tick" style="bottom:${b}px">${this.fmt(step * i / 1e6)}</div>`;
			rt += `<div class="qu-rtick" style="bottom:${b}px">${this.fmt(cstep * i / 1e6)}</div>`;
			grid += `<div class="qt-grid${i === 0 ? " qt-grid0" : ""}" style="bottom:${b}px"></div>`;
		}
		let seps = "", xlab = "";
		list.forEach((x, i) => {
			if (period === "all") {
				if (x.d === 1 || i === 0) {
					if (i > 0) seps += `<div class="qt-sep" style="left:${(i / n * 100).toFixed(2)}%"></div>`;
					xlab += `<div class="qt-xl qt-xlm" style="left:calc(${(i / n * 100).toFixed(2)}% + 4px)">${this.qtOy(x.oy)}</div>`;
				}
			} else if (i === 0) {
				xlab += `<div class="qt-xl qt-xlm" style="left:0">${this.qtOy(x.oy)} ${x.oy.slice(0, 4)}</div>`;
			}
		});
		const dayRow = n <= 40 ? `<div class="qu-days">${list.map((x) =>
			`<span class="${new Date(x.s + "T00:00:00").getDay() === 0 ? "qu-sun" : ""}${x.d === 1 ? " qu-d1" : ""}">${x.d}</span>`).join("")}</div>` : "";

		return `<div class="card qt-chartcard">
			<div class="qt-chart-hd">
				<div><h3>Kunlik tushum</h3>
				<div class="qt-ks">Ustun — kunlik tushum, chiziq — oy boshidan yig'ilgan tushum. Ustunga sichqonchani olib boring.</div></div>
				<div class="qt-legend">
					<span><i style="background:var(--qt-pay)"></i>Kunlik tushum</span>
					<span><i class="qu-leg-line"></i>Oy boshidan yig'ma</span>
					<span><b class="qu-leg-clip">▲</b>Shkaladan katta kun</span>
				</div>
			</div>
			<div class="qt-scroll"><div class="qt-innerw">
				<div class="qt-ylab" style="height:${H}px">${lt}</div>
				<div class="qt-mainw">
					<div class="qt-plot qu-plot" style="height:${H}px">${grid}${seps}
						<div class="qt-bars">${bars}</div>
						<svg viewBox="0 0 1000 ${H}" preserveAspectRatio="none" aria-hidden="true" class="qu-line"><polyline points="${pts}" vector-effect="non-scaling-stroke"></polyline></svg>
						<div class="qt-tip qu-tip" hidden></div>
					</div>
					${dayRow}
					<div class="qt-x">${xlab}</div>
				</div>
				<div class="qu-ylabr" style="height:${H}px">${rt}</div>
			</div></div>
			<div class="qt-foot"><span>Chap o'q — kunlik tushum, mln so'm</span>
			<span>O'ng o'q — oy boshidan yig'ma, mln so'm · yig'ma har oy boshida noldan</span></div>
		</div>`;
	}

	paintQuTip() {
		const v = this._quView;
		if (!v || this.active !== "tushum") return;
		const main = this.page.main;
		const hi = this.quHover == null || this.quHover >= v.n ? v.maxIdx : this.quHover;
		main.find("[data-qui]").removeClass("on");
		main.find(`[data-qui="${hi}"]`).addClass("on");
		const tip = main.find(".qu-tip");
		if (!tip.length || hi < 0) return;
		const x = v.list[hi];
		const wd = this.QT_WD[new Date(x.s + "T00:00:00").getDay()];
		const rows = this.QT_CATS.map(([key, label, color]) =>
			`<div class="qt-tr"><span><i style="background:${color}"></i>${label}</span><b class="num">${this.qtMln(x.p[key])} mln</b></div>`).join("");
		tip.html(`<div class="qt-tip-t">${this.dmy(x.s)}</div>
			<div class="qt-tip-s">${wd} · ${x.pc} ta to'lov${x.pay > v.top ? " · shkaladan katta" : ""}</div>
			<div class="qt-tip-rows">${rows}
				<div class="qt-tr qt-tr-sum"><span>Kun tushumi</span><b class="num" style="color:var(--good-ink)">${this.qtMln(x.pay)} mln</b></div>
				<div class="qt-tr" style="color:var(--warn-ink)"><span>Oy boshidan yig'ma</span><b class="num">${this.qtMln(x.cum)} mln</b></div>
			</div>`);
		const xp = (hi + 0.5) / v.n * 100;
		tip.css(xp < 58 ? { left: `calc(${xp.toFixed(2)}% + 14px)`, right: "auto" }
			: { right: `calc(${(100 - xp).toFixed(2)}% + 14px)`, left: "auto" });
		tip.prop("hidden", false);
	}

	quBuckets(list, pn) {
		const BK = [[1, 5], [6, 10], [11, 15], [16, 20], [21, 25], [26, 31]];
		const vals = BK.map(([a, b]) => list.reduce((s, x) => s + (x.d >= a && x.d <= b ? x.pay : 0), 0));
		const inc = vals.reduce((a, b) => a + b, 0) || 1;
		const bmax = Math.max(1, ...vals);
		const rows = BK.map(([a, b], i) => `<div class="qt-arow">
			<span class="qt-alab">${a}–${b} sana</span>
			<div class="qt-hbar qt-hbar-lg"><div style="width:${(vals[i] / bmax * 100).toFixed(1)}%;background:var(--qt-pay);${vals[i] === bmax ? "" : "opacity:.45"}"></div></div>
			<span class="qt-aval num"><b>${this.qtPct(vals[i] / inc)}</b> · ${this.qtMln(vals[i])} mln</span>
		</div>`).join("");
		return `<div class="card"><h3>Pul oyning qaysi kunlarida tushadi · ${pn}</h3>
			<div class="qt-ks qt-mb">Budjetda katta to'lovlarni shu jadvalga moslab qo'ying</div>
			<div class="qt-arows">${rows}</div></div>`;
	}

	quFlow(S, period, pn) {
		const fk = period === "all" ? S.months : [period];
		const F = this.qt.flow || {}, B = this.qt.boshqa_mijozlar || {};
		const g = (k) => fk.reduce((a, oy) => a + ((F[oy] || {})[k] || 0), 0);
		const fv = { eski: g("eski"), shu: g("shu_oy"), avans: g("avans"),
			oth: fk.reduce((a, oy) => a + Math.max(0, B[oy] || 0), 0) };
		const fT = fv.eski + fv.shu + fv.avans + fv.oth;
		const FR = [
			["eski", "O'tgan oylar qarzi yopildi", "Debitorkadagi eski qarzdan undirildi", "var(--qt-nach)"],
			["shu", "Shu oy hisobi yopildi", "Shu oyning o'quv, forma, kitob, yotoqxona hisobidan", "var(--qt-kitob)"],
			["avans", "Kelgusi oylarga avans", "Qarzdan ortib, oldindan to'langan pul", "var(--qt-yotoq)"],
			["oth", "Boshqa mijozlar", "Investor guruhlari va o'quvchi bo'lmagan mijozlar", "var(--muted)"],
		];
		const seg = fT > 0 ? FR.map(([k, , , c]) =>
			`<div style="width:${(fv[k] / fT * 100).toFixed(2)}%;background:${c}"></div>`).join("") : "";
		const rows = FR.map(([k, label, hint, c]) => `<div class="qu-frow">
			<span class="qt-dot" style="background:${c};margin-top:4px"></span>
			<div><div class="qu-flab">${label}</div><div class="qt-ks" style="margin-top:1px">${hint}</div></div>
			<span class="qt-aval num"><b>${this.qtMln(fv[k])}</b> mln · ${fT > 0 ? this.qtPct(fv[k] / fT) : "—"}</span>
		</div>`).join("");
		let note;
		if (period !== "all") {
			const mi = S.months.indexOf(period) - 1;
			const prev = mi >= 0 ? S.days.filter((x) => x.oy === S.months[mi] && !x.fc) : [];
			const oldD = prev.length ? prev[prev.length - 1].tot : 0;
			const advN = (F[period] || {}).avans_soni || 0;
			note = oldD > 0.01
				? `Debitorka bilan bog'liqligi: oy boshida o'tgan oylardan ${this.qtMln(oldD)} mln qarz bor edi, shundan ${this.qtMln(fv.eski)} mln (${this.qtPct(fv.eski / oldD)}) yopildi. ${advN} o'quvchi qarzidan ortiq to'lab, kelgusi oylarga avans qoldirdi.`
				: `Oy boshida o'tgan oylardan qarz yo'q edi. ${advN} o'quvchi qarzidan ortiq to'lab, kelgusi oylarga avans qoldirdi.`;
		} else {
			note = fT > 0
				? `Davr ichida o'quvchilardan tushgan pulning ${this.qtPct((fv.eski + fv.shu) / fT)} i qarzni yopdi, ${this.qtPct(fv.avans / fT)} i kelgusi oylarga avans bo'ldi.`
				: "";
		}
		return `<div class="card"><h3>Tushum qaysi to'lovlarni yopdi · ${pn}</h3>
			<div class="qt-ks qt-mb">Faqat kirim: o'quvchidan kelgan pul uning qaysi hisobiga yozildi. Xarajatlar bu yerda yo'q</div>
			${fT > 0 ? `<div class="qu-seg">${seg}</div>` : ""}
			<div class="qu-frows">${rows}</div>
			${note ? `<div class="qu-note">${note}</div>` : ""}</div>`;
	}

	quMonths(S, all) {
		const rows = S.months.map((oy) => {
			const md = all.filter((x) => x.oy === oy);
			if (!md.length) return "";
			const sum = (f) => md.reduce((a, x) => a + f(x), 0);
			const nom = oy === S.curOy ? `${this.qtOy(oy)} (${md[md.length - 1].d}-gacha)` : this.qtOy(oy);
			return `<tr>
				<td class="qu-mname">${nom}</td>
				<td class="num r">${this.qtMln(sum((x) => x.p.oquv))}</td>
				<td class="num r">${this.qtMln(sum((x) => x.p.forma))}</td>
				<td class="num r">${this.qtMln(sum((x) => x.p.kitob))}</td>
				<td class="num r">${this.qtMln(sum((x) => x.p.yotoq))}</td>
				<td class="num r"><b>${this.qtMln(sum((x) => x.pay))}</b></td>
				<td class="num r">${this.fmt(sum((x) => x.pc))}</td>
			</tr>`;
		}).join("");
		return `<div class="card"><h3 class="qt-mb">Oylar bo'yicha tushum</h3>
			<div class="table-wrap"><table class="qt-table">
				<thead><tr><th>Oy</th><th class="r">O'quv</th><th class="r">Forma</th><th class="r">Kitob</th><th class="r">Yotoq.</th><th class="r">Jami</th><th class="r">To'lovlar</th></tr></thead>
				<tbody>${rows}</tbody>
			</table></div>
			<div class="qt-ks qt-mt">Summalar mln so'mda, kassaga tushgan real pul bo'yicha.</div></div>`;
	}

	quNext(S, all) {
		const mi = S.months.indexOf(S.curOy);
		if (mi < 1) return "";
		const est = this.quEst(S);
		const BK = [[1, 5], [6, 10], [11, 15], [16, 20], [21, 25], [26, 31]];
		const bsum = (days) => BK.map(([a, b]) => days.reduce((s, x) => s + (x.d >= a && x.d <= b ? x.pay : 0), 0));
		const bases = [];
		// baza — joriy oydan oldingi, TUSHUMI BOR oxirgi oy (ma'lumot eskirgan bo'lsa ham ishlaydi)
		let baseOy = null;
		for (let i = mi - 1; i >= 0; i--) {
			const dd = all.filter((x) => x.oy === S.months[i]);
			const t = dd.reduce((a, x) => a + x.pay, 0);
			if (t > 0) { baseOy = S.months[i]; bases.push({ b: bsum(dd), tot: t }); break; }
		}
		const cDays = all.filter((x) => x.oy === S.curOy);
		if (est && est.est !== null && est.est > 0) {
			const cb = bsum(cDays);
			cb[5] += Math.max(0, est.est - est.curT);   // qolgan kunlar bahosi oxirgi bucketga
			bases.push({ b: cb, tot: est.est });
		} else if (est && est.complete && est.curT > 0) {
			bases.push({ b: bsum(cDays), tot: est.curT });
		}
		if (!bases.length) return "";
		const nextTot = bases.reduce((a, x) => a + x.tot, 0) / bases.length;
		const y = +S.curOy.slice(0, 4), m = +S.curOy.slice(5, 7);
		const nm = m === 12 ? 1 : m + 1, ny = m === 12 ? y + 1 : y;
		const nextNom = `${this.months_uz[nm - 1]}${ny !== y ? " " + ny : ""}`;
		const HINT = ["Oy boshi — tushum kam, faqat kundalik xarajat", "Asosiy to'lovlar boshlanadi",
			"Eng kuchli davr — oylikni shundan keyin rejalashtiring", "Ijara, kommunal uchun qulay",
			"Tushum sekinlashadi", "Oy oxiri — rejali xarajatlar"];
		const rows = BK.map(([a, b], i) => {
			const share = bases.reduce((s, x) => s + x.b[i] / x.tot, 0) / bases.length;
			return `<div class="qu-nrow">
				<span class="qu-nlab">${a}–${b} ${nextNom.split(" ")[0].toLowerCase()}</span>
				<span class="qt-ks" style="margin:0">${HINT[i]}</span>
				<span class="qu-nval num">≈ ${this.qtMln(nextTot * share)} mln</span>
			</div>`;
		}).join("");
		const srcNom = bases.length > 1 ? `${this.qtOy(baseOy)} va ${this.qtOy(S.curOy)} o'rtachasi` : `${this.qtOy(baseOy)} bo'yicha`;
		return `<div class="card"><h3>${nextNom} tushum prognozi</h3>
			<div class="qt-ks qt-mb">${srcNom} ≈ <b class="num">${this.qtMln(nextTot)} mln</b>. Shu pul qachon kelishini kutish mumkin — chiqimlarni shunga moslang.</div>
			<div class="qu-nrows">${rows}</div></div>`;
	}

	// ================= TAB: P&L =================
	// ================= TAB: Personal (kontragentlar kesimi) =================
	renderPersonal() {
		let h = this.sec("Personal", `faqat xodimlar`);
		h += this.card(`
			<div class="hd"><div><h3>Xodimlar kesimida</h3>
				<div class="meta">Oylik ish haqi — Oylik tabeldan (har oyga o'z qiymati; qatorda ko'rinayotgan oylarning o'rtachasi) · qatordagi sonlar — oy kesimining JAMI'si (oy tanlanmasa butun tarix, tanlansa o'sha oylar) · to'langan — nachisleniyaga bog'langan to'lovlar (qachon to'langanidan qat'i nazar) · <b>qatorni bossangiz oy kesimi ochiladi</b> (qaysi oyga qancha yozildi / to'landi / qoldi)${(this.personalMonths || []).length ? ` · <b>${this.personalMonths.map((m) => this.esc(this.monthLabel(m))).join(", ")}</b>` : ` · butun tarix`}</div></div>
				<div class="kt-filter tz-pers-filter-box">${this.personalFilterHtml()}</div></div>
			<div class="tz-pers-body"><div class="tz-loader">Yuklanyapti…</div></div>`, "mb");
		setTimeout(() => { if (this.personal) this.paintPersonal(); else this.loadPersonal(); }, 0);
		return h + this.note();
	}

	// "2026-08" -> "2026 Avgust"
	monthLabel(v) {
		const MM = ["Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun",
			"Iyul", "Avgust", "Sentyabr", "Oktyabr", "Noyabr", "Dekabr"];
		const m = /^(\d{4})-(\d{2})$/.exec(String(v || ""));
		return m ? `${m[1]} ${MM[parseInt(m[2], 10) - 1]}` : String(v || "");
	}

	personalFilterHtml() {
		const p = this.personal || {};
		const months = (p.months || [])
			.map((m) => ({ value: m.label, label: `${this.monthLabel(m.label)} (${m.count})` }));
		const cats = (p.cats || [])
			.map((c) => ({ value: c.label, label: `${c.label} (${c.count})` }));
		const nachOpts = [
			{ value: "qilingan", label: "Nachisleniya qilingan" },
			{ value: "qilinmagan", label: "Nachisleniya qilinmagan" },
		];
		return this.mselHtml("persmonth", "Oy", months, this.personalMonths)
			+ this.mselHtml("persnach", "Nachisleniya", nachOpts, this.personalNach)
			+ this.mselHtml("perscat", "Kategoriya", cats, this.personalCats);
	}

	paintPersonalFilter() {
		const box = this.page.main.find(".tz-pers-filter-box");
		if (box.length) box.html(this.personalFilterHtml());
	}

	loadPersonal() {
		const body = this.page.main.find(".tz-pers-body");
		if (!body.length) return;
		frappe.call({
			method: "target_zenit.target_zenit.page.investor_dashboard.investor_dashboard.get_personal",
			args: {
				from_date: this.state.from_date, to_date: this.state.to_date,
				months: JSON.stringify(this.personalMonths || []),
				nach_status: JSON.stringify(this.personalNach || []),
			},
		}).then((r) => { this.personal = r.message || null; this.paintPersonal(); })
			.catch(() => body.html(`<div class="empty-hint">Personal ma'lumotini yuklab bo'lmadi.</div>`));
	}

	paintPersonal(keepFocus) {
		const body = this.page.main.find(".tz-pers-body");
		if (!body.length) return;
		body.html(this.personalTable());
		body.find("[data-tt]").each((i, el) => { $(el).attr("title", $(el).data("tt")); });
		this.paintPersonalFilter();
		if (keepFocus) {
			const inp = body.find(".tz-pers-search")[0];
			if (inp) { inp.focus(); inp.setSelectionRange(inp.value.length, inp.value.length); }
		}
	}

	personalTable() {
		const d = this.personal;
		if (!d) return `<div class="empty-hint">Ma'lumot yo'q.</div>`;
		const q = this.personalQ || "";
		// qarzdorlik: musbat — qarz (qizil), manfiy — avans/ortiqcha to'lov (yashil)
		// Qoldiq: musbat — to'lanmay qolgan (qizil). Manfiy bo'lsa nachisleniyadan
		// ORTIQ to'langan — "+" bilan yashil ko'rsatiladi (avans/ortiqcha).
		const debtCell = (v, cur) => {
			if (Math.abs(v) < 0.5) return `<span class="muted-s">—</span>`;
			const over = v < 0;
			const txt = over ? "+" + this.mAmt(Math.abs(v), cur) : this.mAmt(v, cur);
			return `<span class="num" style="color:${over ? "var(--good-ink)" : "var(--bad-ink)"};font-weight:700;white-space:nowrap"
				data-tt="${over ? "Nachisleniyadan ORTIQ to'langan (avans)" : "Nachisleniyadan to'lanmay qolgan"}: ${this.fmt(Math.abs(v))} ${this.esc(cur)}">${txt} <small>${this.ccyLabel(cur)}</small></span>`;
		};
		const amt = (v, cur, color) => (Math.abs(v) > 0.5
			? `<span class="num" style="${color ? `color:${color};` : ""}white-space:nowrap">${this.mAmt(v, cur)} <small>${this.ccyLabel(cur)}</small></span>`
			: `<span class="muted-s">—</span>`);

		// Oylik ish haqi — Oylik tabeldan (SSA): har oyga o'z qiymati, qatorda
		// ko'rinayotgan oylarning o'rtachasi (nechta oy hisobga olingani bilan)
		const oylikCell = (r) => {
			if (r.oylik > 0.5) {
				const sub = r.oylik_n > 1
					? `o'rtacha (${this.fmt(r.oylik_n)} oy)`
					: "oyiga";
				return `${amt(r.oylik, r.currency)}<div class="muted-s" data-tt="Oylik tabelda oy uchun belgilangan ish haqi${r.oylik_n > 1 ? ` — ${this.fmt(r.oylik_n)} oyning o'rtachasi` : ""}">${sub}</div>`;
			}
			return `<span class="muted-s" data-tt="Oylik tabelda bu oylar uchun ish haqi kiritilmagan">kiritilmagan</span>`;
		};
		const paidCell = (r) => {
			if (Math.abs(r.paid) < 0.5) return `<span class="muted-s">—</span>`;
			const pct = r.nach > 0.5 ? Math.max(0, Math.min(100, (r.paid / r.nach) * 100)) : 100;
			return `${amt(r.paid, r.currency, "var(--good-ink)")}
				${r.advance > 0.5 ? `<div class="muted-s" data-tt="Nachisleniyaga bog'lanmagan ortiqcha to'lov">shundan ortiqcha: ${this.fmt(r.advance)}</div>` : ""}
				${r.nach > 0.5 ? `<div class="pers-bar" data-tt="Nachisleniyaning ${Math.round(pct)}% i to'langan"><i style="width:${pct}%${pct >= 99.5 ? ";background:var(--good)" : ""}"></i></div>` : ""}`;
		};
		let rows = "", shown = 0;
		const ftot = {};
		(d.rows || []).forEach((r, pi) => {
			if (this.personalCats.length && this.personalCats.indexOf(r.category) === -1) return;
			if (q && String(r.name || "").toLowerCase().indexOf(q) === -1) return;
			shown++;
			const t = ftot[r.currency] || (ftot[r.currency] = { nach: 0, paid: 0, debt: 0 });
			t.nach += r.nach; t.paid += r.paid; t.debt += r.debt;
			rows += `<tr class="pers-row" data-pi="${pi}">
				<td class="ell" data-tt="${this.esc(r.name)} — oy kesimini ochish uchun bosing"><span class="pers-chev">▸</span>${this.esc(r.name)}</td>
				<td class="ell">${this.esc(r.category)}<div class="muted-s">${this.esc(r.pt_label)}</div></td>
				<td class="r">${oylikCell(r)}</td>
				<td class="r">${r.no_nach ? `<span class="muted-s" data-tt="Bu davrda nachisleniya yozilmagan">nachisleniya yo'q</span>` : amt(r.nach, r.currency)}</td>
				<td class="r">${paidCell(r)}</td>
				<td class="r">${debtCell(r.debt, r.currency)}</td>
			</tr>
			<tr class="pers-detail" style="display:none"><td colspan="6"><div class="pers-months"></div></td></tr>`;
		});
		if (!rows) rows = `<tr><td colspan="6" class="empty-hint">${q || this.personalCats.length ? "Filtrga mos kontragent topilmadi." : "Kontragent topilmadi."}</td></tr>`;
		const tot = Object.keys(ftot).map((c) => `<div class="ov-total num" data-tt="${this.esc(c)}">
			<span style="font-size:12px;color:var(--muted)">${this.ccyLabel(c)}</span>
			nach: <b>${this.mAmt(ftot[c].nach, c)}</b> · to'landi: <b style="color:var(--good-ink)">${this.mAmt(ftot[c].paid, c)}</b>
			· qoldiq: <b style="color:${ftot[c].debt > 0 ? "var(--bad-ink)" : "var(--good-ink)"}">${ftot[c].debt < 0 ? "+" + this.mAmt(Math.abs(ftot[c].debt), c) : this.mAmt(ftot[c].debt, c)}</b></div>`).join("");
		return `<div class="ov-totals">${tot}<div class="muted-s">${this.fmt(shown)} ta kontragent</div></div>
			<input type="text" class="tz-ovstud-filter tz-pers-search" placeholder="Ism bo'yicha qidirish…" value="${this.esc(q)}">
			<div class="tbl-wrap"><table>
				<thead><tr><th>F.I.Sh</th><th>Kategoriyasi</th><th class="r">Oylik ish haqi</th><th class="r">Nachisleniya</th><th class="r">To'langan</th><th class="r">Qoldiq</th></tr></thead>
				<tbody>${rows}</tbody>
			</table></div>
			<div class="kt-count">${d.truncated ? `Eng katta qarzdorlikdagi ${this.fmt((d.rows || []).length)} tasi ko'rsatildi (${this.fmt(d.truncated)} ta sig'madi).` : ""}</div>`;
	}

	// -- Personal: bitta kontragentning oy kesimi (qator ochilganda, lazy) --
	togglePersMonths($tr) {
		const $det = $tr.next("tr.pers-detail");
		if (!$det.length) return;
		if ($det.is(":visible")) { $det.hide(); $tr.removeClass("open"); return; }
		$det.show(); $tr.addClass("open");
		const r = ((this.personal && this.personal.rows) || [])[parseInt($tr.attr("data-pi"), 10)];
		if (r) this.loadPersMonths(r, $det.find(".pers-months"));
	}

	loadPersMonths(r, box) {
		// kesh kalitiga "Oy" filtri ham kiradi — filtr o'zgarsa qayta yuklanadi
		const key = r.party_type + "|" + r.party + "|" + (this.personalMonths || []).join(",");
		if (this.persMonths[key]) { box.html(this.persMonthsHtml(this.persMonths[key])); return; }
		box.html(`<div class="tz-loader">Oy kesimi yuklanyapti…</div>`);
		frappe.call({
			method: "target_zenit.target_zenit.page.investor_dashboard.investor_dashboard.get_personal_months",
			args: { party_type: r.party_type, party: r.party,
				months: JSON.stringify(this.personalMonths || []) },
		}).then((res) => {
			this.persMonths[key] = res.message || { months: [] };
			box.html(this.persMonthsHtml(this.persMonths[key]));
			box.find("[data-tt]").each((i, el) => { $(el).attr("title", $(el).data("tt")); });
		}).catch(() => box.html(`<div class="empty-hint">Oy kesimini yuklab bo'lmadi.</div>`));
	}

	persMonthsHtml(d) {
		const ms = d.months || [];
		if (!ms.length) return `<div class="empty-hint">Bu kontragent bo'yicha nachisleniya/to'lov topilmadi.</div>`;
		const pill = (m) => {
			if (m.nach > 0.5 && Math.abs(m.debt) <= 0.5) return `<span class="pers-pill good">To'langan</span>`;
			if (m.nach > 0.5 && m.debt < -0.5) return `<span class="pers-pill good">Ortiq to'langan</span>`;
			if (m.nach > 0.5 && m.paid > 0.5) return `<span class="pers-pill warn">Qisman</span>`;
			if (m.nach > 0.5) return `<span class="pers-pill bad">To'lanmagan</span>`;
			return `<span class="pers-pill good">Avans</span>`;
		};
		const num = (v, cur, color) => (Math.abs(v) > 0.5
			? `<span class="num" style="${color ? `color:${color};` : ""}white-space:nowrap">${this.mAmt(v, cur)}</span>`
			: `<span class="muted-s">—</span>`);
		const rows = ms.map((m) => `<tr>
			<td>${this.esc(this.monthLabel(m.oy))} <small class="muted-s">${this.esc(m.currency)}</small></td>
			<td class="r">${m.oylik > 0.5 ? num(m.oylik, m.currency) : `<span class="muted-s" data-tt="Oylik tabelda bu oy uchun ish haqi kiritilmagan">—</span>`}</td>
			<td class="r">${num(m.nach, m.currency)}</td>
			<td class="r">${num(m.paid, m.currency, "var(--good-ink)")}${m.advance > 0.5 ? `<div class="muted-s" data-tt="Nachisleniyaga bog'lanmagan to'lov (avans)">shundan bog'lanmagan: ${this.fmt(m.advance)}</div>` : ""}</td>
			<td class="r">${m.debt > 0.5 ? num(m.debt, m.currency, "var(--bad-ink)")
				: (m.debt < -0.5 ? `<span class="num" style="color:var(--good-ink);white-space:nowrap">+${this.mAmt(-m.debt, m.currency)}</span>` : `<span class="muted-s">0</span>`)}</td>
			<td>${pill(m)}</td>
		</tr>`).join("");
		const tots = {};
		ms.forEach((m) => {
			const t = tots[m.currency] || (tots[m.currency] = { nach: 0, paid: 0, debt: 0, oySum: 0, oyN: 0 });
			t.nach += m.nach; t.paid += m.paid; t.debt += m.debt;
			if (m.oylik > 0.5) { t.oySum += m.oylik; t.oyN++; }
		});
		const trow = Object.keys(tots).map((c) => `<tr class="b"><td>JAMI <small class="muted-s">${this.esc(c)}</small></td>
			<td class="r num">${tots[c].oyN ? `<span data-tt="Oylik ish haqining ${this.fmt(tots[c].oyN)} oy bo'yicha o'rtachasi">${this.mAmt(tots[c].oySum / tots[c].oyN, c)}<div class="muted-s" style="font-weight:400">o'rtacha</div></span>` : `<span class="muted-s">—</span>`}</td>
			<td class="r num">${this.mAmt(tots[c].nach, c)}</td>
			<td class="r num" style="color:var(--good-ink)">${this.mAmt(tots[c].paid, c)}</td>
			<td class="r num" style="color:${tots[c].debt > 0.5 ? "var(--bad-ink)" : "var(--good-ink)"}">${tots[c].debt < -0.5 ? "+" + this.mAmt(-tots[c].debt, c) : this.mAmt(tots[c].debt, c)}</td>
			<td></td></tr>`).join("");
		return `<table class="pers-mtbl">
			<thead><tr><th>Oy</th><th class="r">Oylik ish haqi</th><th class="r">Nachisleniya</th><th class="r">To'langan</th><th class="r">Qoldiq</th><th>Holat</th></tr></thead>
			<tbody>${rows}${trow}</tbody></table>`;
	}

	renderPnl() {
		const p = this.data.pnl, ccy = this.ccyLabel(this.data.meta.currency), cur = p.current;
		let h = this.sec("Foyda va zarar (P&L)", `${this.data.meta.period.label} · accrual (hisoblangan)`);
		h += `<div class="grid cols-4 mb">
			${this.moneyKpi({ label: "Daromad", raw: cur.income, cmp: p.income_cmp, cmpYoy: p.income_yoy, pin: "var(--good)", valColor: "var(--good-ink)" })}
			${this.moneyKpi({ label: "Xarajat", raw: cur.expense, cmp: p.expense_cmp, cmpYoy: p.expense_yoy, invert: true, pin: "var(--bad)", valColor: "var(--bad-ink)" })}
			${this.moneyKpi({ label: "Sof foyda", raw: cur.net, cmp: p.net_cmp, cmpYoy: p.net_yoy, pin: "var(--brand)", valColor: cur.net < 0 ? "var(--bad-ink)" : "var(--good-ink)" })}
			${this.kpi({ label: "Rentabellik (margin)", value: cur.margin != null ? cur.margin : "—", unit: cur.margin != null ? "%" : "", pin: "var(--c5)", noBadge: true, sub: "Sof foyda / daromad" })}
		</div>`;

		const pv = p.prev, yy = p.yoy;
		const line = (lbl, a, b, c, bold) => `<tr class="${bold ? "b" : ""}"><td>${lbl}</td><td class="r num">${this.fmt(a)}</td><td class="r num">${this.fmt(b)}</td><td class="r num">${this.fmt(c)}</td></tr>`;
		h += this.card(`
			<div class="hd"><div><h3>Foyda hisoboti — taqqoslash</h3><div class="meta">${ccy}</div></div></div>
			<div class="tbl-wrap"><table>
				<thead><tr><th>Ko'rsatkich</th><th class="r">Joriy davr</th><th class="r">Oldingi davr</th><th class="r">O'tgan yil</th></tr></thead>
				<tbody>
					${line("Daromad", cur.income, pv.income, yy.income)}
					${line("(−) Xarajat", cur.expense, pv.expense, yy.expense)}
					${line("= Sof foyda", cur.net, pv.net, yy.net, true)}
					<tr class="b"><td>Rentabellik</td><td class="r num">${cur.margin != null ? cur.margin + "%" : "—"}</td><td class="r num">${pv.margin != null ? pv.margin + "%" : "—"}</td><td class="r num">${yy.margin != null ? yy.margin + "%" : "—"}</td></tr>
				</tbody>
			</table></div>`, "mb");

		const eb = p.expense_breakdown || [];
		const colors = ["var(--c1)", "var(--c2)", "var(--c3)", "var(--c4)", "var(--c5)", "var(--c6)", "var(--muted)"];
		const ebTot = eb.reduce((a, b) => a + b.amount, 0);
		const ebDonut = eb.length ? `<div class="donut-wrap">${this.donutSvg(eb, colors, this.m1(ebTot), "mln")}
			<div class="legend" style="flex-direction:column;gap:9px">${eb.map((it, i) => `<div class="it"><span class="sw" style="background:${colors[i % colors.length]}"></span> <span class="ell" style="max-width:120px">${this.esc(it.label)}</span> <b>${it.pct}%</b></div>`).join("")}</div></div>`
			: `<div class="empty-hint">Xarajat taqsimoti ma'lumoti yo'q.</div>`;
		h += `<div class="grid cols-2 mb">
			${this.card(`<div class="hd"><div><h3>Xarajat taqsimoti</h3><div class="meta">${this.data.meta.period.label}</div></div></div>${ebDonut}`)}
			${this.card(`<div class="hd"><div><h3>Sof foyda — 12 oy</h3><div class="meta">mln ${ccy} · yashil foyda, qizil zarar</div></div></div>${this.barChart(p.monthly.months, p.monthly.net, { color: "var(--good)" })}`)}
		</div>`;
		return h + this.note();
	}

	// ================= TAB: Balans (Balance Sheet) =================
	// ================= Nachisleniya tab =================
	// ============== O'qituvchilar samaradorligi ==============
	renderOqit() {
		let h = this.sec("O'qituvchilar samaradorligi",
			`${this.data.meta.period.label} · dars jadvali, shartnoma turi, yuklama, bo'sh soatlar va darsli kunlarda kelgani`);
		h += this.card(`
			<div class="hd"><div><h3>Yuklama va davomat</h3>
				<div class="meta">Yuklama — haftalik dars soati (jadvaldan) · Oyna — dars kuni ichidagi bo'sh soatlar ·
					Davomat — darsi bor kunlarning nechtasida turniketdan o'tgani</div></div></div>
			<div class="tz-oqit-body"><div class="tz-loader">Yuklanyapti…</div></div>`, "mb");
		setTimeout(() => { if (this.oqit) this.paintOqit(); else this.loadOqit(); }, 0);
		return h + this.note();
	}

	loadOqit() {
		const body = this.page.main.find(".tz-oqit-body");
		if (!body.length) return;
		frappe.call({
			method: "target_zenit.target_zenit.page.investor_dashboard.investor_dashboard.get_oqituvchi_samaradorligi",
			args: { from_date: this.state.from_date, to_date: this.state.to_date },
		}).then((r) => { this.oqit = r.message || null; this.paintOqit(); })
			.catch(() => body.html(`<div class="empty-hint">Ma'lumotni yuklab bo'lmadi.</div>`));
	}

	paintOqit() {
		const body = this.page.main.find(".tz-oqit-body");
		if (!body.length) return;
		body.html(this.renderOqitBody());
		body.find("[data-oqit-sort]").on("click", (e) => {
			this.oqitSort = String($(e.currentTarget).data("oqit-sort"));
			this.paintOqit();
		});
	}

	renderOqitBody() {
		const d = this.oqit;
		if (!d) return `<div class="tz-loader">Yuklanyapti…</div>`;
		const j = d.jami || {};
		const esc = (x) => frappe.utils.escape_html(String(x == null ? "" : x));
		const pct = (v) => (v === null || v === undefined ? "—" : `${v}%`);
		const KUNLAR = ["Dushanba", "Seshanba", "Chorshanba", "Payshanba", "Juma"];

		let rows = (d.oqituvchilar || []).slice();
		if (this.oqitSort === "davomat") {
			rows.sort((a, b) => (a.davomat_foiz === null) - (b.davomat_foiz === null)
				|| (a.davomat_foiz || 0) - (b.davomat_foiz || 0));
		} else if (this.oqitSort === "oyna") {
			rows.sort((a, b) => b.oyna - a.oyna);
		} else {
			rows.sort((a, b) => b.soat - a.soat);
		}

		const kpi = `
			<div class="tz-sotuv-kpi">
				<div class="k"><span class="l">O'qituvchilar</span><span class="v">${this.fmt(j.oqituvchilar)}</span>
					<span class="s">${this.fmt(j.jadvalda)} tasi jadvalda</span></div>
				<div class="k"><span class="l">Haftalik dars soati</span><span class="v">${this.fmt(j.jami_soat)}</span>
					<span class="s">${this.fmt(j.ortiqcha_yuklama)} o'qituvchida 35+ soat</span></div>
				<div class="k"><span class="l">Bo'sh soatlar (oyna)</span><span class="v">${this.fmt(j.jami_oyna)}</span>
					<span class="s">dars kunlari ichidagi bo'shliqlar</span></div>
				<div class="k"><span class="l">Turniketga bog'lanmagan</span><span class="v">${this.fmt(j.turniketsiz)}</span>
					<span class="s">davomat tekshirib bo'lmaydi</span></div>
			</div>`;

		const sortBtn = (k, t) => `<button class="tz-seg-opt${this.oqitSort === k ? " on" : ""}" data-oqit-sort="${k}">${t}</button>`;
		const tools = `<div class="hd"><div></div><div class="tz-nach-tools"><div class="tz-seg">
			${sortBtn("soat", "Yuklama bo'yicha")}${sortBtn("davomat", "Davomat bo'yicha")}${sortBtn("oyna", "Bo'sh soat bo'yicha")}
		</div></div></div>`;

		const body = rows.map((o) => {
			const kunlar = KUNLAR.map((k) => {
				const n = (o.kun_soatlari || {})[k] || 0;
				return `<span class="tz-kunbox${n ? "" : " off"}" title="${k}: ${n} dars">${n || "·"}</span>`;
			}).join("");
			const davomat = o.davomat_foiz === null || o.davomat_foiz === undefined
				? `<span class="tz-chip" title="Turniketda ismi topilmadi">bog'lanmagan</span>`
				: `<b class="${o.davomat_foiz < 70 ? "neg" : ""}">${pct(o.davomat_foiz)}</b>
				   <div class="tz-sub">${o.kelgan_kun}/${o.kutilgan_kun} kun</div>`;
			return `<tr>
				<td><b>${esc(o.nomi)}</b>${o.status && o.status !== "Active" ? ` <span class="tz-chip">${esc(o.status)}</span>` : ""}
					<div class="tz-sub">${esc(o.lavozim || "—")}</div></td>
				<td>${esc(o.asosiy_fan || "—")}${o.fanlar.length > 1 ? `<div class="tz-sub">+${o.fanlar.length - 1} fan</div>` : ""}</td>
				<td>${o.tolov_turi ? esc(o.tolov_turi) : `<span class="tz-chip">xodim emas</span>`}
					${o.oylik ? `<div class="tz-sub">${this.kc(o.oylik)}</div>` : ""}</td>
				<td class="r"><b>${this.fmt(o.soat)}</b><div class="tz-sub">${pct(o.yuklama_foiz)}</div></td>
				<td class="nowrap">${kunlar}</td>
				<td class="r ${o.oyna > 10 ? "neg" : ""}">${this.fmt(o.oyna)}</td>
				<td class="r">${o.bosh_kunlar.length ? esc(o.bosh_kunlar.map((k) => k.slice(0, 2)).join(", ")) : "—"}</td>
				<td class="r">${o.tabel_kun === null || o.tabel_kun === undefined ? "—" : this.fmt(o.tabel_kun)}</td>
				<td class="r">${davomat}</td>
			</tr>`;
		}).join("");

		return kpi + tools + `
			<div class="tbl-wrap"><table class="tz-sotuv-tbl">
				<thead><tr>
					<th>O'qituvchi</th><th>Asosiy fan</th><th>Shartnoma</th><th class="r">Haftalik soat</th>
					<th>Du Se Ch Pa Ju</th><th class="r">Oyna</th><th class="r">Bo'sh kun</th>
					<th class="r">Tabel kun</th><th class="r">Darsli kunlarda keldi</th>
				</tr></thead>
				<tbody>${body || `<tr><td colspan="9" class="empty-hint">Jadval yo'q — avval dars jadvalini import qiling.</td></tr>`}</tbody>
			</table></div>`;
	}

	renderBalance() {
		const perLabels = { "": "Jami", weekly: "Haftalik", monthly: "Oylik", quarterly: "Choraklik", half: "Yarim yillik", yearly: "Yillik" };
		const perOpts = Object.keys(perLabels).map((k) =>
			`<option value="${k}"${this.bsOpt.per === k ? " selected" : ""}>${perLabels[k]}${k ? "" : " (bitta ustun)"}</option>`).join("");
		const mode = this.bsOpt.acc
			? `${this.dmy(this.state.to_date)} holatiga (boshidan yig'ilgan)`
			: `${this.data.meta.period.label} — faqat davr harakati`;
		let h = this.sec("Balans (Balance Sheet)", `${mode} · ${this.ccyLabel(this.data.meta.currency)} (kompaniya valyutasi)`);
		h += this.card(`
			<div class="hd"><div><h3>Aktiv va passiv</h3><div class="meta">Qatorni bosib ichini oching · kontragent sof qoldig'i bo'yicha: bizga qarz — debitorkada, biz qarz — kreditorkada</div></div>
				<div class="bs-opts">
					<select class="form-control tz-bs-per" title="Davr ustunlari — solishtirish uchun">${perOpts}</select>
					<label class="bs-check"><input type="checkbox" class="tz-bs-acc"${this.bsOpt.acc ? " checked" : ""}> Yig'ilgan qiymat (boshidan)</label>
					<label class="bs-check"><input type="checkbox" class="tz-bs-fb"${this.bsOpt.fb ? " checked" : ""}> Default Finance Book yozuvlari</label>
				</div></div>
			<div class="tz-bs-body"><div class="tz-loader">Balans yuklanyapti…</div></div>`, "mb");
		setTimeout(() => { if (this.bs) this.paintBs(); else this.loadBs(); }, 0);
		return h + this.note();
	}

	// balansni serverdan olish — Balans tabi va Umumiy tabdagi debitorka/kreditorka paneli uchun umumiy
	fetchBs(cb) {
		frappe.call({
			method: "target_zenit.target_zenit.page.investor_dashboard.investor_dashboard.get_balance_sheet",
			args: {
				from_date: this.state.from_date, to_date: this.state.to_date,
				accumulated: this.bsOpt.acc, include_default_fb: this.bsOpt.fb,
				periodicity: this.bsOpt.per || null,
			},
		}).then((r) => { this.bs = r.message || null; cb && cb(); })
			.catch(() => { this.bs = null; cb && cb(true); });
	}

	loadBs() {
		const body = this.page.main.find(".tz-bs-body");
		if (!body.length) return;
		body.html(`<div class="tz-loader">Balans yuklanyapti…</div>`);
		this.fetchBs((err) => {
			if (err) this.page.main.find(".tz-bs-body").html(`<div class="empty-hint">Balansni yuklab bo'lmadi.</div>`);
			else this.paintBs();
		});
	}

	paintBs() {
		const body = this.page.main.find(".tz-bs-body");
		if (!body.length) return;
		if (!this.bs) { body.html(`<div class="empty-hint">Balans ma'lumoti yo'q.</div>`); return; }
		body.html(this.bsTree(this.bs));
		body.find("[data-tt]").each((i, el) => { $(el).attr("title", $(el).data("tt")); });
	}

	bsMulti() {
		const b = this.active === "overview" ? (this.bsCat || this.bs) : this.bs;
		return ((b && b.periods) || []).length > 1;
	}

	bsFmt(n) { // balans uchun: to'liq son, kasr yaxlitlanmaydi (masalan 158 688,13)
		const v = Number(n) || 0;
		const [i, d] = Math.abs(v).toFixed(2).split(".");
		const s = i.replace(/\B(?=(\d{3})+(?!\d))/g, " ") + (d === "00" ? "" : "," + d);
		return (v < 0 ? "−" : "") + s;
	}

	bsCells(amounts, color) {
		return (amounts || []).map((v) => {
			const c = color || (v < 0 ? "var(--bad-ink)" : "var(--ink)");
			return `<span class="bs-amt num" style="color:${c}" data-tt="${this.bsFmt(v)} ${this.esc(this.bs.currency)}">${this.bsFmt(v)}</span>`;
		}).join("");
	}

	bsNode(n, depth) {
		const kids = n.children || [];
		const open = this.bsOpen.has(n.key);
		const ar = kids.length ? `<span class="bs-ar">${open ? "▼" : "▶"}</span>` : `<span class="bs-ar bs-ar-e"></span>`;
		let h = `<div class="bs-row bs-d${Math.min(depth, 4)}${kids.length ? " bs-click" : ""}"${kids.length ? ` data-bs-k="${this.esc(n.key)}"` : ""}>
			<span class="bs-lab" style="padding-left:${depth * 20}px"><span class="ell" data-tt="${this.esc(n.label)}">${ar}${this.esc(n.label)}</span>${n.count ? `<span class="bs-cnt">${n.count} ta</span>` : ""}</span>
			${this.bsCells(n.amounts || [n.amount])}</div>`;
		if (open && kids.length) h += kids.map((c) => this.bsNode(c, depth + 1)).join("");
		return h;
	}

	bsTotal(label, amounts, cls, color) {
		return `<div class="bs-row bs-total ${cls || ""}"><span class="bs-lab">${label}</span>${this.bsCells(amounts, color)}</div>`;
	}

	bsTree(b) {
		const t = b.totals || { assets: [b.total_assets], liabilities: [b.total_liabilities], equity: [b.total_equity], passive: [b.total_passive], check: [b.check] };
		const checkV = t.check || [b.check];
		const ok = checkV.every((x) => Math.abs(x || 0) < 1);
		const multi = this.bsMulti();
		const head = multi
			? `<div class="bs-row bs-head"><span class="bs-lab"></span>${(b.periods || []).map((p) => `<span class="bs-amt" data-tt="${this.esc(p.end)}">${this.esc(p.label)}</span>`).join("")}</div>`
			: "";
		let h = `<div class="bs-side-h">Aktiv</div>${head}`;
		h += (b.assets || []).map((n) => this.bsNode(n, 0)).join("");
		h += this.bsTotal("AKTIV JAMI", t.assets, "bs-grand", "var(--good-ink)");
		h += `<div class="bs-side-h" style="margin-top:22px">Passiv</div>${head}`;
		h += (b.liabilities || []).map((n) => this.bsNode(n, 0)).join("");
		h += this.bsTotal("Jami majburiyatlar", t.liabilities, "", "var(--bad-ink)");
		h += (b.equity || []).map((n) => this.bsNode(n, 0)).join("");
		h += this.bsTotal("Jami kapital", t.equity, "", null);
		h += this.bsTotal("PASSIV JAMI (majburiyat + kapital)", t.passive, "bs-grand", "var(--brand-ink)");
		h += this.bsTotal("BALANS FARQI (Aktiv − Passiv)", checkV, "bs-grand", ok ? "var(--good-ink)" : "var(--bad-ink)");
		h += `<div class="bs-eq${ok ? "" : " bad"}">${ok ? "✓ Balans to'g'ri: Aktiv = Majburiyat + Kapital (har ustunda)" : `⚠️ Balans farqi bor — yozuvlarni tekshiring`}</div>`;
		h += b.truncated ? `<div class="bs-trunc">Ustunlar ko'p bo'lgani uchun faqat oxirgi 13 davr ko'rsatildi (oraliqni qisqartiring).</div>` : "";
		return `<div class="bs-scroll"><div class="bs-wrap${multi ? " bs-multi" : ""}">${h}</div></div>`;
	}

	// ================= footer note =================
	note() {
		const w = (this.data.meta.warnings || []);
		const wh = w.length ? `<b>Diqqat:</b> ${w.map((x) => this.esc(x)).join(" ")} ` : "";
		return `<div class="note">${wh}Barcha raqamlar real vaqtda ERPNext'dan (GL Entry): kassa — Mode of Payment hisoblari; debitorka/kreditorka va kontragent — Receivable/Payable; foyda — Income/Expense; xodim avansi — Employee Advance. Budjet bo'linishi Chart of Accounts guruhiga tayanadi.</div>`;
	}
}
