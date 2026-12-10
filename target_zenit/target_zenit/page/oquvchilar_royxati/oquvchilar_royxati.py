# Copyright (c) 2026, Target Zenit
"""O'quvchilar ro'yxati — Google Sheets'dagi «Umumiy + sinf varaqlari»
jadvalining Frappe'dagi jonli o'rnini bosuvchi sahifa.

FAQAT SHARTNOMA QILINGAN faol o'quvchilar ko'rsatiladi
(enabled=1 + custom_shartnoma_qilindi=1) — maktabda faqat shartnoma qilgan
o'quvchilar o'qishadi (foydalanuvchi qarori, 2026-12-10; o'shanda Guruhsiz /
Ketganlar varaqlari ham olib tashlangan).

Har o'quvchi yonida OTA-ONA ma'lumoti (Student Guardian -> Guardian:
ism + kimligi + telefon) — custom_payer_name deyarli bo'sh (2/287), Guardian
esa to'liq (277/287). Telefon: ota-ona telefonlari, bo'lmasa
custom_payer_phone zaxira.

Tuzilish: «Umumiy» + har bir SINF guruhi varaq (tab) sifatida; ustun
filtrlari (jumladan bir nechta guruhni birdan tanlash) mijoz tomonda.

Manba — jonli baza: yangi o'quvchi shartnoma qilinishi bilan ro'yxatda
o'zi paydo bo'ladi. Sinf a'zoligining yagona manbai —
Student.custom_sinf_guruh (student_group_sync tenglab turadi).

Panel FAQAT KO'RSATKICH — hech narsa yozmaydi.

Ruxsat: sahifa (Page) rollari bo'sh — barcha desk foydalanuvchilariga ochiq.
Rol qo'shilsa, faqat o'sha rollarga qoladi (Page.is_permitted mantiqida).
"""
from __future__ import annotations

import re

import frappe
from frappe import _
from frappe.utils import add_days, getdate, nowdate

SAHIFA = "oquvchilar-royxati"

YANGI_KUN = 30  # shu oraliqda kelgan — «Yangi» belgisi

# "10 A(full)" -> (10, "A"); "Pre school" kabi nomlar raqamsiz — eng boshiga
GURUH_RE = re.compile(r"^(\d{1,2})\s*([A-Za-z]*)")

KIMLIGI = {
	"Father": "Ota",
	"Mother": "Ona",
	"Grandfather": "Bobo",
	"Grandmother": "Buvi",
	"Brother": "Aka",
	"Sister": "Opa",
	"Uncle": "Amaki/Tog'a",
	"Aunt": "Amma/Xola",
	"Others": "Boshqa",
}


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


def _ota_onalar(student_names: list[str]) -> dict[str, list[dict]]:
	"""Student -> [{ism, kimligi, tel}, ...] (Student Guardian -> Guardian)."""
	if not student_names:
		return {}
	rows = frappe.db.sql(
		"""
		SELECT sg.parent AS student, sg.relation,
		       g.guardian_name, g.mobile_number
		FROM `tabStudent Guardian` sg
		JOIN `tabGuardian` g ON g.name = sg.guardian
		WHERE sg.parent IN %(students)s
		ORDER BY sg.idx
		""",
		{"students": student_names},
		as_dict=True,
	)
	natija: dict[str, list[dict]] = {}
	for r in rows:
		natija.setdefault(r.student, []).append({
			"ism": r.guardian_name or "",
			"kimligi": KIMLIGI.get(r.relation, r.relation or ""),
			"tel": (r.mobile_number or "").strip(),
		})
	return natija


def _royxat():
	"""Sinf guruhlari (tartibli) + shartnoma qilingan faol o'quvchilar (boyitilgan)."""
	bugun = getdate(nowdate())
	yangi_chegara = add_days(bugun, -YANGI_KUN)

	guruhlar = frappe.get_all(
		"Student Group",
		filters={"custom_guruh_turi": "Sinf", "disabled": 0},
		pluck="name",
	)
	guruhlar.sort(key=_guruh_kalit)

	faol = frappe.get_all(
		"Student",
		filters={"enabled": 1, "custom_shartnoma_qilindi": 1},
		fields=[
			"name",
			"student_name",
			"custom_sinf_guruh",
			"custom_payer_phone",
			"joining_date",
		],
		order_by="student_name",
		limit_page_length=0,
	)

	ota_onalar = _ota_onalar([s.name for s in faol])
	for s in faol:
		s["yangi"] = 1 if (s.joining_date and getdate(s.joining_date) >= yangi_chegara) else 0
		s["ota_onalar"] = ota_onalar.get(s.name, [])
		# Telefon: ota-ona telefonlari; bo'lmasa to'lovchi telefoni zaxira
		tellar = [o["tel"] for o in s["ota_onalar"] if o["tel"]]
		if not tellar and s.custom_payer_phone:
			tellar = [s.custom_payer_phone]
		s["telefonlar"] = tellar
		s.pop("custom_payer_phone", None)
		if s.custom_sinf_guruh not in guruhlar:
			s["custom_sinf_guruh"] = s.custom_sinf_guruh or ""
	return guruhlar, faol


