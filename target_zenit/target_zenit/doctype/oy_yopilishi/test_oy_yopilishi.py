# Copyright (c) 2026, Target Zenit
"""Oy Yopilishi — 5-bosqich: variance izohlari, oy qulfi, qayta ochish."""

import frappe
from frappe.tests.utils import FrappeTestCase

from target_zenit.target_zenit.doctype.oy_yopilishi.oy_yopilishi import (
	oy_yopilganmi,
	oyni_qayta_och,
)

MLN = 1_000_000.0
TEST_OY = "2033-04"  # boshqa testlar bilan to'qnashmaydigan uzoq oy


class TestOyYopilishi(FrappeTestCase):
	def setUp(self):
		self._variance = (
			frappe.db.get_single_value("Budjet Sozlamalari", "variance_foiz"),
			frappe.db.get_single_value("Budjet Sozlamalari", "variance_summa"),
		)
		# oylik budjet (bitta katta chiqim moddasi — fakt 0, og'ish 100%)
		if not frappe.db.exists("Oylik Budjet", {"oy": TEST_OY, "docstatus": ("<", 2)}):
			frappe.get_doc(
				{
					"doctype": "Oylik Budjet",
					"oy": TEST_OY,
					"kurs": 12000,
					"zaxira": 15 * MLN,
					"moddalar": [
						{"nomi": "Test katta modda", "turi": "Chiqim", "reja": 100 * MLN},
						{"nomi": "Test kichik modda", "turi": "Chiqim", "reja": 1 * MLN},
					],
				}
			).insert()

	def tearDown(self):
		frappe.db.set_single_value("Budjet Sozlamalari", "variance_foiz", self._variance[0] or 10)
		frappe.db.set_single_value("Budjet Sozlamalari", "variance_summa", self._variance[1] or 5 * MLN)
		for dt, filtr in (
			("Oy Yopilishi", {"oy": TEST_OY}),
			("Tolov Sorovi", {"izoh": ("like", "TEST oy qulf%")}),
			("Oylik Budjet", {"oy": TEST_OY}),
		):
			for n in frappe.get_all(dt, filters=filtr, pluck="name"):
				d = frappe.get_doc(dt, n)
				if d.docstatus == 1:
					d.flags.ignore_links = True
					d.cancel()
				frappe.delete_doc(dt, n, force=True)

	def _yopilish(self):
		doc = frappe.get_doc({"doctype": "Oy Yopilishi", "oy": TEST_OY})
		doc.insert()
		return doc

	def test_hisobla_va_izoh_sharti(self):
		doc = self._yopilish()
		doc.hisobla()
		self.assertEqual(len(doc.variance), 2)
		katta = next(v for v in doc.variance if v.nomi == "Test katta modda")
		kichik = next(v for v in doc.variance if v.nomi == "Test kichik modda")
		# 100 mln og'ish (100%) > 10% va > 5 mln -> izoh shart
		self.assertTrue(katta.izoh_shart)
		# 1 mln og'ish — summa chegarasidan kichik -> izoh shart emas
		self.assertFalse(kichik.izoh_shart)

	def test_sababsiz_yopilmaydi(self):
		doc = self._yopilish()
		doc.kassa_tekshirildi = 1
		self.assertRaises(frappe.ValidationError, doc.submit)

	def test_kassa_belgisisiz_yopilmaydi(self):
		doc = self._yopilish()
		doc.hisobla()
		for v in doc.variance:
			v.sabab = "Test sabab"
		self.assertRaises(frappe.ValidationError, doc.submit)

	def test_qulf_va_qayta_ochish(self):
		# qulfgacha so'rov kiritiladi
		s1 = frappe.get_doc(
			{
				"doctype": "Tolov Sorovi", "transaction_type": "Расход",
				"company": "Target Zenit", "sana": f"{TEST_OY}-10",
				"party_type": "Xarajatlar - TZ",
				"expense_account": "Visa xarajatlari - TZ",
				"mode_of_payment": "Наличый UZS", "summa": 1 * MLN,
				"izoh": "TEST oy qulf 1",
			}
		).insert()

		doc = self._yopilish()
		doc.hisobla()
		doc.kassa_tekshirildi = 1
		for v in doc.variance:
			v.sabab = "Test sabab"
			v.chora = "Test chora"
		doc.submit()
		self.assertTrue(oy_yopilganmi(TEST_OY))
		self.assertEqual(doc.holat, "Yopilgan")

		# yopilgan oyga yangi so'rov — xato
		self.assertRaises(
			frappe.ValidationError,
			frappe.get_doc(
				{
					"doctype": "Tolov Sorovi", "transaction_type": "Расход",
					"company": "Target Zenit", "sana": f"{TEST_OY}-11",
					"party_type": "Xarajatlar - TZ",
					"expense_account": "Visa xarajatlari - TZ",
					"mode_of_payment": "Наличый UZS", "summa": 2 * MLN,
					"izoh": "TEST oy qulf 2",
				}
			).insert,
		)
		# mavjud so'rovni tahrirlash ham xato
		s1.reload()
		s1.summa = 3 * MLN
		self.assertRaises(frappe.ValidationError, s1.save)

		# sababsiz qayta ochib bo'lmaydi
		self.assertRaises(frappe.ValidationError, oyni_qayta_och, doc.name, " ")

		# qayta ochish -> tahrir yana mumkin
		oyni_qayta_och(doc.name, "Kech kelgan hujjat kiritiladi")
		self.assertFalse(oy_yopilganmi(TEST_OY))
		s1.reload()
		s1.summa = 3 * MLN
		s1.save()  # endi xato yo'q
		self.assertEqual(s1.tasdiq_holati, "Kutilmoqda")

	def test_dublikat_yopilish(self):
		self._yopilish()
		self.assertRaises(frappe.ValidationError, self._yopilish)
