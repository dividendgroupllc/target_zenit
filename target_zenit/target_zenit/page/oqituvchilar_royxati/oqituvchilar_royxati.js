// O'qituvchilar ro'yxati — faol o'qituvchilar: qaysi fandan, qaysi sinflarga
// dars o'tadi (FAOL jadval versiyasidan), haftasiga necha soat. Faqat ko'rsatkich.
// Manba: target_zenit...oqituvchilar_royxati.get_data

frappe.pages["oqituvchilar-royxati"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: "O'qituvchilar ro'yxati",
		single_column: true,
	});
	$(wrapper).addClass("oq-full");

	const holat = {
		data: null,
		tab: "hammasi", // hammasi | vakant | darsi_yoq
		qidiruv: "",
	};

	const $joy = $('<div class="oq-wrap"></div>').appendTo(page.main);
	const esc = (s) => frappe.utils.escape_html(String(s == null ? "" : s));

	function yukla() {
		frappe.call({
			method: "target_zenit.target_zenit.page.oqituvchilar_royxati.oqituvchilar_royxati.get_data",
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
				$(this).find("td.oq-c-nr").text(korinadi);
			}
		});
		$joy.find(".oq-soni").text(korinadi);
	}

	function tabQatorlar() {
		const d = holat.data;
		if (holat.tab === "vakant") return d.qatorlar.filter((q) => q.vakant);
		if (holat.tab === "darsi_yoq") return d.qatorlar.filter((q) => !q.vakant && !q.soat);
		return d.qatorlar;
	}

	function jadval(qatorlar) {
		const th = `<tr><th class="oq-c-nr">№</th><th>O'qituvchi</th>
			<th>Fanlari (haftalik soat)</th><th>Sinflari</th>
			<th class="oq-c-soat">Haftalik soat</th><th>Kunlar taqsimoti</th></tr>`;

		let rows = "";
		qatorlar.forEach((q, i) => {
			const fanlar = q.fanlar.map((f) =>
				`<span class="oq-chip fan">${esc(f.fan)} <b>×${f.soat}</b></span>`).join(" ") || "—";
			const sinflar = q.sinflar.map((s) =>
				`<span class="oq-chip sinf">${esc(s)}</span>`).join(" ") || "—";
			const kunlar = q.kunlar.map((k) =>
				`<span class="oq-kun">${esc(k.kun)} <b>${k.soat}</b></span>`).join(" ") || "—";
			const norma = q.norma ? ` <span class="oq-norma" title="Haftalik norma">/ ${q.norma}</span>` : "";
			const qidiruv = [q.ism, q.fanlar.map((f) => f.fan).join(" "),
				q.sinflar.join(" ")].join(" ").toLowerCase();
			rows += `<tr data-q="${esc(qidiruv)}">
				<td class="oq-c-nr">${i + 1}</td>
				<td class="oq-c-ism"><a href="/app/instructor/${encodeURIComponent(q.name)}"
					title="${esc(q.name)}">${esc(q.ism)}</a>
					${q.vakant ? '<span class="oq-badge vakant">Vakant</span>' : ""}
					${!q.vakant && !q.soat ? '<span class="oq-badge yoq">Darsi yo\'q</span>' : ""}</td>
				<td class="oq-c-fan">${fanlar}</td>
				<td class="oq-c-sinf">${sinflar}</td>
				<td class="oq-c-soat"><b>${q.soat}</b>${norma}</td>
				<td class="oq-c-kun">${kunlar}</td>
			</tr>`;
		});
		if (!rows) rows = `<tr><td colspan="6" class="oq-empty">Hech kim topilmadi</td></tr>`;
		return `<table class="oq-jadval"><thead>${th}</thead><tbody>${rows}</tbody></table>`;
	}

	function tanla(tab) {
		holat.tab = tab;
		chiz();
	}

	function chiz() {
		const d = holat.data;
		$joy.empty();

		// ---- sarlavha + qidiruv ----
		$joy.append(`<div class="oq-bosh">
			<div>
				<h1>O'qituvchilar ro'yxati</h1>
				<div class="oq-sub">Faol jadval${d.versiya ? ` («${esc(d.versiya)}»)` : " — FAOL VERSIYA YO'Q"} bo'yicha
					fan, sinf va soatlar · ko'rinayotgan: <b class="oq-soni">${tabQatorlar().length}</b></div>
			</div>
			<div class="oq-spacer"></div>
			<div class="oq-qidiruv"><input type="text"
				placeholder="🔍 O'qituvchi / fan / sinf" value="${esc(holat.qidiruv)}"></div>
		</div>`);
		$joy.find(".oq-qidiruv input").on("input", function () {
			holat.qidiruv = $(this).val().toLowerCase();
			filtrla();
		});

		// ---- KPI kartalar (bosilsa — tegishli varaqqa o'tadi) ----
		const kpi = [
			{ tab: "hammasi", son: d.kpi.oqituvchi, nom: "Faol o'qituvchilar", rang: "" },
			{ tab: "hammasi", son: d.kpi.jami_soat, nom: "Jami haftalik soat", rang: "" },
			{ tab: "vakant", son: d.kpi.vakant, nom: "Vakant o'rinlar", rang: d.kpi.vakant ? "qizil" : "" },
			{ tab: "vakant", son: d.kpi.vakant_soat, nom: "Vakant soatlar", rang: d.kpi.vakant_soat ? "qizil" : "" },
			{ tab: "darsi_yoq", son: d.kpi.darsi_yoq, nom: "Darsi yo'q", rang: d.kpi.darsi_yoq ? "sariq" : "" },
		];
		const $kpi = $(`<div class="oq-plitkalar"></div>`).append(kpi.map((k) =>
			$(`<div class="oq-plitka" role="button">
				<div class="son ${k.rang}">${k.son}</div><div class="nom">${k.nom}</div>
			</div>`).on("click", () => tanla(k.tab))
		));
		$joy.append($kpi);

		// ---- varaqlar ----
		const tablar = [
			{ kalit: "hammasi", nom: "Hammasi", soni: d.qatorlar.length },
			{ kalit: "vakant", nom: "Vakant", soni: d.kpi.vakant, qizil: 1 },
			{ kalit: "darsi_yoq", nom: "Darsi yo'q", soni: d.kpi.darsi_yoq, ogoh: 1 },
		];
		const $tablar = $(`<div class="oq-tablar"></div>`).append(tablar.map((t) =>
			$(`<button class="oq-tab ${holat.tab === t.kalit ? "faol" : ""} ${t.ogoh ? "ogoh" : ""} ${t.qizil ? "qizil" : ""}">
				${esc(t.nom)} <span class="oq-tab-son">${t.soni}</span></button>`)
				.on("click", () => tanla(t.kalit))
		));
		$joy.append($tablar);

		// ---- jadval ----
		$joy.append(`<div class="oq-orab">${jadval(tabQatorlar())}</div>`);
		$joy.append(`<div class="oq-sub oq-izoh">
			Ro'yxat jonli: fan/sinf/soatlar FAOL jadval versiyasidan olinadi — jadval tahrir qilinib
			e'lon qilinsa, bu yer ham o'zgaradi. Soat = haftadagi dars soni (har dars 40 daqiqa).
			«Vakant» — haqiqiy o'qituvchi yo'q, bo'sh o'rin; «Darsi yo'q» — faol, lekin jadvalda darsi
			yo'q o'qituvchi. Blok/daraja darslarida bitta dars bir nechta sinfga birga o'tiladi —
			sinflar ustunida hammasi ko'rinadi.
		</div>`);

		filtrla();
		page.clear_inner_toolbar();
		page.add_inner_button("↻ Yangilash", () => yukla());
	}

	yukla();
};
