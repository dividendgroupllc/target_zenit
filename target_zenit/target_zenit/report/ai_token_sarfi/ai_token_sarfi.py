# Copyright (c) 2026, Target Zenit
"""AI Token Sarfi — sotuv telefoniyasining kunlik Gemini sarfi.

Manba: «AI Sarf» doctype (har muvaffaqiyatli so'rov bitta yozuv,
`telefoniya/stt.py::_sarf_yoz`). Moodle'dagi aisarf.php sahifasining
Frappe'dagi egizagi — savol bitta: «qaysi kuni qancha token va pul ketdi?»

Narx TAXMINIY: 2026 tarifi (gemini-3.8-flash: kirish $0.75/M, chiqish —
fikrlash bilan birga — $3.75/M). Google 2027-01-01 dan tariflarni 2x
oshiradi — o'sha kundan keyingi sarf avtomatik 2 ga ko'paytiriladi.
"""

from __future__ import annotations

import datetime

import frappe
from frappe import _

# Model tariflari: $ / 1M token. Ro'yxatda yo'q model — 3.8-flash tarifida
# (hammasi bitta oilada; farq arzimas, hisob esa baribir taxminiy).
NARXLAR = {
	"gemini-3.8-flash": (0.75, 3.75),
	"gemini-3.5-flash-lite": (0.30, 2.50),
}
STANDART = (0.75, 3.75)
NARX_2X_DAN = datetime.date(2027, 1, 1)


def execute(filters=None):
	filters = filters or {}
	shart = ""
	qiymat = {}
	if filters.get("from_date"):
		shart += " AND DATE(creation) >= %(from_date)s"
		qiymat["from_date"] = filters["from_date"]
	if filters.get("to_date"):
		shart += " AND DATE(creation) <= %(to_date)s"
		qiymat["to_date"] = filters["to_date"]

	qatorlar = frappe.db.sql(
		f"""
		SELECT DATE(creation) AS kun, model,
		       COUNT(*) AS sorovlar,
		       COUNT(DISTINCT qongiroq) AS qongiroqlar,
		       SUM(audio_sek) AS audio_sek,
		       SUM(kirish) AS kirish, SUM(chiqish) AS chiqish,
		       SUM(fikrlash) AS fikrlash, SUM(jami) AS jami
		FROM `tabAI Sarf`
		WHERE 1=1 {shart}
		GROUP BY DATE(creation), model
		ORDER BY kun DESC
		""",
		qiymat, as_dict=True,
	)

	# Kun bo'yicha yig'ish (model kesimi narxni to'g'ri hisoblash uchun kerak edi)
	kunlar: dict = {}
	for q in qatorlar:
		k = kunlar.setdefault(q.kun, {
			"kun": q.kun, "sorovlar": 0, "qongiroqlar": 0, "audio_daq": 0.0,
			"kirish": 0, "chiqish": 0, "fikrlash": 0, "jami": 0, "narx": 0.0,
		})
		k["sorovlar"] += q.sorovlar
		k["qongiroqlar"] += q.qongiroqlar
		k["audio_daq"] += (q.audio_sek or 0) / 60
		k["kirish"] += q.kirish or 0
		k["chiqish"] += q.chiqish or 0
		k["fikrlash"] += q.fikrlash or 0
		k["jami"] += q.jami or 0
		kirish_n, chiqish_n = NARXLAR.get(q.model, STANDART)
		koef = 2.0 if q.kun >= NARX_2X_DAN else 1.0
		k["narx"] += ((q.kirish or 0) / 1e6 * kirish_n
			+ ((q.chiqish or 0) + (q.fikrlash or 0)) / 1e6 * chiqish_n) * koef

	data = []
	for k in kunlar.values():
		k["audio_daq"] = round(k["audio_daq"], 1)
		k["narx"] = round(k["narx"], 3)
		data.append(k)

	columns = [
		{"fieldname": "kun", "label": _("Kun"), "fieldtype": "Date", "width": 110},
		{"fieldname": "qongiroqlar", "label": _("Qo'ng'iroqlar"), "fieldtype": "Int", "width": 115},
		{"fieldname": "sorovlar", "label": _("So'rovlar"), "fieldtype": "Int", "width": 95},
		{"fieldname": "audio_daq", "label": _("Audio (daq)"), "fieldtype": "Float",
			"precision": 1, "width": 100},
		{"fieldname": "kirish", "label": _("Kirish"), "fieldtype": "Int", "width": 110},
		{"fieldname": "chiqish", "label": _("Chiqish"), "fieldtype": "Int", "width": 100},
		{"fieldname": "fikrlash", "label": _("Fikrlash"), "fieldtype": "Int", "width": 100},
		{"fieldname": "jami", "label": _("Jami token"), "fieldtype": "Int", "width": 120},
		{"fieldname": "narx", "label": _("~Narx $"), "fieldtype": "Float",
			"precision": 3, "width": 90},
	]
	return columns, data
