// Prognoz — «Hisoblash» tugmasi va 12 oylik matritsa (fakt | prognoz ajratilgan).

frappe.ui.form.on("Prognoz", {
	onload(frm) {
		if (frm.doc.__islocal && !frm.doc.versiya_oyi) {
			frm.set_value("versiya_oyi", frappe.datetime.get_today().slice(0, 7));
		}
	},

	refresh(frm) {
		prognoz_matritsa(frm);
		if (!frm.doc.__islocal) {
			frm.add_custom_button(__("Hisoblash"), () => {
				frm.call("hisobla").then((r) => {
					frm.reload_doc();
					const m = r.message || {};
					frappe.show_alert({
						message: __("{0} modda to'ldirildi · ko'rinish {1}", [m.moddalar || 0, m.korinish || ""]),
						indicator: "green",
					});
				});
			});
			frm.add_custom_button(__("Budjet paneli"), () => {
				frappe.set_route("budjet-paneli");
			});
		}
	},
});

function prognoz_matritsa(frm) {
	const joy = frm.get_field("matritsa_html");
	if (!joy || !joy.$wrapper) return;
	const qatorlar = frm.doc.qatorlar || [];
	if (!qatorlar.length) {
		joy.$wrapper.html('<div class="text-muted">«Hisoblash» tugmasini bosing — fakt va limitlardan to\'ldiriladi</div>');
		return;
	}
	const OYLAR = ["Sen", "Okt", "Noy", "Dek", "Yan", "Fev", "Mar", "Apr", "May", "Iyun", "Iyul", "Avg"];
	const faktSoni = parseInt((frm.doc.korinish || "0+12").split("+")[0], 10) || 0;
	const mln = (v) => {
		const n = (v || 0) / 1e6;
		return Math.abs(n) < 0.05 ? "·" : n.toLocaleString("ru-RU", { maximumFractionDigits: 1 });
	};
	const esc = frappe.utils.escape_html;
	let h = `<div style="overflow-x:auto"><table class="table table-bordered" style="font-size:12px;white-space:nowrap">
		<thead><tr><th>Modda</th>${OYLAR.map((o, i) =>
			`<th style="text-align:right${i < faktSoni ? ";background:var(--subtle-fg)" : ""}">${o}${i < faktSoni ? " ✓" : ""}</th>`).join("")}
		<th style="text-align:right">Prognoz</th><th style="text-align:right">Budjet</th><th style="text-align:right">Farq</th></tr></thead><tbody>`;
	const sec = (nom, rows) => {
		if (!rows.length) return;
		h += `<tr><td colspan="16" style="font-weight:700;background:var(--subtle-fg)">${nom}</td></tr>`;
		rows.forEach((q) => {
			h += `<tr><td>${esc(q.nomi || q.katalog || "")}</td>`;
			for (let i = 1; i <= 12; i++) {
				h += `<td style="text-align:right;font-variant-numeric:tabular-nums${i <= faktSoni ? ";background:var(--subtle-fg)" : ""}">${mln(q[`oy_${String(i).padStart(2, "0")}`])}</td>`;
			}
			const farq = q.farq || 0;
			h += `<td style="text-align:right;font-weight:600">${mln(q.yillik_prognoz)}</td>
				<td style="text-align:right">${mln(q.limit_jami)}</td>
				<td style="text-align:right;color:${farq > 0.05e6 ? "var(--red-600,#b42318)" : "var(--text-muted)"}">${mln(farq)}</td></tr>`;
		});
	};
	sec("TUSHUM", qatorlar.filter((q) => q.turi === "Tushum"));
	sec("CHIQIM", qatorlar.filter((q) => q.turi === "Chiqim"));
	h += `</tbody></table></div>
	<div class="text-muted" style="font-size:12px">mln so'm · kulrang ✓ ustunlar — FAKT (Kassa'dan, tahrirlanmaydi) · qolganlari prognoz, qator formasida tahrirlanadi · «·» = 0</div>`;
	joy.$wrapper.html(h);
}
