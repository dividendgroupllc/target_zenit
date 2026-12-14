# Copyright (c) 2026, Target Zenit
"""Xodim kartochkasidan Moodle tizim roli (CEO, direktor, psixolog...).

NEGA KERAK (2026-12-14 talabi: «men rollarni serverdan har doim o'zgartirib
yuborolmayman»). Shu paytgacha Moodle tizim roli IKKI yo'l bilan berilardi:

  1. serverda CLI — `php local/targetzenit/cli/murojaat_rol.php --ber=...`
     (SSH kerak, kundalik ish uchun yaroqsiz);
  2. Moodle Settings'dagi «Lavozim -> Moodle rol» xaritasi — LAVOZIM
     bo'yicha ishlaydi, ya'ni bitta odamga rol berish uchun uning
     lavozimini o'zgartirish kerak bo'lardi.

Natija prodda ko'rindi: `tzceo` roli Moodle'da yaratilgan-u, HECH KIMGA
berilmagan edi — CEO portalga kirsa bo'sh Moodle dashboardini ko'rardi.

Endi uchinchi, oddiy yo'l bor: Employee kartochkasidagi «Moodle tizim roli»
tanlovi. Saqlangan zahoti rol Moodle'ga uzatiladi (07:00 sinxronini kutish
shart emas).

QAMROV CHEGARASI: bu yerda faqat `rollar::BOSHQARILADIGAN` ro'yxatidagi
TIZIM rollari bor. Moodle tomonida push_roles faqat yuborilgan odamga va
faqat shu rollarga tegadi — o'qituvchilik, kursga yozilish va qo'lda
berilgan boshqa rollar daxlsiz qoladi.

Bog'liq: integrations/moodle.py (_rollar_qatorlari — lavozim xaritasi),
Moodle plagin classes/rollar.php.
"""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import cint

# Kartochkadagi KO'RINADIGAN nom -> Moodle rol shortname.
#
# Nega shortname emas, o'zbekcha nom turadi: tanlovni kadrlar xodimi
# qo'yadi, unga `tzkoordinator` hech narsa demaydi. Shortname shu yerda,
# bitta joyda, kodga yashiringan.
#
# «Rol berilmasin» — ATAYLAB alohida tanlov: bo'sh qoldirish «lavozim
# xaritasiga havola qil» degani, bu esa «rol kerak emas» degani. Ikkisi
# bir xil emas (xaritada lavozimi bor odamdan rolni qo'lda olish kerak
# bo'lishi mumkin).
ROLLAR = {
	"Direktor": "tzdirektor",
	"Zam direktor (zavuch)": "tzzam",
	"CEO": "tzceo",
	"O'quv koordinatori": "tzkoordinator",
	"Psixolog": "tzpsixolog",
	"Rol berilmasin": "",
}

MAYDON = "custom_moodle_rol"

CUSTOM_FIELDS = {
	"Employee": [
		{
			"fieldname": MAYDON,
			"label": "Moodle tizim roli",
			"fieldtype": "Select",
			"insert_after": "designation",
			# Birinchi qator BO'SH — sukut bo'yicha «lavozimdan».
			"options": "\n" + "\n".join(ROLLAR.keys()),
			"description": (
				"Moodle'dagi tizim roli. Bo'sh qoldirilsa — rol Moodle "
				"Settings'dagi «Lavozim -> Moodle rol» xaritasidan olinadi. "
				"Saqlangandan keyin Moodle'ga darhol uzatiladi."
			),
			"permlevel": 0,
		}
	]
}


def after_migrate():
	"""Har migrate'da maydon borligini tekshiradi (telefoniya/setup.py naqshi)."""
	create_custom_fields(CUSTOM_FIELDS, ignore_validate=True)


def shortname(tanlov) -> str:
	"""Kartochkadagi tanlov -> Moodle shortname. Noma'lum tanlov = rol yo'q."""
	return ROLLAR.get((tanlov or "").strip(), "")


