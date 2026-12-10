# Copyright (c) 2026, Target Zenit
"""O'quvchilar ro'yxati — Google Sheets'dagi «Umumiy + sinf varaqlari»
jadvalining Frappe'dagi jonli o'rnini bosuvchi sahifa.

Tuzilish (sheets bilan bir xil):
  * «Umumiy» — barcha faol o'quvchilar bitta jadvalda;
  * har bir SINF guruhi (1 A(full) ... 11 B(hybrid), Pre school) — alohida
    varaq (tab), xuddi sheetsdagi «1 full», «11hybrid» kabi;
  * «Guruhsiz» — faol, lekin sinf guruhi biriktirilmaganlar (sheetsdagi
    «bazada yo'q» muammosining teskarisi — bular bazada bor, guruhda yo'q);
  * «Ketganlar» — enabled=0 qilinganlar, ketgan sanasi va sababi bilan.

Manba — jonli baza: yangi o'quvchi kiritilsa (Student + custom_sinf_guruh)
ro'yxatda o'zi paydo bo'ladi; o'chirilsa (enabled=0) «Ketganlar»ga tushadi.
Sinf a'zoligining yagona manbai — Student.custom_sinf_guruh maydoni
(student_group_sync shu maydonni Student Group a'zoligi bilan tenglab turadi).

Panel FAQAT KO'RSATKICH — hech narsa yozmaydi.

Ruxsat: sahifa (Page) rollari bo'sh — barcha desk foydalanuvchilariga ochiq
(foydalanuvchi talabi: hammaga ko'rish). Rol qo'shilsa, faqat o'sha rollarga
qoladi — tekshiruv Page.is_permitted bilan bir xil mantiqda.
"""
from __future__ import annotations

import re

import frappe
from frappe import _
from frappe.utils import add_days, getdate, nowdate

SAHIFA = "oquvchilar-royxati"

YANGI_KUN = 30  # shu oraliqda kelgan — «Yangi» belgisi
KETGAN_KUN = 30  # shu oraliqda ketgan — KPI kartadagi hisob

# "10 A(full)" -> (10, "A"); "Pre school" kabi nomlar raqamsiz — eng boshiga
GURUH_RE = re.compile(r"^(\d{1,2})\s*([A-Za-z]*)")


def _ruxsat_tekshir():
	"""Page rollari bo'sh bo'lsa — hamma kiradi (Page.is_permitted bilan bir xil)."""
	if frappe.session.user in ("Guest", None, ""):
		frappe.throw(_("Ruxsat yo'q"), frappe.PermissionError)
	rollar = frappe.get_all(
		"Has Role", filters={"parent": SAHIFA, "parenttype": "Page"}, pluck="role"
	)
	if rollar and not set(rollar) & set(frappe.get_roles()):
		frappe.throw(_("Ruxsat yo'q"), frappe.PermissionError)


def _guruh_kalit(nom: str):
	m = GURUH_RE.match(nom or "")
	if m:
		return (1, int(m.group(1)), m.group(2))
	return (0, 0, nom or "")


def _format(nom: str) -> str:
	past = (nom or "").lower()
	if "full" in past:
		return "Full"
	if "hybrid" in past:
		return "Hybrid"
	return ""


STUDENT_FIELDS = [
	"name",
	"student_name",
	"custom_sinf_guruh",
	"custom_payer_name",
	"custom_payer_phone",
	"custom_contract_no",
	"custom_contract_date",
	"custom_student_holat",
	"custom_tariff",
	"joining_date",
]


@frappe.whitelist()
def get_data():
	_ruxsat_tekshir()
	bugun = getdate(nowdate())
	yangi_chegara = add_days(bugun, -YANGI_KUN)
	ketgan_chegara = add_days(bugun, -KETGAN_KUN)

	# ---- sinf guruhlari (sheetsdagi varaqlar tartibida) ----
	guruhlar = frappe.get_all(
		"Student Group",
		filters={"custom_guruh_turi": "Sinf", "disabled": 0},
		pluck="name",
	)
	guruhlar.sort(key=_guruh_kalit)

	# ---- faol o'quvchilar ----
	faol = frappe.get_all(
		"Student",
		filters={"enabled": 1},
		fields=STUDENT_FIELDS,
		order_by="student_name",
		limit_page_length=0,
	)
	soni = {g: 0 for g in guruhlar}
	yangi_soni = guruhsiz_soni = 0
	for s in faol:
		s["yangi"] = 1 if (s.joining_date and getdate(s.joining_date) >= yangi_chegara) else 0
		yangi_soni += s["yangi"]
		g = s.custom_sinf_guruh
		if g in soni:
			soni[g] += 1
		else:
			# guruhi yo'q yoki nostandart (o'chirilgan guruhga ishora) — Guruhsizga
			s["custom_sinf_guruh"] = s.custom_sinf_guruh or ""
			guruhsiz_soni += 1

	# ---- ketganlar (enabled=0) ----
	ketganlar = frappe.get_all(
		"Student",
		filters={"enabled": 0},
		fields=STUDENT_FIELDS + ["date_of_leaving", "reason_for_leaving", "modified"],
		limit_page_length=0,
	)
	ketgan_30 = 0
	for s in ketganlar:
		# ketgan sanasi kiritilmagan bo'lsa — oxirgi o'zgartirish sanasi (taxminiy)
		s["ketgan_sana"] = str(s.date_of_leaving or getdate(s.modified))
		s["sana_taxminiy"] = 0 if s.date_of_leaving else 1
		if getdate(s["ketgan_sana"]) >= ketgan_chegara:
			ketgan_30 += 1
	ketganlar.sort(key=lambda s: s["ketgan_sana"], reverse=True)

	return {
		"guruhlar": [
			{"nom": g, "soni": soni[g], "format": _format(g)} for g in guruhlar
		],
		"faol": faol,
		"ketganlar": ketganlar,
		"kpi": {
			"faol": len(faol),
			"guruh_soni": len(guruhlar),
			"yangi": yangi_soni,
			"guruhsiz": guruhsiz_soni,
			"ketgan_30": ketgan_30,
			"ketgan_jami": len(ketganlar),
		},
		"yangi_kun": YANGI_KUN,
		"ketgan_kun": KETGAN_KUN,
	}
