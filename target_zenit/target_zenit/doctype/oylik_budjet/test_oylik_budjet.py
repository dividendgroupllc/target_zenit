# Copyright (c) 2026, Target Zenit
"""Oylik budjet — qabul testlari (texnik topshiriqdagi 8-bo'lim).

Eslatma: navbat misoli (2-test) texnik topshiriqda kassa-kassa bo'lingan
hisob bilan keltirilgan (46,5 dan 3,6 to'lanadi), lekin topshiriqning o'zi
v1 da YAGONA pul havzasiga ruxsat beradi — biz yagona havza bilan ishlaymiz,
shuning uchun kutilmalar yagona havza bo'yicha: 46,5 dan 21,7 to'lanadi
(zaxira 15 saqlanadi), qolgani suriladi.
"""

from datetime import date

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import flt

from target_zenit.target_zenit.api.budjet import (
	OVERDRAFT_PARTIES,
	_fakt_yigish,
	_kassa_yozuvlari,
	_kunlar_engine,
	_oy_oqimi,
	_qoidalar,
	_taqsimla,
	_uzs,
	_yozuv_moddasi,
)

MLN = 1_000_000.0


def sorov(**k):
	"""Sinov uchun yengil to'lov so'rovi obyekti."""
	s = frappe._dict(
		name=k.get("name", "TS-TEST"),
		sana=date(2026, 12, k.get("kun", 5)),
		kun=k.get("kun", 5),
		transaction_type=k.get("tur", "Расход"),
		party_type=k.get("party_type", "Supplier"),
		party=k.get("party", ""),
		expense_account=k.get("expense_account", ""),
		payment_category=k.get("payment_category", ""),
		mode_of_payment=k.get("mop", "Наличый UZS"),
		summa=k["summa"],
		tolangan_summa=0,
		muhimlik=k.get("muhimlik", "Suriladigan"),
		muddat=k.get("muddat"),
		qisman_mumkin=k.get("qisman", 1),
		izoh=k.get("izoh", ""),
		holat="Navbatda",
	)
	s.qolgan_uzs = flt(s.summa)
	return s


def bosh_budjet(**k):
	b = frappe.new_doc("Oylik Budjet")
	b.oy = k.get("oy", "2026-12")
	b.kurs = k.get("kurs", 11930)
	b.zaxira = k.get("zaxira", 15 * MLN)
	b.boshlangich_qoldiq = k.get("boshlangich", 0)
	b.boshlangich_sana = k.get("sana", date(2026, 12, 1))
	for m in k.get("moddalar", []):
		b.append("moddalar", m)
	return b


