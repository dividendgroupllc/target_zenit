// O'quvchilar ro'yxati — FAQAT shartnoma qilingan faol o'quvchilar (maktabda
// faqat shartnomalilar o'qishadi). Tepadagi guruh kartalari KO'P TANLOVLI:
// 2-3 tasini bosib birga ko'rish mumkin (filtr avto qo'llanadi), «Umumiy»
// hammasini qaytaradi. Har ustunda filtr: o'quvchi/ota-ona/telefon.
// «Excel» tugmasi filtrlangan ro'yxatni har sinf alohida varaq qilib beradi
// (Google Sheets'dagi kabi — o'qituvchilarga berish uchun). Faqat ko'rsatkich.
// Manba: target_zenit...oquvchilar_royxati.get_data / .excel

frappe.pages["oquvchilar-royxati"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: "O'quvchilar ro'yxati",
		single_column: true,
	});
	$(wrapper).addClass("or-full");

	const METOD = "target_zenit.target_zenit.page.oquvchilar_royxati.oquvchilar_royxati";

	const holat = {
		data: null,
		// ustun filtrlari (mijoz tomonda ishlaydi); guruhlar — bir nechtasi birdan
		f_guruhlar: [],
		f_ism: "",
		f_ota: "",
		f_tel: "",
	};

	const $joy = $('<div class="or-wrap"></div>').appendTo(page.main);
	const esc = (s) => frappe.utils.escape_html(String(s == null ? "" : s));
	// telefonni solishtirish uchun faqat raqamlarini olamiz (93-555-11-44 = 935551144)
	const raqamlar = (s) => String(s || "").replace(/\D/g, "");

	function yukla() {
		frappe.call({
			method: METOD + ".get_data",
			freeze: true,
			freeze_message: "Yuklanmoqda…",
			callback: (r) => {
				if (!r.message) return;
				holat.data = r.message;
				chiz();
			},
		});
	}

	// ---- filtrlangan qatorlar (server tomondagi _filtrla bilan bir xil mantiq) ----
	function filtrlangan() {
		let rows = holat.data.faol;
		if (holat.f_guruhlar.length) {
			rows = rows.filter((s) => holat.f_guruhlar.includes(s.custom_sinf_guruh));
		}
		const ism = holat.f_ism.toLowerCase();
		if (ism) rows = rows.filter((s) => (s.student_name || "").toLowerCase().includes(ism));
		const ota = holat.f_ota.toLowerCase();
		if (ota) rows = rows.filter((s) =>
			s.ota_onalar.some((o) => (o.ism || "").toLowerCase().includes(ota)));
		const tel = raqamlar(holat.f_tel);
		if (tel) rows = rows.filter((s) =>
			s.telefonlar.some((t) => raqamlar(t).includes(tel)));
		return rows;
	}

	// ---- Excel: filtrlangan ro'yxat, har sinf alohida varaq ----
	function excelYukla() {
		const args = new URLSearchParams();
		args.set("guruhlar", JSON.stringify(holat.f_guruhlar));
		if (holat.f_ism) args.set("ism", holat.f_ism);
		if (holat.f_ota) args.set("ota", holat.f_ota);
		if (holat.f_tel) args.set("tel", holat.f_tel);
		window.open("/api/method/" + METOD + ".excel?" + args.toString());
	}

	// ---- guruh ko'p tanlovli filtr menyusi (ustun sarlavhasida) ----
	function guruhMenyu() {
		const d = holat.data;
		const n = holat.f_guruhlar.length;
		const $f = $(`<div class="or-f">
			<button class="or-f-btn ${n ? "faol" : ""}">${n ? n + " ta guruh" : "Barchasi"} ▾</button>
			<div class="or-f-menu" style="display:none">
				<div class="or-f-list">${d.guruhlar.map((g) => `<label>
					<input type="checkbox" value="${esc(g.nom)}" ${holat.f_guruhlar.includes(g.nom) ? "checked" : ""}>
					<span>${esc(g.nom)} <span class="or-f-son">${g.soni}</span></span></label>`).join("")}</div>
				<div class="or-f-foot">
					<button class="or-f-toza">✕ Tozalash</button>
					<button class="or-f-ok">Qo'llash</button>
				</div>
			</div></div>`);
		const $btn = $f.find(".or-f-btn"), $menu = $f.find(".or-f-menu");
		$btn.on("click", (e) => { e.stopPropagation(); $menu.toggle(); });
		$menu.on("click", (e) => e.stopPropagation());
		$menu.find(".or-f-ok").on("click", () => {
			holat.f_guruhlar = $menu.find("input:checked").map((i, el) => el.value).get();
			chiz();
		});
		$menu.find(".or-f-toza").on("click", () => { holat.f_guruhlar = []; chiz(); });
		return $f;
	}

	function badge(s) {
		return s.yangi ? ' <span class="or-badge yangi">Yangi</span>' : "";
	}

	function jadval(qatorlar, guruhKorinsin) {
		// --- sarlavha ---
		let th = `<tr><th class="or-c-nr">№</th><th>O'quvchi</th>`;
		if (guruhKorinsin) th += `<th>Sinf (guruh)</th>`;
		th += `<th>Ota-ona</th><th>Telefon</th></tr>`;

		// --- ustun filtrlari qatori (sarlavha ostida yopishqoq) ---
		let fr = `<tr class="or-filtr"><th class="or-c-nr"></th>
			<th><input type="text" data-f="ism" placeholder="🔍 Ism…" value="${esc(holat.f_ism)}"></th>`;
		if (guruhKorinsin) fr += `<th class="or-f-guruh"></th>`;
		fr += `<th><input type="text" data-f="ota" placeholder="🔍 Ota-ona…" value="${esc(holat.f_ota)}"></th>
			<th><input type="text" data-f="tel" placeholder="🔍 Raqam…" value="${esc(holat.f_tel)}"></th></tr>`;

		// --- qatorlar ---
		let rows = "";
		qatorlar.forEach((s, i) => {
			const ota = s.ota_onalar.map((o) =>
				`<div class="or-ota">${esc(o.ism)}${o.kimligi ? ` <span class="or-kimligi">(${esc(o.kimligi)})</span>` : ""}</div>`
			).join("") || "—";
			const tel = s.telefonlar.map((t) => `<div class="or-tel">${esc(t)}</div>`).join("") || "—";
			rows += `<tr>
				<td class="or-c-nr">${i + 1}</td>
				<td class="or-c-ism"><a href="/app/student/${encodeURIComponent(s.name)}"
					title="${esc(s.name)}">${esc(s.student_name)}</a>${badge(s)}</td>
				${guruhKorinsin ? `<td class="or-c-guruh">${esc(s.custom_sinf_guruh || "—")}</td>` : ""}
				<td class="or-c-ota">${ota}</td>
				<td class="or-c-tel">${tel}</td>
			</tr>`;
		});
		const ustun = guruhKorinsin ? 5 : 4;
		if (!rows) rows = `<tr><td colspan="${ustun}" class="or-empty">Hech kim topilmadi</td></tr>`;
		return `<table class="or-jadval"><thead>${th}${fr}</thead><tbody>${rows}</tbody></table>`;
	}

	// Guruh kartasi bosilganda: tanlovga qo'shadi/chiqaradi (filtr avto qo'llanadi)
	function guruhToggle(nom) {
		const i = holat.f_guruhlar.indexOf(nom);
		if (i === -1) holat.f_guruhlar.push(nom);
		else holat.f_guruhlar.splice(i, 1);
		chiz();
	}

	function chiz() {
		const d = holat.data;
		const qatorlar = filtrlangan();
		// bitta guruh tanlanganda guruh ustuni ortiqcha (sheetsdagi varaq kabi)
		const guruhKorinsin = holat.f_guruhlar.length !== 1;
		$joy.empty();

		// ---- sarlavha ----
		const $bosh = $(`<div class="or-bosh">
			<div>
				<h1>O'quvchilar ro'yxati</h1>
				<div class="or-sub">Shartnoma qilingan faol o'quvchilar ·
					ko'rinayotgan: <b class="or-soni">${qatorlar.length}</b> / ${d.kpi.faol}</div>
			</div>
			<div class="or-spacer"></div>
			<button class="or-excel" title="Filtrlangan ro'yxatni Excel qilib yuklab olish — har sinf alohida varaqda">📥 Excel</button>
		</div>`);
		$bosh.find(".or-excel").on("click", excelYukla);
		$joy.append($bosh);

		// ---- KPI kartalar ----
		const kpi = [
			{ son: d.kpi.faol, nom: "Faol o'quvchilar (shartnomali)", rang: "" },
			{ son: d.kpi.guruh_soni, nom: "Sinf guruhlari", rang: "" },
			{ son: d.kpi.yangi, nom: `Yangi (${d.yangi_kun} kun)`, rang: "yashil" },
		];
		$joy.append(`<div class="or-plitkalar">${kpi.map((k) =>
			`<div class="or-plitka"><div class="son ${k.rang}">${k.son}</div><div class="nom">${k.nom}</div></div>`
		).join("")}</div>`);

		// ---- guruh kartalari — KO'P TANLOVLI (bosib qo'shasiz/chiqarasiz) ----
		const $tablar = $(`<div class="or-tablar"></div>`);
		$tablar.append(
			$(`<button class="or-tab ${holat.f_guruhlar.length ? "" : "faol"}"
				title="Hamma guruhlar">Umumiy <span class="or-tab-son">${d.kpi.faol}</span></button>`)
				.on("click", () => { holat.f_guruhlar = []; chiz(); })
		);
		d.guruhlar.forEach((g) => {
			const tanlangan = holat.f_guruhlar.includes(g.nom);
			$tablar.append(
				$(`<button class="or-tab ${tanlangan ? "faol" : ""}"
					title="${tanlangan ? "Tanlovdan chiqarish" : "Tanlovga qo'shish"}">${tanlangan ? "✓ " : ""}${esc(g.nom)}
					${g.format ? `<span class="or-format ${g.format.toLowerCase()}">${g.format}</span>` : ""}
					<span class="or-tab-son">${g.soni}</span></button>`)
					.on("click", () => guruhToggle(g.nom))
			);
		});
		$joy.append($tablar);

		// ---- jadval ----
		$joy.append(`<div class="or-orab">${jadval(qatorlar, guruhKorinsin)}</div>`);
		$joy.append(`<div class="or-sub or-izoh">
			Ro'yxat jonli: yangi o'quvchi «Shartnoma qilindi» belgisi bilan kiritilsa shu yerda
			o'zi paydo bo'ladi. «Yangi» belgisi — oxirgi ${d.yangi_kun} kunda kelganlar.
			Guruh kartalarini bosib bir nechtasini birga tanlash mumkin («Umumiy» — hammasi).
			«📥 Excel» hozirgi filtrdagi o'quvchilarni har sinf alohida varaq qilib yuklab beradi.
			Ota-ona ma'lumoti o'quvchi kartochkasidagi Guardian bo'limidan olinadi.
		</div>`);

		// ---- filtr hodisalari ----
		$joy.find(".or-f-guruh").append(guruhMenyu());
		$(document).off("click.orf").on("click.orf", () => $(".or-f-menu").hide());
		const KALIT = { ism: "f_ism", ota: "f_ota", tel: "f_tel" };
		$joy.find(".or-filtr input[data-f]").on("input",
			frappe.utils.debounce(function () {
				holat[KALIT[$(this).data("f")]] = $(this).val();
				qaytaChiz($(this));
			}, 200));

		page.clear_inner_toolbar();
		page.add_inner_button("📥 Excel", excelYukla);
		page.add_inner_button("↻ Yangilash", () => yukla());
	}

	// Matn filtri yozilayotganda butun sahifani qayta chizsak input fokusdan
	// chiqadi — shuning uchun faqat tbody va hisoblagich yangilanadi.
	function qaytaChiz($input) {
		const qatorlar = filtrlangan();
		const guruhKorinsin = holat.f_guruhlar.length !== 1;
		const $yangi = $(jadval(qatorlar, guruhKorinsin));
		$joy.find(".or-jadval tbody").replaceWith($yangi.find("tbody"));
		$joy.find(".or-soni").text(qatorlar.length);
		if ($input) $input.focus();
	}

	yukla();
};
