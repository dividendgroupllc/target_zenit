# Copyright (c) 2026, Target Zenit
"""Prognoz + 13 hafta — 7-bosqich testlari."""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import flt

from target_zenit.target_zenit.doctype.prognoz.prognoz import fiskal_yil

MLN = 1_000_000.0
TEST_YIL = 2035  # boshqa testlar bilan to'qnashmaydigan fiskal yil


def katalog(kod, **k):
	if not frappe.db.exists("Budjet Modda Katalogi", kod):
		frappe.get_doc(
			{
				"doctype": "Budjet Modda Katalogi",
				"kod": kod,
				"nomi": k.get("nomi", kod),
				"turi": k.get("turi", "Chiqim"),
				"dds_kategoriya": "Operatsion",
				"faol": 1,
			}
		).insert(ignore_permissions=True)
	return kod


class TestPrognoz(FrappeTestCase):
	def setUp(self):
		katalog("TSTP-A", nomi="Prognoz test modda")
		# fiskal yil bo'ylab har oyga 10 mln limit
		from target_zenit.target_zenit.doctype.yillik_budjet.yillik_budjet import (
			yil_oylari,
		)

		for oy in yil_oylari(TEST_YIL):
			if not frappe.db.exists("Budjet Oy Limiti", {"oy": oy, "modda": "TSTP-A"}):
				frappe.get_doc(
					{
						"doctype": "Budjet Oy Limiti",
						"oy": oy,
						"modda": "TSTP-A",
						"limit": 10 * MLN,
						"manba_hujjat": "TEST",
					}
				).insert(ignore_permissions=True)

	def tearDown(self):
		for n in frappe.get_all(
			"Prognoz", filters={"yil": TEST_YIL}, pluck="name"
		):
			frappe.delete_doc("Prognoz", n, force=True)
		for n in frappe.get_all(
			"Budjet Oy Limiti", filters={"modda": "TSTP-A"}, pluck="name"
		):
			frappe.delete_doc("Budjet Oy Limiti", n, force=True)
		if frappe.db.exists("Budjet Modda Katalogi", "TSTP-A"):
			frappe.delete_doc("Budjet Modda Katalogi", "TSTP-A", force=True)

	def test_fiskal_yil(self):
		"""Sentabr boshlanishi: avgust o'tgan yilga, sentabr yangi yilga."""
		self.assertEqual(fiskal_yil("2035-09"), 2035)
		self.assertEqual(fiskal_yil("2035-12"), 2035)
		self.assertEqual(fiskal_yil("2036-01"), 2035)
		self.assertEqual(fiskal_yil("2036-08"), 2035)
		self.assertEqual(fiskal_yil("2036-09"), 2036)

	def test_hisobla_va_qolda_prognoz_saqlanadi(self):
		"""Fakt oylar 0 (Kassa yo'q), prognoz oylar limitdan; qo'lda kiritilgani saqlanadi."""
		doc = frappe.get_doc(
			{"doctype": "Prognoz", "versiya_oyi": f"{TEST_YIL}-12"}  # 3+9
		).insert()
		doc.hisobla()
		self.assertEqual(doc.korinish, "3+9")
		q = next(x for x in doc.qatorlar if x.katalog == "TSTP-A")
		# fakt oylar (sen,okt,noy) = 0; prognoz oylar = limit 10
		self.assertAlmostEqual(flt(q.oy_01), 0, places=2)
		self.assertAlmostEqual(q.oy_04 / MLN, 10.0, places=2)  # dekabr = prognoz
		self.assertAlmostEqual(q.limit_jami / MLN, 120.0, places=2)
		self.assertAlmostEqual(q.yillik_prognoz / MLN, 90.0, places=2)  # 9 oy x 10

		# moliyachi dekabr prognozini qo'lda o'zgartiradi
		q.oy_04 = 25 * MLN
		doc.save()
		doc.hisobla()  # qayta hisoblash qo'lda kiritilganini SAQLAYDI
		q = next(x for x in doc.qatorlar if x.katalog == "TSTP-A")
		self.assertAlmostEqual(q.oy_04 / MLN, 25.0, places=2)
		self.assertAlmostEqual(q.yillik_prognoz / MLN, 105.0, places=2)
		self.assertAlmostEqual(q.farq / MLN, -15.0, places=2)  # 105 - 120

	def test_dublikat_versiya(self):
		frappe.get_doc(
			{"doctype": "Prognoz", "versiya_oyi": f"{TEST_YIL}-10"}
		).insert()
		self.assertRaises(
			frappe.ValidationError,
			frappe.get_doc({"doctype": "Prognoz", "versiya_oyi": f"{TEST_YIL}-10"}).insert,
		)

	def test_kassa_13_hafta_tuzilishi(self):
		"""13 hafta API: 13 hafta, sanalar ketma-ket, dushanbaga yakorlangan."""
		from target_zenit.target_zenit.api.budjet import kassa_13_hafta

		natija = kassa_13_hafta()
		haftalar = natija["haftalar"]
		self.assertEqual(len(haftalar), 13)
		import datetime

		boshi = datetime.date.fromisoformat(haftalar[0]["boshi"])
		self.assertEqual(boshi.weekday(), 0)  # dushanba
		for i in range(1, 13):
			oldingi = datetime.date.fromisoformat(haftalar[i - 1]["boshi"])
			joriy = datetime.date.fromisoformat(haftalar[i]["boshi"])
			self.assertEqual((joriy - oldingi).days, 7)
