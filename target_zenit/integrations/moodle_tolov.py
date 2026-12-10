# Copyright (c) 2026, Target Zenit
"""O'QUVCHI TO'LOV HISOBOTI -> MOODLE (ota-ona portalda ko'radi).

Ota-ona (farzand akkaunti bilan) Moodle portalida «To'lovlar» bo'limini
ochganda qarzdorlik panelidagi PDF hisobot BILAN AYNAN BIR XIL hujjatni
ko'rishi va PDF'ini yuklab olishi kerak (foydalanuvchi talabi, 2026-12-10).

QOIDA (hisobot.py bilan bir xil): bu modul HECH NARSA HISOBLAMAYDI —
hamma son `engine.plan_xulosa` / `engine.get_payments` dan, ko'rinish esa
o'sha `qarzdorlik_hisobot.html` shablonidan. Moodle'ga TAYYOR MAHSULOT
boradi: (1) sahifada ko'rsatiladigan HTML bo'lagi, (2) rasmiy PDF (bayt),
(3) o'zgarish hash'i. Moodle hech narsani qayta hisoblamaydi.

OQIM (turniket naqshi): to'lov/nachisleniya submit bo'lishi bilan o'sha
o'quvchiga DARHOL push (navbatda); har kuni 06:30 da to'liq sinxron —
o'zgarmaganlar hash bo'yicha tashlab ketiladi (PDF qayta chizilmaydi).
Moodle Frappe'ni HECH QACHON chaqirmaydi — token faqat Frappe tomonda.

Yoqish: Moodle Settings -> enabled + sync_tolov (default 0 — prodda
Moodle plagin deploy bo'lgach qo'lda yoqiladi; tartib buzilsa ham xavfsiz:
chaqiruv xato oladi va keyingi cron'da qayta uriniladi).
"""

from __future__ import annotations

import base64
import hashlib
import json
import re

import frappe
from frappe.utils import cint

from target_zenit.integrations.moodle import _call, _settings
from target_zenit.qarzdorlik import engine, hisobot

# Bitta WS chaqiruvdagi o'quvchilar soni. Har qatorda base64 PDF (~150-300KB)
# bor — 5 tadan oshirilsa POST hajmi va max_input emas, post_max_size
# chegarasiga yaqinlashish xavfi bor (JADVAL_BATCH saboqlari).
BATCH = 5

# Oxirgi yuborilgan holat hash'lari (redis). Kesh tozalansa — bir kecha
# hammasi qayta yuboriladi, xolos; noto'g'ri holat yuzaga kelmaydi.
CACHE_KALIT = "tz_moodle_tolov_hash"


def _yoqilganmi() -> bool:
	s = _settings()
	return bool(cint(s.enabled) and cint(s.get("sync_tolov")))


# ============================================================== ma'lumot
def _reja(student: str):
	"""O'quvchining FAOL to'lov rejasi (panel ham faqat faollar bilan ishlaydi)."""
	nomlar = frappe.get_all(
		"Tolov Rejasi",
		filters={"student": student, "holat": "Faol"},
		order_by="modified desc", pluck="name", limit=1,
	)
	return frappe.get_doc("Tolov Rejasi", nomlar[0]) if nomlar else None


def _malumot(student: str) -> dict | None:
	"""hisobot.malumot() bilan BIR XIL tuzilma, lekin Qarz Ishi'siz.

	Qarz Ishi faqat qarzdorlarda ochiladi; portalda esa QARZSIZ o'quvchi
	ham hisobotini ko'rishi kerak — shuning uchun to'g'ridan-to'g'ri
	rejadan boriladi. `case` o'rnida o'quvchi ID — hujjatda «Hujjat: …»
	qatori ma'noli bo'lib qoladi."""
	tr = _reja(student)
	if not tr:
		return None

	from target_zenit.target_zenit.page.qarzdorlik.qarzdorlik import _student_live

	jonli = _student_live([student]).get(student) or frappe._dict()
	oquvchi = {
		"ism": jonli.get("student_name") or student,
		"sinf": jonli.get("sinf") or "",
		"tolovchi": jonli.get("payer_name") or "",
		"telefon": jonli.get("payer_phone") or "",
		"id": student,
		"oquv_yili": tr.academic_year or "",
	}

	xulosa = engine.plan_xulosa(tr)
	davr = engine._plan_payment_window(tr)
	tolovlar = engine.get_payments(tr.customer, davr)
	hisobot._taqsimot_biriktir(tolovlar)
	tolovlar = sorted(tolovlar, key=lambda p: str(p["posting_date"]), reverse=True)

	kompaniya = frappe.db.get_value("Company", {}, "name") or "Target International School"
	return {
		"case": student,
		"oquvchi": oquvchi,
		"xulosa": xulosa,
		"oylar": xulosa["oylar"],
		"tolovlar": tolovlar,
		"davr": davr,
		"kompaniya": kompaniya,
		"sana": frappe.utils.nowdate(),
		# Ota-onaga ketadigan nusxada menejer ismi o'rinsiz — tizim nomi.
		"tayyorlagan": kompaniya,
	}


