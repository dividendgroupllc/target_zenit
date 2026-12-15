# Copyright (c) 2026, Target Zenit
"""Oylik budjetdagi TAKROR bog'lamli moddalarni birlashtirish (bir martalik).

Muammo: bitta CoA bog'lami (schyot / kirim turi / kontragent turi) bir nechta
moddaga bo'lingan — «O'quv to'lovi — dekabr / oldingi oylar qarzi / avans» kabi.
Kassa yozuvini ular o'rtasida ajratib bo'lmaydi: fakt faqat birinchisiga
tushadi, qolganlari 0% bo'lib yolg'on ko'rinadi.

Yechim: har takror guruhda reja ASOSIY (birinchi — fakt tushayotgan) moddaga
qo'shiladi, qolgan qatorlar o'chiriladi. Hujjat submitted bo'lgani uchun
to'g'ridan-to'g'ri DB orqali (bir martalik texnik tuzatish, summalar jami
o'zgarmaydi — faqat qatorlar birlashadi).

Ishga tushirish (avval dry_run bilan):
  bench --site <sayt> execute target_zenit.setup.budjet_takror.birlashtir \
      --kwargs "{'oy': '2026-12', 'dry_run': 1}"
  keyin dry_run: 0
"""

import frappe
from frappe.utils import flt

from target_zenit.target_zenit.doctype.budjet_moddasi.budjet_moddasi import qatorlar


def _bog_kalitlari(m):
	"""Modda qatorining bog'lam kalitlari (paneldagi audit bilan bir xil qoida)."""
	kalitlar = []
	if m.turi == "Chiqim":
		kalitlar += [f"schyot «{a}»" for a in qatorlar(m.schyotlar)]
		if m.party_turi:
			kalitlar.append(f"kontragent turi «{m.party_turi}»")
	elif m.kirim_turi == "O'quv to'lovi va Yotoqxona":
		kalitlar += ["kirim turi «O'quv to'lovi»", "kirim turi «Yotoqxona»"]
	elif m.kirim_turi:
		kalitlar.append(f"kirim turi «{m.kirim_turi}»")
	return kalitlar


def _guruhlar(doc):
	"""Takror guruhlar: {asosiy_row: [dublikat_rowlar]} (hujjat tartibida)."""
	egalari = {}
	for m in doc.moddalar:
		for k in _bog_kalitlari(m):
			egalari.setdefault(k, []).append(m)

	natija = {}  # asosiy.name -> {"asosiy": row, "duplar": {name: row}, "sabab": [...]}
	for kalit, rows in egalari.items():
		if len(rows) < 2:
			continue
		asosiy = rows[0]
		g = natija.setdefault(asosiy.name, {"asosiy": asosiy, "duplar": {}, "sabab": []})
		g["sabab"].append(kalit)
		for r in rows[1:]:
			if r.name != asosiy.name:
				g["duplar"][r.name] = r
	return [g for g in natija.values() if g["duplar"]]


def birlashtir(oy="2026-12", dry_run=1):
	dry_run = int(dry_run)
	nomlar = frappe.get_all(
		"Oylik Budjet",
		filters={"oy": oy, "docstatus": ("<", 2)},
		order_by="docstatus desc, modified desc",
		limit=1,
		pluck="name",
	)
	if not nomlar:
		print(f"{oy} uchun budjet topilmadi")
		return
	doc = frappe.get_doc("Oylik Budjet", nomlar[0])
	print(f"Budjet: {doc.name} (docstatus={doc.docstatus}), moddalar: {len(doc.moddalar)}")

	guruhlar = _guruhlar(doc)
	if not guruhlar:
		print("Takror bog'lamli guruh topilmadi — birlashtiriladigan narsa yo'q ✓")
		return

	ochiriladigan = []
	for g in guruhlar:
		a = g["asosiy"]
		duplar = list(g["duplar"].values())
		jami_reja = flt(a.reja) + sum(flt(d.reja) for d in duplar)
		jami_otgan = flt(a.otgan_oy_fakt) + sum(flt(d.otgan_oy_fakt) for d in duplar)
		print(f"\nGURUH ({'; '.join(g['sabab'])}):")
		print(f"  ASOSIY: «{a.nomi}» reja {flt(a.reja)/1e6:.1f} -> {jami_reja/1e6:.1f} mln")
		for d in duplar:
			print(f"  + qo'shiladi va O'CHADI: «{d.nomi}» reja {flt(d.reja)/1e6:.1f} mln (katalog {d.katalog or '—'})")
			if flt(d.valyuta_summa):
				print(f"    DIQQAT: $ summasi bor ({d.valyuta_summa}) — reja so'mda qo'shildi, $ formulasi ko'chirilmadi")
		if not dry_run:
			frappe.db.set_value("Budjet Moddasi", a.name, "reja", jami_reja, update_modified=False)
			if jami_otgan != flt(a.otgan_oy_fakt):
				frappe.db.set_value("Budjet Moddasi", a.name, "otgan_oy_fakt", jami_otgan, update_modified=False)
		ochiriladigan += duplar

	if dry_run:
		print(f"\nDRY RUN: {len(ochiriladigan)} qator birlashtirilardi. dry_run=0 bilan qayta ishga tushiring.")
		return

	for d in ochiriladigan:
		# kunlarga joylashtirilgan ulushlari ham o'chadi (asosiy qayta joylanadi)
		if d.katalog and frappe.db.table_exists("Budjet Kun Taqsimoti"):
			frappe.db.delete("Budjet Kun Taqsimoti", {"oy": oy, "katalog": d.katalog})
		frappe.db.delete("Budjet Moddasi", {"name": d.name})
		# yetim katalogni o'chirib bo'lmaydi (so'rov/limit tarixiy havolasi bo'lishi
		# mumkin) — faol=0: yangi so'rov tanlagichida chiqmaydi
		if d.katalog and frappe.db.exists("Budjet Modda Katalogi", d.katalog):
			boshqa_oyda = frappe.db.exists(
				"Budjet Moddasi", {"katalog": d.katalog, "name": ("!=", d.name)}
			)
			if not boshqa_oyda:
				frappe.db.set_value("Budjet Modda Katalogi", d.katalog, "faol", 0, update_modified=False)
				print(f"  katalog {d.katalog} faol=0 (yetim qoldi)")
			limitlar = frappe.get_all("Budjet Oy Limiti", filters={"modda": d.katalog}, pluck="name") \
				if frappe.db.table_exists("Budjet Oy Limiti") else []
			if limitlar:
				print(f"  DIQQAT: {d.katalog} uchun {len(limitlar)} oy limiti bor — "
					  f"yillikda asosiy moddaga qo'shib qo'yish kerak (qo'lda/virement)")

	# idx qayta tartiblash
	for i, r in enumerate(
		frappe.get_all("Budjet Moddasi", filters={"parent": doc.name}, order_by="idx", pluck="name"),
		start=1,
	):
		frappe.db.set_value("Budjet Moddasi", r, "idx", i, update_modified=False)

	frappe.db.commit()
	frappe.clear_cache()
	print(f"\nBIRLASHTIRILDI ✓ — {len(ochiriladigan)} qator asosiylariga qo'shildi. Panelni yangilang.")
