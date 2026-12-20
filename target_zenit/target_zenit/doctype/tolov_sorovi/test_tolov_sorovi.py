# Copyright (c) 2026, Target Zenit
"""Tolov Sorovi — 3-bosqich: CEO tasdiq oqimi (maker-checker) testlari."""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import flt

from target_zenit.target_zenit.api.budjet import (
	_mop_valyutalari,
	_otgan_navbat,
	_sorovlar,
	sorovni_rad_et,
	sorovni_tasdiqla,
)

MLN = 1_000_000.0
TEST_OY = "2032-03"  # real ma'lumotlar bilan to'qnashmaydigan uzoq oy


def sorov_yarat(**k):
	return frappe.get_doc(
		{
			"doctype": "Tolov Sorovi",
			"transaction_type": k.get("tur", "Расход"),
			"company": "Target Zenit",
			"sana": k.get("sana", f"{TEST_OY}-05"),
			"party_type": k.get("party_type", "Xarajatlar - TZ"),
			"expense_account": k.get("expense_account", "Visa xarajatlari - TZ"),
			"party": k.get("party"),
			"payment_category": k.get("payment_category"),
			"mode_of_payment": k.get("mop", "Наличый UZS"),
			"summa": k.get("summa", 1 * MLN),
			"muhimlik": k.get("muhimlik", "Suriladigan"),
			"izoh": k.get("izoh", "TEST tasdiq oqimi"),
		}
	).insert()


