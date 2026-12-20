# Copyright (c) 2026, Target Zenit
"""Ovoz yozuvini ESHITISH ruxsati — qo'ng'iroqni KO'RISH ruxsatidan alohida.

Nega alohida: qo'ng'iroq metadatasi, transkript va AI tahlili ko'pchilikka
kerak (menejer, sotuv nazorati, investor, rahbariyat) — ularsiz panellar
ishlamaydi. Ovozning o'zi esa shaxsiy ma'lumot: ota-onaning jonli ovozi,
to'lov qiyinchiliklari, oiladagi holat. Shu sababli audio faqat ADMINISTRATOR
(va unga tenglashtirilgan `AUDIO_ROL` egalari) uchun ochiladi.

MUHIM: bu modul tahlil qoidalariga TEGMAYDI. Transkript, AI xulosa, taklif va
shikoyat, hisobot raqamlari — hammasi avvalgidek hisoblanadi va ko'rinadi;
faqat audio oqimi va pleer yopiladi.

Qamrov: System Manager, investor, CEO, Direktor, Operator va sotuv rollari —
hech biri yetarli emas. Faqat `Administrator` foydalanuvchisi yoki aniq
biriktirilgan "Yozuv Eshituvchi" roli.
"""

import frappe
from frappe import _

# Administratordan tashqari audio ochiladigan YAGONA rol. Hech kimga avtomatik
# berilmaydi — administrator uni qo'lda biriktiradi (Role Profile emas, User).
AUDIO_ROL = "Yozuv Eshituvchi"


def eshitishi_mumkinmi(user: str | None = None) -> bool:
	user = user or frappe.session.user
	if user == "Administrator":
		return True
	# Guest hech qachon.
	if user == "Guest":
		return False
	return AUDIO_ROL in frappe.get_roles(user)


def tekshir(user: str | None = None) -> None:
	"""Ruxsat bo'lmasa so'rovni to'xtatadi (HTTP 403)."""
	if not eshitishi_mumkinmi(user):
		frappe.throw(
			_("Ovoz yozuvini faqat administrator eshita oladi. Tahlil va transkript ochiq."),
			frappe.PermissionError,
		)


@frappe.whitelist()
def audio_ruxsati() -> int:
	"""Frontend uchun: pleerni chizish kerakmi."""
	return 1 if eshitishi_mumkinmi() else 0


def bootinfo(bootinfo=None) -> None:
	"""`frappe.boot.telefoniya_audio` — desk JS pleerni shu bayroq bo'yicha chizadi.

	Bayroq faqat UI uchun: haqiqiy himoya `api.stream_recording` ichida.
	"""
	try:
		(bootinfo if bootinfo is not None else frappe.local.boot)["telefoniya_audio"] = (
			1 if eshitishi_mumkinmi() else 0
		)
	except Exception:
		# Boot hech qachon yiqilmasligi kerak — yomon holatda audio YOPIQ qoladi.
		pass
