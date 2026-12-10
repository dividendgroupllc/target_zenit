// Оплаты учеников — sinf x o'quvchi jadvali: forma / kitob / (yotoqxona) va
// oyma-oy nachisleniya qoldig'i + to'langan summa.
// Manba: target_zenit...tolov_dashboard.get_data (qarzdorlik enginesi rejalari).
// Panel FAQAT KO'RSATKICH — hech narsa yozmaydi.
// Har ustunda filtr (sarlavha ostidagi qator): Группа/Ученик matn bo'yicha,
// har "остатка" ustunida Есть долг/Нет долга, har to'lov ustunida
// Оплачено/Не оплачено — qarzdorlarni yoki to'laganlarni ajratib ko'rish uchun.
// ИТОГО qatori filtrlangan qatorlar bo'yicha qayta hisoblanadi.

frappe.pages["tolov-dashboard"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: "Оплаты учеников",
		single_column: true,
	});

	// Desk konteyneri kengligini ochib beramiz — jadval ekranni to'liq egallaydi
	$(wrapper).addClass("td-full");

	const holat = {
		data: null,
		sinflar: [],        // tanlangan sinflar (bo'sh = hammasi) — serverga boradi
		oylar: [],          // tanlangan oy kalitlari "YYYY-MM" (bo'sh = default)
		yotoqxona: 0,       // tepadagi belgi: yotoqxona ustunlari + ro'yxati
		qidiruv: "",
		f_sinf: "",         // ustun filtrlari (mijoz tomonda)
		f_ism: "",
		f_kol: {},          // "forma|ost" -> "" | "bor" | "yoq"
	};

	const $joy = $('<div class="td-wrap"></div>').appendTo(page.main);
	const nf = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 0 });
	const fmt = (n) => nf.format(Math.round(n || 0));
	const esc = (s) => frappe.utils.escape_html(String(s == null ? "" : s));
	// 0 bo'lsa chiziqcha — jadval "0" lar bilan to'lib ketmasin
	const son = (n) => (Math.abs(n || 0) < 0.5 ? "—" : fmt(n));

	// Jadval oynaning qolgan balandligini to'liq egallaydi (har qanday ekranda)
	function balandlikOlchash() {
		const $orab = $joy.find(".td-orab");
		if (!$orab.length) return;
		const tepa = $orab.offset().top - $(window).scrollTop();
		// pastdagi izoh va kichik zaxira uchun joy qoldiramiz
		const izoh = $joy.find(".td-izoh").outerHeight(true) || 0;
		const h = Math.max(240, window.innerHeight - tepa - izoh - 24);
		$orab.css("max-height", h + "px");
		// filtr qatori sarlavha ostiga yopishadi — sarlavha balandligi ekranga qarab
		// o'zgaradi (media query), shuning uchun JS'da o'lchaymiz
		const thH = $joy.find(".td-jadval thead tr:first th:first").outerHeight() || 29;
		$joy.find(".td-filtr th").css({ position: "sticky", top: thH + "px", "z-index": 3 });
		$joy.find(".td-filtr .td-c-nr, .td-filtr .td-c-sinf, .td-filtr .td-c-ism").css("z-index", 4);
	}
	$(window).off("resize.td").on("resize.td", frappe.utils.debounce(balandlikOlchash, 120));

	function yukla() {
		frappe.call({
			method: "target_zenit.target_zenit.page.tolov_dashboard.tolov_dashboard.get_data",
			args: {
				sinflar: JSON.stringify(holat.sinflar),
				oylar: JSON.stringify(holat.oylar),
				yotoqxona: holat.yotoqxona,
			},
			freeze: true,
			freeze_message: "Загрузка…",
			callback: (r) => {
				if (!r.message) return;
				holat.data = r.message;
				holat.f_kol = {}; // ustunlar o'zgargan bo'lishi mumkin (oylar/yotoqxona)
				chiz();
			},
		});
	}

	// ---- ustun bloklari (forma/kitob/[yotoqxona] + oylar) ----
	function bloklarRoyxati() {
		const d = holat.data;
		const bloklar = [
			{ kalit: "forma", nom: "Форма" },
			{ kalit: "kitob", nom: "Книга" },
		];
		if (d.yotoqxona) bloklar.push({ kalit: "yotoqxona", nom: "Общежитие" });
		return { bloklar, oyBloklar: d.oylar.map((o) => ({ kalit: o.kalit, nom: o.label, oy: true })) };
	}

	function qiymat(q, blok) {
		if (blok.oy) return q.oylar[blok.kalit] || { ostatka: 0, tolangan: 0 };
		return q[blok.kalit] || { ostatka: 0, tolangan: 0 };
	}

	// ---- filtrlangan qatorlar ----
	function filtrlangan() {
		const d = holat.data;
		const { bloklar, oyBloklar } = bloklarRoyxati();
		const hammasi = bloklar.concat(oyBloklar);
		let rows = d.qatorlar;
		const qs = holat.qidiruv.toLowerCase();
		if (qs) rows = rows.filter((q) =>
			((q.sinf || "") + " " + (q.ism || "")).toLowerCase().includes(qs));
		const fs = holat.f_sinf.toLowerCase();
		if (fs) rows = rows.filter((q) => (q.sinf || "").toLowerCase().includes(fs));
		const fi = holat.f_ism.toLowerCase();
		if (fi) rows = rows.filter((q) => (q.ism || "").toLowerCase().includes(fi));
		Object.keys(holat.f_kol).forEach((fkalit) => {
			const v = holat.f_kol[fkalit];
			if (!v) return;
			const kol = fkalit.split("|")[0], tur = fkalit.split("|")[1];
			const blok = hammasi.find((b) => b.kalit === kol);
			if (!blok) return;
			rows = rows.filter((q) => {
				const x = qiymat(q, blok);
				const s = tur === "ost" ? x.ostatka : x.tolangan;
				return v === "bor" ? Math.abs(s || 0) >= 0.5 : Math.abs(s || 0) < 0.5;
			});
		});
		return rows;
	}

	// Ko'p tanlovli filtr (sinflar / oylar) — checkbox ro'yxat + ichki qidiruv
	function filtrMenyu({ nom, belgi, variantlar, tanlangan, ozgardi }) {
		const $f = $(`<div class="td-f">
			<button class="td-btn ${tanlangan.length ? "faol" : ""}">${belgi}${tanlangan.length ? ` · ${tanlangan.length}` : ""} ▾</button>
			<div class="td-f-menu" style="display:none">
				<input class="td-f-qidir" type="text" placeholder="Поиск…">
				<div class="td-f-list">${variantlar.map((v) => `<label>
					<input type="checkbox" value="${esc(v.kalit)}" ${tanlangan.indexOf(v.kalit) !== -1 ? "checked" : ""}>
					<span>${esc(v.nom)}</span></label>`).join("")}</div>
				<div class="td-f-foot">
					<button class="td-f-toza">✕ Сбросить</button>
					<button class="td-f-ok">Применить</button>
				</div>
			</div></div>`);
		const $btn = $f.find(".td-btn"), $menu = $f.find(".td-f-menu");
		$btn.on("click", (e) => { e.stopPropagation(); $(".td-f-menu").not($menu).hide(); $menu.toggle(); });
		$menu.on("click", (e) => e.stopPropagation());
		$menu.find(".td-f-qidir").on("input", function () {
			const s = $(this).val().toLowerCase();
			$menu.find("label").each(function () { $(this).toggle($(this).text().toLowerCase().includes(s)); });
		});
		$menu.find(".td-f-ok").on("click", () => {
			$menu.hide();
			ozgardi($menu.find("input[type=checkbox]:checked").map((i, el) => el.value).get());
		});
		$menu.find(".td-f-toza").on("click", () => { $menu.hide(); ozgardi([]); });
		$f.attr("data-nom", nom);
		return $f;
	}

	// ---- jadval tanasi + ИТОГО (filtrlangan qatorlar bo'yicha) ----
	function tanaVaJami(rows) {
		const d = holat.data;
		const { bloklar, oyBloklar } = bloklarRoyxati();
		const hammasi = bloklar.concat(oyBloklar);

		const katak = (v, tur) =>
			`<td class="${tur}${Math.abs(v || 0) < 0.5 ? " nol" : ""}">${son(v)}</td>`;
		let body = "";
		rows.forEach((q, i) => {
			let tr = `<tr>
				<td class="td-c-nr">${i + 1}</td>
				<td class="td-c-sinf">${esc(q.sinf || "—")}</td>
				<td class="td-c-ism" title="${esc(q.ism)}">${esc(q.ism)}</td>`;
			hammasi.forEach((b) => {
				const x = qiymat(q, b);
				tr += katak(x.ostatka, "ost") + katak(x.tolangan, "tol");
			});
			body += tr + "</tr>";
		});
		if (!body) {
			const ustun = 3 + hammasi.length * 2;
			body = `<tr><td colspan="${ustun}" class="td-empty">Ничего не найдено</td></tr>`;
		}

		// ИТОГО — ko'rinayotgan (filtrlangan) qatorlar yig'indisi
		let foot = `<tr><td class="td-c-nr"></td><td class="td-c-sinf">ИТОГО</td>
			<td class="td-c-ism">${rows.length} ученик</td>`;
		hammasi.forEach((b) => {
			let ost = 0, tol = 0;
			rows.forEach((q) => {
				const x = qiymat(q, b);
				ost += x.ostatka || 0;
				tol += x.tolangan || 0;
			});
			foot += `<td class="ost">${son(ost)}</td><td>${son(tol)}</td>`;
		});
		foot += "</tr>";
		return { body, foot };
	}

	// Excel: ekranda ko'rinib turgan (barcha filtrlar qo'llangan) jadval —
	// server ustun filtrlarini xuddi shu mantiqda qayta qo'llaydi.
	function excelYukla() {
		const args = new URLSearchParams();
		args.set("sinflar", JSON.stringify(holat.sinflar));
		args.set("oylar", JSON.stringify(holat.oylar));
		args.set("yotoqxona", holat.yotoqxona);
		args.set("f_kol", JSON.stringify(holat.f_kol));
		if (holat.qidiruv) args.set("qidiruv", holat.qidiruv);
		if (holat.f_sinf) args.set("f_sinf", holat.f_sinf);
		if (holat.f_ism) args.set("f_ism", holat.f_ism);
		window.open("/api/method/target_zenit.target_zenit.page.tolov_dashboard.tolov_dashboard.excel?"
			+ args.toString());
	}

	// Matn filtri yozilayotganda butun sahifani qayta chizsak input fokusdan
	// chiqadi — shuning uchun faqat tbody/tfoot va hisoblagich yangilanadi.
	function qaytaChiz($input) {
		const rows = filtrlangan();
		const { body, foot } = tanaVaJami(rows);
		$joy.find(".td-jadval tbody").html(body);
		$joy.find(".td-jadval tfoot").html(foot);
		$joy.find(".td-soni").text(rows.length);
		if ($input) $input.focus();
	}

	function chiz() {
		const d = holat.data;
		$joy.empty();

		// ---- sarlavha va filtrlar ----
		const $bosh = $(`<div class="td-bosh">
			<div>
				<h1>Оплаты учеников</h1>
				<div class="td-sub">Начисление и оплата: форма, книга${d.yotoqxona ? ", общежитие" : ""} и по месяцам ·
					учеников: <b class="td-soni">${d.soni}</b></div>
			</div>
			<div class="td-spacer"></div>
			<label class="td-btn ${d.yotoqxona ? "faol" : ""}" style="display:flex;gap:6px;align-items:center"
				title="Показать столбцы общежития и только тех учеников, у кого есть оплата за общежитие">
				<input type="checkbox" class="td-yotoq" ${d.yotoqxona ? "checked" : ""}> Общежитие
				<span class="td-bosh-guruh">(${d.yotoqxona_soni})</span>
			</label>
			<div class="td-qidiruv"><input type="text" placeholder="🔍 Поиск: ученик / группа" value="${esc(holat.qidiruv)}"></div>
			<button class="td-btn td-excel" title="Скачать видимую (отфильтрованную) таблицу в Excel">📥 Excel</button>
		</div>`);
		$bosh.find(".td-excel").on("click", excelYukla);

		$bosh.find(".td-spacer").after(
			filtrMenyu({
				nom: "sinf", belgi: "👥 Группы",
				variantlar: d.sinflar.map((s) => ({ kalit: s, nom: s })),
				tanlangan: holat.sinflar,
				ozgardi: (v) => { holat.sinflar = v; yukla(); },
			}),
			filtrMenyu({
				nom: "oy", belgi: "📅 Месяцы",
				variantlar: d.mavjud_oylar.map((o) => ({
					kalit: o.kalit,
					nom: `${o.nom} ${o.yil}${o.kalit === d.joriy_oy ? " · текущий" : ""}`,
				})),
				tanlangan: holat.oylar,
				ozgardi: (v) => { holat.oylar = v; yukla(); },
			})
		);
		$bosh.find(".td-yotoq").on("change", function () {
			holat.yotoqxona = this.checked ? 1 : 0;
			yukla();
		});
		$bosh.find(".td-qidiruv input").on("input", frappe.utils.debounce(function () {
			holat.qidiruv = $(this).val().toLowerCase();
			qaytaChiz($(this));
		}, 200));
		$joy.append($bosh);
		$(document).off("click.tdf").on("click.tdf", () => $(".td-f-menu").hide());

		// ---- plitkalar: jami ostatka / to'lovlar (server filtri bo'yicha umumiy) ----
		const oyOst = d.oylar.reduce((s, o) => s + d.jami.oylar[o.kalit].ostatka, 0);
		const oyTol = d.oylar.reduce((s, o) => s + d.jami.oylar[o.kalit].tolangan, 0);
		const jamiOst = d.jami.forma.ostatka + d.jami.kitob.ostatka + oyOst
			+ (d.yotoqxona ? d.jami.yotoqxona.ostatka : 0);
		$joy.append(`<div class="td-plitkalar">
			<div class="td-plitka"><div class="son qizil">${fmt(jamiOst)}</div><div class="nom">Общий остаток (сум)</div></div>
			<div class="td-plitka"><div class="son qizil">${fmt(oyOst)}</div><div class="nom">Остаток по месяцам</div></div>
			<div class="td-plitka"><div class="son">${fmt(oyTol)}</div><div class="nom">Оплачено по месяцам</div></div>
			<div class="td-plitka"><div class="son qizil">${fmt(d.jami.forma.ostatka)}</div><div class="nom">Форма остаток</div></div>
			<div class="td-plitka"><div class="son qizil">${fmt(d.jami.kitob.ostatka)}</div><div class="nom">Книга остаток</div></div>
			${d.yotoqxona ? `<div class="td-plitka"><div class="son qizil">${fmt(d.jami.yotoqxona.ostatka)}</div><div class="nom">Общежитие остаток</div></div>` : ""}
		</div>`);

		// ---- jadval sarlavhasi ----
		// Har bir blok (forma / kitob / yotoqxona / oy) ikki ustun: остатка + оплата
		const { bloklar, oyBloklar } = bloklarRoyxati();
		const hammasi = bloklar.concat(oyBloklar);

		let th = `<tr><th class="td-c-nr">№</th><th class="td-c-sinf">Группа</th><th class="td-c-ism">Ученик</th>`;
		hammasi.forEach((b) => {
			th += `<th class="ost-bosh${b.oy ? " oy-bosh" : ""}">${esc(b.nom)} остатка</th>`;
			th += `<th${b.oy ? ' class="oy-bosh"' : ""}>${esc(b.nom)}</th>`;
		});
		th += "</tr>";

		// ---- ustun filtrlari qatori ----
		const sel = (fkalit, bor, yoq) => {
			const v = holat.f_kol[fkalit] || "";
			return `<select data-fk="${esc(fkalit)}">
				<option value="">Все</option>
				<option value="bor" ${v === "bor" ? "selected" : ""}>${bor}</option>
				<option value="yoq" ${v === "yoq" ? "selected" : ""}>${yoq}</option>
			</select>`;
		};
		let fr = `<tr class="td-filtr">
			<th class="td-c-nr"></th>
			<th class="td-c-sinf"><input type="text" data-f="sinf" placeholder="🔍 Группа…" value="${esc(holat.f_sinf)}"></th>
			<th class="td-c-ism"><input type="text" data-f="ism" placeholder="🔍 Ученик…" value="${esc(holat.f_ism)}"></th>`;
		hammasi.forEach((b) => {
			fr += `<th>${sel(b.kalit + "|ost", "Есть долг", "Нет долга")}</th>`;
			fr += `<th>${sel(b.kalit + "|tol", "Оплатившие", "Не оплатившие")}</th>`;
		});
		fr += "</tr>";

		const rows = filtrlangan();
		const { body, foot } = tanaVaJami(rows);
		$joy.append(`<div class="td-orab"><table class="td-jadval">
			<thead>${th}${fr}</thead><tbody>${body}</tbody><tfoot>${foot}</tfoot></table></div>`);
		$joy.find(".td-soni").text(rows.length);
		$joy.append(`<div class="td-sub td-izoh" style="margin-top:8px">
			«Остатка» — начислено минус оплачено (красным). Месяцы берутся из начислений:
			по умолчанию текущий месяц и следующие; в фильтре можно выбрать любые прошлые месяцы.
			Фильтры под заголовком действуют на каждый столбец: «Есть долг / Нет долга» по остатку,
			«Оплатившие / Не оплатившие» по оплате; строка ИТОГО пересчитывается по отфильтрованным.
			Форма и книга считаются по позициям счёта (Forma / Kitob) пропорционально.
		</div>`);

		// ---- filtr hodisalari ----
		$joy.find(".td-filtr input[data-f]").on("input", frappe.utils.debounce(function () {
			holat[$(this).data("f") === "sinf" ? "f_sinf" : "f_ism"] = $(this).val();
			qaytaChiz($(this));
		}, 200));
		$joy.find(".td-filtr select[data-fk]").on("change", function () {
			holat.f_kol[$(this).data("fk")] = $(this).val();
			$(this).toggleClass("faol", !!$(this).val());
			qaytaChiz();
		});
		$joy.find(".td-filtr select[data-fk]").each(function () {
			$(this).toggleClass("faol", !!(holat.f_kol[$(this).data("fk")] || ""));
		});

		page.clear_inner_toolbar();
		page.add_inner_button("📥 Excel", excelYukla);
		page.add_inner_button("↻ Обновить", () => yukla());
		balandlikOlchash();
	}

	yukla();
};
