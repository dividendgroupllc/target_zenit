# Copyright (c) 2026, Target Zenit
"""Tolov Sorovi — 3-bosqich: CEO tasdiq oqimi (maker-checker) testlari."""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import flt

from target_zenit.target_zenit.api.budjet import (
	_mop_valyutalari,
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

	def tearDown(self):
		frappe.db.set_single_value(
			"Budjet Sozlamalari", "ceo_tasdiq_chegarasi", self._eski_chegara or 0
		)
		for n in frappe.get_all(
			"Tolov Sorovi", filters={"izoh": ("like", "TEST tasdiq%")}, pluck="name"
		):
			frappe.delete_doc("Tolov Sorovi", n, force=True)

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
