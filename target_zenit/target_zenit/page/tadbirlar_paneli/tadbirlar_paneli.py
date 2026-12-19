# Copyright (c) 2026, Target Zenit
"""Tadbirlar paneli — rahbariyat uchun tadbir xarajatlarining to'liq kesimi.

Savollar (CEO so'ragan): nechta tadbir bo'ldi, jami qancha xarajat, qanchasi
to'langan, qanchasi to'lanishi kerak, kelajakda bizni nima kutmoqda va davr
ichida sarf qanday taqsimlangan.

Panel FAQAT KO'RSATKICH — hech narsa yozmaydi. Manba: Tadbir hujjatining
saqlangan maydonlari (tolangan_summa/maktab_qarzi Kassa submit/cancel'da
avtomatik qayta hisoblanadi) + Tolov Sorovi (tasdiq navbati).
"""

import frappe
from frappe import _
from frappe.utils import add_days, flt, getdate, nowdate

OY_NOMLARI = [
	"Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun",
	"Iyul", "Avgust", "Sentabr", "Oktabr", "Noyabr", "Dekabr",
]

# Kelgusi tadbirlar ro'yxatida nechtasi ko'rsatiladi
KELGUSI_LIMIT = 10


def _ruxsat():
	if not frappe.has_permission("Tadbir", "read"):
		frappe.throw(_("Tadbirlar panelini ko'rishga ruxsat yo'q"), frappe.PermissionError)


def _davr(rejim, sana):
	"""Davr chegaralari + sarlavha. rejim: hafta | oy | yil."""
	kun = getdate(sana or nowdate())

	if rejim == "hafta":
		boshlanish = add_days(kun, -kun.weekday())
		tugash = add_days(boshlanish, 6)
		b_oy = OY_NOMLARI[boshlanish.month - 1][:3]
		t_oy = OY_NOMLARI[tugash.month - 1][:3]
		sarlavha = f"{boshlanish.day} {b_oy} — {tugash.day} {t_oy}"
	elif rejim == "yil":
		boshlanish = getdate(f"{kun.year}-01-01")
		tugash = getdate(f"{kun.year}-12-31")
		sarlavha = str(kun.year)
	else:
		rejim = "oy"
		boshlanish = getdate(f"{kun.year}-{kun.month:02d}-01")
		keyingi = getdate(f"{kun.year + 1}-01-01") if kun.month == 12 else getdate(
			f"{kun.year}-{kun.month + 1:02d}-01"
		)
		tugash = add_days(keyingi, -1)
		sarlavha = f"{OY_NOMLARI[kun.month - 1]} {kun.year}"

	return rejim, boshlanish, tugash, sarlavha


def _surish(rejim, sana, yonalish):
	"""Oldingi/keyingi davrga o'tish uchun yangi tayanch sana."""
	kun = getdate(sana or nowdate())
	if rejim == "hafta":
		return add_days(kun, 7 * yonalish)
	if rejim == "yil":
		return getdate(f"{kun.year + yonalish}-{kun.month:02d}-01")
	oy = kun.month + yonalish
	yil = kun.year + (oy - 1) // 12
	oy = (oy - 1) % 12 + 1
	return getdate(f"{yil}-{oy:02d}-01")


def _tadbirlar(boshlanish, tugash):
	# Bekor qilingan tadbirlar panelga kirmaydi: ular na xarajat, na qarz
	return frappe.get_all(
		"Tadbir",
		filters={"sana": ("between", [boshlanish, tugash]), "bekor_qilindi": 0},
		fields=[
			"name", "tadbir_nomi", "sana", "moliya_turi", "holat",
			"umumiy_summa", "tolangan_summa", "qoldiq_summa", "maktab_summasi",
			"maktab_qarzi", "ota_ona_summasi", "ota_ona_yigilgan", "ota_ona_holati",
			"tolov_sorovi",
		],
		order_by="sana asc, creation asc",
	)


def _hisobot_kesimi(tadbirlar):
	"""Har tadbirga yuklangan rasmlar soni — hisobot topshirilganini ko'rsatadi."""
	nomlar = [t["name"] for t in tadbirlar]
	if not nomlar:
		return
	sanoq = {}
	for r in frappe.get_all(
		"Tadbir Rasmi", filters={"parent": ("in", nomlar)}, fields=["parent", "name"]
	):
		sanoq[r.parent] = sanoq.get(r.parent, 0) + 1
	for t in tadbirlar:
		t["rasm_soni"] = sanoq.get(t["name"], 0)


def _sorov_holatlari(tadbirlar):
	"""Tadbirlarning ochiq to'lov so'rovlari: jami + har tadbir bo'yicha kesim.

	Har tadbirga so'rov holati yoziladi — KPI kartalari filtr bo'lib ishlashi
	va jadvalda «CEO tasdig'i» ustuni ko'rinishi uchun.
	"""
	natija = {"tasdiq_kutilmoqda": 0.0, "tasdiq_soni": 0, "navbatda": 0.0,
			  "navbat_soni": 0, "rad_soni": 0}
	nomlar = [t["name"] for t in tadbirlar]
	if not nomlar:
		return natija

	kesim = {}
	for s in frappe.get_all(
		"Tolov Sorovi",
		filters={
			"tadbir": ("in", nomlar),
			"holat": ("in", ["Navbatda", "Qisman", "Surildi"]),
		},
		fields=["name", "tadbir", "summa", "tolangan_summa", "tasdiq_holati", "holat"],
	):
		qolgan = max(flt(s.summa) - flt(s.tolangan_summa), 0.0)
		if qolgan <= 0.5:
			continue
		kesim[s.tadbir] = {
			"sorov": s.name,
			"sorov_tasdiq": s.tasdiq_holati,
			"sorov_holat": s.holat,
			"sorov_qolgan": qolgan,
		}
		if s.tasdiq_holati == "Tasdiqlandi":
			natija["navbatda"] += qolgan
			natija["navbat_soni"] += 1
		elif s.tasdiq_holati == "Kutilmoqda":
			natija["tasdiq_kutilmoqda"] += qolgan
			natija["tasdiq_soni"] += 1
		elif s.tasdiq_holati == "Rad etildi":
			natija["rad_soni"] += 1

	for t in tadbirlar:
		t.update(
			kesim.get(
				t["name"],
				{"sorov": None, "sorov_tasdiq": None, "sorov_holat": None, "sorov_qolgan": 0.0},
			)
		)
	return natija