def _hash(d: dict) -> str:
	"""Mazmun hash'i. `sana`/`tayyorlagan` chiqariladi — hujjat sanasi har
	kuni o'zgaradi, mazmun esa o'zgarmagan bo'lishi mumkin."""
	toza = {k: v for k, v in d.items() if k not in ("sana", "tayyorlagan")}
	return hashlib.md5(
		json.dumps(toza, default=str, sort_keys=True).encode()
	).hexdigest()


# ============================================================ HTML / PDF
def _render(d: dict) -> str:
	return frappe.render_template(hisobot.SHABLON, {
		**d,
		"son": hisobot.son,
		"sana_f": hisobot.sana,
		"oy_nomi": hisobot.oy_nomi,
		"logo": hisobot.logo_uri(),
	})


def _css_scope(css: str, qobiq: str) -> str:
	"""Shablon CSS'ini `.tz-tolov-doc` ichiga qamaydi.

	Shablon mustaqil sahifa uchun yozilgan (`body { … }`, `* { … }`) —
	Moodle sahifasi ichida xom holicha ulansa BUTUN portalni qayta
	bo'yab yuboradi. Media-qoidalar shablonda yo'q, selektorlar oddiy —
	shuning uchun sodda prefikslash yetarli (murakkab CSS bo'lsa bu yerni
	qayta ko'rish kerak)."""
	chiqdi = []
	for blok in css.split("}"):
		if "{" not in blok:
			continue
		sel, tana = blok.split("{", 1)
		yangi_sel = []
		for s in sel.split(","):
			s = s.strip()
			if not s:
				continue
			if s in ("body", "html"):
				yangi_sel.append(qobiq)
			elif s == "*":
				yangi_sel.append(f"{qobiq} *")
			else:
				yangi_sel.append(f"{qobiq} {s}")
		chiqdi.append(", ".join(yangi_sel) + " {" + tana + "}")
	return "\n".join(chiqdi)


def _fragment(kontent: str) -> str:
	"""To'liq HTML hujjatdan Moodle sahifasiga qo'yiladigan bo'lak:
	qamalgan <style> + <body> ichi."""
	style = re.search(r"<style>([\s\S]*?)</style>", kontent)
	body = re.search(r"<body>([\s\S]*?)</body>", kontent)
	css = _css_scope(style.group(1), ".tz-tolov-doc") if style else ""
	return "<style>" + css + "</style>" + (body.group(1) if body else kontent)


def _row(student: str, d: dict) -> dict:
	kontent = _render(d)
	return {
		"idnumber": student,
		"html": _fragment(kontent),
		"pdf": base64.b64encode(hisobot._pdf_bayt(kontent)).decode(),
		"hash": _hash(d),
	}


# ================================================================= push
def push_student(student: str) -> str:
	"""Bitta o'quvchini DARHOL yuborish (hodisa hooklari shu orqali)."""
	if not _yoqilganmi():
		return "o'chiq"
	d = _malumot(student)
	if not d:
		return "reja yo'q"
	row = _row(student, d)
	_call("local_targetzenit_push_tolov", {"rows": [row]})
	frappe.cache().hset(CACHE_KALIT, student, row["hash"])
	return "yuborildi"