class TestOylikBudjet(FrappeTestCase):
	# ------------------------------------------------- 1. reja jami (dekabr)
	def test_dekabr_reja_jami(self):
		"""Buxgalter Excel'idagi dekabr raqamlari: oy oxiri qoldiq -611,6 mln."""
		b = bosh_budjet(
			boshlangich=121.65 * MLN,
			sana=date(2026, 12, 5),
			moddalar=[
				# tushum (798,66 mln)
				{"nomi": "O'quv to'lovi — dekabr", "turi": "Tushum", "reja": 683.7 * MLN},
				{"nomi": "Eski qarzdan", "turi": "Tushum", "reja": 73 * MLN},
				{"nomi": "Elektr zaryad", "turi": "Tushum", "reja": 20 * MLN},
				{"nomi": "Kitob", "turi": "Tushum", "reja": 14.95 * MLN},
				{"nomi": "Forma", "turi": "Tushum", "reja": 7.01 * MLN},
				# chiqim (1 531,89 mln)
				{"nomi": "Oylik — noyabr", "turi": "Chiqim", "reja": 636 * MLN},
				{"nomi": "Arenda — dekabr", "turi": "Chiqim", "valyuta_summa": 25587},
				{"nomi": "Oshxona", "turi": "Chiqim", "reja": 120 * MLN},
				{"nomi": "Sud / boj", "turi": "Chiqim", "reja": 100 * MLN},
				{"nomi": "Kommunal va aloqa", "turi": "Chiqim", "reja": 70 * MLN},
				{"nomi": "Vozvrat", "turi": "Chiqim", "reja": 64.15 * MLN},
				{"nomi": "Boshqa xarajatlar", "turi": "Chiqim", "reja": 57 * MLN},
				{"nomi": "Arenda qarzi", "turi": "Chiqim", "reja": 46.5 * MLN},
				{"nomi": "Soliqlar", "turi": "Chiqim", "reja": 42.68 * MLN},
				{"nomi": "Oylik qarzi", "turi": "Chiqim", "reja": 28.37 * MLN},
				{"nomi": "Yotoqxona arendasi", "turi": "Chiqim", "valyuta_summa": 1701},
				{"nomi": "Kvartira", "turi": "Chiqim", "valyuta_summa": 1388},
				{"nomi": "Tadbirlar", "turi": "Chiqim", "reja": 15 * MLN},
				{"nomi": "Kredit foizlari", "turi": "Chiqim", "reja": 10.04 * MLN},
			],
		)
		b.moddalarni_hisobla()
		b.jamini_hisobla()

		# $ moddalar kurs bilan: 25 587$ x 11 930 = 305,25 mln
		arenda = next(m for m in b.moddalar if m.nomi == "Arenda — dekabr")
		self.assertAlmostEqual(arenda.reja / MLN, 305.25, places=1)

		self.assertAlmostEqual(b.tushum_jami / MLN, 798.66, places=1)
		self.assertAlmostEqual(b.chiqim_jami / MLN, 1531.9, delta=0.3)
		self.assertAlmostEqual(b.yakuniy_qoldiq / MLN, -611.6, delta=0.3)

	# ----------------------------------------------- 2. navbat algoritmi
	def test_navbat_misoli(self):
		"""5-dekabr misoli: zaxira 15, boshlang'ich 55,9 (37,3 naqd + 18,6 bank)."""
		b = bosh_budjet(boshlangich=55.9 * MLN, sana=date(2026, 12, 5))
		b.append("moddalar", {"nomi": "x", "turi": "Chiqim", "taqsimot": "Bir martalik"})

		sorovlar = [
			sorov(name="S1", summa=4.2 * MLN, muhimlik="Majburiy"),
			sorov(name="S2", summa=15 * MLN, muhimlik="Majburiy", mop="Bank 001"),
			sorov(name="S3", summa=46.5 * MLN, muhimlik="Muddatli",
				  muddat=date(2026, 12, 10), mop="Bank 001", qisman=1),
			sorov(name="S4", summa=15 * MLN, muhimlik="Suriladigan"),
		]
		fakt = {"modda_jami": {}, "modda_kunlik": {}, "kun_kirim": {}, "kun_chiqim": {},
				"taqsimlanmagan": {"kirim": 0, "chiqim": 0, "yozuvlar": []},
				"overdraft": {"olindi": 0, "qaytarildi": 0}, "yolda": {}}
		ish = {d for d in range(1, 32) if date(2026, 12, d).weekday() != 6}

		days = _kunlar_engine(b, fakt, sorovlar, bugun=5, kunlar=31,
							  ish_kunlari=ish, otgan_profil={})
		kun5 = next(x for x in days if x["d"] == 5)
		qaror = {r["sorov"]: r for r in kun5["rows"]}

		# Majburiylar to'liq to'lanadi
		self.assertEqual(qaror["S1"]["st"], "tolanadi")
		self.assertEqual(qaror["S2"]["st"], "tolanadi")
		# Muddatli qisman: 55,9 - 4,2 - 15 = 36,7; zaxira 15 -> 21,7 to'lanadi
		self.assertEqual(qaror["S3"]["st"], "qisman")
		self.assertAlmostEqual(qaror["S3"]["tolanadi"] / MLN, 21.7, places=1)
		self.assertAlmostEqual(qaror["S3"]["qoladi"] / MLN, 24.8, places=1)
		# Suriladigan: zaxira sabab suriladi
		self.assertEqual(qaror["S4"]["st"], "surildi")
		# Kun oxiri = zaxira
		self.assertAlmostEqual(kun5["bal"] / MLN, 15.0, places=1)

		# surilganlar 7-kunga (6 — yakshanba, lekin navbat har kuni ishlaydi):
		# 6-kunda kirim yo'q, zaxira ostida — yana suriladi
		kun6 = next(x for x in days if x["d"] == 6)
		self.assertEqual(len(kun6["rows"]), 2)
		# surilgan to'lov asl sanasini saqlaydi
		self.assertTrue(all(r["asl_kun"] == 5 for r in kun6["rows"]))

	def test_muddatli_majburiyga_aylanadi(self):
		"""Muddati kelgan Muddatli to'lov zaxiradan ham o'tadi."""
		b = bosh_budjet(boshlangich=20 * MLN, sana=date(2026, 12, 5))
		b.append("moddalar", {"nomi": "x", "turi": "Chiqim", "taqsimot": "Bir martalik"})
		sorovlar = [sorov(name="S1", summa=18 * MLN, muhimlik="Muddatli",
						  muddat=date(2026, 12, 5), qisman=0)]
		fakt = {"modda_jami": {}, "modda_kunlik": {}, "kun_kirim": {}, "kun_chiqim": {},
				"taqsimlanmagan": {"kirim": 0, "chiqim": 0, "yozuvlar": []},
				"overdraft": {"olindi": 0, "qaytarildi": 0}, "yolda": {}}
		days = _kunlar_engine(b, fakt, sorovlar, bugun=5, kunlar=31,
							  ish_kunlari=set(range(1, 32)), otgan_profil={})
		kun5 = next(x for x in days if x["d"] == 5)
		r = kun5["rows"][0]
		self.assertEqual(r["muhimlik"], "Majburiy")
		self.assertEqual(r["st"], "tolanadi")  # 20 - 18 = 2 < zaxira, lekin Majburiy
		self.assertAlmostEqual(kun5["bal"] / MLN, 2.0, places=1)

	# -------------------------- 2b: reja ulushlari YAGONA navbatda qatnashadi
	def test_reja_ulushi_navbatda(self):
		"""Reja ulushi navbatga muhimligi bilan kiradi: Muddatli zaxirani buzmaydi,
		pul yetmasa qisman to'lanib qolgani keyingi kunga suriladi."""
		b = bosh_budjet(boshlangich=20 * MLN, sana=date(2026, 12, 5))
		b.append("moddalar", {"nomi": "Oshxona", "turi": "Chiqim", "reja": 30 * MLN,
							  "taqsimot": "Aniq sana", "sanalar": "5"})
		fakt = {"modda_jami": {}, "modda_kunlik": {}, "kun_kirim": {}, "kun_chiqim": {},
				"taqsimlanmagan": {"kirim": 0, "chiqim": 0, "yozuvlar": []},
				"overdraft": {"olindi": 0, "qaytarildi": 0}, "yolda": {}}
		m_name = b.moddalar[0].name

		days = _kunlar_engine(b, fakt, [], bugun=5, kunlar=31,
							  ish_kunlari=set(range(1, 32)), otgan_profil={},
							  plan_muhimlik={m_name: "Muddatli"})
		kun5 = next(x for x in days if x["d"] == 5)
		r = kun5["rows"][0]
		self.assertEqual(r["tur"], "reja")
		self.assertIsNone(r["sorov"])
		# 20 − zaxira 15 = 5 to'lanadi, 25 suriladi; kassa minusga TUSHMAYDI
		self.assertEqual(r["st"], "qisman")
		self.assertAlmostEqual(r["tolanadi"] / MLN, 5.0, places=1)
		self.assertAlmostEqual(kun5["bal"] / MLN, 15.0, places=1)
		self.assertAlmostEqual(kun5["carried"] / MLN, 25.0, places=1)
		# surilgan ulush keyingi kunda ham navbatda, asl kuni saqlanadi
		kun6 = next(x for x in days if x["d"] == 6)
		self.assertEqual(kun6["rows"][0]["asl_kun"], 5)

		# Majburiy bo'lsa — zaxiradan ham o'tadi, minusga tushadi
		days = _kunlar_engine(b, fakt, [], bugun=5, kunlar=31,
							  ish_kunlari=set(range(1, 32)), otgan_profil={},
							  plan_muhimlik={m_name: "Majburiy"})
		kun5 = next(x for x in days if x["d"] == 5)
		self.assertEqual(kun5["rows"][0]["st"], "tolanadi")
		self.assertAlmostEqual(kun5["bal"] / MLN, -10.0, places=1)

	def test_qolda_joylashuv_engine(self):
		"""1d ekran: qo'lda kunlarga joylashtirilgan reja qoidadan ustun, ochiq
		so'rov xronologik tartibda ulushlardan ayiriladi."""
		b = bosh_budjet(boshlangich=100 * MLN, sana=date(2026, 12, 5))
		b.append("moddalar", {"nomi": "Oylik", "turi": "Chiqim", "reja": 30 * MLN,
							  "taqsimot": "Ish kunlariga teng", "party_turi": "Employee"})
		m_name = b.moddalar[0].name
		s = sorov(name="S1", kun=7, summa=8 * MLN, muhimlik="Majburiy",
				  party_type="Employee", party="X")
		fakt = {"modda_jami": {}, "modda_kunlik": {}, "kun_kirim": {}, "kun_chiqim": {},
				"taqsimlanmagan": {"kirim": 0, "chiqim": 0, "yozuvlar": []},
				"overdraft": {"olindi": 0, "qaytarildi": 0}, "yolda": {}}

		days = _kunlar_engine(b, fakt, [s], bugun=5, kunlar=31,
							  ish_kunlari=set(range(1, 32)), otgan_profil={},
							  joylashuv={m_name: {7: 10 * MLN, 9: 20 * MLN}})
		kun5 = next(x for x in days if x["d"] == 5)
		self.assertFalse(kun5["rows"])  # qoida emas, joylashuv ishladi — 5-kunda yo'q
		kun7 = next(x for x in days if x["d"] == 7)
		# so'rov 8 ayirildi: reja ulushi 10−8=2 + so'rovning o'zi 8
		reja7 = next(r for r in kun7["rows"] if r["tur"] == "reja")
		sorov7 = next(r for r in kun7["rows"] if r["tur"] == "sorov")
		self.assertAlmostEqual(reja7["summa"] / MLN, 2.0, places=1)
		self.assertAlmostEqual(sorov7["summa"] / MLN, 8.0, places=1)
		kun9 = next(x for x in days if x["d"] == 9)
		self.assertAlmostEqual(
			sum(r["summa"] for r in kun9["rows"] if r["tur"] == "reja") / MLN, 20.0, places=1
		)

	# ------------------------------------------------- 3. taqsimlash
	def test_taqsimlash(self):
		m = frappe._dict(taqsimot="Aniq sana", sanalar="14,16")
		t = _taqsimla(m, 636 * MLN, 5, 31, set(range(1, 32)), None)
		self.assertAlmostEqual(t[14] / MLN, 318.0, places=1)
		self.assertAlmostEqual(t[16] / MLN, 318.0, places=1)

		# o'tib ketgan sana qolganlarga tushmaydi
		t = _taqsimla(m, 636 * MLN, 15, 31, set(range(1, 32)), None)
		self.assertAlmostEqual(t[16] / MLN, 636.0, places=1)
		self.assertNotIn(14, t)

		m = frappe._dict(taqsimot="Ish kunlariga teng", sanalar="")
		ish = {1, 2, 3, 4, 5}
		t = _taqsimla(m, 100 * MLN, 1, 31, ish, None)
		self.assertAlmostEqual(sum(t.values()) / MLN, 100.0, places=1)
		self.assertAlmostEqual(t[3] / MLN, 20.0, places=1)

		m = frappe._dict(taqsimot="O'tgan oy profili", sanalar="")
		profil = {1: 30.0, 2: 70.0}
		t = _taqsimla(m, 200 * MLN, 1, 31, set(range(1, 32)), profil)
		self.assertAlmostEqual(t[1] / MLN, 60.0, places=1)
		self.assertAlmostEqual(t[2] / MLN, 140.0, places=1)

		m = frappe._dict(taqsimot="Bir martalik", sanalar="")
		self.assertEqual(_taqsimla(m, 100 * MLN, 1, 31, ish, None), {})

	# ------------------------------------- 4. modda bog'lash va taqsimlanmagan
	def test_yozuv_moddaga_boglash(self):
		b = bosh_budjet(moddalar=[
			{"nomi": "O'quv to'lovi", "turi": "Tushum", "kirim_turi": "O'quv to'lovi"},
			{"nomi": "Investor", "turi": "Tushum", "kirim_turi": "Investor"},
			{"nomi": "Oshxona", "turi": "Chiqim",
			 "schyotlar": "5231 - Oziq-ovqat mahsulotlari - TZ"},
			{"nomi": "Oylik", "turi": "Chiqim", "party_turi": "Employee"},
			{"nomi": "Zaryad", "turi": "Tushum", "kirim_turi": "Elektr zaryad",
			 "kalit": "zaryad"},
		])
		q = _qoidalar(b)

		m = _yozuv_moddasi({"transaction_type": "Расход",
							"expense_account": "5231 - Oziq-ovqat mahsulotlari - TZ"}, q)
		self.assertEqual(m["nomi"], "Oshxona")

		m = _yozuv_moddasi({"transaction_type": "Расход", "party_type": "Employee"}, q)
		self.assertEqual(m["nomi"], "Oylik")

		m = _yozuv_moddasi({"transaction_type": "Приход", "party_type": "Customer",
							"payment_category": "O'quv to'lovi"}, q)
		self.assertEqual(m["nomi"], "O'quv to'lovi")

		m = _yozuv_moddasi({"transaction_type": "Приход", "party_type": "Shareholder"}, q)
		self.assertEqual(m["nomi"], "Investor")

		m = _yozuv_moddasi({"transaction_type": "Приход", "party_type": "Supplier",
							"remarks": "Elektr zaryad dekabr"}, q)
		self.assertEqual(m["nomi"], "Zaryad")

		# hech biriga tushmagan chiqim — None (ya'ni taqsimlanmagan)
		m = _yozuv_moddasi({"transaction_type": "Расход", "party_type": "Supplier",
							"expense_account": "Bank foize - TZ"}, q)
		self.assertIsNone(m)

	# --------------------------------------------------------- chetki holatlar
	def test_oy_formati_notogri(self):
		from target_zenit.target_zenit.api.budjet import _oy_chegara

		for yomon in ("2026-13", "2026", "abc", "", None, "2026-00"):
			self.assertRaises(frappe.ValidationError, _oy_chegara, yomon)

	def test_boshlanish_sana_kelajakda(self):
		"""Boshlang'ich sana bugundan keyin (xato) — bugunga bog'lanadi, crash yo'q."""
		b = bosh_budjet(boshlangich=50 * MLN, sana=date(2026, 12, 20))
		b.append("moddalar", {"nomi": "x", "turi": "Chiqim", "taqsimot": "Bir martalik"})
		fakt = {"modda_jami": {}, "modda_kunlik": {}, "kun_kirim": {}, "kun_chiqim": {},
				"taqsimlanmagan": {"kirim": 0, "chiqim": 0, "yozuvlar": []},
				"overdraft": {"olindi": 0, "qaytarildi": 0}, "yolda": {}}
		days = _kunlar_engine(b, fakt, [], bugun=5, kunlar=31,
							  ish_kunlari=set(range(1, 32)), otgan_profil={})
		self.assertEqual(len(days), 31)
		kun5 = next(x for x in days if x["d"] == 5)
		self.assertFalse(kun5["fakt"])
		self.assertAlmostEqual(kun5["open"] / MLN, 50.0, places=1)

	def test_zaxira_nol(self):
		"""Zaxira 0 — Suriladigan to'lov qoldiq 0 gacha to'lanadi."""
		b = bosh_budjet(boshlangich=10 * MLN, zaxira=0, sana=date(2026, 12, 5))
		b.append("moddalar", {"nomi": "x", "turi": "Chiqim", "taqsimot": "Bir martalik"})
		sorovlar = [sorov(name="S1", summa=25 * MLN, muhimlik="Suriladigan", qisman=1)]
		fakt = {"modda_jami": {}, "modda_kunlik": {}, "kun_kirim": {}, "kun_chiqim": {},
				"taqsimlanmagan": {"kirim": 0, "chiqim": 0, "yozuvlar": []},
				"overdraft": {"olindi": 0, "qaytarildi": 0}, "yolda": {}}
		days = _kunlar_engine(b, fakt, sorovlar, bugun=5, kunlar=31,
							  ish_kunlari=set(range(1, 32)), otgan_profil={})
		kun5 = next(x for x in days if x["d"] == 5)
		self.assertEqual(kun5["rows"][0]["st"], "qisman")
		self.assertAlmostEqual(kun5["rows"][0]["tolanadi"] / MLN, 10.0, places=1)
		self.assertAlmostEqual(kun5["bal"], 0.0, places=1)

	def test_otib_ketgan_aniq_sana_va_qisman_sorov(self):
		"""O'tgan 'aniq sana' reja yo'qolmaydi — bugunga suriladi; Qisman so'rov qolgani bilan navbatda."""
		b = bosh_budjet(boshlangich=100 * MLN, sana=date(2026, 12, 20))
		b.append("moddalar", {"nomi": "Oylik", "turi": "Chiqim", "reja": 50 * MLN,
							  "taqsimot": "Aniq sana", "sanalar": "14,16",
							  "party_turi": "Employee"})
		s = sorov(name="S1", kun=18, summa=30 * MLN, muhimlik="Majburiy",
				  party_type="Employee", party="X")
		s.tolangan_summa = 12 * MLN
		s.qolgan_uzs = 18 * MLN  # _sorovlar shunday hisoblaydi
		fakt = {"modda_jami": {}, "modda_kunlik": {}, "kun_kirim": {}, "kun_chiqim": {},
				"taqsimlanmagan": {"kirim": 0, "chiqim": 0, "yozuvlar": []},
				"overdraft": {"olindi": 0, "qaytarildi": 0}, "yolda": {}}
		days = _kunlar_engine(b, fakt, [s], bugun=20, kunlar=31,
							  ish_kunlari=set(range(1, 32)), otgan_profil={})
		kun20 = next(x for x in days if x["d"] == 20)
		# surilgan so'rovning faqat QOLGANI (18) bugunga keladi, asl kuni 18
		self.assertAlmostEqual(kun20["rows"][0]["tolanadi"] / MLN, 18.0, places=1)
		self.assertEqual(kun20["rows"][0]["asl_kun"], 18)
		# 14,16 sanalari o'tgan, lekin pul to'lanmagan: reja YO'QOLMAYDI —
		# so'rovning qolgani (18) ayirilgach, 32 mln bugungi navbatga tushadi
		# (to'lanmasa kundan kunga, oy oxirida keyingi oyga suriladi)
		self.assertAlmostEqual(
			sum(r["summa"] for r in kun20["reja_chiqim"]) / MLN, 32.0, places=1
		)
		for x in days:
			if x["d"] != 20:
				self.assertFalse(x["reja_chiqim"], f"kun {x['d']} da kutilmagan reja chiqimi")

	def test_fakt_rekonsiliatsiyasi(self):
		"""Modda faktlari + taqsimlanmagan + overdraft = Kassa jami (oy bo'yicha)."""
		sanalar = frappe.get_all(
			"Kassa",
			filters={"docstatus": 1, "transaction_type": ("in", ["Приход", "Расход"])},
			pluck="date", limit=5000,
		)
		if not sanalar:
			self.skipTest("Kassa yozuvlari yo'q")
		# eng ko'p yozuvli oy
		hisob = {}
		for s in sanalar:
			hisob[str(s)[:7]] = hisob.get(str(s)[:7], 0) + 1
		oy = max(hisob, key=hisob.get)
		kurs = 11930

		b = bosh_budjet(oy=oy, moddalar=[
			{"nomi": "Oshxona", "turi": "Chiqim",
			 "schyotlar": "5231 - Oziq-ovqat mahsulotlari - TZ"},
			{"nomi": "Oylik", "turi": "Chiqim", "party_turi": "Employee"},
			{"nomi": "O'quv to'lovi", "turi": "Tushum", "kirim_turi": "O'quv to'lovi"},
			{"nomi": "Boshqa kirim", "turi": "Tushum", "kirim_turi": "Boshqa"},
		])
		fakt = _fakt_yigish(oy, _qoidalar(b), kurs)

		jami_hisoblangan = (
			sum(fakt["modda_jami"].values())
			+ fakt["taqsimlanmagan"]["kirim"] + fakt["taqsimlanmagan"]["chiqim"]
			+ fakt["overdraft"]["olindi"] + fakt["overdraft"]["qaytarildi"]
		)
		jami_togridan = sum(
			_uzs(r.amount, r.cash_account_currency, kurs, r.exchange_rate)
			for r in _kassa_yozuvlari(oy)
		)
		self.assertAlmostEqual(jami_hisoblangan, jami_togridan, places=2)

		# overdraft yozuvlari modda/taqsimlanmaganga TUSHMAGANINI tekshirish
		for y in fakt["taqsimlanmagan"]["yozuvlar"]:
			self.assertNotIn(y["kim"], OVERDRAFT_PARTIES)

	# ------------------------------- oy chegarasidan surilish (to'lanmagan xarajat)

	def test_otib_ketgan_aniq_sana_yoqolmaydi(self):
		"""Sanasi o'tib ketgan to'lanmagan reja bugungi navbatga tushadi."""
		m = frappe._dict(taqsimot="Aniq sana", sanalar="5,10", nomi="Arenda")
		ish = set(range(1, 32))
		# bugun 20-kun: 5 va 10 o'tib ketgan — reja yo'qolmaydi, 20-kunga tushadi
		taq = _taqsimla(m, 50 * MLN, 20, 31, ish, None)
		self.assertEqual(list(taq), [20])
		self.assertAlmostEqual(taq[20] / MLN, 50.0, places=2)
		# kelgusi sana bor bo'lsa — odatdagidek o'sha sanaga
		taq = _taqsimla(m, 50 * MLN, 7, 31, ish, None)
		self.assertEqual(list(taq), [10])

	def test_otgan_oy_rejasi_xarajat_bolib_suriladi(self):
		"""To'lanmagan reja keyingi oyga QOLDIQ emas, XARAJAT bo'lib o'tadi."""
		oy = "2025-02"  # uzoq o'tgan oy — real hujjatlar yo'q
		for n in frappe.get_all("Oylik Budjet", filters={"oy": oy}, pluck="name"):
			frappe.delete_doc("Oylik Budjet", n, force=True)
		b = frappe.new_doc("Oylik Budjet")
		b.oy = oy
		b.kurs = 12000
		b.zaxira = 0
		b.boshlangich_qoldiq = 10 * MLN
		b.append("moddalar", {"nomi": "TEST surilish — ijara", "turi": "Chiqim",
							  "reja": 50 * MLN, "taqsimot": "Ish kunlariga teng"})
		b.append("moddalar", {"nomi": "TEST surilish — bir martalik", "turi": "Chiqim",
							  "reja": 30 * MLN, "taqsimot": "Bir martalik"})
		b.insert()
		try:
			r = _oy_oqimi(oy)
			self.assertEqual(r["manba"], "budjet")
			surilgan = [e for e in r["carry"] if e["tur"] == "reja"]
			# «Ish kunlariga teng» reja to'lanmagan — to'liq suriladi
			self.assertEqual([e["nomi"] for e in surilgan], ["TEST surilish — ijara"])
			self.assertAlmostEqual(surilgan[0]["qolgan"] / MLN, 50.0, places=2)
			self.assertEqual(surilgan[0]["otgan_oy"], oy)
			# «Bir martalik» surilmaydi — u faqat to'lov so'rovi bilan to'lanadi
			self.assertNotIn("TEST surilish — bir martalik", [e["nomi"] for e in surilgan])

			# kelgusi oy navbati shu xarajat bilan BOSHLANADI (qoldiq emas, xarajat)
			keyingi = _oy_oqimi("2035-03", boshlangich=r["bal"], oldingi_carry=r["carry"])
			birinchi = next(d for d in keyingi["days"] if d["rows"])
			qator = next(x for x in birinchi["rows"] if x["nomi"] == "TEST surilish — ijara")
			self.assertAlmostEqual(qator["summa"] / MLN, 50.0, places=2)
			self.assertEqual(qator["otgan_oy"], oy)
		finally:
			frappe.delete_doc("Oylik Budjet", b.name, force=True)