def _dinamika(rejim, boshlanish, tugash, rows):
	"""Davr ichidagi taqsimot: yil -> oylar, oy/hafta -> kunlar (faqat tadbirli)."""
	bolimlar = {}

	for r in rows:
		kun = getdate(r["sana"])
		if rejim == "yil":
			kalit = f"{kun.year}-{kun.month:02d}"
			label = OY_NOMLARI[kun.month - 1][:3]
		else:
			kalit = str(kun)
			label = f"{kun.day} {OY_NOMLARI[kun.month - 1][:3]}"
		b = bolimlar.setdefault(
			kalit, {"kalit": kalit, "label": label, "reja": 0.0, "tolangan": 0.0, "soni": 0}
		)
		b["reja"] += flt(r["umumiy_summa"])
		b["tolangan"] += flt(r["tolangan_summa"])
		b["soni"] += 1

	# Yil rejimida bo'sh oylar ham ko'rinadi — trend uzilib qolmasin
	if rejim == "yil":
		yil = getdate(boshlanish).year
		for oy in range(1, 13):
			kalit = f"{yil}-{oy:02d}"
			bolimlar.setdefault(
				kalit,
				{"kalit": kalit, "label": OY_NOMLARI[oy - 1][:3],
				 "reja": 0.0, "tolangan": 0.0, "soni": 0},
			)

	return [bolimlar[k] for k in sorted(bolimlar)]


def _kelgusi(bugun):
	"""Bugundan keyingi tadbirlar — «bizni nima kutmoqda»."""
	rows = frappe.get_all(
		"Tadbir",
		filters={"sana": (">", bugun), "bekor_qilindi": 0},
		fields=["name", "tadbir_nomi", "sana", "umumiy_summa", "tolangan_summa",
				"maktab_qarzi", "ota_ona_summasi", "holat", "tolov_sorovi"],
		order_by="sana asc",
	)
	for r in rows:
		r["sana"] = str(r["sana"])
	return {
		"soni": len(rows),
		"umumiy": sum(flt(r["umumiy_summa"]) for r in rows),
		"qarz": sum(flt(r["maktab_qarzi"]) for r in rows),
		"royxat": rows[:KELGUSI_LIMIT],
	}


@frappe.whitelist()
def get_data(rejim="oy", sana=None, surish=0):
	"""Panel ma'lumoti. surish: -1 oldingi davr, +1 keyingi davr."""
	_ruxsat()

	surish = frappe.utils.cint(surish)
	if surish:
		sana = _surish(rejim, sana, surish)

	rejim, boshlanish, tugash, sarlavha = _davr(rejim, sana)
	bugun = getdate(nowdate())
	rows = _tadbirlar(boshlanish, tugash)
	sorovlar = _sorov_holatlari(rows)   # rows'ga so'rov holatini ham yozadi
	_hisobot_kesimi(rows)               # rows'ga rasm sonini yozadi

	jami = {
		"soni": len(rows),
		"umumiy": sum(flt(r["umumiy_summa"]) for r in rows),
		"tolangan": sum(flt(r["tolangan_summa"]) for r in rows),
		"qarz": sum(flt(r["maktab_qarzi"]) for r in rows),
		"maktab": sum(flt(r["maktab_summasi"]) for r in rows),
		"ota_ona": sum(flt(r["ota_ona_summasi"]) for r in rows),
		"ota_ona_yigilgan": sum(flt(r["ota_ona_yigilgan"]) for r in rows),
		"otgan": sum(1 for r in rows if getdate(r["sana"]) <= bugun),
		"kelgusi": sum(1 for r in rows if getdate(r["sana"]) > bugun),
		"yopilgan": sum(1 for r in rows if r["holat"] == "To'langan"),
		"rasmli": sum(1 for r in rows if r.get("rasm_soni")),
		# O'tib ketgan, lekin hisoboti (rasmi) yo'q tadbirlar — event manager qarzi
		"hisobotsiz": sum(
			1 for r in rows if getdate(r["sana"]) <= bugun and not r.get("rasm_soni")
		),
	}

	for r in rows:
		r["sana"] = str(r["sana"])
		r["otgan"] = 1 if getdate(r["sana"]) <= bugun else 0

	return {
		"rejim": rejim,
		"sana": str(getdate(sana or nowdate())),
		"boshlanish": str(boshlanish),
		"tugash": str(tugash),
		"sarlavha": sarlavha,
		"bugun": str(bugun),
		"jami": jami,
		"sorovlar": sorovlar,
		"dinamika": _dinamika(rejim, boshlanish, tugash, rows),
		"royxat": rows,
		"kelgusi": _kelgusi(bugun),
		"valyuta": "UZS",
	}
