// Virement — manba/maqsad moddalarning jonli holati (limit, band, fakt, mavjud).

frappe.ui.form.on("Virement", {
	onload(frm) {
		if (frm.doc.__islocal && !frm.doc.oy) {
			frm.set_value("oy", frappe.datetime.get_today().slice(0, 7));
		}
	},
	refresh(frm) {
		virement_holat(frm, "manba_modda", "manba_info");
		virement_holat(frm, "maqsad_modda", "maqsad_info");
	},
	oy(frm) {
		virement_holat(frm, "manba_modda", "manba_info");
		virement_holat(frm, "maqsad_modda", "maqsad_info");
	},
	manba_modda(frm) { virement_holat(frm, "manba_modda", "manba_info"); },
	maqsad_modda(frm) { virement_holat(frm, "maqsad_modda", "maqsad_info"); },
});

function virement_holat(frm, maydon, joy) {
	const field = frm.get_field(joy);
	if (!field || !field.$wrapper) return;
	const modda = frm.doc[maydon];
	if (!modda || !frm.doc.oy) {
		field.$wrapper.empty();
		return;
	}
	frappe.call({
		method: "target_zenit.target_zenit.api.budjet.modda_mavjud",
		args: { oy: frm.doc.oy, modda },
		callback(r) {
			const m = r.message || {};
			const mln = (v) => ((v || 0) / 1e6).toLocaleString("ru-RU", { maximumFractionDigits: 1 });
			field.$wrapper.html(
				m.bor
					? `<div style="font-size:12px;color:var(--text-muted);font-variant-numeric:tabular-nums">
						Limit <b>${mln(m.limit)}</b> · band ${mln(m.band)} · fakt ${mln(m.fakt)} ·
						<b style="color:${m.mavjud < 0 ? "var(--red-600,#b42318)" : "var(--green-600,#17632f)"}">mavjud ${mln(m.mavjud)} mln</b></div>`
					: `<div style="font-size:12px;color:var(--text-muted)">Bu oy uchun limit yo'q (yillik tasdiqlanmagan yoki modda yillikda yo'q)</div>`
			);
		},
	});
}
