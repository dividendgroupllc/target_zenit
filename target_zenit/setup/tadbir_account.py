# Copyright (c) 2026, Target Zenit
# Tadbir xarajatlari uchun expense hisobi: "Tadbirlar" (Xarajatlar papkasi ostida).
#
# Hisob CoA'da allaqachon bor (prod/lokal: "Tadbirlar - TZ", 2026-07 dan beri
# ishlatiladi) — setup faqat borligini tasdiqlaydi; yo'q muhitda (yangi sayt)
# o'zi yaratadi. Idempotent — har `bench migrate` da ishlaydi.

import frappe

# Hisob nomi (docname emas! docname kompaniya abbr bilan tugaydi: "Tadbirlar - TZ")
TADBIR_ACCOUNT_NAME = "Tadbirlar"

# Yaratish kerak bo'lib qolsa — shu papka ostida (Kassa party_type papkasi)
FOLDER_ACCOUNT_NAME = "Xarajatlar"


def get_tadbir_account(company, create=False):
	"""Kompaniyaning "Tadbirlar" xarajat hisobi (docname).

	Topilmasa: create=False — None (chaqiruvchi o'zi xabar beradi),
	create=True — Xarajatlar papkasi ostida yaratib qaytaradi.
	"""
	if not company:
		return None

	account = frappe.db.get_value(
		"Account",
		{
			"account_name": TADBIR_ACCOUNT_NAME,
			"company": company,
			"root_type": "Expense",
			"is_group": 0,
		},
		"name",
	)
	if account or not create:
		return account

	doc = frappe.get_doc(
		{
			"doctype": "Account",
			"account_name": TADBIR_ACCOUNT_NAME,
			"company": company,
			"parent_account": _get_or_create_folder(company),
			"root_type": "Expense",
			"is_group": 0,
		}
	)
	doc.flags.ignore_permissions = True
	doc.insert()
	return doc.name


def _get_or_create_folder(company):
	""""Xarajatlar" guruh hisobi — Kassa'da xarajat papkasi sifatida chiqadigani."""
	folder = frappe.db.get_value(
		"Account",
		{
			"account_name": FOLDER_ACCOUNT_NAME,
			"company": company,
			"root_type": "Expense",
			"is_group": 1,
		},
		"name",
	)
	if folder:
		return folder

	# Papka ham yo'q (butunlay yangi CoA) — Indirect Expenses ostida yaratamiz.
	# Lazy import — kassa.py bilan aylanma import bo'lmasligi uchun.
	from target_zenit.target_zenit.doctype.kassa.kassa import get_expense_parent_account

	parent = get_expense_parent_account(company)
	if not parent:
		frappe.throw(
			f"{company}: 'Indirect Expenses' guruh hisobi topilmadi — CoA tekshirilsin"
		)

	doc = frappe.get_doc(
		{
			"doctype": "Account",
			"account_name": FOLDER_ACCOUNT_NAME,
			"company": company,
			"parent_account": parent.name,
			"root_type": "Expense",
			"is_group": 1,
		}
	)
	doc.flags.ignore_permissions = True
	doc.insert()
	return doc.name


def after_migrate():
	for company in frappe.get_all("Company", pluck="name"):
		get_tadbir_account(company, create=True)
