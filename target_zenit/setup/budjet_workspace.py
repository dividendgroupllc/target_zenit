# Copyright (c) 2026, Target Zenit
"""Budjet yorliqlarini workspace'larga joylash (idempotent, har migrate'da).

QAROR: budjet boshqaruvi RAHBARIYAT workspace'ida (CEO boshqaradi; investor
faqat ko'radi — ruxsatlar doctype/sahifa darajasida read-only), kassir esa
o'ziga tegishli yorliqlarni O'Z paneli — "Operator" workspace'ida ko'radi.

Workspace DB'da yuritiladi (fayl-sinxron emas) — tadbir_workspace naqshi.
Mavjud yorliqlarga tegilmaydi, faqat yetishmagani qo'shiladi.
"""

import json

import frappe

# workspace nomi -> (sarlavha bloki, yorliqlar, ta'minlanadigan rollar)
JOYLASHUV = {
	"Rahbariyat": {
		"sarlavha": "Budjet boshqaruvi",
		"rollar": ("CEO", "investor", "Budjet ko'ruvchi"),
		"yorliqlar": [
			{"label": "Budjet paneli", "type": "Page", "link_to": "budjet-paneli", "color": "Blue"},
			{"label": "Kassir navbati", "type": "Page", "link_to": "kassir-navbati", "color": "Green"},
			{"label": "Yillik Budjet", "type": "DocType", "link_to": "Yillik Budjet", "doc_view": "List", "color": "Green"},
			{"label": "To'lov so'rovlari", "type": "DocType", "link_to": "Tolov Sorovi", "doc_view": "List", "color": "Orange"},
			{"label": "Virement (ko'chirish)", "type": "DocType", "link_to": "Virement", "doc_view": "List", "color": "Yellow"},
			{"label": "Prognoz (rolling)", "type": "DocType", "link_to": "Prognoz", "doc_view": "List", "color": "Cyan"},
			{"label": "Oy yopilishi", "type": "DocType", "link_to": "Oy Yopilishi", "doc_view": "List", "color": "Grey"},
			{"label": "Modda katalogi", "type": "DocType", "link_to": "Budjet Modda Katalogi", "doc_view": "List", "color": "Grey"},
			{"label": "Oy limitlari", "type": "DocType", "link_to": "Budjet Oy Limiti", "doc_view": "List", "color": "Grey"},
			{"label": "Budjet sozlamalari", "type": "DocType", "link_to": "Budjet Sozlamalari", "color": "Grey"},
		],
	},
	"Operator": {
		"sarlavha": "Budjet (kassir)",
		"rollar": (),
		"yorliqlar": [
			{"label": "Kassir navbati", "type": "Page", "link_to": "kassir-navbati", "color": "Green"},
			{"label": "Budjet paneli", "type": "Page", "link_to": "budjet-paneli", "color": "Blue"},
			{"label": "To'lov so'rovlari", "type": "DocType", "link_to": "Tolov Sorovi", "doc_view": "List", "color": "Orange"},
		],
	},
}

# 2026-12-14: «Kunlarga joylashtirish» sahifasi budjet panelining «Joylash»
# tabiga ko'chdi — eski yorliq va Page yozuvi olib tashlanadi.
ESKI_YORLIQLAR = {"Kunlarga joylashtirish"}
ESKI_SAHIFALAR = ("kunlarga-joylash",)


def _eski_yorliqlarni_ochir(nom):
	if not frappe.db.exists("Workspace", nom):
		return
	ws = frappe.get_doc("Workspace", nom)
	ozgardi = False

	qoladigan = [s for s in ws.shortcuts if s.label not in ESKI_YORLIQLAR]
	if len(qoladigan) != len(ws.shortcuts):
		ws.set("shortcuts", qoladigan)
		ozgardi = True

	try:
		blocks = json.loads(ws.content or "[]")
	except Exception:
		blocks = []
	yangi_bloklar = [
		b for b in blocks
		if not (
			b.get("type") == "shortcut"
			and (b.get("data") or {}).get("shortcut_name") in ESKI_YORLIQLAR
		)
	]
	if len(yangi_bloklar) != len(blocks):
		ws.content = json.dumps(yangi_bloklar)
		ozgardi = True

	if ozgardi:
		ws.flags.ignore_permissions = True
		ws.save()
		print(f"{nom}: eski '{'/'.join(ESKI_YORLIQLAR)}' yorlig'i olib tashlandi")


def _eski_sahifalarni_ochir():
	for sahifa in ESKI_SAHIFALAR:
		if frappe.db.exists("Page", sahifa):
			frappe.delete_doc("Page", sahifa, force=True, ignore_permissions=True)
			print(f"Page o'chirildi (panel tabiga ko'chgan): {sahifa}")


def _workspacega_joyla(nom, cfg):
	if not frappe.db.exists("Workspace", nom):
		print(f"Workspace topilmadi, o'tkazildi: {nom}")
		return

	ws = frappe.get_doc("Workspace", nom)
	ozgardi = False

	try:
		blocks = json.loads(ws.content or "[]")
	except Exception:
		blocks = []
	mavjud_sc = {s.label for s in ws.shortcuts}
	mavjud_bloklar = {
		b.get("data", {}).get("shortcut_name") for b in blocks if b.get("type") == "shortcut"
	}
	sarlavha_bor = any(
		cfg["sarlavha"] in str((b.get("data") or {}).get("text", ""))
		for b in blocks if b.get("type") == "header"
	)
	if not sarlavha_bor:
		blocks.append(
			{
				"id": frappe.generate_hash(length=10),
				"type": "header",
				"data": {"text": f'<span class="h4">{cfg["sarlavha"]}</span>', "col": 12},
			}
		)
		ozgardi = True

	for sc in cfg["yorliqlar"]:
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

	mavjud_rollar = {r.role for r in ws.roles}
	for rol in cfg["rollar"]:
		if rol not in mavjud_rollar and frappe.db.exists("Role", rol):
			ws.append("roles", {"role": rol})
			ozgardi = True

	if ozgardi:
		ws.content = json.dumps(blocks)
		ws.flags.ignore_permissions = True
		ws.save()
		print(f"{nom} workspace yangilandi")


def after_migrate():
	try:
		_eski_sahifalarni_ochir()
		for nom, cfg in JOYLASHUV.items():
			_eski_yorliqlarni_ochir(nom)
			_workspacega_joyla(nom, cfg)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "budjet_workspace after_migrate")
