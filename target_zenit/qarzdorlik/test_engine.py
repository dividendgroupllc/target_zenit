# Copyright (c) 2026, Target Zenit
"""Qarzdorlik taqsimot yadrosi (`_taqsimla`) testlari.

Taqsimot qoidasi (2026-10-12, kategoriya pollari 2026-12-09):
  * Kitob/forma/yotoqxona (SI qatori) — o'sha nachisleniyaga bog'langan to'lov
    (yoki buxgalteriyada yopilgani) + o'sha KATEGORIYA belgilangan bog'lanmagan
    to'lovlar FIFO bilan hisoblanadi;
  * o'quv to'lovi SI'siga bog'langan pul — o'sha oy qatoriga;
  * kategoriyasiz bog'lanmagan pul — oylik qatorlarga FIFO;
  * kategoriya polining ortig'i avansda qoladi, o'quv oylariga oqmaydi.
"""

import frappe
from frappe.tests.utils import FrappeTestCase

from target_zenit.qarzdorlik.engine import _taqsimla


def oy(nomi, sana, summa, nachisleniya=None):
	"""Oylik o'quv to'lovi qatori (manba_hujjat yo'q).

	`nachisleniya` — shu oyning o'quv to'lovi Sales Invoice'i (summa manbai).
	Qator FIFO polidan chiqmaydi, lekin nachisleniya buxgalteriyada yopilgan
	bo'lsa qator to'langan hisoblanadi."""
	return frappe._dict(
		name=nomi, due_date=sana, amount=summa, manba_hujjat=None, nachisleniya=nachisleniya
	)


def si(nomi, sana, summa, hujjat):
	"""Nachisleniya qatori (Kitob/Forma/Yotoqxona)."""
	return frappe._dict(name=nomi, due_date=sana, amount=summa, manba_hujjat=hujjat)


def taqsim(rows, tolov=0.0, qaytim=0.0, linked_t=None, linked_q=None, tuition=None,
           qoldiq=None, kat_t=None, kat_q=None, si_kat=None):
	return _taqsimla(
		rows, tolov, qaytim, linked_t or {}, linked_q or {}, tuition or {}, qoldiq or {},
		kat_t, kat_q, si_kat,
	)


