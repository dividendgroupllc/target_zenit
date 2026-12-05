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


def rol_yarat():
	if frappe.db.exists("Role", ROL):
		return
	frappe.get_doc(
		{
			"doctype": "Role",
			"role_name": ROL,
			"desk_access": 1,
			"is_custom": 1,
		}
	).insert(ignore_permissions=True)
	print(f"Rol yaratildi: {ROL}")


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
