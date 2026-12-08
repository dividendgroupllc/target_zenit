// Copyright (c) 2026, Target Zenit — Yo'qlama (zavuch uchun)
// Kunlik yo'qlama: xodimlar x kunlar to'ri. PUL MA'LUMOTI YO'Q.
// Belgilangan kunlar ERPNext Attendance'ga yoziladi — oylik tabel shuni o'qiydi.
// UX: katak bosilganda KELDI/KELMADI tanlovi ochiladi (aylantirish emas);
// kategoriya filtri KO'P TANLOVLI chiplar; qidiruvda faqat jadval tanasi
// yangilanadi — fokus yo'qolmaydi.
frappe.pages["yoqlama"].on_page_load = function (wrapper) {
	new TZYoqlama(wrapper);
};

const YQ_M = "target_zenit.yoqlama";

class TZYoqlama {
	constructor(wrapper) {
		this.wrapper = $(wrapper);
		this.page = frappe.ui.make_app_page({ parent: wrapper, title: __("Yo'qlama"), single_column: true });
		const b = frappe.datetime.str_to_obj(frappe.datetime.get_today());
		this.yil = b.getFullYear();
		this.oy = b.getMonth() + 1;
		this.rejim = "oy";                          // "oy" — oylik to'r, "kun" — bitta kun (turniket dalili)
		this.sana = frappe.datetime.get_today();    // kun ko'rinishida tanlangan sana
		this.fKats = [];         // ish haqi kategoriyalari — KO'P TANLOV (bo'sh = hammasi)
		this.q = "";
		this.make_skeleton();
		this.load();
	}

	esc(s) { return frappe.utils.escape_html(String(s == null ? "" : s)); }
	oyNomi(o) {
		return ["", "Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun",
			"Iyul", "Avgust", "Sentabr", "Oktabr", "Noyabr", "Dekabr"][o] || o;
	}

	make_skeleton() {
		this.wrapper.find(".page-head").hide();
		this.wrapper.find(".layout-main-section-wrapper").addClass("tz-fullbleed-wrap");
		this.wrapper.find(".container").addClass("tz-container-fluid");
		this.body = $(`<div class="tz-jadval tz-yoqlama"><div class="loading">Yuklanmoqda…</div></div>`)
			.appendTo(this.wrapper.find(".layout-main-section"));
	}

	load() {
		if (this.rejim === "kun") {
			frappe.call({
				method: `${YQ_M}.kun_data`,
				args: { sana: this.sana, kategoriya: JSON.stringify(this.fKats) },
				callback: (r) => { this.data = r.message; this.renderKun(); },
				error: () => this.body.html(`<div class="loading">Xatolik. Sahifani yangilang.</div>`),
			});
			return;
		}
		frappe.call({
			method: `${YQ_M}.get_data`,
			args: { yil: this.yil, oy: this.oy, kategoriya: JSON.stringify(this.fKats) },
			callback: (r) => { this.data = r.message; this.render(); },
			error: () => this.body.html(`<div class="loading">Xatolik. Sahifani yangilang.</div>`),
		});
	}

	oyOzgart(delta) {
		let o = this.oy + delta, y = this.yil;
		if (o < 1) { o = 12; y -= 1; }
		if (o > 12) { o = 1; y += 1; }
		this.oy = o; this.yil = y;
		this.load();
	}

	kunOzgart(delta) {
		this.sana = frappe.datetime.add_days(this.sana, delta);
		this.load();
	}

	qatorlar() {
		const q = this.q.trim().toLowerCase();
		const rows = (this.data.qatorlar || []);
		return q ? rows.filter((r) => `${r.ism} ${r.lavozim}`.toLowerCase().includes(q)) : rows;
	}

