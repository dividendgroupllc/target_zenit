# Copyright (c) 2026, Target Zenit
"""Virement — 6-bosqich: nol-sum ko'chirish, contingency, DOA, bekor qilish."""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import flt

MLN = 1_000_000.0
TEST_OY = "2033-08"  # boshqa testlar bilan to'qnashmaydigan oy


def katalog(kod, **k):
	if not frappe.db.exists("Budjet Modda Katalogi", kod):
		frappe.get_doc(
			{
				"doctype": "Budjet Modda Katalogi",
				"kod": kod,
				"nomi": k.get("nomi", kod),
				"turi": k.get("turi", "Chiqim"),
				"dds_kategoriya": "Operatsion",
				"faol": k.get("faol", 1),
				"contingency": k.get("contingency", 0),
			}
		).insert(ignore_permissions=True)
	return kod


def limit(modda, summa):
	frappe.get_doc(
		{
			"doctype": "Budjet Oy Limiti",
			"oy": TEST_OY,
			"modda": modda,
			"limit": summa,
			"manba_hujjat": "TEST",
		}
	).insert(ignore_permissions=True)


def limit_qiymati(modda):
	return flt(
		frappe.db.get_value("Budjet Oy Limiti", {"oy": TEST_OY, "modda": modda}, "limit")
	)


def virement(**k):
	doc = frappe.get_doc(
		{
			"doctype": "Virement",
			"oy": TEST_OY,
			"manba_modda": k.get("manba", "TSTV-A"),
			"maqsad_modda": k.get("maqsad", "TSTV-B"),
			"summa": k["summa"],
			"sabab": k.get("sabab", "Test ko'chirish"),
		}
	)
	doc.insert()
	if k.get("submit", True):
		doc.submit()
	return doc


class TestVirement(FrappeTestCase):
	def setUp(self):
		self._chegara = frappe.db.get_single_value(
			"Budjet Sozlamalari", "virement_chegarasi"
		)
		katalog("TSTV-A", nomi="Test manba")
		katalog("TSTV-B", nomi="Test maqsad")
		katalog("TSTV-T", nomi="Test tushum", turi="Tushum")
		katalog("TSTV-Z", nomi="Test zaxira", contingency=1)
		limit("TSTV-A", 50 * MLN)
		limit("TSTV-B", 10 * MLN)

	def tearDown(self):
		frappe.db.set_single_value(
			"Budjet Sozlamalari", "virement_chegarasi", self._chegara or 0
		)
		for n in frappe.get_all("Virement", filters={"oy": TEST_OY}, pluck="name"):
			d = frappe.get_doc("Virement", n)
			if d.docstatus == 1:
				d.cancel()
			frappe.delete_doc("Virement", n, force=True)
		for n in frappe.get_all(
			"Budjet Oy Limiti", filters={"oy": TEST_OY}, pluck="name"
		):
			frappe.delete_doc("Budjet Oy Limiti", n, force=True)
		for kod in ("TSTV-A", "TSTV-B", "TSTV-T", "TSTV-Z"):
			if frappe.db.exists("Budjet Modda Katalogi", kod):
				frappe.delete_doc("Budjet Modda Katalogi", kod, force=True)

	def test_nol_sum_kochirish_va_bekor(self):
		v = virement(summa=20 * MLN)
		self.assertAlmostEqual(limit_qiymati("TSTV-A") / MLN, 30.0, places=2)
		self.assertAlmostEqual(limit_qiymati("TSTV-B") / MLN, 30.0, places=2)
		self.assertEqual(v.holat, "Tasdiqlangan")

		v.cancel()
		self.assertAlmostEqual(limit_qiymati("TSTV-A") / MLN, 50.0, places=2)
		self.assertAlmostEqual(limit_qiymati("TSTV-B") / MLN, 10.0, places=2)

	def test_mavjuddan_ortiq_kochirib_bolmaydi(self):
		self.assertRaises(frappe.ValidationError, virement, summa=60 * MLN)

	def test_contingencyga_qoshib_bolmaydi(self):
		limit("TSTV-Z", 30 * MLN)
		# zaxiraga qo'shish — xato
		self.assertRaises(
			frappe.ValidationError, virement, maqsad="TSTV-Z", summa=5 * MLN
		)
		# zaxiradan olish — mumkin
		v = virement(manba="TSTV-Z", maqsad="TSTV-B", summa=5 * MLN)
		self.assertAlmostEqual(limit_qiymati("TSTV-Z") / MLN, 25.0, places=2)
		v.cancel()

	def test_turlar_mos_bolishi_shart(self):
		limit("TSTV-T", 30 * MLN)
		self.assertRaises(
			frappe.ValidationError, virement, manba="TSTV-T", summa=5 * MLN
		)

	def test_ozi_oziga_va_sababsiz(self):
		self.assertRaises(
			frappe.ValidationError, virement, maqsad="TSTV-A", summa=1 * MLN
		)
		self.assertRaises(
			frappe.ValidationError, virement, summa=1 * MLN, sabab="  "
		)

	def test_maqsadda_limiti_yoq_modda(self):
		"""Maqsad yillikda bo'lmasa — yangi limit qatori ochiladi."""
		katalog("TSTV-C", nomi="Yillikda yo'q modda")
		try:
			v = virement(maqsad="TSTV-C", summa=7 * MLN)
			self.assertAlmostEqual(limit_qiymati("TSTV-C") / MLN, 7.0, places=2)
			v.cancel()
			self.assertAlmostEqual(limit_qiymati("TSTV-C") / MLN, 0.0, places=2)
		finally:
			if frappe.db.exists("Budjet Modda Katalogi", "TSTV-C"):
				frappe.delete_doc("Budjet Modda Katalogi", "TSTV-C", force=True)

	def test_doa_chegarasi(self):
		"""Chegaradan katta virement faqat CEO/SM; kichigi moliyachi vakolatida."""
		frappe.db.set_single_value(
			"Budjet Sozlamalari", "virement_chegarasi", 10 * MLN
		)
		# Administrator (SM) — katta ham o'tadi
		v = virement(summa=20 * MLN)
		v.cancel()
