# Copyright (c) 2026, Target Zenit
"""«Budjet ko'ruvchi» roli — investor va rahbar uchun faqat o'qish.

Doctype ruxsatlari JSON'larda (Oylik Budjet, Tolov Sorovi — read),
sahifa ruxsati budjet_paneli.json ichida. Bu yerda faqat rolning o'zi
yaratiladi: before_migrate'da — chunki Page/DocType JSON sinxronlanishida
rol nomi link validatsiyasidan o'tishi kerak.

Rol foydalanuvchiga PROD'da qo'lda tayinlanadi (User hujjatida).
"""

import frappe

ROL = "Budjet ko'ruvchi"

# Doctype JSON'laridagi ruxsat qatorlari uchun mavjud bo'lishi SHART rollar
# (investor roli prod'da investor-dashboard bilan bor, lekin kafolat uchun)
KERAKLI_ROLLAR = (ROL, "investor")


def rol_yarat():
	for rol in KERAKLI_ROLLAR:
		if frappe.db.exists("Role", rol):
			continue
		frappe.get_doc(
			{
				"doctype": "Role",
				"role_name": rol,
				"desk_access": 1,
				"is_custom": 1,
			}
		).insert(ignore_permissions=True)
		print(f"Rol yaratildi: {rol}")


def before_migrate():
	try:
		rol_yarat()
		frappe.db.commit()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "budjet_rol before_migrate")


def after_migrate():
	try:
		rol_yarat()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "budjet_rol after_migrate")