class TestTaqsimot(FrappeTestCase):
	# ---------------------------------------------------------- SI qatorlari

	def test_boglanmagan_nachisleniya_tolanmagan_qoladi(self):
		"""Asosiy yangi qoida: kitob puli bog'lanmasa qator to'lanmaydi,
		pul esa o'quv to'loviga ketadi."""
		rows = [
			si("r_kitob", "2026-08-31", 2_000_000, "SI-1"),
			oy("r_sent", "2026-09-01", 5_000_000),
		]
		alloc, _q, avans = taqsim(rows, tolov=3_000_000)

		self.assertEqual(alloc["r_kitob"], 0)            # bog'lanmagan -> to'lanmagan
		self.assertEqual(alloc["r_sent"], 3_000_000)     # pul o'quv to'loviga
		self.assertEqual(avans, 0)

	def test_boglangan_nachisleniya_tolanadi_va_poldan_chiqadi(self):
		"""Bog'langan pul o'z qatoriga tushadi va o'quv to'loviga ikkinchi
		marta hisoblanmaydi."""
		rows = [
			si("r_kitob", "2026-08-31", 2_000_000, "SI-1"),
			oy("r_sent", "2026-09-01", 5_000_000),
		]
		alloc, _q, avans = taqsim(
			rows, tolov=3_000_000, linked_t={"SI-1": 2_000_000}
		)

		self.assertEqual(alloc["r_kitob"], 2_000_000)
		self.assertEqual(alloc["r_sent"], 1_000_000)     # 3M - 2M (bog'langan)
		self.assertEqual(avans, 0)

	def test_qisman_boglangan_nachisleniya(self):
		rows = [si("r_kitob", "2026-08-31", 2_000_000, "SI-1")]
		alloc, _q, avans = taqsim(rows, tolov=2_000_000, linked_t={"SI-1": 800_000})

		self.assertEqual(alloc["r_kitob"], 800_000)
		self.assertEqual(avans, 1_200_000)               # qolgani joy topmadi

	def test_qator_summasidan_ortiq_boglanish_polga_qaytadi(self):
		"""Bog'langan summa qator summasidan katta bo'lsa, ortig'i yo'qolmaydi."""
		rows = [
			si("r_kitob", "2026-08-31", 1_000_000, "SI-1"),
			oy("r_sent", "2026-09-01", 5_000_000),
		]
		alloc, _q, _a = taqsim(rows, tolov=1_500_000, linked_t={"SI-1": 1_500_000})

		self.assertEqual(alloc["r_kitob"], 1_000_000)
		self.assertEqual(alloc["r_sent"], 500_000)       # ortiqcha 500k polga qaytdi

	def test_buxgalteriyada_yopilgan_nachisleniya_tolangan_hisoblanadi(self):
		"""Journal Entry/kredit-nota bilan yopilgan nachisleniya noto'g'ri
		qarz bo'lib turmasligi kerak. Bu pul mijoz to'lovi emas, shuning
		uchun o'quv to'lovi polini KAMAYTIRMAYDI."""
		rows = [
			si("r_kitob", "2026-08-31", 2_000_000, "SI-1"),
			oy("r_sent", "2026-09-01", 5_000_000),
		]
		alloc, _q, _a = taqsim(
			rows,
			tolov=3_000_000,
			qoldiq={"SI-1": (2_000_000, 0.0)},           # jami 2M, qoldiq 0 -> yopilgan
		)

		self.assertEqual(alloc["r_kitob"], 2_000_000)
		self.assertEqual(alloc["r_sent"], 3_000_000)     # pol to'liq qoldi

	# ------------------------------------------------- o'quv SI -> oy qatori

	def test_oquv_si_boglanishi_ozining_oyiga_tushadi(self):
		"""Oktabr nachisleniyasiga bog'langan pul FIFO qoidasini buzib,
		aynan Oktabr qatoriga yozilishi kerak."""
		rows = [
			oy("r_sent", "2026-09-01", 5_000_000),
			oy("r_okt", "2026-10-01", 5_000_000),
		]
		alloc, _q, _a = taqsim(
			rows,
			tolov=5_000_000,
			linked_t={"SI-OKT": 5_000_000},
			tuition={"SI-OKT": "2026-10"},
		)

		self.assertEqual(alloc["r_sent"], 0)             # FIFO bo'lsa shu to'lanardi
		self.assertEqual(alloc["r_okt"], 5_000_000)

	def test_oquv_si_va_boglanmagan_pul_birga(self):
		rows = [
			oy("r_sent", "2026-09-01", 5_000_000),
			oy("r_okt", "2026-10-01", 5_000_000),
		]
		alloc, _q, _a = taqsim(
			rows,
			tolov=8_000_000,
			linked_t={"SI-OKT": 5_000_000},
			tuition={"SI-OKT": "2026-10"},
		)

		self.assertEqual(alloc["r_okt"], 5_000_000)      # bog'langan
		self.assertEqual(alloc["r_sent"], 3_000_000)     # qolgani FIFO bilan

	def test_oyi_topilmagan_boglanish_polga_qaytadi(self):
		"""Rejada bunday oy qatori bo'lmasa pul yo'qolmasligi kerak."""
		rows = [oy("r_sent", "2026-09-01", 5_000_000)]
		alloc, _q, _a = taqsim(
			rows,
			tolov=4_000_000,
			linked_t={"SI-IYUL": 4_000_000},
			tuition={"SI-IYUL": "2026-07"},              # bunday qator yo'q
		)
		self.assertEqual(alloc["r_sent"], 4_000_000)

	def test_egasiz_boglanish_polga_qaytadi(self):
		"""Bog'langan SI na qator, na o'quv SI'si bo'lsa (masalan davr
		tashqarisidagi hujjat) — pul polga qaytadi."""
		rows = [oy("r_sent", "2026-09-01", 5_000_000)]
		alloc, _q, _a = taqsim(rows, tolov=2_000_000, linked_t={"SI-NOMALUM": 2_000_000})
		self.assertEqual(alloc["r_sent"], 2_000_000)

	# ------------------------------------------------------------- qaytim

	def test_boglangan_qaytim_oz_qatoridan_yechiladi(self):
		rows = [
			si("r_kitob", "2026-08-31", 2_000_000, "SI-1"),
			oy("r_sent", "2026-09-01", 5_000_000),
		]
		alloc, qaytim, _a = taqsim(
			rows,
			tolov=2_000_000,
			qaytim=500_000,
			linked_t={"SI-1": 2_000_000},
			linked_q={"SI-1": 500_000},
		)

		self.assertEqual(alloc["r_kitob"], 2_000_000)
		self.assertEqual(qaytim["r_kitob"], 500_000)
		self.assertEqual(qaytim.get("r_sent", 0), 0)

	def test_boglanmagan_qaytim_si_qatoriga_tegmaydi(self):
		"""Poldan oshgan bog'lanmagan qaytim faqat oylik qatorlardan (LIFO)
		yechiladi — SI qatoriga tegmaydi. Pol bo'sh bo'lishi uchun hamma
		to'lov bog'langan."""
		rows = [
			si("r_kitob", "2026-08-31", 2_000_000, "SI-1"),
			oy("r_sent", "2026-09-01", 3_000_000),
			oy("r_okt", "2026-10-01", 3_000_000),
		]
		alloc, qaytim, _a = taqsim(
			rows,
			tolov=8_000_000,
			qaytim=1_000_000,
			linked_t={"SI-1": 2_000_000, "SI-SENT": 3_000_000, "SI-OKT": 3_000_000},
			tuition={"SI-SENT": "2026-09", "SI-OKT": "2026-10"},
		)

		self.assertEqual(qaytim["r_kitob"], 0)           # SI qatoriga tegilmadi
		self.assertEqual(qaytim["r_okt"], 1_000_000)     # LIFO: oxirgi to'langan
		self.assertEqual(qaytim["r_sent"], 0)
		self.assertEqual(alloc["r_kitob"], 2_000_000)

	def test_qaytim_avvalo_avansdan_yechiladi(self):
		"""Ortiqcha to'langan pul qaytarilsa, to'liq to'langan oy "to'lanmagan"
		bo'lib qolmasligi kerak — qaytim avansdan beriladi."""
		rows = [oy("r_sent", "2026-09-05", 5_000_000, "SI-SENT")]
		alloc, qaytim, avans = taqsim(rows, tolov=8_000_000, qaytim=130_000)

		self.assertEqual(alloc["r_sent"], 5_000_000)        # oy to'liq yopilgan
		self.assertEqual(qaytim["r_sent"], 0)               # qator qarzga aylanmadi
		self.assertEqual(avans, 2_870_000)                  # 3M avans - 130k qaytim

	def test_qaytim_polga_sigsa_oylar_sof_pul_bilan_tolanadi(self):
		"""Qaytim taqsimlanmagan pulga sig'sa, oylar SOF pol bilan to'lanadi —
		oyga brutto yozilib, keyin undan qaytim yechilmaydi (2026-12-24:
		Xayrullayev M. — avansdan berilgan qaytim Dekabrni brutto "to'langan"
		qilib ko'rsatardi)."""
		rows = [
			oy("r_sent", "2026-09-05", 5_000_000, "SI-SENT"),
			oy("r_okt", "2026-10-05", 5_000_000, "SI-OKT"),
		]
		alloc, qaytim, avans = taqsim(rows, tolov=11_000_000, qaytim=1_500_000)

		self.assertEqual(avans, 0)                          # 11M - 1.5M = 9.5M sof pol
		self.assertEqual(alloc["r_sent"], 5_000_000)
		self.assertEqual(alloc["r_okt"], 4_500_000)         # sof poldan FIFO
		self.assertEqual(qaytim.get("r_okt", 0), 0)         # oydan qaytim yechilmadi
		self.assertEqual(qaytim.get("r_sent", 0), 0)

	def test_xayrullayev_avans_qaytimi_keyingi_oyni_brutto_kilmaydi(self):
		"""2026-12-24 regressiyasi (TR-2026-142007): avgustda 3 895 000 avans,
		noyabrda shundan 215 000 qaytarilgan. Dekabrga bog'langan 2 020 000 +
		avans qoldig'i 3 680 000 = 5 700 000 tushgan. Oldin panel Dekabrni
		brutto 5 760 000 "to'langan" + 60 000 qaytim deb ko'rsatardi."""
		m = 5_760_000
		rows = [
			si("r_kitob", "2026-08-31", 2_000_000, "SI-KITOB"),
			oy("r_sen", "2026-09-01", m),
			oy("r_okt", "2026-10-01", m),
			oy("r_noy", "2026-11-01", m),
			oy("r_dek", "2026-12-01", m),
		]
		alloc, qaytim, avans = taqsim(
			rows,
			tolov=2_000_000 + m * 3 + 2_020_000 + 3_895_000,
			qaytim=215_000,
			linked_t={"SI-KITOB": 2_000_000, "SI-SEN": m, "SI-OKT": m,
			          "SI-NOY": m, "SI-DEK": 2_020_000},
			tuition={"SI-SEN": "2026-09", "SI-OKT": "2026-10",
			         "SI-NOY": "2026-11", "SI-DEK": "2026-12"},
		)

		self.assertEqual(alloc["r_dek"], 5_700_000)        # sof tushgan pul
		self.assertEqual(qaytim.get("r_dek", 0), 0)
		# qoldiq = amount - alloc + qaytim = 60 000
		self.assertEqual(m - alloc["r_dek"] + qaytim.get("r_dek", 0), 60_000)
		self.assertEqual(alloc["r_noy"], m)
		self.assertEqual(avans, 0)

	# ------------------------------------------------------- pul saqlanishi

	def test_pul_yoqolmaydi(self):
		"""Taqsimlangan + avans = jami to'lov (sig'im yetarli bo'lsa)."""
		rows = [
			si("r_kitob", "2026-08-31", 2_000_000, "SI-1"),
			si("r_forma", "2026-09-05", 1_000_000, "SI-2"),
			oy("r_sent", "2026-09-01", 5_000_000),
			oy("r_okt", "2026-10-01", 5_000_000),
		]
		tolov = 9_000_000
		alloc, _q, avans = taqsim(
			rows, tolov=tolov, linked_t={"SI-1": 2_000_000}
		)
		self.assertAlmostEqual(sum(alloc.values()) + avans, tolov, places=2)
		self.assertEqual(alloc["r_forma"], 0)            # bog'lanmagan

	def test_bosh_reja(self):
		alloc, qaytim, avans = taqsim([], tolov=1_000_000)
		self.assertEqual(alloc, {})
		self.assertEqual(qaytim, {})
		self.assertEqual(avans, 1_000_000)

	# ------------------------------------- nachisleniya asosidagi oylik qatorlar

	def test_nachisleniyasiz_oy_pul_yutmaydi(self):
		"""Nachisleniya qilinmagan oy summasi 0 bo'ladi — FIFO unga pul yozmaydi,
		pul keyingi nachislangan oyga yoki avansga ketadi."""
		rows = [
			oy("r_sent", "2026-09-05", 0),                 # nachisleniya yo'q
			oy("r_okt", "2026-10-05", 5_000_000, "SI-OKT"),
		]
		alloc, _q, avans = taqsim(rows, tolov=6_000_000)

		self.assertEqual(alloc["r_sent"], 0)
		self.assertEqual(alloc["r_okt"], 5_000_000)
		self.assertEqual(avans, 1_000_000)                 # kelgusi oylarga avans

	def test_buxgalteriyada_yopilgan_oquv_nachisleniyasi(self):
		"""Grant/investor farzandi: o'quv nachisleniyasi Journal Entry bilan
		yopilgan — qator to'langan bo'ladi, lekin boshqa pul polidan hech narsa
		ayirilmaydi."""
		rows = [
			oy("r_sent", "2026-09-05", 5_000_000, "SI-SENT"),
			oy("r_okt", "2026-10-05", 5_000_000, "SI-OKT"),
		]
		alloc, _q, avans = taqsim(
			rows,
			tolov=5_000_000,
			qoldiq={"SI-SENT": (5_000_000, 0.0)},          # JE bilan yopilgan
		)

		self.assertEqual(alloc["r_sent"], 5_000_000)
		self.assertEqual(alloc["r_okt"], 5_000_000)        # haqiqiy pul shu oyga
		self.assertEqual(avans, 0)

	def test_qisman_yopilgan_oquv_nachisleniyasi(self):
		"""Nachisleniyaning bir qismi buxgalteriyada yopilgan, qolgani FIFO
		puli bilan — ikkisi birga qatorni yopadi, ortig'i yozilmaydi."""
		rows = [oy("r_sent", "2026-09-05", 5_000_000, "SI-SENT")]
		alloc, _q, avans = taqsim(
			rows, tolov=1_000_000, qoldiq={"SI-SENT": (5_000_000, 3_000_000)}
		)

		# 2M buxgalteriyada yopilgan + 1M haqiqiy pul = 3M to'langan, 2M qoldi
		self.assertEqual(alloc["r_sent"], 3_000_000)
		self.assertEqual(avans, 0)

	def test_bir_necha_nachisleniya_bitta_oyda(self):
		"""Oyda ikki SI bo'lsa (tuzatish) ikkisi ham hisobga olinadi."""
		rows = [oy("r_sent", "2026-09-05", 6_000_000, "SI-A, SI-B")]
		alloc, _q, _a = taqsim(
			rows, qoldiq={"SI-A": (5_000_000, 0.0), "SI-B": (1_000_000, 0.0)}
		)
		self.assertEqual(alloc["r_sent"], 6_000_000)

	# -------------------------------------- kategoriya pollari (2026-12-09)

	def test_kategoriya_puli_oz_qatorlariga_fifo(self):
		"""Yotoqxona deb belgilangan bog'lanmagan pul yotoqxona qatorlarini
		eskisidan boshlab yopadi; o'quv oyiga tegmaydi."""
		rows = [
			si("r_yot1", "2026-09-01", 1_000_000, "SI-YOT1"),
			si("r_yot2", "2026-10-01", 1_000_000, "SI-YOT2"),
			oy("r_sent", "2026-09-05", 5_000_000),
		]
		alloc, _q, avans = taqsim(
			rows, tolov=1_500_000,
			kat_t={"Yotoqxona": 1_500_000},
			si_kat={"SI-YOT1": ["Yotoqxona"], "SI-YOT2": ["Yotoqxona"]},
		)
		self.assertEqual(alloc["r_yot1"], 1_000_000)      # eskisi birinchi
		self.assertEqual(alloc["r_yot2"], 500_000)
		self.assertEqual(alloc["r_sent"], 0)              # o'quvga oqmadi
		self.assertEqual(avans, 0)

	def test_kategoriya_avansi_oquvga_oqmaydi(self):
		"""5 oylik yotoqxona oldindan to'landi, nachisleniya hali bitta — ortig'i
		avansda turadi, o'quv oylari "to'langan" bo'lib ko'rinmaydi."""
		rows = [
			si("r_yot", "2026-09-01", 1_000_000, "SI-YOT"),
			oy("r_sent", "2026-09-05", 2_000_000),
			oy("r_okt", "2026-10-05", 2_000_000),
		]
		alloc, _q, avans = taqsim(
			rows, tolov=5_000_000,
			kat_t={"Yotoqxona": 5_000_000},
			si_kat={"SI-YOT": ["Yotoqxona"]},
		)
		self.assertEqual(alloc["r_yot"], 1_000_000)
		self.assertEqual(alloc["r_sent"], 0)
		self.assertEqual(alloc["r_okt"], 0)
		self.assertEqual(avans, 4_000_000)                # kelgusi yotoqxona oylariga

	def test_aralash_si_ikki_poldan_ichadi(self):
		""""Forma + Kitob" birga yozilgan nachisleniya — qator bitta, ikkala
		kategoriya puli ham shu qatorni to'ldiradi."""
		rows = [si("r_fk", "2026-09-01", 800_000, "SI-FK")]
		alloc, _q, avans = taqsim(
			rows, tolov=800_000,
			kat_t={"Kitob": 500_000, "Forma": 300_000},
			si_kat={"SI-FK": ["Kitob", "Forma"]},
		)
		self.assertEqual(alloc["r_fk"], 800_000)
		self.assertEqual(avans, 0)

	def test_boglangan_va_kategoriya_puli_birga(self):
		"""Qatorning bir qismi bog'langan to'lov bilan, qolgani kategoriya
		polidan to'ladi — ikki marta hisoblanmaydi."""
		rows = [si("r_yot", "2026-09-01", 1_000_000, "SI-YOT")]
		alloc, _q, avans = taqsim(
			rows, tolov=1_000_000,
			linked_t={"SI-YOT": 600_000},
			kat_t={"Yotoqxona": 400_000},
			si_kat={"SI-YOT": ["Yotoqxona"]},
		)
		self.assertEqual(alloc["r_yot"], 1_000_000)
		self.assertEqual(avans, 0)

	def test_kategoriya_qaytimi_oz_polidan(self):
		"""Kategoriya avansidan berilgan qaytim o'sha polni kamaytiradi —
		oylarga ham, boshqa kategoriyaga ham tegmaydi."""
		rows = [
			si("r_yot", "2026-09-01", 1_000_000, "SI-YOT"),
			oy("r_sent", "2026-09-05", 2_000_000),
		]
		alloc, qaytim, avans = taqsim(
			rows, tolov=2_000_000, qaytim=500_000,
			kat_t={"Yotoqxona": 2_000_000}, kat_q={"Yotoqxona": 500_000},
			si_kat={"SI-YOT": ["Yotoqxona"]},
		)
		self.assertEqual(alloc["r_yot"], 1_000_000)
		self.assertEqual(alloc["r_sent"], 0)
		self.assertEqual(qaytim.get("r_sent", 0), 0)
		self.assertEqual(avans, 500_000)                  # 2M - 1M qator - 500k qaytim

	def test_kategoriya_qaytimi_polidan_oshsa_umumiyga(self):
		"""Qaytim o'z kategoriya polidan katta bo'lsa, ortig'i umumiy qaytim
		yo'liga tushadi (avval umumiy pol, yetmasa oylardan LIFO)."""
		rows = [oy("r_sent", "2026-09-05", 1_000_000)]
		alloc, qaytim, avans = taqsim(
			rows, tolov=1_100_000, qaytim=300_000,
			kat_t={"Kitob": 100_000}, kat_q={"Kitob": 300_000},
		)
		# kitob polidan 100k, qolgan 200k umumiy poldan (1M - 200k = 800k sof)
		self.assertEqual(alloc["r_sent"], 800_000)
		self.assertEqual(qaytim.get("r_sent", 0), 0)
		self.assertEqual(avans, 0)

	def test_pul_yoqolmaydi_kategoriya_bilan(self):
		"""Kategoriya pollari bilan ham: taqsimlangan + avans = sof to'lov."""
		rows = [
			si("r_yot", "2026-09-01", 1_000_000, "SI-YOT"),
			si("r_kitob", "2026-09-02", 700_000, "SI-K"),
			oy("r_sent", "2026-09-05", 3_000_000),
		]
		tolov = 6_000_000
		alloc, _q, avans = taqsim(
			rows, tolov=tolov,
			linked_t={"SI-K": 200_000},
			kat_t={"Yotoqxona": 2_500_000, "Kitob": 300_000},
			si_kat={"SI-YOT": ["Yotoqxona"], "SI-K": ["Kitob"]},
		)
		self.assertAlmostEqual(sum(alloc.values()) + avans, tolov, places=2)
		self.assertEqual(alloc["r_yot"], 1_000_000)       # yotoqxona polidan
		self.assertEqual(alloc["r_kitob"], 500_000)       # 200k bog'langan + 300k pol
		self.assertEqual(alloc["r_sent"], 3_000_000)      # kategoriyasiz 3M o'quvga
		self.assertEqual(avans, 1_500_000)                # yotoqxona polining ortig'i