	// Bitta xodim qatori HTML'i
	rowHtml(r) {
		const d = this.data, kunlar = d.kunlar || [];
		const kataklar = r.kunlik.map((c, i) => {
			const k = kunlar[i];
			const darsli = r.dars_kunlari.includes(new Date(k.sana).getDay() === 0 ? 6 : new Date(k.sana).getDay() - 1);
			// Ishga kirmagan / ishdan ketgan kunlar — oylik tabeldagi kabi "—"
			if (c.tashqari) {
				const izoh = c.tashqari === "ketgan"
					? `${r.ketgan_sana} da ishdan ketgan`
					: `${r.kirgan_sana} da ishga kirgan`;
				return `<td><button class="yc tashqari" disabled title="${k.sana} · ${izoh}">—</button></td>`;
			}
			let cls = "yc", matn = "";
			if (c.holat === "Present") { cls += " keldi"; matn = r.soatbay ? (c.koef || "") : "✓"; }
			else if (c.holat === "Absent") { cls += " yoq"; matn = "✕"; }
			else if (k.kelajak) { cls += " kelajak"; }
			else if (k.dam) { cls += " dam"; }
			else { cls += " bosh"; matn = "·"; }
			if (darsli && !k.dam) cls += " darsli";
			// Zavuch faqat BUGUNGI kunni belgilaydi; qolgan kunlar ko'rinadi, lekin tegilmaydi
			const bugunmi = k.sana === d.bugun;
			// faqat_korish (direktor): hamma katak ko'rinadi, hech biri bosilmaydi
			const bloklangan = d.faqat_korish || k.kelajak || !d.oy_ochiq || (d.faqat_bugun && !bugunmi);
			if (bugunmi) cls += " bugun";
			return `<td><button class="${cls}" data-x="${this.esc(r.xodim)}" data-s="${k.sana}"
				${bloklangan ? "disabled" : ""}
				title="${k.sana}${darsli ? " · darsi bor" : ""}${!d.faqat_korish && d.faqat_bugun && !bugunmi ? " · faqat bugungi kun belgilanadi" : ""}">${matn}</button></td>`;
		}).join("");
		return `<tr>
			<th class="nom" title="${this.esc(r.ism)}${r.lavozim ? ` — ${this.esc(r.lavozim)}` : ""}${r.fanlar && r.fanlar.length ? ` · fanlar: ${this.esc(r.fanlar.join(", "))}` : ""}${r.ketgan_sana ? ` — ${r.ketgan_sana} da ishdan ketgan` : ""}"><b>${this.esc(r.ism)}</b><span>${this.esc(r.lavozim || r.kategoriya || "")}${r.soatbay ? " · soatbay" : ""}</span>${r.fanlar && r.fanlar.length ? `<span class="fan">${this.esc(this.fanQisqa(r.fanlar))}</span>` : ""}${r.ketgan_sana ? `<span class="ketgan">ketgan: ${this.esc(r.ketgan_sana)}</span>` : ""}</th>
			${kataklar}
			<td class="jami"><b>${r.keldi}</b></td>
			<td class="jami kerak" title="${this.kerakIzoh(r)}">${r.kerak_kun}</td></tr>`;
	}

	// Fanlar ko'p bo'lsa ism ustuni cho'zilib ketmasin: 3 tasi + "+N"
	fanQisqa(fanlar) {
		return fanlar.length > 3
			? `${fanlar.slice(0, 3).join(", ")} +${fanlar.length - 3}`
			: fanlar.join(", ");
	}

	// "Kerak" ustuni izohi — son qayerdan olingani
	kerakIzoh(r) {
		if (r.kerak_manba === "jadval") {
			return `Dars jadvali bo'yicha: shu oyda ${r.kerak_kun} dars kuni`
				+ (r.fanlar && r.fanlar.length ? ` · ${r.fanlar.join(", ")}` : "");
		}
		const m = { oy: "oylik tabelda shu oy uchun qo'lda kiritilgan norma",
			xodim: "xodimning doimiy normasi",
			default: "default norma (o'qituvchi 21, boshqalar 26)" }[r.kerak_manba] || "norma";
		return `Norma ish kuni — ${m}`;
	}

	tbodyHtml() {
		const rows = this.qatorlar();
		return rows.map((r) => this.rowHtml(r)).join("")
			|| `<tr><td colspan="41" class="empty">Xodim topilmadi</td></tr>`;
	}

	// Qidiruvda FAQAT jadval tanasi yangilanadi — input fokusi saqlanadi
	paintBody() {
		this.body.find("table.ytbl tbody").html(
			this.rejim === "kun" ? this.kunTbodyHtml() : this.tbodyHtml());
		this.body.find("th.nom-head").html(`Xodim (${this.qatorlar().length})`);
	}

