// O'quvchilar ro'yxati — Google Sheets'dagi «Umumiy + sinf varaqlari»ning
// jonli o'rnini bosuvchi sahifa. Varaqlar (tablar): Umumiy, har bir sinf
// guruhi, Guruhsiz, Ketganlar. Panel FAQAT KO'RSATKICH — hech narsa yozmaydi.
// Manba: target_zenit...oquvchilar_royxati.get_data

frappe.pages["oquvchilar-royxati"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: "O'quvchilar ro'yxati",
		single_column: true,
	});
	$(wrapper).addClass("or-full");

	const holat = {
		data: null,
		tab: "umumiy", // umumiy | guruh:<nom> | guruhsiz | ketganlar
		qidiruv: "",
	};

	const $joy = $('<div class="or-wrap"></div>').appendTo(page.main);
	const esc = (s) => frappe.utils.escape_html(String(s == null ? "" : s));
	const sana = (s) => (s ? frappe.datetime.str_to_user(s) : "—");

	function yukla() {
		frappe.call({
			method: "target_zenit.target_zenit.page.oquvchilar_royxati.oquvchilar_royxati.get_data",
			freeze: true,
			freeze_message: "Yuklanmoqda…",
			callback: (r) => {
				if (!r.message) return;
				holat.data = r.message;
				chiz();
			},
		});
	}

	// Qidiruv — serverga bormaydi, qatorlar data-q bo'yicha yashirinadi
	function filtrla() {
		const q = (holat.qidiruv || "").toLowerCase();
		let korinadi = 0;
		$joy.find("tbody tr").each(function () {
			const mos = !q || String($(this).data("q") || "").includes(q);
			$(this).toggle(mos);
			if (mos) {
				korinadi += 1;
				$(this).find("td.or-c-nr").text(korinadi);
			}
		});
		$joy.find(".or-soni").text(korinadi);
	}

	function badge(s) {
		let b = "";
		if (s.yangi) b += ' <span class="or-badge yangi">Yangi</span>';
		return b;
	}

	// Bitta o'quvchi qatori uchun qidiruv indeksi
	function qidiruvMatn(s) {
		return [s.student_name, s.custom_sinf_guruh, s.custom_payer_name,
			s.custom_payer_phone, s.custom_contract_no]
			.map((v) => v || "").join(" ").toLowerCase();
	}

	function ismKatak(s) {
		return `<td class="or-c-ism"><a href="/app/student/${encodeURIComponent(s.name)}"
			title="${esc(s.name)}">${esc(s.student_name)}</a>${badge(s)}</td>`;
	}

	// ---- jadval: faol o'quvchilar (umumiy / bitta guruh / guruhsiz) ----
	function faolJadval(qatorlar, guruhKorinsin) {
		let th = `<tr><th class="or-c-nr">№</th><th>O'quvchi</th>`;
		if (guruhKorinsin) th += `<th>Sinf (guruh)</th>`;
		th += `<th>To'lovchi</th><th>Telefon</th><th>Shartnoma №</th>
			<th>Shartnoma sanasi</th><th>Tarif</th><th>Holat</th></tr>`;

		let rows = "";
		qatorlar.forEach((s, i) => {
			rows += `<tr data-q="${esc(qidiruvMatn(s))}">
				<td class="or-c-nr">${i + 1}</td>
				${ismKatak(s)}
				${guruhKorinsin ? `<td class="or-c-guruh">${esc(s.custom_sinf_guruh || "—")}</td>` : ""}
				<td>${esc(s.custom_payer_name || "—")}</td>
				<td class="or-c-tel">${esc(s.custom_payer_phone || "—")}</td>
				<td>${esc(s.custom_contract_no || "—")}</td>
				<td>${sana(s.custom_contract_date)}</td>
				<td>${esc(s.custom_tariff || "—")}</td>
				<td>${esc(s.custom_student_holat || "—")}</td>
			</tr>`;
		});
		if (!rows) rows = `<tr><td colspan="9" class="or-empty">O'quvchi yo'q</td></tr>`;
		return `<table class="or-jadval"><thead>${th}</thead><tbody>${rows}</tbody></table>`;
	}

	// ---- jadval: ketganlar ----
	function ketganJadval(qatorlar) {
		const th = `<tr><th class="or-c-nr">№</th><th>O'quvchi</th><th>Sinf (oxirgi guruh)</th>
			<th>Ketgan sana</th><th>Sabab</th><th>To'lovchi</th><th>Telefon</th></tr>`;
		let rows = "";
		qatorlar.forEach((s, i) => {
			rows += `<tr data-q="${esc(qidiruvMatn(s))}">
				<td class="or-c-nr">${i + 1}</td>
				${ismKatak(s)}
				<td class="or-c-guruh">${esc(s.custom_sinf_guruh || "—")}</td>
				<td>${sana(s.ketgan_sana)}${s.sana_taxminiy ? ' <span class="or-sub" title="Ketgan sanasi kiritilmagan — oxirgi oʼzgartirish sanasi">≈</span>' : ""}</td>
				<td class="or-c-sabab" title="${esc(s.reason_for_leaving || "")}">${esc(s.reason_for_leaving || "—")}</td>
				<td>${esc(s.custom_payer_name || "—")}</td>
				<td class="or-c-tel">${esc(s.custom_payer_phone || "—")}</td>
			</tr>`;
		});
		if (!rows) rows = `<tr><td colspan="7" class="or-empty">Ketganlar yo'q</td></tr>`;
		return `<table class="or-jadval"><thead>${th}</thead><tbody>${rows}</tbody></table>`;
	}

	function tabMazmun() {
		const d = holat.data;
		if (holat.tab === "ketganlar") return ketganJadval(d.ketganlar);
		if (holat.tab === "guruhsiz") {
			const guruhNomlari = new Set(d.guruhlar.map((g) => g.nom));
			return faolJadval(d.faol.filter((s) => !guruhNomlari.has(s.custom_sinf_guruh)), true);
		}
		if (holat.tab.startsWith("guruh:")) {
			const nom = holat.tab.slice(6);
			return faolJadval(d.faol.filter((s) => s.custom_sinf_guruh === nom), false);
		}
		return faolJadval(d.faol, true); // umumiy
	}

	function tabSoni() {
		const d = holat.data;
		if (holat.tab === "ketganlar") return d.ketganlar.length;
		if (holat.tab === "guruhsiz") return d.kpi.guruhsiz;
		if (holat.tab.startsWith("guruh:")) {
			const g = d.guruhlar.find((g) => g.nom === holat.tab.slice(6));
			return g ? g.soni : 0;
		}
		return d.kpi.faol;
	}

	function tanla(tab) {
		holat.tab = tab;
		chiz();
	}

	function chiz() {
		const d = holat.data;
		$joy.empty();

		// ---- sarlavha + qidiruv ----
		$joy.append(`<div class="or-bosh">
			<div>
				<h1>O'quvchilar ro'yxati</h1>
				<div class="or-sub">Sinf guruhlari bo'yicha jonli ro'yxat ·
					ko'rinayotgan: <b class="or-soni">${tabSoni()}</b></div>
			</div>
			<div class="or-spacer"></div>
			<div class="or-qidiruv"><input type="text"
				placeholder="🔍 O'quvchi / to'lovchi / telefon / shartnoma №" value="${esc(holat.qidiruv)}"></div>
		</div>`);
		$joy.find(".or-qidiruv input").on("input", function () {
			holat.qidiruv = $(this).val().toLowerCase();
			filtrla();
		});

		// ---- KPI kartalar (bosilsa — tegishli varaqqa o'tadi) ----
		const kpi = [
			{ tab: "umumiy", son: d.kpi.faol, nom: "Faol o'quvchilar", rang: "" },
			{ tab: "umumiy", son: d.kpi.guruh_soni, nom: "Sinf guruhlari", rang: "" },
			{ tab: "umumiy", son: d.kpi.yangi, nom: `Yangi (${d.yangi_kun} kun)`, rang: "yashil" },
			{ tab: "guruhsiz", son: d.kpi.guruhsiz, nom: "Guruhsiz", rang: d.kpi.guruhsiz ? "sariq" : "" },
			{ tab: "ketganlar", son: d.kpi.ketgan_30, nom: `Ketgan (${d.ketgan_kun} kun)`, rang: d.kpi.ketgan_30 ? "qizil" : "" },
			{ tab: "ketganlar", son: d.kpi.ketgan_jami, nom: "Ketganlar jami", rang: "" },
		];
		const $kpi = $(`<div class="or-plitkalar"></div>`).append(kpi.map((k) =>
			$(`<div class="or-plitka" role="button">
				<div class="son ${k.rang}">${k.son}</div><div class="nom">${k.nom}</div>
			</div>`).on("click", () => tanla(k.tab))
		));
		$joy.append($kpi);

		// ---- varaqlar (tablar) — sheetsdagi pastki varaqlar kabi ----
		const tablar = [{ kalit: "umumiy", nom: "Umumiy", soni: d.kpi.faol }]
			.concat(d.guruhlar.map((g) => ({
				kalit: "guruh:" + g.nom, nom: g.nom, soni: g.soni, format: g.format,
			})));
		if (d.kpi.guruhsiz) tablar.push({ kalit: "guruhsiz", nom: "Guruhsiz", soni: d.kpi.guruhsiz, ogoh: 1 });
		tablar.push({ kalit: "ketganlar", nom: "Ketganlar", soni: d.kpi.ketgan_jami, qizil: 1 });

		const $tablar = $(`<div class="or-tablar"></div>`).append(tablar.map((t) =>
			$(`<button class="or-tab ${holat.tab === t.kalit ? "faol" : ""} ${t.ogoh ? "ogoh" : ""} ${t.qizil ? "qizil" : ""}"
				title="${esc(t.nom)}">${esc(t.nom)}
				${t.format ? `<span class="or-format ${t.format.toLowerCase()}">${t.format}</span>` : ""}
				<span class="or-tab-son">${t.soni}</span></button>`)
				.on("click", () => tanla(t.kalit))
		));
		$joy.append($tablar);

		// ---- jadval ----
		$joy.append(`<div class="or-orab">${tabMazmun()}</div>`);
		$joy.append(`<div class="or-sub or-izoh">
			Ro'yxat jonli: yangi o'quvchi kiritilsa (Student + «Sinf (guruh)» maydoni) shu yerda
			o'zi paydo bo'ladi; o'quvchi o'chirilsa (enabled belgisi olinsa) «Ketganlar»ga tushadi.
			«Yangi» belgisi — oxirgi ${d.yangi_kun} kunda kelganlar. «Guruhsiz» — faol, lekin sinf
			guruhi biriktirilmaganlar: ularni o'quvchi kartochkasida «Sinf (guruh)» maydonidan biriktiring.
		</div>`);

		filtrla();
		page.clear_inner_toolbar();
		page.add_inner_button("↻ Yangilash", () => yukla());
	}

	yukla();
};
