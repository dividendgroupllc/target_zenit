# Copyright (c) 2026, Target Zenit
"""O'qituvchilar ro'yxati — faol o'qituvchilar va ularning FAOL jadvaldagi
yuklamasi: qaysi fanlardan, qaysi sinflarga dars o'tadi, haftasiga necha soat.

Manba — jonli baza:
  * Instructor (status=Active) — o'qituvchilar ro'yxati; custom_vakant=1
    bo'lganlar haqiqiy odam emas, bo'sh o'rin (VAKANT) belgisi;
  * Jadval Yozuvi (Faol Jadval Versiyasi, joylanmagan emas) — har yozuv bitta
    haftalik dars: fan (Course), guruh va `sinflar` (guruhning sinf tarkibi
    snapshoti — blok/daraja guruhlarida bir nechta sinf, vergul bilan).

Soat = faol versiyadagi haftalik dars soni (har dars 40 daq, maktab shunday
sanaydi — Excel'dagi «Erdullaeva 40 soat» bilan bir xil o'lchov).

Panel FAQAT KO'RSATKICH — hech narsa yozmaydi. Ruxsat: o'quvchilar ro'yxati
bilan bir xil — Page rollari bo'sh = barcha desk foydalanuvchilariga ochiq.
"""
from __future__ import annotations

import re

import frappe
from frappe import _

SAHIFA = "oqituvchilar-royxati"

KUN_TARTIB = ["Dushanba", "Seshanba", "Chorshanba", "Payshanba", "Juma", "Shanba"]
KUN_QISQA = {
	"Dushanba": "Du", "Seshanba": "Se", "Chorshanba": "Cho",
	"Payshanba": "Pa", "Juma": "Ju", "Shanba": "Sha",
}

# "10 A(full)" -> (10, "A..."); raqamsiz nomlar (Pre school) eng boshiga
SINF_RE = re.compile(r"^(\d{1,2})\s*(.*)")


def _ruxsat_tekshir():
	"""Page rollari bo'sh bo'lsa — hamma kiradi (Page.is_permitted bilan bir xil)."""
	if frappe.session.user in ("Guest", None, ""):
		frappe.throw(_("Ruxsat yo'q"), frappe.PermissionError)
	rollar = frappe.get_all(
		"Has Role", filters={"parent": SAHIFA, "parenttype": "Page"}, pluck="role"
	)
	if rollar and not set(rollar) & set(frappe.get_roles()):
		frappe.throw(_("Ruxsat yo'q"), frappe.PermissionError)


def _sinf_kalit(nom: str):
	m = SINF_RE.match(nom or "")
	if m:
		return (1, int(m.group(1)), m.group(2))
	return (0, 0, nom or "")


@frappe.whitelist()
def get_data():
	_ruxsat_tekshir()

	versiya = frappe.db.get_value("Jadval Versiyasi", {"holat": "Faol"}, "name")

	oqituvchilar = frappe.get_all(
		"Instructor",
		filters={"status": "Active"},
		fields=["name", "instructor_name", "employee", "custom_vakant", "custom_haftalik_norma"],
		order_by="instructor_name",
		limit_page_length=0,
	)

	darslar = []
	if versiya:
		filters = {"versiya": versiya}
		# prod'da migrate kechiksa ustun hali bo'lmasligi mumkin — himoya
		if frappe.db.has_column("Jadval Yozuvi", "joylanmagan"):
			filters["joylanmagan"] = 0
		darslar = frappe.get_all(
			"Jadval Yozuvi",
			filters=filters,
			fields=["oqituvchi", "fan", "sinflar", "guruh_nomi", "kun"],
			limit_page_length=0,
		)

	# ---- o'qituvchi bo'yicha yig'ish ----
	agg = {}  # oqituvchi -> {soat, fanlar{fan:soat}, sinflar set, kunlar{kun:soat}}
	for d in darslar:
		if not d.oqituvchi:
			continue
		a = agg.setdefault(d.oqituvchi, {"soat": 0, "fanlar": {}, "sinflar": set(), "kunlar": {}})
		a["soat"] += 1
		if d.fan:
			a["fanlar"][d.fan] = a["fanlar"].get(d.fan, 0) + 1
		if d.kun:
			a["kunlar"][d.kun] = a["kunlar"].get(d.kun, 0) + 1
		for sinf in (d.sinflar or d.guruh_nomi or "").split(","):
			sinf = sinf.strip()
			if sinf:
				a["sinflar"].add(sinf)

	qatorlar = []
	jami_soat = vakant_soat = darsi_yoq = 0
	for o in oqituvchilar:
		a = agg.get(o.name, {"soat": 0, "fanlar": {}, "sinflar": set(), "kunlar": {}})
		fanlar = sorted(a["fanlar"].items(), key=lambda f: (-f[1], f[0]))
		sinflar = sorted(a["sinflar"], key=_sinf_kalit)
		kunlar = [
			{"kun": KUN_QISQA[k], "soat": a["kunlar"][k]}
			for k in KUN_TARTIB
			if a["kunlar"].get(k)
		]
		jami_soat += a["soat"]
		if o.custom_vakant:
			vakant_soat += a["soat"]
		elif not a["soat"]:
			darsi_yoq += 1
		qatorlar.append({
			"name": o.name,
			"ism": o.instructor_name or o.name,
			"employee": o.employee,
			"vakant": o.custom_vakant or 0,
			"norma": o.custom_haftalik_norma or 0,
			"soat": a["soat"],
			"fanlar": [{"fan": f, "soat": s} for f, s in fanlar],
			"sinflar": sinflar,
			"kunlar": kunlar,
		})
	qatorlar.sort(key=lambda q: (-q["soat"], q["ism"]))

	return {
		"versiya": versiya,
		"qatorlar": qatorlar,
		"kpi": {
			"oqituvchi": sum(1 for q in qatorlar if not q["vakant"]),
			"vakant": sum(1 for q in qatorlar if q["vakant"]),
			"jami_soat": jami_soat,
			"vakant_soat": vakant_soat,
			"darsi_yoq": darsi_yoq,
		},
	}
