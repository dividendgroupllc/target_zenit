# Copyright (c) 2026, Target Zenit
# DAVOMAT SABAB -> MOODLE (direktor turniket tahlili uchun).
#
# Yo'qlamada zavuch qo'ygan sabab (Ruxsat olgan/Kasal/Xizmatda/Sababsiz +
# tushuntirish) Moodle'dagi `local_targetzenit_sabab` jadvaliga uzatiladi —
# direktorning oylik tahlil sahifasi (turniket_tahlil.php) shundan o'qiydi.
#
# SEMANTIKA — KUN BO'YICHA TO'LIQ ALMASHTIRISH: har o'zgarishda o'sha KUNNING
# BARCHA qaydlari yuboriladi, Moodle kunni tozalab qayta yozadi. Shu tufayli
# o'chirish ham o'z-o'zidan sinxron bo'ladi (bo'sh ro'yxat = kun toza) va
# qayta yuborish har doim xavfsiz (dublikat bo'lmaydi).
from __future__ import annotations

import frappe
from frappe.utils import add_days, cint, getdate, nowdate

from target_zenit.integrations.moodle import _call, _settings


def _yoqilganmi() -> bool:
	# Turniket oilasining umumiy kaliti bilan boshqariladi (sync_turniket):
	# kirdi-chiqdi Moodle'ga ketar ekan, sabablari ham ketishi tabiiy.
	s = _settings()
	return bool(cint(s.enabled) and cint(s.get("sync_turniket")))


def on_sabab_change(doc, method=None):
	"""Davomat Sabab yozildi / o'zgardi / O'CHIRILDI -> kun Moodle'ga (navbatda)."""
	if not _yoqilganmi():
		return
	frappe.enqueue(
		"target_zenit.integrations.moodle_sabab.push_kun",
		queue="short", timeout=120, enqueue_after_commit=True,
		job_name=f"moodle_sabab:{doc.sana}",
		sana=str(doc.sana),
	)


def push_kun(sana):
	"""Bitta kunning BARCHA sabab qaydlarini uzatadi (bo'sh bo'lsa ham —
	bo'sh ro'yxat Moodle'da kunni tozalaydi)."""
	rows = frappe.get_all(
		"Davomat Sabab", filters={"sana": str(sana)},
		fields=["xodim", "sabab", "tushuntirish"],
		limit_page_length=0, ignore_permissions=True,
	)
	return _call("local_targetzenit_push_sabab", {
		"sana": str(sana),
		"rows": [{
			"useridnumber": r.xodim,
			"sabab": r.sabab,
			"tushuntirish": r.tushuntirish or "",
		} for r in rows],
	})


def daily_sync():
	"""ZAXIRA (kunlik): oxirgi 40 kunni qayta tekislash.

	Asosiy yo'l — o'zgarish zahoti (doc_events). Bu cron Moodle o'chiq
	turganda o'tkazib yuborilganlarni oladi. Qaydi bor kunlar + oxirgi 3 kun
	(faqat-o'chirish holati ham tekislansin) yuboriladi."""
	if not _yoqilganmi():
		return
	bugun = getdate(nowdate())
	sanalar = {str(r.sana) for r in frappe.get_all(
		"Davomat Sabab",
		filters={"sana": [">=", add_days(bugun, -40)]},
		fields=["sana"], limit_page_length=0, ignore_permissions=True,
	)}
	for k in range(0, 3):
		sanalar.add(str(add_days(bugun, -k)))
	for s in sorted(sanalar):
		try:
			push_kun(s)
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Moodle sabab sinxroni")
			return  # Moodle o'chiq bo'lsa qolganlarini ham urinib o'tirmaymiz
