# Copyright (c) 2026, Target Zenit
"""Yillik Budjet — phasing, fiskal oylar, limit generatsiyasi, 12 oylik ko'rinish."""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import flt

from target_zenit.target_zenit.doctype.yillik_budjet.yillik_budjet import yil_oylari

MLN = 1_000_000.0
TEST_YIL = 2031  # real ma'lumotlar bilan to'qnashmasligi uchun uzoq yil


def katalog_moddasi(kod, **k):
	if frappe.db.exists("Budjet Modda Katalogi", kod):
		return kod
	frappe.get_doc(
		{
			"doctype": "Budjet Modda Katalogi",
			"kod": kod,
			"nomi": k.get("nomi", kod),
			"turi": k.get("turi", "Chiqim"),
			"dds_kategoriya": k.get("kategoriya", "Operatsion"),
			"faol": 1,
			"taqsimot_default": k.get("taqsimot", "Ish kunlariga teng"),
		}
	).insert(ignore_permissions=True)
	return kod


class TestYillikBudjet(FrappeTestCase):
	def tearDown(self):
		for n in frappe.get_all(
			"Yillik Budjet", filters={"yil": TEST_YIL}, pluck="name"
		):
			d = frappe.get_doc("Yillik Budjet", n)
			if d.docstatus == 1:
				d.cancel()
			frappe.delete_doc("Yillik Budjet", d.name, force=True)
		for n in frappe.get_all(
			"Oylik Budjet", filters={"oy": ("like", f"{TEST_YIL}-%")}, pluck="name"
		):
			frappe.delete_doc("Oylik Budjet", n, force=True)

	def test_fiskal_oylar_sentabr(self):
		"""Sentabr boshlanishi: 2031 -> 2031-09 … 2032-08."""
		oylar = yil_oylari(TEST_YIL)
		self.assertEqual(oylar[0], f"{TEST_YIL}-09")
		self.assertEqual(oylar[3], f"{TEST_YIL}-12")
		self.assertEqual(oylar[4], f"{TEST_YIL + 1}-01")
		self.assertEqual(oylar[-1], f"{TEST_YIL + 1}-08")
		self.assertEqual(len(oylar), 12)

	def _yillik(self, qatorlar):
		doc = frappe.get_doc(
			{"doctype": "Yillik Budjet", "yil": TEST_YIL, "kurs": 12000, "qatorlar": qatorlar}
		)
		doc.insert()
		return doc

	def test_phasing_va_jami(self):
		k1 = katalog_moddasi("TST-OP-1", nomi="Test oshxona")
		k2 = katalog_moddasi("TST-TU-1", nomi="Test tushum", turi="Tushum")
		k3 = katalog_moddasi("TST-OP-2", nomi="Test arenda $")

		doc = self._yillik([
			{"katalog": k1, "yillik_summa": 120 * MLN, "phasing": "Teng taqsim"},
			{"katalog": k2, "phasing": "Qo'lda", "oy_01": 50 * MLN, "oy_04": 70 * MLN},
			{"katalog": k3, "valyuta_summa": 1000, "phasing": "Teng taqsim"},
		])

		q1 = doc.qatorlar[0]
		self.assertAlmostEqual(q1.oy_01 / MLN, 10.0, places=2)
		self.assertAlmostEqual(sum(flt(q1.get(f"oy_{i:02d}")) for i in range(1, 13)) / MLN,
							   120.0, places=2)

		q2 = doc.qatorlar[1]
		self.assertAlmostEqual(q2.yillik_summa / MLN, 120.0, places=2)  # qo'lda: yig'indi

		q3 = doc.qatorlar[2]
		self.assertAlmostEqual(q3.yillik_summa, 1000 * 12000, places=2)  # $ x kurs

		self.assertAlmostEqual(doc.tushum_jami / MLN, 120.0, places=2)
		self.assertAlmostEqual(doc.chiqim_jami, 120 * MLN + 12_000_000, places=2)

	def test_dublikat_modda(self):
		k1 = katalog_moddasi("TST-OP-1", nomi="Test oshxona")
		self.assertRaises(
			frappe.ValidationError,
			self._yillik,
			[{"katalog": k1, "yillik_summa": 1}, {"katalog": k1, "yillik_summa": 2}],
		)

	def test_limit_generatsiyasi_va_bekor(self):
		k1 = katalog_moddasi("TST-OP-1", nomi="Test oshxona")
		doc = self._yillik([{"katalog": k1, "yillik_summa": 120 * MLN, "phasing": "Teng taqsim"}])
		doc.submit()

		limitlar = frappe.get_all(
			"Budjet Oy Limiti", filters={"yillik_budjet": doc.name},
			fields=["oy", "limit"], order_by="oy",
		)
		self.assertEqual(len(limitlar), 12)
		self.assertEqual(limitlar[0].oy, f"{TEST_YIL}-09")  # fiskal boshlanish
		self.assertEqual(limitlar[-1].oy, f"{TEST_YIL + 1}-08")
		dek = next(x for x in limitlar if x.oy == f"{TEST_YIL}-12")
		self.assertAlmostEqual(dek.limit / MLN, 10.0, places=2)
		self.assertEqual(doc.holat, "Tasdiqlangan")

		doc.cancel()
		self.assertEqual(
			frappe.db.count("Budjet Oy Limiti", {"yillik_budjet": doc.name}), 0
		)

	def test_oylik_yillikdan(self):
		"""Tasdiqlangan yillikdan oylik qoralama yaratish."""
		from target_zenit.target_zenit.api.budjet import oylik_rejani_yillikdan_toldir

		k1 = katalog_moddasi("TST-OP-1", nomi="Test oshxona")
		k2 = katalog_moddasi("TST-TU-1", nomi="Test tushum", turi="Tushum")
		doc = self._yillik([
			{"katalog": k1, "yillik_summa": 120 * MLN, "phasing": "Teng taqsim"},
			{"katalog": k2, "yillik_summa": 240 * MLN, "phasing": "Teng taqsim"},
		])
		doc.submit()

		oy = f"{TEST_YIL}-10"
		oylik = frappe.get_doc("Oylik Budjet", oylik_rejani_yillikdan_toldir(oy))
		self.assertEqual(oylik.docstatus, 0)  # QORALAMA — buxgalter ko'radi
		self.assertEqual(len(oylik.moddalar), 2)
		m1 = next(m for m in oylik.moddalar if m.katalog == k1)
		self.assertAlmostEqual(m1.reja / MLN, 10.0, places=2)
		self.assertEqual(m1.turi, "Chiqim")
		self.assertAlmostEqual(oylik.tushum_jami / MLN, 20.0, places=2)

		# ikkinchi marta — xato (allaqachon bor)
		self.assertRaises(
			frappe.ValidationError, oylik_rejani_yillikdan_toldir, oy
		)
		doc.cancel()

	def test_yillik_panel_zanjiri(self):
		"""12 oylik ko'rinish: 12 oy, qoldiq keyingi oyga o'tadi, limit = reja."""
		from target_zenit.target_zenit.api.budjet import yillik_panel

		k1 = katalog_moddasi("TST-OP-1", nomi="Test oshxona")
		doc = self._yillik([{"katalog": k1, "yillik_summa": 120 * MLN, "phasing": "Teng taqsim"}])
		doc.submit()

		p = yillik_panel(TEST_YIL)
		self.assertEqual(len(p["oylar"]), 12)
		self.assertEqual(p["oylar"][0]["oy"], f"{TEST_YIL}-09")
		self.assertEqual(p["yillik"]["name"], doc.name)

		for i, x in enumerate(p["oylar"]):
			# reja manbasi — yillik oy limiti (oylik budjet tuzilmagan)
			self.assertEqual(x["manba"], "limit")
			self.assertAlmostEqual(x["reja_chiqim"] / MLN, 10.0, places=2)
			if i:
				# oy boshi = o'tgan oy oxiri (zanjir uzilmaydi)
				self.assertAlmostEqual(
					x["ochilish"], p["oylar"][i - 1]["qoldiq"], places=2
				)
		doc.cancel()

	def test_oy_oxirida_tolanmagan_keyingi_oyga_suriladi(self):
		"""Pul yetmasa xarajat keyingi oy navbatining boshiga o'tadi."""
		from datetime import date

		from target_zenit.target_zenit.api.budjet import _kunlar_engine

		budjet = frappe._dict(
			oy=f"{TEST_YIL}-10", kurs=1, zaxira=0, boshlangich_qoldiq=100.0,
			boshlangich_sana=f"{TEST_YIL}-10-01", moddalar=[],
		)
		fakt = {
			"modda_jami": {}, "modda_kunlik": {}, "modda_schyot": {}, "modda_mop": {},
			"kun_kirim": {}, "kun_chiqim": {}, "yolda": {},
			"taqsimlanmagan": {"kirim": 0, "chiqim": 0, "yozuvlar": [], "schyot_kesim": {}},
			"overdraft": {"olindi": 0, "qaytarildi": 0},
		}
		# o'tgan oydan 150 surilgan, kassada 100 — 100 to'lanadi, 50 keyingi oyga
		surilgan = [{
			"tur": "sorov", "sorov": None, "nomi": "Ijara", "muhimlik": "Suriladigan",
			"muddat": None, "sana": date(TEST_YIL, 9, 25), "asl_kun": 25,
			"qisman": True, "qolgan": 150.0, "mop": "", "modda": "Ijara",
		}]
		chiqdi = []
		days = _kunlar_engine(
			budjet, fakt, [], 1, 31, set(range(1, 32)), {},
			oldingi_carry=surilgan, carry_out=chiqdi,
		)
		self.assertAlmostEqual(days[0]["paid"], 100.0, places=2)
		self.assertAlmostEqual(days[-1]["bal"], 0.0, places=2)
		self.assertEqual(len(chiqdi), 1)
		self.assertAlmostEqual(chiqdi[0]["qolgan"], 50.0, places=2)
		# kiruvchi ro'yxat o'zgarmaydi (nusxa olinadi)
		self.assertAlmostEqual(surilgan[0]["qolgan"], 150.0, places=2)
