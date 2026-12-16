# Copyright (c) 2026, Target Zenit
# Tadbir xarajat turlari — boshlang'ich ro'yxat (idempotent seed).
#
# Nega kerak: tadbir xarajatlari ko'pincha servis (ofarmleniya, transport,
# oziq-ovqat) — Item master'da ularning o'rni yo'q. Tur esa ikki ish qiladi:
#   1) tadbir summasini reja bo'yicha kesimlarga bo'ladi (reja vs fakt);
#   2) kassadan to'lovda qaysi xarajat hisobi taklif qilinishini aytadi.
#
# Hisob nomlari muhitda bo'lmasligi mumkin — topilmasa tur hisobsiz yaratiladi
# (u holda "Tadbirlar" hisobi ishlatiladi). Hech narsa qayta yozilmaydi:
# mavjud turning hisobi foydalanuvchi tomonidan o'zgartirilgan bo'lishi mumkin.

import frappe

# tur nomi -> taklif qilinadigan hisobning account_name'i (docname emas)
BOSHLANGICH_TURLAR = {
	"Ofarmleniya": None,          # "Tadbirlar" hisobiga tushadi
	"Oziq-ovqat": "Oziq-ovqat mahsulotlari",
	"Transport": "Transport (taksi, schoolbus)",
	"Sovg'a / mukofot": None,
	"Texnika / ijara": None,
	"Reklama / banner": None,
	"Boshqa": None,
}


def _hisob_docname(account_name, company):
	if not account_name or not company:
		return None
	return frappe.db.get_value(
		"Account",
		{"account_name": account_name, "company": company, "is_group": 0},
		"name",
	)


def seed(company=None):
	"""Boshlang'ich turlarni yaratish — faqat yo'qlarini."""
	company = company or frappe.defaults.get_global_default("company")

	yaratildi = []
	for tur, hisob_nomi in BOSHLANGICH_TURLAR.items():
		if frappe.db.exists("Tadbir Xarajat Turi", tur):
			continue
		doc = frappe.get_doc(
			{
				"doctype": "Tadbir Xarajat Turi",
				"tur_nomi": tur,
				"faol": 1,
				"xarajat_hisobi": _hisob_docname(hisob_nomi, company),
			}
		)
		doc.insert(ignore_permissions=True)
		yaratildi.append(tur)

	return yaratildi


def after_migrate():
	if not frappe.db.table_exists("Tadbir Xarajat Turi"):
		return
	try:
		yaratildi = seed()
		if yaratildi:
			print(f"Tadbir xarajat turlari yaratildi: {', '.join(yaratildi)}")
	except Exception:
		# Qulaylik qadami migratsiyani yiqitmasligi kerak
		frappe.log_error(frappe.get_traceback(), "Tadbir xarajat turi seed")