def _raqamlar(s: str) -> str:
	return re.sub(r"\D", "", s or "")


def _filtrla(faol, guruhlar=None, ism=None, ota=None, tel=None):
	"""Sahifadagi ustun filtrlarining server tomondagi aynan o'zi (Excel uchun)."""
	rows = faol
	if guruhlar:
		rows = [s for s in rows if s["custom_sinf_guruh"] in guruhlar]
	if ism:
		past = ism.lower()
		rows = [s for s in rows if past in (s["student_name"] or "").lower()]
	if ota:
		past = ota.lower()
		rows = [s for s in rows if any(past in (o["ism"] or "").lower() for o in s["ota_onalar"])]
	if tel:
		raqam = _raqamlar(tel)
		if raqam:
			rows = [s for s in rows if any(raqam in _raqamlar(t) for t in s["telefonlar"])]
	return rows


@frappe.whitelist()
def get_data():
	_ruxsat_tekshir()
	guruhlar, faol = _royxat()

	soni = dict.fromkeys(guruhlar, 0)
	for s in faol:
		if s.custom_sinf_guruh in soni:
			soni[s.custom_sinf_guruh] += 1

	return {
		"guruhlar": [
			{"nom": g, "soni": soni[g], "format": _format(g)} for g in guruhlar
		],
		"faol": faol,
		"kpi": {
			"faol": len(faol),
			"guruh_soni": len(guruhlar),
			"yangi": sum(s["yangi"] for s in faol),
		},
		"yangi_kun": YANGI_KUN,
	}


@frappe.whitelist()
def excel(guruhlar=None, ism=None, ota=None, tel=None):
	"""Filtrlangan ro'yxatni Excel qilib beradi — Google Sheets'dagi kabi HAR SINF
	ALOHIDA VARAQ (o'qituvchiga o'z sinfi ro'yxatini berish uchun).

	Chaqiruv: GET /api/method/...excel?guruhlar=["7 A(full)"]&ism=... (window.open).
	"""
	_ruxsat_tekshir()
	if isinstance(guruhlar, str):
		guruhlar = frappe.parse_json(guruhlar or "[]")

	hamma_guruhlar, faol = _royxat()
	rows = _filtrla(faol, guruhlar=guruhlar, ism=ism, ota=ota, tel=tel)

	# guruh -> o'quvchilar (sheetsdagi varaqlar tartibida)
	tartib = {g: i for i, g in enumerate(hamma_guruhlar)}
	boyicha: dict[str, list] = {}
	for s in rows:
		boyicha.setdefault(s["custom_sinf_guruh"] or "Guruhsiz", []).append(s)

	from io import BytesIO

	from openpyxl import Workbook
	from openpyxl.styles import Font

	wb = Workbook()
	wb.remove(wb.active)
	qalin = Font(bold=True)
	for guruh in sorted(boyicha, key=lambda g: tartib.get(g, 999)):
		# Excel varaq nomi: maks 31 belgi, []:*?/\ taqiqlangan
		varaq_nom = re.sub(r"[\[\]:*?/\\]", "", guruh)[:31] or "Royxat"
		ws = wb.create_sheet(varaq_nom)
		ws.append(["№", "O'quvchi", "Ota-ona", "Telefon", "Sinf (guruh)"])
		for cell in ws[1]:
			cell.font = qalin
		for i, s in enumerate(boyicha[guruh], start=1):
			ota_str = "; ".join(
				f"{o['ism']} ({o['kimligi']})" if o["kimligi"] else o["ism"]
				for o in s["ota_onalar"] if o["ism"]
			)
			ws.append([
				i, s["student_name"], ota_str,
				"; ".join(s["telefonlar"]), s["custom_sinf_guruh"],
			])
		# ustun kengliklari — o'qilishi qulay bo'lsin
		for ustun, eni in zip("ABCDE", (5, 36, 40, 26, 16), strict=True):
			ws.column_dimensions[ustun].width = eni

	if not wb.sheetnames:
		ws = wb.create_sheet("Royxat")
		ws.append(["Hech kim topilmadi"])

	buf = BytesIO()
	wb.save(buf)
	frappe.response["filename"] = f"Oquvchilar_royxati_{nowdate()}.xlsx"
	frappe.response["filecontent"] = buf.getvalue()
	frappe.response["type"] = "binary"