class TestTolovSorovi(FrappeTestCase):
	def setUp(self):
		self._eski_chegara = frappe.db.get_single_value(
			"Budjet Sozlamalari", "ceo_tasdiq_chegarasi"
		)
		self._eski_rejim = frappe.db.get_single_value(
			"Budjet Sozlamalari", "funds_check_rejimi"
		)

	def tearDown(self):
		frappe.db.set_single_value(
			"Budjet Sozlamalari", "ceo_tasdiq_chegarasi", self._eski_chegara or 0
		)
		frappe.db.set_single_value(
			"Budjet Sozlamalari", "funds_check_rejimi", self._eski_rejim or "Ogohlantirish"
		)
		for n in frappe.get_all(
			"Tolov Sorovi", filters={"izoh": ("like", "TEST tasdiq%")}, pluck="name"
		):
			frappe.delete_doc("Tolov Sorovi", n, force=True)
		for n in frappe.get_all(
			"Budjet Oy Limiti", filters={"modda": "TSTF-01"}, pluck="name"
		):
			frappe.delete_doc("Budjet Oy Limiti", n, force=True)
		if frappe.db.exists("Budjet Modda Katalogi", "TSTF-01"):
			frappe.delete_doc("Budjet Modda Katalogi", "TSTF-01", force=True)

	def _limitli_katalog(self, limit):
		"""Sinov katalogi (bo'sh schyot — boshqa moddalar bilan to'qnashmaydi) + oy limiti."""
		if not frappe.db.exists("Budjet Modda Katalogi", "TSTF-01"):
			frappe.get_doc(
				{
					"doctype": "Budjet Modda Katalogi",
					"kod": "TSTF-01",
					"nomi": "Test funds-check moddasi",
					"turi": "Chiqim",
					"dds_kategoriya": "Operatsion",
					"faol": 1,
					"schyotlar": "Valyuta farqidan zarar - TZ",
				}
			).insert(ignore_permissions=True)
		frappe.get_doc(
			{
				"doctype": "Budjet Oy Limiti",
				"oy": TEST_OY,
				"modda": "TSTF-01",
				"limit": limit,
				"manba_hujjat": "TEST",
			}
		).insert(ignore_permissions=True)

	def test_yangi_sorov_ceo_ga_boradi(self):
		"""Chegara 0 — har chiqim so'rovi Kutilmoqda bo'lib tug'iladi va navbatga kirmaydi."""
		frappe.db.set_single_value("Budjet Sozlamalari", "ceo_tasdiq_chegarasi", 0)
		s = sorov_yarat()
		self.assertEqual(s.tasdiq_holati, "Kutilmoqda")

		navbat = _sorovlar(TEST_OY, _mop_valyutalari(), 12000)
		self.assertNotIn(s.name, [x.name for x in navbat])

	def test_tasdiqlash_va_navbat(self):
		s = sorov_yarat()
		sorovni_tasdiqla(s.name)
		s.reload()
		self.assertEqual(s.tasdiq_holati, "Tasdiqlandi")
		self.assertEqual(s.tasdiqlagan, "Administrator")

		navbat = _sorovlar(TEST_OY, _mop_valyutalari(), 12000)
		self.assertIn(s.name, [x.name for x in navbat])

	def test_tahrir_qayta_tasdiqqa_qaytaradi(self):
		s = sorov_yarat()
		sorovni_tasdiqla(s.name)
		s.reload()
		s.summa = 2 * MLN
		s.save()
		self.assertEqual(s.tasdiq_holati, "Kutilmoqda")
		self.assertFalse(s.tasdiqlagan)

	def test_rad_va_qayta_topshirish(self):
		s = sorov_yarat()
		# sababsiz rad — xato
		self.assertRaises(frappe.ValidationError, sorovni_rad_et, s.name, "  ")

		sorovni_rad_et(s.name, "Summa asossiz")
		s.reload()
		self.assertEqual(s.tasdiq_holati, "Rad etildi")
		self.assertEqual(s.rad_sababi, "Summa asossiz")
		navbat = _sorovlar(TEST_OY, _mop_valyutalari(), 12000)
		self.assertNotIn(s.name, [x.name for x in navbat])

		# moliyachi to'g'rilab qayta topshiradi -> yana Kutilmoqda
		s.summa = 0.5 * MLN
		s.save()
		self.assertEqual(s.tasdiq_holati, "Kutilmoqda")
		self.assertFalse(s.rad_sababi)

	def test_prixod_tasdiq_talab_qilmaydi(self):
		mijoz = frappe.get_all("Customer", limit=1, pluck="name")[0]
		s = sorov_yarat(tur="Приход", party_type="Customer", party=mijoz,
						expense_account=None, payment_category="O'quv to'lovi")
		self.assertEqual(s.tasdiq_holati, "Tasdiqlandi")

	def test_doa_chegarasi_dinamik(self):
		"""Chegara ko'tarilsa — kichik UZS so'rov avto o'tadi, kattasi CEO'ga boradi."""
		frappe.db.set_single_value(
			"Budjet Sozlamalari", "ceo_tasdiq_chegarasi", 10 * MLN
		)
		kichik = sorov_yarat(summa=5 * MLN)
		self.assertEqual(kichik.tasdiq_holati, "Tasdiqlandi")
		self.assertFalse(kichik.tasdiqlagan)  # avto (DOA)

		katta = sorov_yarat(summa=50 * MLN)
		self.assertEqual(katta.tasdiq_holati, "Kutilmoqda")

		# USD kassa — summa valyutada, chegara bilan solishtirilmaydi
		usd = sorov_yarat(summa=100, mop="Наличый USD")
		self.assertEqual(usd.tasdiq_holati, "Kutilmoqda")

	# ------------------------------------------- 4-bosqich: commitment control
	def test_funds_check_qattiq_rejim(self):
		"""Qattiq rejim: limitga sig'magan so'rov umuman saqlanmaydi."""
		self._limitli_katalog(10 * MLN)
		frappe.db.set_single_value("Budjet Sozlamalari", "funds_check_rejimi", "Qattiq")

		# sig'adi: katalog topiladi, belgi yo'q
		s = sorov_yarat(expense_account="Valyuta farqidan zarar - TZ", summa=8 * MLN)
		self.assertEqual(s.katalog, "TSTF-01")
		self.assertFalse(s.budjetdan_tashqari)

		# sig'maydi (8 band emas hali — tasdiqlanmagan; limit 10, yangi 15 > 10)
		self.assertRaises(
			frappe.ValidationError, sorov_yarat,
			expense_account="Valyuta farqidan zarar - TZ", summa=15 * MLN,
		)

	def test_funds_check_band_hisobga_olinadi(self):
		"""Tasdiqlangan ochiq so'rov = BAND: keyingi so'rov uchun mavjud kamayadi."""
		self._limitli_katalog(10 * MLN)
		frappe.db.set_single_value("Budjet Sozlamalari", "funds_check_rejimi", "Qattiq")

		s1 = sorov_yarat(expense_account="Valyuta farqidan zarar - TZ", summa=8 * MLN)
		sorovni_tasdiqla(s1.name)  # endi 8 mln BAND

		# mavjud = 10 − 8 = 2; 5 mln sig'maydi
		self.assertRaises(
			frappe.ValidationError, sorov_yarat,
			expense_account="Valyuta farqidan zarar - TZ", summa=5 * MLN,
		)
		# 2 mln sig'adi
		s2 = sorov_yarat(expense_account="Valyuta farqidan zarar - TZ", summa=2 * MLN)
		self.assertFalse(s2.budjetdan_tashqari)

	def test_funds_check_ogohlantirish_rejimi(self):
		"""Ogohlantirish rejimi: saqlanadi, lekin «budjetdan tashqari» + avto-tasdiq yo'q."""
		self._limitli_katalog(10 * MLN)
		frappe.db.set_single_value(
			"Budjet Sozlamalari", "funds_check_rejimi", "Ogohlantirish"
		)
		# chegara baland bo'lsa ham budjetdan tashqari so'rov CEO'ga boradi
		frappe.db.set_single_value(
			"Budjet Sozlamalari", "ceo_tasdiq_chegarasi", 100 * MLN
		)

		s = sorov_yarat(expense_account="Valyuta farqidan zarar - TZ", summa=15 * MLN)
		self.assertTrue(s.budjetdan_tashqari)
		self.assertEqual(s.tasdiq_holati, "Kutilmoqda")

		# budjet ichidagi kichik so'rov esa avto o'tadi
		s2 = sorov_yarat(expense_account="Valyuta farqidan zarar - TZ", summa=3 * MLN)
		self.assertFalse(s2.budjetdan_tashqari)
		self.assertEqual(s2.tasdiq_holati, "Tasdiqlandi")

	def test_limit_yoq_bolsa_bloklamaydi(self):
		"""Limit qatlami hali yo'q (yillik tasdiqlanmagan) — so'rov erkin kiritiladi."""
		frappe.db.set_single_value("Budjet Sozlamalari", "funds_check_rejimi", "Qattiq")
		s = sorov_yarat(summa=500 * MLN)  # Visa xarajatlari — limiti yo'q
		self.assertFalse(s.budjetdan_tashqari)

	# --------------------------------------------- kassir navbati (4-dizayn)
	def test_sorovni_tola_validatsiyalari(self):
		from target_zenit.target_zenit.api.budjet import sorovni_tola

		s = sorov_yarat(summa=5 * MLN)
		# tasdiqlanmagan — to'lab bo'lmaydi
		self.assertRaises(frappe.ValidationError, sorovni_tola, s.name)

		sorovni_tasdiqla(s.name)
		# qolgandan katta summa — xato
		self.assertRaises(frappe.ValidationError, sorovni_tola, s.name, 6 * MLN)
		# qisman taqiqlangan bo'lsa — qisman to'lash xato
		s.reload()
		s.qisman_mumkin = 0
		s.save()
		sorovni_tasdiqla(s.name)  # saqlashda qayta Kutilmoqda bo'lgan bo'lishi mumkin emas
		# (qisman_mumkin TASDIQ_MAYDONLARI da emas — tasdiq saqlanadi)
		s.reload()
		self.assertEqual(s.tasdiq_holati, "Tasdiqlandi")
		self.assertRaises(frappe.ValidationError, sorovni_tola, s.name, 2 * MLN)

	def test_sorovni_tola_qoralama_oqimi(self):
		"""To'lash = QORALAMA Kassa; so'rov Kassa SUBMIT bo'lgandagina To'landi.

		QAROR (2026-12-19): avto-submit yo'q — schyot/kassa tanlovi kassirda.
		"""
		from target_zenit.target_zenit.api.budjet import sorovni_tola

		s = sorov_yarat(summa=1 * MLN, izoh="TEST qoralama oqimi")
		sorovni_tasdiqla(s.name)

		r1 = sorovni_tola(s.name)
		self.assertTrue(r1["qoralama"])
		self.assertFalse(r1["mavjud"])
		kassa = frappe.get_doc("Kassa", r1["kassa"])
		self.assertEqual(kassa.docstatus, 0)  # QORALAMA — submit bo'lmagan
		s.reload()
		self.assertEqual(s.holat, "Navbatda")  # hali to'lanmagan
		self.assertEqual(flt(s.tolangan_summa), 0.0)
		self.assertEqual(s.linked_kassa, kassa.name)

		# ikkinchi bosish — yangi qoralama YARATILMAYDI, o'shanisi qaytadi
		r2 = sorovni_tola(s.name)
		self.assertEqual(r2["kassa"], r1["kassa"])
		self.assertTrue(r2["mavjud"])

		try:
			# kassir Kassa'ni submit qiladi — so'rov shundagina To'landi
			kassa.submit()
			s.reload()
			self.assertEqual(s.holat, "To'landi")
			self.assertEqual(flt(s.tolangan_summa), 1 * MLN)

			# cancel — so'rov navbatga qaytadi
			kassa.reload()
			kassa.cancel()
			s.reload()
			self.assertEqual(s.holat, "Navbatda")
			self.assertEqual(flt(s.tolangan_summa), 0.0)
		finally:
			# iz qoldirmaslik: kassa + u yaratgan JE/PE lar
			if kassa.docstatus == 1:
				kassa.reload()
				kassa.cancel()
			frappe.delete_doc("Kassa", kassa.name, force=True)
			for nm in frappe.get_all("Journal Entry", filters={"cheque_no": kassa.name}, pluck="name"):
				frappe.delete_doc("Journal Entry", nm, force=True)
			for nm in frappe.get_all("Payment Entry", filters={"reference_no": kassa.name}, pluck="name"):
				frappe.delete_doc("Payment Entry", nm, force=True)

	def test_kassir_navbati_tuzilishi(self):
		"""Kassir ekrani: faqat tasdiqlangan, sana<=bugun; kechikkanlar tepada."""
		from target_zenit.target_zenit.api.budjet import kassir_navbati

		bugun = frappe.utils.nowdate()
		kecha = frappe.utils.add_days(bugun, -1)
		ertaga = frappe.utils.add_days(bugun, 1)

		kechikkan = sorov_yarat(sana=kecha, summa=1 * MLN, izoh="TEST tasdiq kechikkan")
		bugungi = sorov_yarat(sana=bugun, summa=2 * MLN, izoh="TEST tasdiq bugungi")
		ertangi = sorov_yarat(sana=ertaga, summa=3 * MLN, izoh="TEST tasdiq ertangi")
		tasdiqsiz = sorov_yarat(sana=bugun, summa=4 * MLN, izoh="TEST tasdiq tasdiqsiz")
		for s in (kechikkan, bugungi, ertangi):
			sorovni_tasdiqla(s.name)

		d = kassir_navbati()
		nomlar = [x["sorov"] for x in d["navbat"]]
		self.assertIn(kechikkan.name, nomlar)
		self.assertIn(bugungi.name, nomlar)
		self.assertNotIn(ertangi.name, nomlar)    # kelgusi kun ko'rinmaydi
		self.assertNotIn(tasdiqsiz.name, nomlar)  # CEO tasdiqlamagani ko'rinmaydi

		# kechikkan har doim bugungidan OLDIN turadi
		self.assertLess(nomlar.index(kechikkan.name), nomlar.index(bugungi.name))
		k = next(x for x in d["navbat"] if x["sorov"] == kechikkan.name)
		self.assertEqual(k["kechikdi"], 1)
		# KPI maydonlari mavjud
		for kalit in ("pul_bor", "kun_boshi", "kutilayotgan_kirim", "jami",
					  "yetmaydi", "kassalar", "tolangan_bugun"):
			self.assertIn(kalit, d)

	def test_ruxsatsiz_tasdiqlay_olmaydi(self):
		s = sorov_yarat()
		frappe.set_user("xojakbar@gmail.com")
		try:
			self.assertRaises(frappe.PermissionError, sorovni_tasdiqla, s.name)
			self.assertRaises(
				frappe.PermissionError, sorovni_rad_et, s.name, "sabab"
			)
		finally:
			frappe.set_user("Administrator")
		s.reload()
		self.assertEqual(s.tasdiq_holati, "Kutilmoqda")
		self.assertTrue(flt(s.summa) > 0)

	def test_tolanmagan_sorov_keyingi_oyga_suriladi(self):
		"""Oy chegarasi: to'lanmagan tasdiqlangan so'rov keyingi oy navbatiga o'tadi."""
		s = sorov_yarat(izoh="TEST tasdiq surilish")
		sorovni_tasdiqla(s.name)

		keyingi = f"{TEST_OY[:4]}-{int(TEST_OY[5:7]) + 1:02d}"
		# keyingi oyning O'Z navbatida yo'q (sanasi o'tgan oyda)
		self.assertNotIn(
			s.name, [x.name for x in _sorovlar(keyingi, _mop_valyutalari(), 12000)]
		)
		# lekin oy chegarasidan o'tuvchi navbatda bor — to'langunicha suriladi
		surilgan = _otgan_navbat(keyingi, 12000, _mop_valyutalari())
		qator = next((e for e in surilgan if e["sorov"].name == s.name), None)
		self.assertIsNotNone(qator)
		self.assertAlmostEqual(qator["qolgan"] / MLN, 1.0, places=2)
		self.assertEqual(qator["otgan_oy"], TEST_OY)

		# to'langandan keyin surilmaydi
		frappe.db.set_value("Tolov Sorovi", s.name, {"holat": "To'landi",
													 "tolangan_summa": s.summa})
		surilgan = _otgan_navbat(keyingi, 12000, _mop_valyutalari())
		self.assertNotIn(s.name, [e["sorov"].name for e in surilgan])
