# Copyright (c) 2026, Target Zenit
"""OTA-ONA (VASIY) AKKAUNTLARI: Frappe Guardian -> Moodle.

Ota-ona ilovasiga o'z logini bilan kiradi. Akkaunt Education ilovasining
`Guardian` yozuvidan yaratiladi, farzandlari `Student` ning vasiylar jadvalidan
(`Student Guardian`) olinadi.

KALIT: idnumber = Guardian kodi (Moodle `local_targetzenit_ota` jadvali va
`push_ota` shuni kutadi), username = telefon (998XXXXXXXXX).
Bir xil raqam ikki Guardian yozuvida bo'lsa (masalan har farzand uchun alohida
kiritilgan ona) — bitta akkaunt (eng kichik kod), farzandlar birlashadi va
jurnalga «Takror telefon» yoziladi. Raqamsiz vasiy akkaunt olmaydi.

Parol `moodle.py` ning umumiy oqimida yaratiladi va `Moodle User Link`
(`initial_password`) da saqlanadi — qabulxona ota-onaga shu yerdan beradi.

Juftliklar (ota <-> farzand) foydalanuvchilar yaratilgandan keyin
`local_targetzenit_push_ota` bilan yuboriladi: birinchi bo'lak `replace`
(Moodle jadvalni to'liq almashtiradi), qolganlari `append`.
"""

from __future__ import annotations

import re

import frappe

# 300 juftlik x 2 maydon = 600 o'zgaruvchi < PHP max_input_vars (1000).
BOLAK = 300


def telefon(raw: str | None) -> str | None:
	"""Faqat raqamlar; 9 xonali bo'lsa 998 qo'shiladi. Noto'g'ri bo'lsa None."""
	raqam = re.sub(r"\D", "", raw or "")
	if len(raqam) == 9:
		raqam = "998" + raqam
	if len(raqam) != 12 or not raqam.startswith("998"):
		return None
	return raqam


def vasiylar(guardians, links, faol_oquvchilar):
	"""Sof funksiya: (people, bog'lanishlar, ogohlantirishlar).

	people[i] — `moodle._students()` shaklida + `username`.
	"""
	by_name = {g["name"]: g for g in guardians}
	# Har raqam uchun bitta kod: eng kichigi (sinxrondan sinxronga o'zgarmaydi).
	asosiy: dict[str, str] = {}
	for g in sorted(guardians, key=lambda x: x["name"]):
		tel = telefon(g.get("mobile_number"))
		if tel and tel not in asosiy:
			asosiy[tel] = g["name"]
	odamlar: dict[str, dict] = {}
	takror: set[str] = set()
	boglanishlar: dict[tuple, dict] = {}
	ogoh: list[str] = []
	telefonsiz: set[str] = set()

	for l in links:
		g = by_name.get(l.get("guardian"))
		if not g or not l.get("student"):
			continue
		tel = telefon(g.get("mobile_number"))
		if not tel:
			if g["name"] not in telefonsiz:
				telefonsiz.add(g["name"])
				ogoh.append(f"Telefonsiz vasiy: {g['name']}")
			continue
		key = asosiy[tel]
		if g["name"] != key and g["name"] not in takror:
			takror.add(g["name"])
			ogoh.append(f"Takror telefon {tel}: {g['name']} -> {key}")
		p = odamlar.get(key)
		if not p:
			k = by_name[key]
			p = odamlar[key] = {
				"idnumber": key,
				"person_type": "Guardian",
				"reference_name": key,
				"full_name": (k.get("guardian_name") or "").strip() or tel,
				"active": False,
				"username": tel,
			}
		if l["student"] in faol_oquvchilar:
			p["active"] = True
		boglanishlar.setdefault((key, l["student"]), {"ota": key, "farzand": l["student"]})

	return list(odamlar.values()), list(boglanishlar.values()), ogoh


def yigish(faol_oquvchilar):
	"""DB'dan o'qib `vasiylar()` ga beradi."""
	guardians = frappe.get_all(
		"Guardian", fields=["name", "guardian_name", "mobile_number"], limit_page_length=0
	)
	links = frappe.get_all(
		"Student Guardian",
		filters={"parenttype": "Student"},
		fields=["parent as student", "guardian", "relation"],
		limit_page_length=0,
	)
	return vasiylar(guardians, links, faol_oquvchilar)


def yubor_juftliklar(call, juftliklar) -> dict:
	"""`call` = moodle._call. Birinchi bo'lak replace, qolganlari append."""
	jami = {"yangi": 0, "topilmadi": 0}
	if not juftliklar:
		# replace + bo'sh ro'yxat Moodle'dagi HAMMA juftlikni o'chirardi —
		# ma'lumot o'qishda xato bo'lsa bu halokat.
		return jami
	for i in range(0, len(juftliklar), BOLAK):
		res = call("local_targetzenit_push_ota", {
			"mode": "replace" if i == 0 else "append",
			"rows": juftliklar[i : i + BOLAK],
		}) or {}
		for k in jami:
			jami[k] += int(res.get(k) or 0)
	return jami