def push_all(majbur: int = 0) -> dict:
	"""Kunlik to'liq sinxron (06:30). O'zgarmaganlar hash bo'yicha o'tkazib
	yuboriladi — PDF chizish qimmat. `majbur=1` — hammasini qayta yuborish
	(masalan shablon o'zgarganda, konsoldan)."""
	if not _yoqilganmi():
		return {"holat": "o'chiq"}

	# Faol reja + faol (ketmagan) o'quvchi. Ketganning akkaunti Moodle'da
	# suspend bo'ladi — unga push behuda.
	studentlar = frappe.db.sql_list(
		"""SELECT DISTINCT tr.student
		     FROM `tabTolov Rejasi` tr
		     JOIN `tabStudent` st ON st.name = tr.student
		    WHERE tr.holat = 'Faol' AND st.enabled = 1"""
	)
	kesh = frappe.cache()
	natija = {"jami": len(studentlar), "yuborildi": 0, "otkazildi": 0, "xato": 0}
	partiya: list[dict] = []

	def _jonat():
		if not partiya:
			return
		_call("local_targetzenit_push_tolov", {"rows": list(partiya)})
		for r in partiya:
			kesh.hset(CACHE_KALIT, r["idnumber"], r["hash"])
		natija["yuborildi"] += len(partiya)
		partiya.clear()

	for student in studentlar:
		try:
			d = _malumot(student)
			if not d:
				natija["otkazildi"] += 1
				continue
			h = _hash(d)
			eski = kesh.hget(CACHE_KALIT, student)
			if not majbur and eski and str(eski) == h:
				natija["otkazildi"] += 1
				continue
			partiya.append(_row(student, d))
			if len(partiya) >= BATCH:
				_jonat()
		except Exception:
			# Bitta o'quvchidagi nuqson butun sinxronni to'xtatmasin.
			natija["xato"] += 1
			frappe.log_error(
				title=f"moodle_tolov: {student}",
				message=frappe.get_traceback(),
			)
	try:
		_jonat()
	except Exception:
		natija["xato"] += len(partiya)
		frappe.log_error(title="moodle_tolov: oxirgi partiya",
		                 message=frappe.get_traceback())
	return natija


# ======================================================= hodisa hooklari
def _customer_studentlari(customer: str) -> list[str]:
	if not customer:
		return []
	return frappe.get_all(
		"Tolov Rejasi",
		filters={"customer": customer, "holat": "Faol"},
		pluck="student",
	)


def _navbatga(studentlar) -> None:
	for student in set(filter(None, studentlar)):
		frappe.enqueue(
			"target_zenit.integrations.moodle_tolov.push_student",
			queue="long", timeout=300, enqueue_after_commit=True,
			# Bir tranzaksiyada bir necha hujjat submit bo'lsa ham bitta ish.
			job_name=f"moodle_tolov:{student}",
			student=student,
		)


def on_payment(doc, method=None):
	"""Payment Entry submit/cancel — o'quvchi to'lovi bo'lsa darhol yangilaymiz."""
	if not _yoqilganmi():
		return
	if (doc.get("party_type") or "") != "Customer":
		return
	_navbatga(_customer_studentlari(doc.get("party")))


def on_invoice(doc, method=None):
	"""Sales Invoice submit/cancel — nachisleniya o'zgardi."""
	if not _yoqilganmi():
		return
	_navbatga(_customer_studentlari(doc.get("customer")))


def on_journal_entry(doc, method=None):
	"""Journal Entry — buxgalter to'lovni provodka bilan yozgan holat."""
	if not _yoqilganmi():
		return
	mijozlar = {
		r.party for r in (doc.get("accounts") or [])
		if (r.get("party_type") or "") == "Customer" and r.get("party")
	}
	studentlar: list[str] = []
	for c in mijozlar:
		studentlar.extend(_customer_studentlari(c))
	_navbatga(studentlar)


def holat() -> dict:
	"""Konsol tekshiruvi: bench console'da tez holat ko'rish."""
	s = _settings()
	return {
		"enabled": cint(s.enabled),
		"sync_tolov": cint(s.get("sync_tolov")),
		"keshdagi": len(frappe.cache().hgetall(CACHE_KALIT) or {}),
	}