	render() {
		$(".yq-pop").remove();
		const d = this.data;
		const kunlar = d.kunlar || [];

		const head = kunlar.map((k) =>
			`<th class="kun ${k.dam ? "dam" : ""}${k.sana === d.bugun ? " bugun" : ""}" data-sana="${k.sana}"
				title="${k.sana} — bosing: shu kunning turniket kirdi-chiqdisi">
				<span>${k.kun}</span><em>${k.hafta}</em></th>`).join("");

		// Kategoriya chiplari — KO'P TANLOV: bosilgani yonadi/o'chadi, bo'sh = hammasi
		const katlar = (d.kategoriyalar || []).map((k) =>
			`<button class="chip kchip ${this.fKats.indexOf(k) !== -1 ? "on" : ""}" data-kat="${this.esc(k)}">${this.esc(k)}</button>`).join("")
			+ `<button class="chip kchip ${this.fKats.indexOf("__none") !== -1 ? "on" : ""}" data-kat="__none">Belgilanmagan</button>`;

		this.body.html(`
			<div class="topbar">
				<div>
					<h1>Yo'qlama</h1>
					<div class="sub">Kunlik yo'qlama · belgilangan kunlar oylik tabelga avtomatik tushadi${d.faqat_korish
						? ` · <b>faqat ko'rish rejimi</b>`
						: d.faqat_bugun
							? ` · <b>faqat bugungi kun (${this.esc(frappe.datetime.str_to_user(d.bugun))}) belgilanadi</b>` : ""}</div>
				</div>
				<div class="spacer"></div>
				<div class="chips">
					<button class="chip" data-oy="-1">‹</button>
					<button class="chip on">${this.oyNomi(this.oy)} ${this.yil}</button>
					<button class="chip" data-oy="1">›</button>
				</div>
				<div class="chips" title="Oy — oylik to'r; Kun — bitta kunning turniket kirdi-chiqdisi">
					<button class="chip on">Oy</button>
					<button class="chip" data-rejim="kun">Kun</button>
				</div>
				${d.oy_ochiq ? "" : `<span class="pill-yopiq">Oy yopilgan — o'zgartirib bo'lmaydi</span>`}
				<button class="refresh" data-act="reload"><span class="dot"></span> Yangilash</button>
			</div>

			<div class="controls mb">
				<input type="text" class="q" placeholder="Qidiruv: ism yoki lavozim…" value="${this.esc(this.q)}">
				<div class="chips kchips" title="Kategoriya — bir nechtasini tanlash mumkin">${katlar}</div>
				<div class="spacer"></div>
				<span class="legend"><i class="keldi"></i> keldi <i class="yoq"></i> kelmadi
					<i class="darsli"></i> darsi bor kun <i class="bosh"></i> belgilanmagan · <b>—</b> ishlamagan kun (kirmagan/ketgan)${d.faqat_korish ? "" : " · katakni bosing — tanlov ochiladi"}</span>
			</div>

			<div class="card scroll-x">
				<table class="ytbl">
					<thead><tr><th class="nom nom-head">Xodim (${this.qatorlar().length})</th>${head}<th class="jami">Keldi</th><th class="jami kerak" title="Shu oyda necha kun kelishi kerak">Kerak</th></tr></thead>
					<tbody>${this.tbodyHtml()}</tbody>
				</table>
			</div>
		`);
		this.bind();
	}

	// ===== KUN ko'rinishi: turniket kirdi-chiqdisi (DALIL) + zavuch belgisi (TASDIQ)

	// Sabab tugmasi ko'rinishi: saqlangan sababdan matn + rang klassi
	sababKorinish(s) {
		if (!s) return { matn: "sabab…", cls: "bosh" };
		if (s.sabab === "Sababsiz") {
			return s.tushuntirish === "Yozgan"
				? { matn: "sababsiz · tushuntirish yozgan", cls: "s-yozgan" }
				: { matn: "sababsiz · tushuntirish yozmagan", cls: "s-yozmagan" };
		}
		return {
			matn: s.sabab.toLowerCase(),
			cls: { "Ruxsat olgan": "s-ruxsat", "Kasal": "s-kasal", "Xizmatda": "s-xizmat" }[s.sabab] || "bosh",
		};
	}

	// Bitta xodimning kun qatori
	kunRowHtml(r) {
		const d = this.data;
		const evs = (r.hodisalar || []).map((h) =>
			`<span class="tev ${h.turi === "IN" ? "in" : "out"}" title="${this.esc(h.terminal || "terminal noma'lum")}">${h.turi === "IN" ? "↓" : "↑"} ${this.esc(h.vaqt)}</span>`).join("");
		const evCell = evs || `<span class="tev-yoq">${d.kelajak ? "—" : "turniketda ko'rinmagan"}</span>`;
		const xulosa = (r.hodisalar || []).length
			? `<b>${r.kirdi_soni}</b> kirdi · <b>${r.chiqdi_soni}</b> chiqdi
				<span class="fl">birinchi: ${this.esc(r.birinchi || "—")} · oxirgi: ${this.esc(r.oxirgi || "—")}</span>`
			: "";
		const ogoh = (r.ogohlar || []).map((o) =>
			`<span class="ogoh-b ${this.esc(o.turi)}">${this.esc(o.matn)}</span>`).join(" ");

		// Zavuch belgisi — oy ko'rinishidagi katak bilan AYNAN bir xil mexanizm
		// (tanlovPop + saqla), faqat kattaroq tugma
		const c = r.kunlik[0];
		let cls = "yc", matn = "·";
		if (c.holat === "Present") { cls += " keldi"; matn = r.soatbay ? (c.koef || "") : "✓"; }
		else if (c.holat === "Absent") { cls += " yoq"; matn = "✕"; }
		else cls += " bosh";
		const bloklangan = d.faqat_korish || d.kelajak || !d.oy_ochiq
			|| (d.faqat_bugun && d.sana !== d.bugun);
		// Sabab tugmasi: kelmagan/erta ketganning sababi (Davomat Sabab).
		// Oylikka ta'sir qilmaydi — intizomiy qayd. Har qatorda bor: kech
		// kelganga ham, boshqa holatga ham yozib qo'yish mumkin.
		const sb = this.sababKorinish(r.sabab);
		return `<tr>
			<th class="nom" title="${this.esc(r.ism)}${r.lavozim ? ` — ${this.esc(r.lavozim)}` : ""}"><b>${this.esc(r.ism)}</b><span>${this.esc(r.lavozim || r.kategoriya || "")}${r.soatbay ? " · soatbay" : ""}</span></th>
			<td class="belgi"><button class="${cls}" data-x="${this.esc(r.xodim)}" data-s="${d.sana}"
				${bloklangan ? "disabled" : ""} title="${d.sana} · zavuch belgisi — oylikka shu tushadi">${matn}</button></td>
			<td class="tevs">${evCell}</td>
			<td class="txul">${xulosa}</td>
			<td class="togoh">${ogoh}</td>
			<td class="tsabab"><button class="sb ${sb.cls}" data-x="${this.esc(r.xodim)}" data-s="${d.sana}"
				${bloklangan ? "disabled" : ""} title="${r.sabab && r.sabab.izoh ? this.esc(r.sabab.izoh) : "Kelmagan / erta ketgan sababi"}">${this.esc(sb.matn)}</button></td></tr>`;
	}

