# Copyright (c) 2026, Target Zenit
# "O'quvchilar ro'yxati" / "O'qituvchilar ro'yxati" sahifalari yorliqlarini
# DB'da (UI orqali) yaratilgan workspace'larga qo'shish. "Zavuch" va
# "Kassa Nigora" app JSON'ida — yorliq to'g'ridan-to'g'ri JSON'ga qo'shilgan;
# "Sotuv Menejr" esa faqat DB'da bor, shuning uchun bu yerda after_migrate'da
# idempotent qo'shiladi (qarzdorlik/setup_workspace.py naqshi).

import frappe

from target_zenit.qarzdorlik.setup_workspace import add_qarzdorlik_shortcuts

SHORTCUTS = [
	{
		"label": "O'quvchilar ro'yxati",
		"type": "Page",
		"link_to": "oquvchilar-royxati",
		"color": "Blue",
	},
	{
		"label": "O'qituvchilar ro'yxati",
		"type": "Page",
		"link_to": "oqituvchilar-royxati",
		"color": "Green",
	},
]

WORKSPACES = ["Sotuv Menejr"]


def after_migrate():
	for ws in WORKSPACES:
		try:
			add_qarzdorlik_shortcuts(ws, SHORTCUTS)
		except Exception:
			frappe.log_error(frappe.get_traceback(), f"oquvchilar_workspace: {ws}")
