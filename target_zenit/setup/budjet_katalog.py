# Copyright (c) 2026, Target Zenit
"""Oylik Budjet moddalarini doimiy katalogga ko'chirish (1-bosqich migratsiyasi).

Idempotent: nomi bo'yicha mavjud katalog yozuvi topilsa qayta yaratilmaydi,
faqat bo'sh maydonlari to'ldiriladi. Child qatorlarga `katalog` havolasi yoziladi.

Ishlatish (lokal va prod):
  bench --site <sayt> execute target_zenit.setup.budjet_katalog.moddalardan_katalog
"""

import frappe
from frappe.utils import cint

PREFIKS = {
	("Tushum", "Operatsion"): "TU",
	("Tushum", "Moliyaviy"): "TU-FIN",
	("Tushum", "Investitsion"): "TU-INV",
	("Chiqim", "Operatsion"): "OP",
	("Chiqim", "Investitsion"): "INV",
	("Chiqim", "Moliyaviy"): "FIN",
}


def _keyingi_kod(prefiks):
	mavjud = frappe.get_all(
		"Budjet Modda Katalogi",
		filters={"kod": ("like", f"{prefiks}-%")},
		pluck="kod",
	)
	raqamlar = []
	for k in mavjud:
		qism = k[len(prefiks) + 1:]
		if qism.isdigit():
			raqamlar.append(int(qism))
	return f"{prefiks}-{(max(raqamlar) + 1 if raqamlar else 1):02d}"


def moddalardan_katalog():
	"""Barcha Oylik Budjet moddalaridan katalog yaratish + child'larga havola."""
	yaratildi, boglandi = 0, 0

	budjetlar = frappe.get_all(
		"Oylik Budjet", filters={"docstatus": ("<", 2)}, order_by="oy", pluck="name"
	)
	for b in budjetlar:
		doc = frappe.get_doc("Oylik Budjet", b)
		for m in doc.moddalar:
			nomi = (m.nomi or "").strip()
			if not nomi:
				continue
			katalog = frappe.db.get_value(
				"Budjet Modda Katalogi", {"nomi": nomi, "turi": m.turi}, "name"
			)
			if not katalog:
				kategoriya = m.kategoriya or "Operatsion"
				kod = _keyingi_kod(PREFIKS[(m.turi, kategoriya)])
				kat_doc = frappe.get_doc(
					{
						"doctype": "Budjet Modda Katalogi",
						"kod": kod,
						"nomi": nomi,
						"turi": m.turi,
						"dds_kategoriya": kategoriya,
						"faol": 1,
						"schyotlar": m.schyotlar,
						"kirim_turi": m.kirim_turi,
						"party_turi": m.party_turi,
						"kalit": m.kalit,
						"kassalar": m.kassalar,
						"taqsimot_default": m.taqsimot,
						"sanalar": m.sanalar,
						"izoh": m.asos,
					}
				)
				kat_doc.insert(ignore_permissions=True)
				katalog = kat_doc.name
				yaratildi += 1

			if m.katalog != katalog:
				# submit bo'lgan hujjatda ham havola yozilsin (metadata)
				frappe.db.set_value("Budjet Moddasi", m.name, "katalog", katalog,
									update_modified=False)
				boglandi += 1

	frappe.db.commit()
	jami = frappe.db.count("Budjet Modda Katalogi", {"faol": 1})
	print(f"Katalog: {yaratildi} ta yangi, {boglandi} ta qator bog'landi, jami faol: {jami}")
	return {"yaratildi": yaratildi, "boglandi": boglandi, "jami": jami}


def sorovlarga_katalog():
	"""Ochiq to'lov so'rovlariga katalog havolasini to'ldirish (idempotent).

	`katalog` maydoni keyin qo'shilgan — eski so'rovlarda bo'sh. Funds check
	va band (encumbrance) hisobi shu havolaga tayanadi.

	Ishlatish: bench --site <sayt> execute target_zenit.setup.budjet_katalog.sorovlarga_katalog
	"""
	from target_zenit.target_zenit.api.budjet import sorov_katalogini_top

	soni = 0
	for nom in frappe.get_all(
		"Tolov Sorovi",
		filters={"katalog": ("is", "not set"), "holat": ("in", ["Navbatda", "Qisman", "Surildi"])},
		pluck="name",
	):
		sorov = frappe.get_doc("Tolov Sorovi", nom)
		kod = sorov_katalogini_top(sorov)
		if kod:
			sorov.db_set("katalog", kod, update_modified=False)
			soni += 1
	frappe.db.commit()
	print(f"Katalog havolasi to'ldirildi: {soni} ta so'rov")
	return soni


def contingency_moddasi():
	"""Zaxira (contingency) moddasini katalogda ta'minlash (idempotent).

	Yillik rejada kutilmagan xarajatlar uchun ajratiladigan modda: unga virement
	bilan QO'SHIB bo'lmaydi, undan faqat olinadi. Foizi Budjet Sozlamalarida.

	Ishlatish: bench --site <sayt> execute target_zenit.setup.budjet_katalog.contingency_moddasi
	"""
	bor = frappe.db.get_value("Budjet Modda Katalogi", {"contingency": 1}, "name")
	if bor:
		print("Zaxira moddasi allaqachon bor:", bor)
		return bor
	doc = frappe.get_doc(
		{
			"doctype": "Budjet Modda Katalogi",
			"kod": "ZAX-01",
			"nomi": "Zaxira (contingency)",
			"turi": "Chiqim",
			"dds_kategoriya": "Operatsion",
			"contingency": 1,
			"faol": 1,
			"taqsimot_default": "Bir martalik",
			"izoh": "Kutilmagan xarajatlar zaxirasi — olish faqat Virement hujjati bilan",
		}
	).insert(ignore_permissions=True)
	frappe.db.commit()
	print("Zaxira moddasi yaratildi:", doc.name)
	return doc.name


def sozlamalarni_tayyorla():
	"""Budjet Sozlamalari standart qiymatlar bilan mavjudligini ta'minlash."""
	doc = frappe.get_single("Budjet Sozlamalari")
	ozgardi = False
	if not doc.kompaniya:
		doc.kompaniya = frappe.db.get_value("Company", {"abbr": "TZ"}, "name")
		ozgardi = True
	if not doc.moliya_yili_boshi:
		doc.moliya_yili_boshi = "Sentabr"
		ozgardi = True
	if not cint(doc.kunlik_zaxira):
		doc.kunlik_zaxira = 15_000_000
		ozgardi = True
	if ozgardi:
		doc.save(ignore_permissions=True)
		frappe.db.commit()
	print("Budjet Sozlamalari tayyor:", doc.kompaniya, "| yil boshi:", doc.moliya_yili_boshi,
		  "| CEO chegarasi:", doc.ceo_tasdiq_chegarasi)
