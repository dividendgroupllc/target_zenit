// Kunlarga joylashtirish — 1d (kalendar) va 1c (jadval) dizaynlari.
// Oylik summa O'ZGARMAYDI — faqat kunlarga bo'linadi. Har o'zgarishda barcha
// keyingi kunlarning qoldig'i JONLI qayta hisoblanadi, minus kunlar qizil.
// Saqlanganda engine qoidaviy taqsimot o'rniga shu joylashuvni ishlatadi.

frappe.pages["kunlarga-joylash"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Kunlarga joylashtirish"),
		single_column: true,
	});

	const holat = {
		oy: frappe.datetime.get_today().slice(0, 7),
		data: null,
		taq: {}, // {katalog: {kun: summa_som}}
		tanlangan: null, // katalog kodi
		rejim: "kalendar", // kalendar | jadval
		ozgardi: false,
	};

	const $joy = $('<div class="kj-wrap"></div>').appendTo(page.main);
	const esc = (s) => frappe.utils.escape_html(String(s == null ? "" : s));
	const WD = ["Ya", "Du", "Se", "Ch", "Pa", "Ju", "Sh"];
	const mln = (v) => {
		const n = (v || 0) / 1e6;
		const s = Math.abs(n).toLocaleString("ru-RU", { maximumFractionDigits: 1 });
		return (n < -0.049 ? "−" : "") + s;
	};
	const mlnQisqa = (v) => {
		const n = (v || 0) / 1e6;
		return Math.abs(n) < 0.05 ? "" : n.toLocaleString("ru-RU", { maximumFractionDigits: 1 });
	};
	function dow(d) {
		const [y, m] = holat.oy.split("-").map(Number);
		return new Date(y, m - 1, d).getDay();
	}

	// ------------------------------------------------------------- hisob-kitob

	function moddaJami(kod) {
		return Object.values(holat.taq[kod] || {}).reduce((a, v) => a + (v || 0), 0);
	}
	function kunChiqim(d) {
		let j = 0;
		Object.values(holat.taq).forEach((kunlar) => { j += kunlar[d] || 0; });
		return j;
	}
	// kunlik balanslar: boshlanish kunidan oldin fakt (orqaga), keyin reja zanjiri
	function balanslar() {
		const d = holat.data;
		const natija = {};
		let bal = d.boshlangich_qoldiq;
		for (let k = d.boshlanish_kuni; k <= d.kunlar; k++) {
			const otgan = k < d.bugun;
			const inc = otgan ? (d.fakt_kunlik.kirim[k] || 0) : (d.kirim_kunlik[k] || 0);
			const out = otgan ? (d.fakt_kunlik.chiqim[k] || 0) : kunChiqim(k);
			natija[k] = { boshi: bal, inc, out, oxiri: bal + inc - out, fakt: otgan };
			bal = bal + inc - out;
		}
		// boshlanishdan oldingi kunlar — fakt, orqaga to'ldiriladi
		let open = natija[d.boshlanish_kuni] ? natija[d.boshlanish_kuni].boshi : d.boshlangich_qoldiq;
		for (let k = d.boshlanish_kuni - 1; k >= 1; k--) {
			const inc = d.fakt_kunlik.kirim[k] || 0;
			const out = d.fakt_kunlik.chiqim[k] || 0;
			natija[k] = { boshi: open - inc + out, inc, out, oxiri: open, fakt: true };
			open = open - inc + out;
		}
		return natija;
	}

	// ------------------------------------------------------- taqsimlash amallari

	function tanlanganKunlar(kod) {
		return Object.keys(holat.taq[kod] || {}).map(Number).filter((k) => (holat.taq[kod][k] || 0) > 0).sort((a, b) => a - b);
	}
	function tengBolish(kod, kunlar) {
		const m = holat.data.moddalar.find((x) => x.katalog === kod);
		if (!m) return;
		holat.taq[kod] = {};
		if (!kunlar.length) return;
		const ulush = m.oylik / kunlar.length;
		kunlar.forEach((k) => { holat.taq[kod][k] = ulush; });
	}
	const amallar = {
		teng(kod) {
			const bor = tanlanganKunlar(kod);
			tengBolish(kod, bor.length ? bor : holat.data.ish_kunlari.slice());
		},
		profil(kod) {
			const m = holat.data.moddalar.find((x) => x.katalog === kod);
			const profil = m.profil || {};
			const jami = Object.values(profil).reduce((a, v) => a + v, 0);
			holat.taq[kod] = {};
			if (jami > 0) {
				Object.entries(profil).forEach(([k, v]) => {
					if (v > 0) holat.taq[kod][Number(k)] = m.oylik * v / jami;
				});
			} else {
				frappe.show_alert({ message: __("O'tgan oyda bu moddada fakt yo'q — ish kunlariga teng bo'lindi"), indicator: "orange" });
				tengBolish(kod, holat.data.ish_kunlari.slice());
			}
		},
		aniq(kod) {
			frappe.prompt(
				{ fieldname: "s", label: __("Kunlar (vergul bilan, masalan 14,16)"), fieldtype: "Data", reqd: 1 },
				(q) => {
					const kunlar = q.s.split(",").map((x) => parseInt(x.trim(), 10))
						.filter((x) => x >= 1 && x <= holat.data.kunlar);
					if (kunlar.length) { tengBolish(kod, kunlar); ozgardi(); chiz(); }
				},
				__("Aniq sana"), __("Qo'llash")
			);
			return "async";
		},
		tozalash(kod) { holat.taq[kod] = {}; },
	};
	function amal(nomi) {
		if (!holat.tanlangan) {
			frappe.show_alert({ message: __("Avval moddani tanlang"), indicator: "orange" });
			return;
		}
		if (amallar[nomi](holat.tanlangan) !== "async") { ozgardi(); chiz(); }
	}
	function ozgardi() { holat.ozgardi = true; }

	// ---------------------------------------------------------------- yuklash

	function yukla() {
		$joy.html('<div style="padding:40px;text-align:center;color:var(--text-muted)">' + __("Yuklanmoqda…") + "</div>");
		frappe.call({
			method: "target_zenit.target_zenit.api.budjet.joylash_malumot",
			args: { oy: holat.oy },
			callback(r) {
				holat.data = r.message;
				holat.taq = {};
				(holat.data.moddalar || []).forEach((m) => {
					holat.taq[m.katalog] = Object.assign({}, m.joylashuv);
					Object.keys(holat.taq[m.katalog]).forEach((k) => {
						holat.taq[m.katalog][Number(k)] = holat.taq[m.katalog][k];
					});
				});
				holat.tanlangan = null;
				holat.ozgardi = false;
				chiz();
			},
			error() {
				$joy.html(`<div class="kj-card" style="padding:40px;text-align:center">
					${__("{0} uchun oylik budjet topilmadi", [esc(holat.oy)])}
					<div style="margin-top:12px"><button class="kj-btn pri" data-panel>${__("Budjet paneliga qaytish")}</button></div></div>`);
				$joy.find("[data-panel]").on("click", () => frappe.set_route("budjet-paneli", { oy: holat.oy }));
			},
		});
	}

	// ----------------------------------------------------------------- chizish

	function chiz() {
		const d = holat.data;
		if (!d) return;
		const ballar = balanslar();
		const qizilSoni = Object.values(ballar).filter((b) => b.oxiri < -0.009).length;
		const jamiOylik = d.moddalar.reduce((a, m) => a + m.oylik, 0);
		const jamiJoy = d.moddalar.reduce((a, m) => a + Math.min(moddaJami(m.katalog), m.oylik), 0);
		const qoldi = jamiOylik - jamiJoy;

		$joy.html(`
		<div style="display:flex;gap:12px;align-items:center;justify-content:space-between;flex-wrap:wrap;margin-bottom:13px">
			<div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap">
				<h2 style="margin:0;font-size:19px;font-weight:700">${esc(oyNomi())} — xarajatlarni kunlarga joylashtirish</h2>
				${qizilSoni ? `<span class="kj-chip" style="background:#fde8e6;color:#b42318">${qizilSoni} kun minusda</span>` : '<span class="kj-chip" style="background:#e6f4ea;color:#17632f">minus kun yo\'q</span>'}
				${d.oy_yopilgan ? '<span class="kj-chip" style="background:#eef1f3;color:#5f6b76">🔒 oy yopilgan</span>' : ""}
			</div>
			<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
				<div style="display:inline-flex;border:1px solid var(--border-color,#d5dbe0);border-radius:7px;overflow:hidden">
					<button class="kj-btn" style="border:0;border-radius:0;${holat.rejim === "kalendar" ? "background:var(--text-color,#1f272e);color:var(--card-bg,#fff)" : ""}" data-rejim="kalendar">Kalendar</button>
					<button class="kj-btn" style="border:0;border-radius:0;${holat.rejim === "jadval" ? "background:var(--text-color,#1f272e);color:var(--card-bg,#fff)" : ""}" data-rejim="jadval">Jadval</button>
				</div>
				<button class="kj-btn" data-panel>${__("Panel")}</button>
				<button class="kj-btn" data-bekor ${holat.ozgardi ? "" : "disabled"}>${__("Bekor")}</button>
				<button class="kj-btn pri" data-saqla ${d.oy_yopilgan ? "disabled" : ""}>${__("Saqlash")}${holat.ozgardi ? " •" : ""}</button>
			</div>
		</div>

		<div class="kj-card" style="padding:10px 14px;display:flex;align-items:center;gap:14px;flex-wrap:wrap;margin-bottom:13px">
			<span class="kj-lbl">jami <b class="num" style="color:var(--text-color)">${mln(jamiOylik)}</b> · joylashtirildi <b class="num" style="color:#17632f">${mln(jamiJoy)}</b>${qoldi > 0.05e6 ? ` · <b class="num" style="color:#b42318">${mln(qoldi)} mln qoldi</b>` : ' · <b style="color:#17632f">hammasi joylashtirildi ✓</b>'}</span>
			<div style="margin-left:auto;display:flex;gap:6px;align-items:center;flex-wrap:wrap">
				<span class="kj-lbl">${__("Tanlangan qatorga")}:</span>
				<button class="kj-btn" data-amal="profil">${__("O'tgan oy profili")}</button>
				<button class="kj-btn" data-amal="teng">${__("Ish kunlariga teng")}</button>
				<button class="kj-btn" data-amal="aniq">${__("Aniq sana…")}</button>
				<button class="kj-btn" data-amal="tozalash">${__("Tozalash")}</button>
			</div>
		</div>

		${moddalarJadvali()}
		${holat.tanlangan ? yoriq() : ""}
		${holat.rejim === "kalendar" ? kirimProfili() + kalendar(ballar) : matritsa(ballar)}
		`);
		ula();
	}

	function oyNomi() {
		const OYLAR = ["Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun",
			"Iyul", "Avgust", "Sentabr", "Oktabr", "Noyabr", "Dekabr"];
		return OYLAR[parseInt(holat.oy.slice(5, 7), 10) - 1] + " " + holat.oy.slice(0, 4);
	}

	function moddalarJadvali() {
		const d = holat.data;
		if (holat.rejim === "jadval") return ""; // jadval rejimida moddalar matritsaning o'zida
		return `<div class="kj-card" style="padding:0;overflow:hidden;margin-bottom:13px">
			<table class="kj-moddalar">
				<thead><tr><th>Modda</th><th style="text-align:right;width:90px">Oylik summa</th>
					<th style="width:148px">Joylashtirildi</th><th style="text-align:right;width:76px">Qoldi</th>
					<th style="width:170px">Qaysi kunlarga</th></tr></thead>
				<tbody>${d.moddalar.map((m) => {
					const joy = moddaJami(m.katalog);
					const qoldi = m.oylik - joy;
					const kunlar = tanlanganKunlar(m.katalog);
					const foiz = m.oylik ? Math.min(100, joy / m.oylik * 100) : 0;
					return `<tr data-modda="${esc(m.katalog)}" class="${holat.tanlangan === m.katalog ? "sel" : ""}">
						<td><span style="font-weight:500">${holat.tanlangan === m.katalog ? '<span style="display:inline-block;width:7px;height:7px;border-radius:4px;background:#c2410c;margin-right:6px;vertical-align:1px"></span>' : ""}${esc(m.nomi)}</span></td>
						<td class="num" style="text-align:right;font-weight:700">${mln(m.oylik)}</td>
						<td><div class="kj-bar"><i style="width:${foiz}%;background:${Math.abs(qoldi) < 0.05e6 ? "#17632f" : "#c2410c"}"></i></div></td>
						<td class="num" style="text-align:right">${Math.abs(qoldi) < 0.05e6 ? '<span class="kj-ok">✓</span>' : `<span class="kj-lf num">${mln(qoldi)}</span>`}</td>
						<td style="font-size:11px;color:#8a949d" class="num">${kunlar.length > 9 ? kunlar.slice(0, 9).join(", ") + ",…" : kunlar.join(", ") || "—"}</td>
					</tr>`;
				}).join("")}</tbody>
			</table>
		</div>`;
	}

	function yoriq() {
		const m = holat.data.moddalar.find((x) => x.katalog === holat.tanlangan);
		if (!m) return "";
		const joy = moddaJami(m.katalog);
		const qoldi = m.oylik - joy;
		return `<div class="kj-card" style="padding:9px 14px;display:flex;align-items:center;gap:12px;flex-wrap:wrap;background:#fff9f5;border-color:#f0c4b2;margin-bottom:13px">
			<span class="kj-chip" style="background:#c2410c;color:#fff">${__("Tanlandi")}</span>
			<span style="font-size:13px"><b>${esc(m.nomi)}</b> · <span class="num">${mln(m.oylik)} mln</span> · ${Math.abs(qoldi) < 0.05e6 ? '<span style="color:#17632f">hammasi joylashtirildi</span>' : `<span class="num" style="color:#b42318">${mln(qoldi)} mln qoldi</span>`}</span>
			<span style="font-size:12px;color:#5f6b76">→ ${__("Kalendardan kun bosing — summa bosilgan kunlarga TENG bo'linadi; katakdagi raqamni qo'lda o'zgartirsa bo'ladi; qayta bossangiz kun olib tashlanadi.")}</span>
		</div>`;
	}

	function kirimProfili() {
		const b = holat.data.kirim_bolaklar || [];
		if (!b.length) return "";
		const mx = Math.max(...b.map((x) => x.foiz), 1);
		return `<div class="kj-card" style="padding:12px 16px;margin-bottom:13px">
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

	function kalendar(ballar) {
		const d = holat.data;
		const yaksh = new Set(d.yakshanbalar);
		const bayram = new Set(d.bayramlar);
		const lead = (dow(1) + 6) % 7;
		let cells = "";
		for (let i = 0; i < lead; i++) cells += '<div class="kj-cell empty"></div>';
		for (let k = 1; k <= d.kunlar; k++) {
			const b = ballar[k] || { boshi: 0, inc: 0, out: 0, oxiri: 0 };
			const off = yaksh.has(k) || bayram.has(k);
			const otgan = k < d.bugun;
			const chunk = holat.tanlangan ? (holat.taq[holat.tanlangan] || {})[k] : null;
			const bosiladi = holat.tanlangan && !off && !otgan && !d.oy_yopilgan;
			cells += `<div class="kj-cell ${off ? "off" : ""} ${b.oxiri < -0.009 ? "neg" : ""} ${otgan ? "past" : ""} ${bosiladi ? "tanlanadi" : ""}" ${bosiladi ? `data-kun="${k}"` : ""}>
				<div class="kj-dh"><span class="kj-dn">${k}</span><span class="kj-dw">${WD[dow(k)]}${otgan ? " · fakt" : ""}</span></div>
				${off ? `<span style="font-size:9.5px;color:#9aa4ac">${yaksh.has(k) ? "yakshanba" : "bayram"}</span>` : ""}
				${chunk > 0.009 ? `<span class="kj-tag" data-tag="${k}">${esc(qisqaNom())} <input type="text" inputmode="decimal" data-chunk="${k}" value="${mlnQisqa(chunk)}"></span>` : ""}
				${off ? `<div class="kj-ln end"><span>qoldiq</span><b class="num">${mln(b.oxiri)}</b></div>` : `
				<div class="kj-ln"><span>boshi</span><b class="num">${mln(b.boshi)}</b></div>
				<div class="kj-ln i"><span>kirim</span><b class="num">${b.inc > 0.01e6 ? "+" + mln(b.inc) : "0"}</b></div>
				<div class="kj-ln o"><span>chiqim</span><b class="num">${b.out > 0.01e6 ? "−" + mln(b.out) : "0"}</b></div>
				<div class="kj-ln end ${b.oxiri < -0.009 ? "bad" : ""}"><span>oxiri</span><b class="num">${mln(b.oxiri)}</b></div>`}
			</div>`;
		}
		return `<div class="kj-card" style="padding:13px 15px 15px">
			<div style="display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:8px;margin-bottom:9px">
				<div style="font-size:14px;font-weight:600">${esc(oyNomi())} kalendari</div>
				<span class="kj-lbl">${__("katakda: kun boshi · kirim · chiqim · kun oxiri — mln so'm. Kirim o'tgan oy profilidan.")}</span>
			</div>
			<div class="kj-cal" style="margin-bottom:5px"><div class="kj-wh">Du</div><div class="kj-wh">Se</div><div class="kj-wh">Ch</div><div class="kj-wh">Pa</div><div class="kj-wh">Ju</div><div class="kj-wh">Sh</div><div class="kj-wh">Ya</div></div>
			<div class="kj-cal">${cells}</div>
		</div>`;
	}

	function qisqaNom() {
		const m = holat.data.moddalar.find((x) => x.katalog === holat.tanlangan);
		const n = (m && m.nomi) || "";
		return n.length > 11 ? n.slice(0, 10) + "…" : n;
	}

	function matritsa(ballar) {
		const d = holat.data;
		const yaksh = new Set(d.yakshanbalar);
		const bayram = new Set(d.bayramlar);
		const kunlarRoy = [];
		for (let k = 1; k <= d.kunlar; k++) kunlarRoy.push(k);
		const off = (k) => yaksh.has(k) || bayram.has(k);

		const head = `<tr><th class="kj-mn" style="text-align:left;padding:5px 9px !important">Modda</th>
			<th class="r kj-w1">Oylik</th><th class="r kj-w1">Taqsim.</th><th class="r kj-w1">Qoldi</th>
			${kunlarRoy.map((k) => `<th style="width:34px;${off(k) ? "background:var(--subtle-fg,#f1f3f5);color:#a7b0b8" : ""}"><span style="display:block;font-size:10.5px;font-weight:700">${k}</span><span style="display:block;font-size:8px">${WD[dow(k)]}</span></th>`).join("")}</tr>`;

		const satrlar = d.moddalar.map((m) => {
			const joy = moddaJami(m.katalog);
			const qoldi = m.oylik - joy;
			return `<tr data-modda-row="${esc(m.katalog)}" class="${holat.tanlangan === m.katalog ? "sel" : ""}">
				<td class="kj-mn"><div style="font-size:11.5px;font-weight:600;line-height:1.25">${esc(m.nomi)}</div>
					<div style="font-size:9.5px;color:${Math.abs(qoldi) < 0.05e6 ? "#8a949d" : "#b42318"}">${Math.abs(qoldi) < 0.05e6 ? esc(m.taqsimot || "") : "TUGALLANMAGAN"}</div></td>
				<td class="r num" style="font-weight:700">${mln(m.oylik)}</td>
				<td class="r num">${mln(joy)}</td>
				<td class="r num">${Math.abs(qoldi) < 0.05e6 ? '<span class="kj-ok">✓</span>' : `<span style="color:#b42318;font-weight:700;background:#fde8e6;border-radius:4px;padding:1px 5px">${mln(qoldi)}</span>`}</td>
				${kunlarRoy.map((k) => {
					const v = (holat.taq[m.katalog] || {})[k] || 0;
					const kulf = off(k) || k < d.bugun || d.oy_yopilgan;
					return `<td class="c ${off(k) ? "off" : ""}"><input type="text" inputmode="decimal" data-mat="${esc(m.katalog)}:${k}" value="${mlnQisqa(v)}" ${kulf ? "disabled" : ""}></td>`;
				}).join("")}
			</tr>`;
		}).join("");

		const jamiOylik = d.moddalar.reduce((a, m) => a + m.oylik, 0);
		const jamiJoy = d.moddalar.reduce((a, m) => a + moddaJami(m.katalog), 0);
		const sumRow = `<tr class="kj-sum"><td class="kj-mn" style="cursor:default"><b>KUNLIK CHIQIM</b></td>
			<td class="r num">${mln(jamiOylik)}</td><td class="r num">${mln(jamiJoy)}</td>
			<td class="r num">${jamiOylik - jamiJoy > 0.05e6 ? `<span style="color:#b42318">${mln(jamiOylik - jamiJoy)}</span>` : "✓"}</td>
			${kunlarRoy.map((k) => `<td class="tot num">${mlnQisqa(kunChiqim(k)) || ""}</td>`).join("")}</tr>`;
		const incRow = `<tr class="kj-inc"><td class="kj-mn" style="cursor:default">Kirim prognozi</td>
			<td class="r num" colspan="3">${mln(Object.values(d.kirim_kunlik).reduce((a, v) => a + v, 0))}</td>
			${kunlarRoy.map((k) => `<td class="tot num">${mlnQisqa(d.kirim_kunlik[k] || 0) || ""}</td>`).join("")}</tr>`;
		const balRow = `<tr class="kj-bal"><td class="kj-mn" style="cursor:default"><b>KUN OXIRI QOLDIQ</b><div style="font-size:9.5px;color:#8a949d;font-weight:400">boshi ${mln(d.boshlangich_qoldiq)} mln</div></td>
			<td class="r num" colspan="3">oy oxiri <b style="color:${(ballar[d.kunlar] || {}).oxiri < 0 ? "#b42318" : "#17632f"}">${mln((ballar[d.kunlar] || {}).oxiri)}</b></td>
			${kunlarRoy.map((k) => { const b = ballar[k]; return `<td class="tot num ${b && b.oxiri < -0.009 ? "negc" : ""}">${b ? mln(b.oxiri) : ""}</td>`; }).join("")}</tr>`;

		return `<div class="kj-card" style="padding:0;overflow:hidden">
			<div style="overflow:auto;max-height:70vh">
				<table class="kj-mat"><thead>${head}</thead><tbody>${satrlar}${sumRow}${incRow}${balRow}</tbody></table>
			</div>
			<div style="padding:9px 14px;border-top:1px solid var(--border-color,#e2e6ea);font-size:11.5px;color:#5f6b76">
				${__("Kataklar mln so'mda. Qator nomini bosib tanlang, tepadagi tugmalar bilan taqsimlang yoki katakka to'g'ridan-to'g'ri yozing. O'tgan kunlar va yakshanba/bayram qulflangan.")}
			</div>
		</div>`;
	}

	// ---------------------------------------------------------------- hodisalar

	function ula() {
		$joy.find("[data-rejim]").on("click", function () {
			holat.rejim = $(this).attr("data-rejim");
			chiz();
		});
		$joy.find("[data-panel]").on("click", () =>
			frappe.set_route("budjet-paneli", { oy: holat.oy }));
		$joy.find("[data-amal]").on("click", function () { amal($(this).attr("data-amal")); });

		$joy.find("[data-modda]").on("click", function () {
			const kod = $(this).attr("data-modda");
			holat.tanlangan = holat.tanlangan === kod ? null : kod;
			chiz();
		});
		$joy.find("[data-modda-row] .kj-mn").on("click", function () {
			const kod = $(this).closest("tr").attr("data-modda-row");
			holat.tanlangan = holat.tanlangan === kod ? null : kod;
			chiz();
		});

		// kalendar: kun bosish — teng bo'lish toggle
		$joy.find(".kj-cell[data-kun]").on("click", function (e) {
			if ($(e.target).is("input")) return;
			const k = parseInt($(this).attr("data-kun"), 10);
			const kod = holat.tanlangan;
			const bor = tanlanganKunlar(kod);
			const idx = bor.indexOf(k);
			if (idx >= 0) bor.splice(idx, 1); else bor.push(k);
			tengBolish(kod, bor.sort((a, b) => a - b));
			ozgardi();
			chiz();
		});

		// kalendar katak ichidagi qiymat tahriri (mln)
		$joy.find("input[data-chunk]").on("click", (e) => e.stopPropagation())
			.on("change", function () {
				const k = parseInt($(this).attr("data-chunk"), 10);
				const v = parseFloat(String($(this).val()).replace(",", ".")) || 0;
				if (!holat.taq[holat.tanlangan]) holat.taq[holat.tanlangan] = {};
				if (v > 0) holat.taq[holat.tanlangan][k] = v * 1e6;
				else delete holat.taq[holat.tanlangan][k];
				ozgardi();
				chiz();
			});

		// matritsa kataklari
		$joy.find("input[data-mat]").on("change", function () {
			const [kod, kun] = $(this).attr("data-mat").split(":");
			const v = parseFloat(String($(this).val()).replace(",", ".")) || 0;
			if (!holat.taq[kod]) holat.taq[kod] = {};
			if (v > 0) holat.taq[kod][Number(kun)] = v * 1e6;
			else delete holat.taq[kod][Number(kun)];
			ozgardi();
			chiz();
		});

		$joy.find("[data-saqla]").on("click", () => {
			frappe.call({
				method: "target_zenit.target_zenit.api.budjet.joylashni_saqla",
				args: { oy: holat.oy, taqsimot: holat.taq },
				freeze: true,
				freeze_message: __("Saqlanmoqda…"),
				callback(r) {
					holat.ozgardi = false;
					frappe.show_alert({
						message: __("Joylashtirish saqlandi ({0} yozuv) — panel endi shu taqsimot bilan ishlaydi",
							[(r.message || {}).yozuvlar || 0]),
						indicator: "green",
					});
					chiz();
				},
			});
		});
		$joy.find("[data-bekor]").on("click", () => {
			frappe.confirm(__("Saqlanmagan o'zgarishlar bekor qilinsinmi?"), () => yukla());
		});
	}

	// ----------------------------------------------------------------- start

	if (frappe.route_options && frappe.route_options.oy) {
		holat.oy = frappe.route_options.oy;
		frappe.route_options = null;
	}
	yukla();

	wrapper.kunlarga_joylash_oy = (oy) => { if (oy) holat.oy = oy; yukla(); };
};

frappe.pages["kunlarga-joylash"].on_page_show = function (wrapper) {
	if (frappe.route_options && frappe.route_options.oy && wrapper.kunlarga_joylash_oy) {
		const oy = frappe.route_options.oy;
		frappe.route_options = null;
		wrapper.kunlarga_joylash_oy(oy);
	}
};
