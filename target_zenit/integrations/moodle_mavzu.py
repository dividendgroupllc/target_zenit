# Copyright (c) 2026, Target Zenit
"""Frappe -> Moodle mavzu (KTP) push'i — UZILGAN (2026-12-08).

Foydalanuvchi qarori: «Frappe dars rejasini hech qachon yuklamaydi, hamma
rejani Moodle orqali o'qituvchining o'zi yuklaydi». KTP endi to'liq Moodle'da:

  * kiritish/yuklash — `local_targetzenit/reja.php` (o'qituvchi o'zi);
  * saqlash — o'sha `local_targetzenit_mavzu` jadvali;
  * darsga biriktirish — `mavzu::biriktir`, jadval o'zgarganda Moodle'ning
    o'zi qayta chaqiradi (slot_build / slot_rebuild_now vazifalarida).

Moodle tomonida `local_targetzenit_push_mavzular` web-funksiyasi ham
o'chirilgan — bu yerdan yuborishning texnik iloji ham yo'q. To'liq
arxitektura: Moodle plaginidagi KTP_OQITUVCHI_ARXITEKTURA.md.

Bu fayl faqat eski chaqiruvlarga tushunarli javob berish uchun qoldi
(masalan brauzer keshida qolgan eski sahifadagi «Moodle'ga yuborish»
tugmasi). `Oquv Reja` doctype'ining taqdiri — alohida qaror.
"""

from __future__ import annotations

import frappe

UZILGAN_XABAR = (
	"KTP push'i uzilgan (2026-12-08): o'quv rejani endi o'qituvchining o'zi "
	"Moodle'dagi «O'quv rejam (KTP)» sahifasida kiritadi/yuklaydi. "
	"Frappe'dan reja yuborilmaydi."
)


@frappe.whitelist()
def push_now(academic_year: str | None = None, fan: str | None = None) -> dict:
	"""Eski UI tugmasi uchun tushunarli javob — yuborish yo'q."""
	frappe.only_for(("System Manager", "Zavuch", "Academics User", "Education Manager"))
	return {"holat": "uzilgan", "xabar": UZILGAN_XABAR}