def tanlangan(tanlov) -> bool:
	"""Kartochkada ATAYLAB tanlov qilinganmi (bo'sh = lavozim xaritasiga havola)."""
	return (tanlov or "").strip() in ROLLAR


# ------------------------------------------------------------------ darhol push

def on_employee_update(doc, method=None):
	"""Kartochkadagi rol o'zgarsa — Moodle'ga DARHOL.

	NEGA 07:00 sinxronini kutmaymiz: kadrlar xodimi rolni beradi va o'sha
	zahoti «ishladimi?» deb tekshiradi. Ertalabgacha kutish «ishlamadi»
	degan xulosaga olib keladi (2026-12-14 shikoyatining ildizi shu edi).

	NEGA `sync_roles` belgisiga BOG'LIQ EMAS: o'sha belgi LAVOZIM bo'yicha
	ommaviy sinxronni yoqadi (u hammaning rolini qayta hisoblaydi va
	xaritada yo'qlaridan oladi). Kartochkadagi tanlov esa BITTA odam
	haqida — uni yoqish uchun ommaviy sinxronni yoqish shart emas.
	"""
	if not doc.has_value_changed(MAYDON):
		return
	try:
		from target_zenit.integrations.moodle import _settings

		if not cint(_settings().enabled):
			return
	except Exception:
		return

	frappe.enqueue(
		"target_zenit.setup.moodle_rol.push_bitta",
		queue="short", timeout=120, enqueue_after_commit=True,
		job_name=f"moodle_rol:{doc.name}",
		employee=doc.name, tanlov=doc.get(MAYDON),
	)


def push_bitta(employee: str, tanlov=None):
	"""Bitta xodimning rolini Moodle'ga uzatadi va natijani kartochkaga yozadi.

	Moodle tomoni (push_roles) FAQAT shu idnumber'ga tegadi: tanlangan rolni
	beradi, boshqariladigan ortiqcha rollarini oladi. Odam Moodle'da topilmasa
	(akkaunt hali yaratilmagan) — xato emas, kartochkada shunday deb yoziladi.
	"""
	from target_zenit.integrations.moodle import MoodleError, _call

	if tanlov is None:
		tanlov = frappe.db.get_value("Employee", employee, MAYDON)
	rol = shortname(tanlov)

	# Nofaol xodimga rol bermaymiz (sinxrondagi qoida bilan bir xil).
	if frappe.db.get_value("Employee", employee, "status") != "Active":
		rol = ""

	try:
		res = _call("local_targetzenit_push_roles",
			{"rows": [{"idnumber": employee, "rol": rol}]})
	except MoodleError as e:
		frappe.log_error(f"{employee}: {e}", "Moodle rol push")
		_izoh(employee, f"Moodle roli uzatilmadi: {e}")
		return

	if cint(res.get("topilmadi")):
		_izoh(employee, "Moodle roli uzatilmadi: bu xodimning Moodle akkaunti "
			"topilmadi (xodim sinxroni hali o'tmagan).")
		return
	if cint(res.get("xato")):
		_izoh(employee, f"Moodle roli uzatilmadi (xato): {res.get('log') or ''}")
		return

	_izoh(employee, f"Moodle roli yangilandi: «{(tanlov or '').strip() or 'lavozimdan'}»"
		+ (f" ({rol})" if rol else " — boshqariladigan rollar olindi"))


def _izoh(employee: str, matn: str):
	"""Natija xodim kartochkasining lentasiga yoziladi — foydalanuvchi uni
	Moodle'ga kirmasdan ko'radi (fon jarayonida msgprint ko'rinmaydi)."""
	try:
		frappe.get_doc("Employee", employee).add_comment("Comment", matn)
		frappe.db.commit()
	except Exception:
		frappe.log_error(f"{employee}: {matn}", "Moodle rol izohi")