	kunTbodyHtml() {
		const rows = this.qatorlar();
		return rows.map((r) => this.kunRowHtml(r)).join("")
			|| `<tr><td colspan="6" class="empty">Xodim topilmadi</td></tr>`;
	}

	renderKun() {
		$(".yq-pop").remove();
		const d = this.data;
		const katlar = (d.kategoriyalar || []).map((k) =>
			`<button class="chip kchip ${this.fKats.indexOf(k) !== -1 ? "on" : ""}" data-kat="${this.esc(k)}">${this.esc(k)}</button>`).join("")
			+ `<button class="chip kchip ${this.fKats.indexOf("__none") !== -1 ? "on" : ""}" data-kat="__none">Belgilanmagan</button>`;
		const korinmagan = (d.qatorlar || []).length - (d.turniketda || 0);

		this.body.html(`
			<div class="topbar">
				<div>
					<h1>Yo'qlama — kun</h1>
					<div class="sub">Turniket kirdi-chiqdisi — DALIL · oylik tabelga faqat zavuch belgisi tushadi${d.faqat_korish
						? ` · <b>faqat ko'rish rejimi</b>`
						: d.faqat_bugun ? ` · <b>faqat bugungi kun belgilanadi</b>` : ""}</div>
				</div>
				<div class="spacer"></div>
				<div class="chips">
					<button class="chip" data-kun-nav="-1">‹</button>
					<button class="chip on">${this.esc(frappe.datetime.str_to_user(d.sana))} · ${this.esc(d.hafta)}${d.dam ? " (dam)" : ""}</button>
					<button class="chip" data-kun-nav="1">›</button>
					<input type="date" class="kun-sana" value="${d.sana}" title="Sanani tanlash">
				</div>
				<div class="chips">
					<button class="chip" data-rejim="oy">Oy</button>
					<button class="chip on">Kun</button>
				</div>
				${d.oy_ochiq ? "" : `<span class="pill-yopiq">Oy yopilgan — o'zgartirib bo'lmaydi</span>`}
				<button class="refresh" data-act="reload"><span class="dot"></span> Yangilash</button>
			</div>

			<div class="controls mb">
				<input type="text" class="q" placeholder="Qidiruv: ism yoki lavozim…" value="${this.esc(this.q)}">
				<div class="chips kchips" title="Kategoriya — bir nechtasini tanlash mumkin">${katlar}</div>
				<div class="spacer"></div>
				<span class="legend">↓ turniketdan kirdi · ↑ chiqdi · ish vaqti ${this.esc(d.ish_boshi)}–${this.esc(d.ish_tugashi)} (soatbayga kech/erta hisobi yo'q)</span>
			</div>

			<div class="kun-pills mb">
				<span class="pill"><b>${(d.qatorlar || []).length}</b> xodim</span>
				<span class="pill">turniketda ko'ringan: <b>${d.turniketda || 0}</b></span>
				<span class="pill ${korinmagan ? "bad" : ""}">ko'rinmagan: <b>${korinmagan}</b></span>
				<span class="pill ${d.kechikkan ? "warn" : ""}">kechikkan: <b>${d.kechikkan || 0}</b></span>
				<span class="pill ${d.erta_ketgan ? "warn" : ""}">erta ketgan: <b>${d.erta_ketgan || 0}</b></span>
				${d.kun_yakun ? "" : `<span class="pill">kun hali tugamagan — «erta ketdi» ${this.esc(d.ish_tugashi)} dan keyin baholanadi</span>`}
			</div>

			<div class="card scroll-x">
				<table class="ytbl ktbl">
					<thead><tr>
						<th class="nom nom-head">Xodim (${this.qatorlar().length})</th>
						<th title="Zavuch belgisi — oylik tabelga faqat shu tushadi">Yo'qlama</th>
						<th>Turniket o'tishlari</th>
						<th>Kirdi / Chiqdi</th>
						<th>Ogohlantirish</th>
						<th title="Kelmagan / erta ketgan sababi — oylikka ta'sir qilmaydi">Sabab</th>
					</tr></thead>
					<tbody>${this.kunTbodyHtml()}</tbody>
				</table>
			</div>
		`);
		this.bind();
	}

	bind() {
		// Delegatlangan hodisalar — tbody qayta chizilganda ham ishlayveradi
		this.body.off(".yq");
		this.body.on("click.yq", "[data-act='reload']", () => this.load());
		this.body.on("click.yq", "[data-oy]", (e) => this.oyOzgart(Number($(e.currentTarget).data("oy"))));
		// Oy <-> Kun rejimi; oy to'rida kun sarlavhasini bossa — shu kunga o'tadi
		this.body.on("click.yq", "[data-rejim]", (e) => {
			this.rejim = String($(e.currentTarget).data("rejim"));
			if (this.rejim === "oy" && this.sana) {
				const s = frappe.datetime.str_to_obj(this.sana);
				this.yil = s.getFullYear(); this.oy = s.getMonth() + 1;
			}
			this.load();
		});
		this.body.on("click.yq", "thead th.kun[data-sana]", (e) => {
			this.sana = String($(e.currentTarget).data("sana"));
			this.rejim = "kun";
			this.load();
		});
		this.body.on("click.yq", "[data-kun-nav]", (e) => this.kunOzgart(Number($(e.currentTarget).data("kun-nav"))));
		this.body.on("change.yq", "input.kun-sana", (e) => {
			if (e.target.value) { this.sana = e.target.value; this.load(); }
		});
		this.body.on("click.yq", ".kchip", (e) => {
			const k = String($(e.currentTarget).data("kat"));
			const i = this.fKats.indexOf(k);
			if (i === -1) this.fKats.push(k); else this.fKats.splice(i, 1);
			this.load();
		});
		this.body.on("input.yq", ".q", frappe.utils.debounce((e) => {
			this.q = e.target.value;
			this.paintBody();               // to'liq render EMAS — fokus joyida qoladi
		}, 150));
		this.body.on("click.yq", "button.yc:not(:disabled)", (e) => this.tanlovPop($(e.currentTarget)));
		this.body.on("click.yq", "button.sb:not(:disabled)", (e) => this.sababPop($(e.currentTarget)));
	}

	// Sabab popoveri. "Sababsiz" bosilsa DARHOL saqlanadi (tushuntirish
	// default YOZMAGAN); sababsiz turgan qatorda popover tushuntirish
	// almashtirgichini ham ko'rsatadi — xodim tushuntirish topshirgach
	// zavuch "yozgan"ga o'tkazadi.
	sababPop($btn) {
		$(".yq-pop").remove();
		const xodim = $btn.data("x"), sana = $btn.data("s");
		const qator = (this.data.qatorlar || []).find((r) => r.xodim === xodim);
		if (!qator) return;

		const sababsizmi = qator.sabab && qator.sabab.sabab === "Sababsiz";
		const hozirgi = qator.sabab && qator.sabab.sabab;
		const tanlangan = (v) => hozirgi === v ? " on" : "";
		const $p = $(`<div class="yq-pop sb-pop">
			<div class="sb-qator">
				<span class="t">${this.esc(qator.ism)} · sabab</span>
				<button class="p-s s-ruxsat${tanlangan("Ruxsat olgan")}" data-v="Ruxsat olgan">Ruxsat olgan</button>
				<button class="p-s s-kasal${tanlangan("Kasal")}" data-v="Kasal">Kasal</button>
				<button class="p-s s-xizmat${tanlangan("Xizmatda")}" data-v="Xizmatda">Xizmatda</button>
				<button class="p-s s-yozmagan${tanlangan("Sababsiz")}" data-v="Sababsiz">Sababsiz</button>
				${qator.sabab ? `<button class="p-toza" title="Sababni o'chirish">↺</button>` : ""}
			</div>
			${sababsizmi ? `<div class="sb-qator">
				<span class="t">tushuntirish yozganmi:</span>
				<button class="p-t s-yozgan${qator.sabab.tushuntirish === "Yozgan" ? " on" : ""}" data-t="Yozgan">yozgan</button>
				<button class="p-t s-yozmagan${qator.sabab.tushuntirish !== "Yozgan" ? " on" : ""}" data-t="Yozmagan">yozmagan</button>
			</div>` : ""}
		</div>`);
		$p.find(".p-s").on("click", (e) => {
			e.stopPropagation();
			$p.remove();
			// "Sababsiz" darhol saqlanadi — tushuntirish serverda default
			// YOZMAGAN bo'ladi; keyin tugmani qayta bosib o'zgartiriladi
			this.sababSaqla($btn, qator, sana, $(e.currentTarget).data("v"), null);
		});
		$p.find(".p-t").on("click", (e) => {
			e.stopPropagation();
			$p.remove();
			this.sababSaqla($btn, qator, sana, "Sababsiz", $(e.currentTarget).data("t"));
		});
		$p.find(".p-toza").on("click", (e) => {
			e.stopPropagation();
			$p.remove(); this.sababSaqla($btn, qator, sana, "tozalash", null);
		});
		$("body").append($p);
		const off = $btn.offset(), w = $p.outerWidth();
		let left = off.left + $btn.outerWidth() / 2 - w / 2;
		left = Math.max(8, Math.min(left, $(window).width() - w - 8));
		$p.css({ top: off.top + $btn.outerHeight() + 5, left: left });
		setTimeout(() => $(document).off("click.yqpop").on("click.yqpop", (e) => {
			if (!$(e.target).closest(".yq-pop").length) { $p.remove(); $(document).off("click.yqpop"); }
		}), 0);
	}

	sababSaqla($btn, qator, sana, sabab, tushuntirish) {
		frappe.call({
			method: `${YQ_M}.sabab_belgila`,
			args: { xodim: qator.xodim, sana, sabab, tushuntirish },
			callback: (r) => {
				qator.sabab = r.message && r.message.sabab;
				const sb = this.sababKorinish(qator.sabab);
				$btn.removeClass("bosh s-ruxsat s-kasal s-xizmat s-yozgan s-yozmagan")
					.addClass(sb.cls).text(sb.matn);
			},
			error: (err) => frappe.show_alert({ message: (err && err.message) || "Xatolik", indicator: "red" }),
		});
	}

	// Katak bosilganda tanlov popover: ✅ Keldi / ✖ Kelmadi (+ Tozalash)
	tanlovPop($btn) {
		$(".yq-pop").remove();
		const xodim = $btn.data("x"), sana = $btn.data("s");
		const qator = (this.data.qatorlar || []).find((r) => r.xodim === xodim);
		if (!qator) return;
		const belgilangan = $btn.hasClass("keldi") || $btn.hasClass("yoq");
		const $p = $(`<div class="yq-pop">
			<span class="t">${this.esc(qator.ism)} · ${this.esc(sana.slice(8))}-kun</span>
			<button class="p-keldi">✅ Keldi${qator.soatbay ? " (soat)" : ""}</button>
			<button class="p-yoq">✖ Kelmadi</button>
			${belgilangan ? `<button class="p-toza" title="Belgini olib tashlash">↺</button>` : ""}
		</div>`);
		$("body").append($p);
		const off = $btn.offset(), w = $p.outerWidth();
		let left = off.left + $btn.outerWidth() / 2 - w / 2;
		left = Math.max(8, Math.min(left, $(window).width() - w - 8));
		$p.css({ top: off.top + $btn.outerHeight() + 5, left: left });

		$p.find(".p-keldi").on("click", () => { $p.remove(); this.saqla($btn, qator, sana, "Keldi"); });
		$p.find(".p-yoq").on("click", () => { $p.remove(); this.saqla($btn, qator, sana, "Kelmadi"); });
		$p.find(".p-toza").on("click", () => { $p.remove(); this.saqla($btn, qator, sana, "tozalash"); });
		setTimeout(() => $(document).off("click.yqpop").on("click.yqpop", (e) => {
			if (!$(e.target).closest(".yq-pop").length) { $p.remove(); $(document).off("click.yqpop"); }
		}), 0);
	}

	// Serverga yozish + katakni JOYIDA yangilash (jadval qayta chizilmaydi)
	saqla($btn, qator, sana, holat) {
		const yuborish = (koef) => frappe.call({
			method: `${YQ_M}.belgila`,
			args: { xodim: qator.xodim, sana, holat, koef },
			callback: (r) => {
				const h = r.message && r.message.holat;
				$btn.removeClass("keldi yoq bosh");
				if (h === "Present") { $btn.addClass("keldi").text(qator.soatbay ? (r.message.koef || "") : "✓"); }
				else if (h === "Absent") { $btn.addClass("yoq").text("✕"); }
				else { $btn.addClass("bosh").text("·"); }
				const c = qator.kunlik.find((x) => x.sana === sana);
				if (c) { c.holat = h; c.koef = r.message.koef; }
				qator.keldi = qator.kunlik.filter((x) => x.holat === "Present").length;
				$btn.closest("tr").find("td.jami b").text(qator.keldi);
			},
			error: (err) => frappe.show_alert({ message: (err && err.message) || "Xatolik", indicator: "red" }),
		});

		if (holat === "Keldi" && qator.soatbay) {
			frappe.prompt([{ fieldname: "soat", fieldtype: "Float", label: "Necha soat ishladi", default: 8, reqd: 1 }],
				(v) => yuborish(v.soat), "Soatbay xodim", "Saqlash");
		} else {
			yuborish(null);
		}
	}
}
