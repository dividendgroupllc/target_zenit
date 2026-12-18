# Copyright (c) 2026, Target Zenit
# "Tadbirlar" workspace — event manager'ning ish stoli.
#
# Rollar: Event Manager (+ System Manager ko'rishi uchun). Event Manager'ning
# Tadbir'ga to'liq CRUD ruxsati doctype JSON'ida; kassir (Accounts User/Manager)
# esa Tadbir'ni faqat o'qiydi va to'lovni Kassa'dan qiladi.
#
# Workspace DB'da yaratiladi (fayl-sinxron emas) — "Kassa Nigora" naqshi.
# Idempotent: har migrate'da bor-yo'qligi tekshiriladi.

import json

import frappe

WORKSPACE = "Tadbirlar"
# CEO tadbir xarajatlarini panelda ko'radi (faqat o'qish — Tadbir'ga yozmaydi)
ROLLAR = ("Event Manager", "System Manager", "CEO")

SHORTCUTS = [
	{
		"label": "Tadbirlar paneli",
		"type": "Page",
		"link_to": "tadbirlar-paneli",
		"color": "Grey",
	},
	{
		"label": "Tadbirlar",
		"type": "DocType",
		"link_to": "Tadbir",
		"doc_view": "List",
		"color": "Green",
	},
	{
		"label": "Yangi tadbir",
		"type": "DocType",
		"link_to": "Tadbir",
		"doc_view": "New",
		"color": "Blue",
	},
]


def ensure_workspace():
	yangi = not frappe.db.exists("Workspace", WORKSPACE)
	if yangi:
		ws = frappe.new_doc("Workspace")
		ws.label = WORKSPACE
		ws.title = WORKSPACE
		ws.icon = "calendar"
		ws.module = "target_zenit"
		ws.public = 1
		ws.content = json.dumps(
			[
				{
					"id": frappe.generate_hash(length=10),
					"type": "header",
					"data": {"text": '<span class="h4">Tadbirlar</span>', "col": 12},
				}
			]
		)
	else:
		ws = frappe.get_doc("Workspace", WORKSPACE)

	ozgardi = yangi

	# Yorliqlar (bor bo'lsa tegmaydi — foydalanuvchi keyin o'zi o'zgartirishi mumkin)
	mavjud_sc = {s.label for s in ws.shortcuts}
	try:
		blocks = json.loads(ws.content or "[]")
	except Exception:
		blocks = []
	mavjud_bloklar = {
		b.get("data", {}).get("shortcut_name") for b in blocks if b.get("type") == "shortcut"
	}
	for sc in SHORTCUTS:
		if sc["label"] not in mavjud_sc:
			ws.append("shortcuts", sc)
			ozgardi = True
		if sc["label"] not in mavjud_bloklar:
			blocks.append(
				{
					"id": frappe.generate_hash(length=10),
					"type": "shortcut",
					"data": {"shortcut_name": sc["label"], "col": 3},
				}
			)
			ozgardi = True
	ws.content = json.dumps(blocks)

	# Rollar — workspace faqat shu rollarga ko'rinadi
	mavjud_rollar = {r.role for r in ws.roles}
	for rol in ROLLAR:
		if rol not in mavjud_rollar and frappe.db.exists("Role", rol):
			ws.append("roles", {"role": rol})
			ozgardi = True

	if not ozgardi:
		return

	ws.flags.ignore_permissions = True
	if yangi:
		ws.insert()
	else:
		ws.save()


def after_migrate():
	ensure_workspace()
