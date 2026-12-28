# Copyright (c) 2026, Target Zenit
"""Oylik budjet va to'lov kalendari — server API.

Panel (/app/budjet-paneli) bitta chaqiriq bilan ishlaydi: get_panel(oy) —
reja (Oylik Budjet), fakt (Kassa'dan modda bo'yicha), kunlik navbat va
31 kunlik kalendar. Hisob har so'rovda qayta bajariladi, kesh yo'q (hajm kichik).

Asosiy qoidalar (texnik topshiriqdan):
  - Fakt FAQAT Kassa (docstatus=1) yozuvlaridan: Приход/Расход, overdraft va
    Перемещения/Конвертация chiqarib tashlanadi.
  - Har Kassa yozuvi ko'pi bilan BITTA moddaga tushadi; tartib:
    expense_account -> payment_category -> party_type -> kalit so'z.
    Hech biriga tushmasa "Taqsimlanmagan" (yo'qolmaydi).
  - Oylik -> kunlik bir tomonlama: qolgan reja (reja - fakt - ochiq so'rovlar)
    taqsimot qoidasi bo'yicha qolgan kunlarga yoyiladi; manfiy bo'lmaydi.
  - Navbat: muhimlik (Majburiy -> Muddatli -> Suriladigan), keyin asl sana,
    keyin summa (kattasi oldin). Majburiy uchun chegara yo'q, qolganlarga
    chegara = minimal zaxira. Muddatli muddati kelganda Majburiy bo'ladi.
  - Pul havzasi v1 da YAGONA (kassalar bo'yicha bo'linmaydi) — texnik
    topshiriq shunga ruxsat beradi; USD kassadagi summalar kurs bilan so'mga
    o'girib hisoblanadi.
"""

import calendar
import re
from datetime import date

import frappe
from frappe import _
from frappe.utils import add_months, cint, flt, getdate, nowdate

from target_zenit.target_zenit.doctype.budjet_moddasi.budjet_moddasi import qatorlar

# Overdraft kontragentlari: bu yozuvlar kirim ham, chiqim ham emas —
# jamilardan chiqariladi, alohida qatorda ko'rsatiladi.
OVERDRAFT_PARTIES = ("Overdraft Kredit 400 ml", "Bank overdraft")

# Bankka 1 kun kechikib tushadigan kassalar ("yo'ldagi pul" ko'rsatkichi uchun)
YOLDA_MOPLAR = ("Payme", "Click", "Uzum bank", "Terminal Uzcard(003)", "Terminal Humo(200)")

MUHIMLIK_TARTIB = {"Majburiy": 1, "Muddatli": 2, "Suriladigan": 3}

KIRIM_KATEGORIYALAR = ("O'quv to'lovi", "Kitob", "Forma", "Yotoqxona")


# ---------------------------------------------------------------- yordamchilar

def _ruxsat():
	if not frappe.has_permission("Oylik Budjet", "read"):
		frappe.throw(_("Budjet panelini ko'rishga ruxsat yo'q"), frappe.PermissionError)


def _kompaniya():
	return (
		frappe.defaults.get_global_default("company")
		or frappe.db.get_value("Company", {"abbr": "TZ"}, "name")
		or frappe.get_all("Company", limit=1, pluck="name")[0]
	)


def _oy_chegara(oy):
	if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", str(oy or "")):
		frappe.throw(_("Oy YYYY-MM ko'rinishida bo'lsin, masalan 2026-12 (berildi: {0})").format(oy))
	yil, oy_raqam = int(oy[:4]), int(oy[5:7])
	kunlar = calendar.monthrange(yil, oy_raqam)[1]
	return yil, oy_raqam, kunlar


def _sana(oy, kun):
	yil, oy_raqam, _k = _oy_chegara(oy)
	return date(yil, oy_raqam, kun)


def _bugun_kuni(oy):
	"""Panel oyi ichidagi "bugun": oy o'tib bo'lgan bo'lsa kunlar+1, kelmagan bo'lsa 1."""
	bugun = getdate(nowdate())
	yil, oy_raqam, kunlar = _oy_chegara(oy)
	if (bugun.year, bugun.month) < (yil, oy_raqam):
		return 1, False  # kelajak oyi: hammasi reja
	if (bugun.year, bugun.month) > (yil, oy_raqam):
		return kunlar + 1, False  # o'tgan oy: hammasi fakt
	return bugun.day, True


def _bayramlar(oy, company):
	"""Oy ichidagi bayram kunlari (Holiday List bo'lmasa — bo'sh)."""
	holiday_list = frappe.db.get_value("Company", company, "default_holiday_list")
	if not holiday_list:
		return set()
	yil, oy_raqam, kunlar = _oy_chegara(oy)
	sanalar = frappe.get_all(
		"Holiday",
		filters={
			"parent": holiday_list,
			"holiday_date": ("between", [date(yil, oy_raqam, 1), date(yil, oy_raqam, kunlar)]),
		},
		pluck="holiday_date",
	)
	return {s.day for s in sanalar}


def _mop_valyutalari():
	"""Mode of Payment -> kassa schyoti valyutasi."""
	rows = frappe.db.sql(
		"""SELECT mp.parent, a.account_currency
		   FROM `tabMode of Payment Account` mp
		   JOIN tabAccount a ON a.name = mp.default_account""",
	)
	return {r[0]: r[1] for r in rows}


def _uzs(summa, valyuta, kurs, exchange_rate=0):
	if valyuta == "USD":
		return flt(summa) * (flt(exchange_rate) or flt(kurs) or 1)
	return flt(summa)


# ------------------------------------------------------------- budjet va fakt

def _budjetni_top(oy):
	nomlar = frappe.get_all(
		"Oylik Budjet",
		filters={"oy": oy, "docstatus": ("<", 2)},
		order_by="docstatus desc, modified desc",
		limit=1,
		pluck="name",
	)
	return frappe.get_doc("Oylik Budjet", nomlar[0]) if nomlar else None


def _kassa_yozuvlari(oy):
	yil, oy_raqam, kunlar = _oy_chegara(oy)
	return frappe.db.sql(
		"""SELECT name, date, transaction_type, party_type, party, party_name,
				  expense_account, payment_category, mode_of_payment, amount,
				  cash_account_currency, exchange_rate, remarks
		   FROM tabKassa
		   WHERE docstatus = 1
			 AND transaction_type IN ('Приход', 'Расход')
			 AND date BETWEEN %(b)s AND %(t)s""",
		{"b": date(yil, oy_raqam, 1), "t": date(yil, oy_raqam, kunlar)},
		as_dict=True,
	)


def _qoidalar(budjet):
	"""Moddalarni tez solishtirish uchun tayyorlangan qoidalar ro'yxati (hujjat tartibida)."""
	qoida = []
	for m in budjet.moddalar:
		qoida.append(
			{
				"name": m.name,
				"nomi": m.nomi,
				"turi": m.turi,
				"schyotlar": set(qatorlar(m.schyotlar)),
				"kirim_turi": m.kirim_turi or "",
				"party_turi": m.party_turi or "",
				# kalit: vergul bilan bir nechta so'z bo'lishi mumkin ("arenda,ijara")
				"kalit": [k.strip() for k in (m.kalit or "").lower().split(",") if k.strip()],
				"kassalar": set(qatorlar(m.kassalar)),
				"katalog": m.katalog or "",
			}
		)
	return qoida


def _kassa_mosmi(q, mode_of_payment):
	return not q["kassalar"] or (mode_of_payment or "") in q["kassalar"]


def _yozuv_moddasi(row, qoidalar):
	"""Bitta Kassa yozuvi (yoki so'rov) qaysi moddaga tushadi.

	Tartib: expense_account -> payment_category -> party_type -> kalit so'z ->
	"Boshqa" (faqat kirim). Birinchi mos kelgan modda oladi.
	"""
	chiqim = row.get("transaction_type") == "Расход"
	moddalar = [q for q in qoidalar if q["turi"] == ("Chiqim" if chiqim else "Tushum")]

	if chiqim:
		acc = row.get("expense_account") or ""
		if acc:
			for q in moddalar:
				if acc in q["schyotlar"] and _kassa_mosmi(q, row.get("mode_of_payment")):
					return q
		for q in moddalar:
			if q["party_turi"] and q["party_turi"] == (row.get("party_type") or "") \
					and _kassa_mosmi(q, row.get("mode_of_payment")):
				return q
	else:
		if (row.get("party_type") or "") == "Customer":
			kat = row.get("payment_category") or "O'quv to'lovi"
			for q in moddalar:
				mos = q["kirim_turi"] == kat or (
					q["kirim_turi"] == "O'quv to'lovi va Yotoqxona"
					and kat in ("O'quv to'lovi", "Yotoqxona")
				)
				if mos and _kassa_mosmi(q, row.get("mode_of_payment")):
					return q
		if (row.get("party_type") or "") == "Shareholder":
			for q in moddalar:
				if q["kirim_turi"] == "Investor" and _kassa_mosmi(q, row.get("mode_of_payment")):
					return q

	# kalit izohda HAM kontragent nomida qidiriladi (izoh bo'sh bo'lsa ham
	# "Arenda" kabi kontragent nomi yozuvni to'g'ri moddaga olib boradi)
	izoh = ((row.get("remarks") or row.get("izoh") or "") + " " + (row.get("party") or "")).lower().strip()
	if izoh:
		for q in moddalar:
			if q["kalit"] and any(k in izoh for k in q["kalit"]) and _kassa_mosmi(q, row.get("mode_of_payment")):
				return q

	if not chiqim:
		for q in moddalar:
			if q["kirim_turi"] == "Boshqa" and _kassa_mosmi(q, row.get("mode_of_payment")):
				return q
	return None


def _fakt_yigish(oy, qoidalar, kurs):
	"""Oy fakti: modda bo'yicha jami va kun bo'yicha; taqsimlanmagan; overdraft.

	Qaytaradi:
	  modda_jami   {modda_name: fakt}
	  modda_kunlik {modda_name: {kun: fakt}}
	  modda_schyot {modda_name: {CoA schyot / kirim turi: fakt}} — reja-fakt
	               bog'lamini tekshirish uchun: pul AYNAN qaysi schyotdan ketdi
	  modda_mop    {modda_name: {kassa (MOP): fakt}} — qaysi kassadan to'landi
	  kun_kirim / kun_chiqim {kun: fakt} — overdraftsiz umumiy oqim
	  taqsimlanmagan {kirim, chiqim, yozuvlar[], schyot_kesim{label: {...}}}
	  overdraft {olindi, qaytarildi}
	  yolda {kun: summa} — Payme/Click/terminal orqali kirgan fakt (yo'ldagi pul)
	"""
	rows = _kassa_yozuvlari(oy)
	modda_jami, modda_kunlik = {}, {}
	modda_schyot, modda_mop = {}, {}
	kun_kirim, kun_chiqim, yolda = {}, {}, {}
	taqsimlanmagan = {"kirim": 0.0, "chiqim": 0.0, "yozuvlar": [], "schyot_kesim": {}}
	overdraft = {"olindi": 0.0, "qaytarildi": 0.0}

	for r in rows:
		summa = _uzs(r.amount, r.cash_account_currency, kurs, r.exchange_rate)
		kun = getdate(r.date).day

		if (r.party or "") in OVERDRAFT_PARTIES or (r.party_name or "") in OVERDRAFT_PARTIES:
			if r.transaction_type == "Приход":
				overdraft["olindi"] += summa
			else:
				overdraft["qaytarildi"] += summa
			continue

		if r.transaction_type == "Приход":
			kun_kirim[kun] = kun_kirim.get(kun, 0) + summa
			if r.mode_of_payment in YOLDA_MOPLAR:
				yolda[kun] = yolda.get(kun, 0) + summa
		else:
			kun_chiqim[kun] = kun_chiqim.get(kun, 0) + summa

		# yozuvning CoA darajasidagi belgisi: chiqimda xarajat schyoti,
		# kirimda kirim turi; schyotsiz (oylik kabi) — kontragent turi bilan
		if r.transaction_type == "Расход":
			schyot_label = r.expense_account or f"Schyotsiz · {r.party_type or '—'}"
		else:
			schyot_label = r.payment_category or f"Kirim · {r.party_type or '—'}"

		q = _yozuv_moddasi(r, qoidalar)
		if q:
			modda_jami[q["name"]] = modda_jami.get(q["name"], 0) + summa
			modda_kunlik.setdefault(q["name"], {})
			modda_kunlik[q["name"]][kun] = modda_kunlik[q["name"]].get(kun, 0) + summa
			sch = modda_schyot.setdefault(q["name"], {})
			sch[schyot_label] = sch.get(schyot_label, 0) + summa
			mop = modda_mop.setdefault(q["name"], {})
			mop_nomi = r.mode_of_payment or "—"
			mop[mop_nomi] = mop.get(mop_nomi, 0) + summa
		else:
			kalit = "kirim" if r.transaction_type == "Приход" else "chiqim"
			taqsimlanmagan[kalit] += summa
			kesim = taqsimlanmagan["schyot_kesim"].setdefault(
				schyot_label, {"summa": 0.0, "soni": 0, "tur": kalit}
			)
			kesim["summa"] += summa
			kesim["soni"] += 1
			if len(taqsimlanmagan["yozuvlar"]) < 30:
				taqsimlanmagan["yozuvlar"].append(
					{
						"kassa": r.name,
						"kun": kun,
						"tur": r.transaction_type,
						"kim": r.party_name or r.party or r.expense_account or "",
						"schyot": r.expense_account or r.payment_category or "",
						"summa": summa,
						"izoh": r.remarks or "",
					}
				)

	return {
		"modda_jami": modda_jami,
		"modda_kunlik": modda_kunlik,
		"modda_schyot": modda_schyot,
		"modda_mop": modda_mop,
		"kun_kirim": kun_kirim,
		"kun_chiqim": kun_chiqim,
		"taqsimlanmagan": taqsimlanmagan,
		"overdraft": overdraft,
		"yolda": yolda,
	}


# ----------------------------------------------------------------- so'rovlar

def _sorovlar(oy, mop_valyuta, kurs):
	"""Oyning ochiq va CEO TASDIQLAGAN so'rovlari — so'mda.

	Maker-checker: tasdiqlanmagan (Kutilmoqda/Rad) so'rov navbatga tushmaydi
	va kassirga ko'rinmaydi — faqat panelning «tasdiq kutilmoqda» bo'limida turadi.
	"""
	yil, oy_raqam, kunlar = _oy_chegara(oy)
	rows = frappe.get_all(
		"Tolov Sorovi",
		filters={
			"sana": ("between", [date(yil, oy_raqam, 1), date(yil, oy_raqam, kunlar)]),
			"holat": ("in", ["Navbatda", "Qisman", "Surildi"]),
			"tasdiq_holati": "Tasdiqlandi",
		},
		fields=[
			"name", "sana", "transaction_type", "party_type", "party",
			"expense_account", "payment_category", "mode_of_payment", "summa",
			"tolangan_summa", "muhimlik", "muddat", "qisman_mumkin", "izoh", "holat",
			"katalog", "tadbir", "tartib",
		],
	)
	for r in rows:
		r.kun = getdate(r.sana).day
		valyuta = mop_valyuta.get(r.mode_of_payment, "UZS")
		r.valyuta = valyuta
		r.qolgan_uzs = _uzs(max(0.0, flt(r.summa) - flt(r.tolangan_summa)), valyuta, kurs)
		r.muddat_kuni = getdate(r.muddat).day if r.muddat and getdate(r.muddat).month == oy_raqam else None
	return [r for r in rows if r.qolgan_uzs > 0.009]


def _otgan_navbat(oy, kurs, mop_valyuta, qoidalar=None):
	"""Shu oydan OLDIN sanalangan, hali to'lanmagan tasdiqlangan chiqim so'rovlari.

	Oy chegarasidan o'tuvchi navbat: oyda to'lanmay qolgan to'lov yo'qolmaydi —
	keyingi oyning birinchi hisob kunida navbat boshiga tushadi va to'langunicha
	oydan oyga suriladi (kunlik kalendar kundan kunga surgani kabi).
	"""
	yil, oy_raqam, _k = _oy_chegara(oy)
	rows = frappe.get_all(
		"Tolov Sorovi",
		filters={
			"sana": ("<", date(yil, oy_raqam, 1)),
			"holat": ("in", ["Navbatda", "Qisman", "Surildi"]),
			"tasdiq_holati": "Tasdiqlandi",
			"transaction_type": "Расход",
		},
		fields=[
			"name", "sana", "transaction_type", "party_type", "party",
			"expense_account", "payment_category", "mode_of_payment", "summa",
			"tolangan_summa", "muhimlik", "muddat", "qisman_mumkin", "izoh",
			"holat", "katalog", "tadbir", "tartib",
		],
		order_by="sana",
	)
	natija = []
	for r in rows:
		qolgan = _uzs(
			max(0.0, flt(r.summa) - flt(r.tolangan_summa)),
			mop_valyuta.get(r.mode_of_payment, "UZS"), kurs,
		)
		if qolgan <= 0.009:
			continue
		q = _yozuv_moddasi(r, qoidalar) if qoidalar else None
		sana = getdate(r.sana)
		natija.append(
			{
				"tur": "sorov", "sorov": r, "otgan_oy": str(r.sana)[:7],
				"nomi": r.izoh or (q["nomi"] if q else "") or r.party
						or r.expense_account or r.name,
				"muhimlik": r.muhimlik, "muddat": r.muddat, "tartib": cint(r.tartib),
				"sana": sana, "asl_kun": sana.day,
				"qisman": bool(r.qisman_mumkin), "qolgan": qolgan,
				"mop": r.mode_of_payment, "modda": (q["nomi"] if q else ""),
			}
		)
	return natija


# --------------------------------------------------------------- taqsimlash

def _taqsimla(modda, qolgan, boshlanish, kunlar, ish_kunlari, profil):
	"""Bitta moddaning qolgan rejasini boshlanish..kunlar oralig'iga yoyish."""
	natija = {}
	if qolgan <= 0.009:
		return natija
	taqsimot = modda.taqsimot or "Ish kunlariga teng"

	if taqsimot == "Bir martalik":
		return natija  # faqat aniq so'rov orqali

	if taqsimot == "Aniq sana" and modda.sanalar:
		sanalar = [int(s) for s in str(modda.sanalar).split(",") if s.strip().isdigit()]
		qolgan_sanalar = [s for s in sanalar if boshlanish <= s <= kunlar]
		if not qolgan_sanalar:
			# belgilangan sanalar o'tib ketgan, lekin pul hali to'lanmagan:
			# reja yo'qolmaydi — muddati o'tgan to'lov sifatida BUGUNGI navbat
			# boshiga tushadi, pul yetmasa keyingi kunga (va oyga) suriladi
			return {min(boshlanish, kunlar): qolgan}
		for s in qolgan_sanalar:
			natija[s] = qolgan / len(qolgan_sanalar)
		return natija

	if taqsimot == "O'tgan oy profili" and profil:
		jami = sum(v for k, v in profil.items() if boshlanish <= k <= kunlar)
		if jami > 0.009:
			for k, v in profil.items():
				if boshlanish <= k <= kunlar and v > 0:
					natija[k] = qolgan * v / jami
			return natija
		# profil qolgan kunlarga tushmagan — ish kunlariga teng (quyida)

	qolgan_ish = [k for k in ish_kunlari if boshlanish <= k <= kunlar]
	if not qolgan_ish:
		qolgan_ish = list(range(boshlanish, kunlar + 1)) or [kunlar]
	for k in qolgan_ish:
		natija[k] = qolgan / len(qolgan_ish)
	return natija


# ------------------------------------------------------------------- engine


def _plan_muhimlik(budjet):
	"""Oylik modda qatorlari uchun reja-muhimligi (katalogdan)."""
	kodlar = [m.katalog for m in budjet.moddalar if m.get("katalog")]
	if not kodlar:
		return {}
	xarita = {
		r.name: r.muhimlik_default or "Suriladigan"
		for r in frappe.get_all(
			"Budjet Modda Katalogi", filters={"name": ("in", kodlar)},
			fields=["name", "muhimlik_default"],
		)
	}
	return {
		m.name: xarita.get(m.katalog, "Suriladigan")
		for m in budjet.moddalar if m.get("katalog")
	}


def _joylashuv(budjet):
	"""Qo'lda kunlarga joylashtirilgan reja: {modda_row_name: {kun: summa}}."""
	rows = frappe.get_all(
		"Budjet Kun Taqsimoti", filters={"oy": budjet.oy},
		fields=["katalog", "kun", "summa"],
	) if frappe.db.table_exists("Budjet Kun Taqsimoti") else []
	if not rows:
		return {}
	kod_kun = {}
	for r in rows:
		kod_kun.setdefault(r.katalog, {})[int(r.kun)] = flt(r.summa)
	return {
		m.name: kod_kun[m.katalog]
		for m in budjet.moddalar if m.get("katalog") and m.katalog in kod_kun
	}


def _kunlar_engine(budjet, fakt, sorovlar, bugun, kunlar, ish_kunlari, otgan_profil,
				   plan_muhimlik=None, joylashuv=None, oldingi_carry=None,
				   carry_out=None):
	"""31 kunlik kalendar + YAGONA navbat (so'rovlar + reja ulushlari).

	2b dizayn modeli: REJA ulushlari ham navbatda qatnashadi — har biri modda
	katalogidagi muhimlik bilan (plan_muhimlik: {modda_row_name: muhimlik}).
	Pul yetmasa reja ulushi ham suriladi (qismani to'lanadi) — kassa hech
	qachon "rejaga ko'ra" o'z-o'zidan minusga tushmaydi, minusga faqat
	Majburiy to'lovlar tushiradi.

	joylashuv: {modda_row_name: {kun: summa}} — buxgalter kunlarga QO'LDA
	joylashtirgan reja (1d ekran). Berilgan modda uchun qoida o'rniga shu
	ishlatiladi.

	oldingi_carry / carry_out: oy CHEGARASIDAN o'tuvchi navbat (yillik
	ko'rinish uchun). Oy oxirida to'lanmay qolgan to'lov keyingi oyning
	birinchi hisob kunida navbat boshiga tushadi — kunlik kalendar kundan
	kunga surgani kabi.
	"""
	zaxira = flt(budjet.zaxira)
	yil, oy_raqam, _k = _oy_chegara(budjet.oy)
	plan_muhimlik = plan_muhimlik or {}
	joylashuv = joylashuv or {}

	# Har moddaga ochiq so'rovlar jami (taqsimotdan ayirish uchun).
	# So'rovda katalog (qo'lda yoki avto) bo'lsa — modda shu orqali topiladi:
	# so'rov yozuvchi schyot yozmasa ham bog'lam buzilmaydi.
	qoidalar = _qoidalar(budjet)
	kat_qoida = {q["katalog"]: q for q in qoidalar if q["katalog"]}
	sorov_modda = {}
	for s in sorovlar:
		q = kat_qoida.get(s.get("katalog")) or _yozuv_moddasi(s, qoidalar)
		s.modda = q["name"] if q else None
		s.modda_nomi = q["nomi"] if q else ""
		if q:
			sorov_modda[q["name"]] = sorov_modda.get(q["name"], 0) + s.qolgan_uzs

	# FIFO YOPISH (2026-12-27, Abdulloh): shu oyda to'langan pul AVVAL o'tgan
	# oylardan surilgan o'sha modda qarzini yopadi (eng eskisidan), qolgani
	# joriy oy rejasiga hisoblanadi. fakt["eski_qarzga"] — modda NOMI bo'yicha
	# eski qarzlarga ketgan fakt; joriy oy hisob-kitoblarida fakt shu summaga
	# kamaytirib olinadi (bitta pul ikki joyni yopmasin).
	nomi_fakt = {}
	for m in budjet.moddalar:
		nomi_fakt[m.nomi] = nomi_fakt.get(m.nomi, 0) + flt(
			fakt["modda_jami"].get(m.name, 0)
		)
	eski_qarzga = {}
	for e in sorted(
		[e for e in (oldingi_carry or []) if e.get("tur") == "reja"],
		key=lambda x: str(x.get("otgan_oy") or ""),
	):
		nomi = e.get("modda") or e.get("nomi") or ""
		mavjud = nomi_fakt.get(nomi, 0) - eski_qarzga.get(nomi, 0)
		if mavjud <= 0.009:
			continue
		eski_qarzga[nomi] = eski_qarzga.get(nomi, 0) + min(mavjud, flt(e.get("qolgan")))
	fakt["eski_qarzga"] = eski_qarzga
	_sarf_qoldiq = dict(eski_qarzga)  # ulushda ishlatiladigan nusxa

	# Reja taqsimoti: kirim — prognoz oqimi; chiqim — navbatga kiradigan ulushlar
	reja_kirim = {}  # {kun: summa}
	chiqim_ulush = {}  # {kun: [{modda, nomi, summa, muhimlik}]}
	reja_chiqim_nomlari = {}  # {kun: [{nomi, summa}]} — kalendar/ogohlantirish uchun
	for m in budjet.moddalar:
		fakt_jami = sum(
			v for k, v in fakt["modda_kunlik"].get(m.name, {}).items() if k <= min(bugun, kunlar)
		)
		# eski qarzni yopgan qism joriy oy rejasini kamaytirmaydi
		if _sarf_qoldiq.get(m.nomi):
			yegani = min(fakt_jami, _sarf_qoldiq[m.nomi])
			fakt_jami -= yegani
			_sarf_qoldiq[m.nomi] -= yegani
		if m.name in joylashuv and m.turi == "Chiqim":
			# qo'lda joylashtirilgan kunlar: faqat kelgusi kunlar olinadi,
			# ochiq so'rovlar xronologik tartibda ulushlardan ayiriladi
			taq = {
				k: flt(v) for k, v in joylashuv[m.name].items()
				if min(bugun, kunlar) <= int(k) <= kunlar and flt(v) > 0.009
			}
			taq = {int(k): v for k, v in taq.items()}
			ayirma = sorov_modda.get(m.name, 0)
			for k in sorted(taq):
				if ayirma <= 0.009:
					break
				olib = min(taq[k], ayirma)
				taq[k] -= olib
				ayirma -= olib
			taq = {k: v for k, v in taq.items() if v > 0.009}
		else:
			qolgan = max(0.0, flt(m.reja) - fakt_jami - sorov_modda.get(m.name, 0))
			taq = _taqsimla(m, qolgan, min(bugun, kunlar), kunlar, ish_kunlari,
							otgan_profil.get(m.name))

		if m.turi == "Tushum":
			for k, v in taq.items():
				reja_kirim[k] = reja_kirim.get(k, 0) + v
		else:
			muhim = plan_muhimlik.get(m.name) or "Suriladigan"
			for k, v in taq.items():
				chiqim_ulush.setdefault(k, []).append(
					{"modda": m.name, "nomi": m.nomi, "summa": v, "muhimlik": muhim,
					 "kategoriya": m.get("kategoriya") or "Operatsion"}
				)
				reja_chiqim_nomlari.setdefault(k, []).append({"nomi": m.nomi, "summa": v})

	# So'rovlarni kunlarga ajratish
	kirim_sorov, chiqim_sorov = {}, {}
	for s in sorovlar:
		kun = min(max(s.kun, 1), kunlar)
		if s.transaction_type == "Приход":
			kirim_sorov.setdefault(max(kun, bugun), []).append(s)
		else:
			chiqim_sorov.setdefault(kun if kun >= bugun else bugun, []).append(s)

	boshlanish_kuni = 1
	if budjet.boshlangich_sana:
		bs = getdate(budjet.boshlangich_sana)
		if (bs.year, bs.month) == (yil, oy_raqam):
			boshlanish_kuni = bs.day
	if boshlanish_kuni > bugun and bugun <= kunlar:
		boshlanish_kuni = max(1, bugun)

	days = []
	bal = flt(budjet.boshlangich_qoldiq)
	carry = [dict(e) for e in (oldingi_carry or [])]
	# FIFO: yuqorida hisoblangan yopishlarni carry nusxalariga tatbiq etamiz
	_yop = dict(eski_qarzga)
	for e in sorted(
		[e for e in carry if e.get("tur") == "reja"],
		key=lambda x: str(x.get("otgan_oy") or ""),
	):
		nomi = e.get("modda") or e.get("nomi") or ""
		if _yop.get(nomi, 0) > 0.009:
			k = min(_yop[nomi], flt(e.get("qolgan")))
			e["qolgan"] = flt(e.get("qolgan")) - k
			_yop[nomi] -= k
	carry = [e for e in carry if e.get("tur") != "reja" or flt(e.get("qolgan")) > 0.009]

	for d in range(boshlanish_kuni, kunlar + 1):
		sana_d = date(yil, oy_raqam, d)
		yakshanba = sana_d.weekday() == 6
		bayram = d not in ish_kunlari and not yakshanba

		if d < bugun:
			inc = fakt["kun_kirim"].get(d, 0)
			out = fakt["kun_chiqim"].get(d, 0)
			days.append(
				{
					"d": d, "yakshanba": yakshanba, "bayram": bayram, "fakt": True,
					"open": bal, "inc": inc, "paid": out, "bal": bal + inc - out,
					"carried": 0, "carry_n": 0, "rows": [], "inc_rows": [],
					"reja_chiqim": [],
				}
			)
			bal = bal + inc - out
			continue

		# bugungi yoki kelgusi kun
		inc = flt(reja_kirim.get(d, 0))
		inc_rows = []
		for s in kirim_sorov.get(d, []):
			inc += s.qolgan_uzs
			inc_rows.append({"sorov": s.name, "nomi": s.izoh or s.modda_nomi or "Kirim",
							 "summa": s.qolgan_uzs, "mop": s.mode_of_payment})
		fakt_in = fakt["kun_kirim"].get(d, 0) if d == bugun else 0
		fakt_out = fakt["kun_chiqim"].get(d, 0) if d == bugun else 0
		inc += fakt_in

		avail = bal + inc - fakt_out

		# ---- YAGONA navbat: so'rovlar + reja ulushlari ----
		navbat = list(carry)
		for s in chiqim_sorov.get(d, []):
			navbat.append(
				{
					"tur": "sorov", "sorov": s, "nomi": s.izoh or s.modda_nomi
						or s.party or s.expense_account or "",
					"muhimlik": s.muhimlik, "muddat": s.muddat, "tartib": cint(s.tartib),
					"sana": getdate(s.sana), "asl_kun": s.kun,
					"qisman": bool(s.qisman_mumkin), "qolgan": s.qolgan_uzs,
					"mop": s.mode_of_payment, "modda": s.modda_nomi,
				}
			)
		for u in chiqim_ulush.get(d, []):
			navbat.append(
				{
					"tur": "reja", "sorov": None, "nomi": u["nomi"],
					"kategoriya": u.get("kategoriya") or "Operatsion",
					"muhimlik": u["muhimlik"], "muddat": None, "tartib": 0,
					"sana": sana_d, "asl_kun": d,
					"qisman": True, "qolgan": u["summa"],
					"mop": "", "modda": u["nomi"],
				}
			)

		def _tartib(e):
			# CEO qo'lda tartib bergan so'rovlar (tartib > 0) navbatning eng
			# boshida, aynan berilgan ketma-ketlikda; qolganlari avtomatik qoida
			majburiy = e["muhimlik"] == "Majburiy" or (
				e["muhimlik"] == "Muddatli" and e["muddat"]
				and getdate(e["muddat"]) <= sana_d
			)
			qolda = cint(e.get("tartib"))
			return (
				0 if qolda > 0 else 1,
				qolda if qolda > 0 else (1 if majburiy else MUHIMLIK_TARTIB.get(e["muhimlik"], 3)),
				e["sana"],
				-e["qolgan"],
			)

		navbat.sort(key=_tartib)

		paid = 0.0
		rows = []
		next_carry = []
		for e in navbat:
			majburiy = e["muhimlik"] == "Majburiy" or (
				e["muhimlik"] == "Muddatli" and e["muddat"]
				and getdate(e["muddat"]) <= sana_d
			)
			chegara = float("-inf") if majburiy else zaxira
			mumkin = avail - chegara
			qator = {
				"tur": e["tur"],
				"otgan_oy": e.get("otgan_oy") or "",
				"sorov": e["sorov"].name if e["sorov"] is not None else None,
				"nomi": e["nomi"],
				"muhimlik": "Majburiy" if majburiy else e["muhimlik"],
				"mop": e["mop"], "modda": e["modda"],
				"asl_kun": e["asl_kun"], "summa": e["qolgan"],
				"tolanadi": 0.0, "qoladi": 0.0,
			}
			if mumkin <= 0.009:
				qator["st"] = "surildi"
				qator["qoladi"] = e["qolgan"]
				next_carry.append(dict(e))
			elif mumkin >= e["qolgan"] - 0.009:
				qator["st"] = "tolanadi"
				qator["tolanadi"] = e["qolgan"]
				avail -= e["qolgan"]
				paid += e["qolgan"]
			elif e["qisman"]:
				qator["st"] = "qisman"
				qator["tolanadi"] = mumkin
				qator["qoladi"] = e["qolgan"] - mumkin
				avail -= mumkin
				paid += mumkin
				qoldiq_e = dict(e)
				qoldiq_e["qolgan"] = e["qolgan"] - mumkin
				next_carry.append(qoldiq_e)
			else:
				qator["st"] = "surildi"
				qator["qoladi"] = e["qolgan"]
				next_carry.append(dict(e))
			rows.append(qator)

		days.append(
			{
				"d": d, "yakshanba": yakshanba, "bayram": bayram, "fakt": False,
				"bugun": d == bugun,
				"open": bal, "inc": inc,
				"paid": paid + fakt_out,
				"bal": avail,
				"carried": sum(e["qolgan"] for e in next_carry),
				"carry_n": len(next_carry),
				"rows": rows, "inc_rows": inc_rows,
				"reja_chiqim": reja_chiqim_nomlari.get(d, []),
			}
		)
		bal = avail
		carry = next_carry
	if carry_out is not None:
		# OY CHEGARASI QOIDASI (2026-12-26, Abdulloh):
		#  - so'rovlar (tasdiqlangan to'lovlar) — to'liq keyingi oyga o'tadi;
		#  - reja ulushlaridan faqat MAJBURIY moddalarniki o'tadi (oylik, ijara,
		#    soliq) — bular to'lanmagani chin qarz. Muddatli/Suriladigan rejaning
		#    bajarilmagani qarz EMAS — "Bajarilmadi" hisobotida ko'rinadi, xolos;
		#  - o'tadigan reja ulushlari modda bo'yicha BITTAGA jamlanadi
		#    (kunlik bo'laklar ro'yxatni bosib yubormasin).
		# Chegara qoidasi: so'rovlar va ALLAQACHON QARZ deb tan olingan reja
		# yozuvlari (otgan_oy muhrlangan — oldingi oy kamomadi) o'taveradi,
		# to'languncha yo'qolmaydi. SHU oyning ichki kunlik bo'laklari esa
		# o'tmaydi — oy kamomadini quyidagi (ikkinchi) yo'l butun oy bo'yicha
		# aniq hisoblaydi, dublikat bo'lmasin.
		carry_out.extend(
			e for e in carry if e.get("tur") != "reja" or e.get("otgan_oy")
		)
	# boshlanish kunidan OLDINGI kunlar — orqaga qarab fakt bilan to'ldiriladi
	oldingi = []
	open_keyingi = days[0]["open"] if days else flt(budjet.boshlangich_qoldiq)
	for d in range(boshlanish_kuni - 1, 0, -1):
		sana_d = date(yil, oy_raqam, d)
		inc = fakt["kun_kirim"].get(d, 0)
		out = fakt["kun_chiqim"].get(d, 0)
		oldingi.append(
			{
				"d": d, "yakshanba": sana_d.weekday() == 6, "bayram": False, "fakt": True,
				"open": open_keyingi - inc + out, "inc": inc, "paid": out,
				"bal": open_keyingi, "carried": 0, "carry_n": 0,
				"rows": [], "inc_rows": [], "reja_chiqim": [],
			}
		)
		open_keyingi = open_keyingi - inc + out
	oldingi.reverse()

	return oldingi + days


# ---------------------------------------------------------------- holat chipi

def _modda_holati(m, fakt, oy_otishi, keyingi_kun):
	reja, f = flt(m.reja), flt(fakt)
	if not reja:
		return "Reja yo'q" if f > 0.009 else ""
	if f <= 0.009:
		if m.turi == "Chiqim" and keyingi_kun:
			return f"Kutilmoqda {keyingi_kun}"
		return "Boshlanmadi"
	foiz = f / reja * 100
	if f > reja + 0.009:
		return "Rejadan oshdi"
	if m.turi == "Chiqim" and foiz > oy_otishi + 10:
		return "Tez sarflanmoqda"
	return "Rejada"


# -------------------------------------------------------------------- panel

@frappe.whitelist()
def get_panel(oy=None, kun=None):
	"""Panelning barcha ma'lumotlari bitta chaqiriqda."""
	_ruxsat()
	oy = oy or nowdate()[:7]
	_oy_chegara(oy)  # formatni erta tekshirish (budjet topilmasa ham)
	company = _kompaniya()

	oylar = frappe.get_all(
		"Oylik Budjet", filters={"docstatus": ("<", 2)}, pluck="oy", order_by="oy"
	)

	from target_zenit.target_zenit.doctype.budjet_oy_limiti.budjet_oy_limiti import (
		oy_limitlari,
	)

	limitlar = oy_limitlari(oy)

	budjet = _budjetni_top(oy)
	if not budjet:
		return {
			"oy": oy,
			"budjet": None,
			"oylar": sorted(set(oylar)),
			"yillik_bor": bool(limitlar),
		}

	yil, oy_raqam, kunlar = _oy_chegara(oy)
	bugun, oy_ichida = _bugun_kuni(oy)
	kurs = flt(budjet.kurs)

	bayramlar = _bayramlar(oy, company)
	ish_kunlari = {
		d for d in range(1, kunlar + 1)
		if date(yil, oy_raqam, d).weekday() != 6 and d not in bayramlar
	}

	qoidalar = _qoidalar(budjet)
	fakt = _fakt_yigish(oy, qoidalar, kurs)

	otgan_oy = add_months(date(yil, oy_raqam, 1), -1).strftime("%Y-%m")
	otgan_fakt = _fakt_yigish(otgan_oy, qoidalar, kurs)
	otgan_profil = otgan_fakt["modda_kunlik"]

	mop_valyuta = _mop_valyutalari()
	sorovlar = _sorovlar(oy, mop_valyuta, kurs)

	# ---- oy chegarasidan o'tuvchi zanjir ----
	# To'lanmagan to'lov keyingi oyga suriladi (kunlik kalendar kundan kunga
	# surgani kabi): o'tgan oylardan qolgan tasdiqlangan so'rovlar shu oyning
	# birinchi hisob kunida navbat boshiga tushadi.
	otgan = _oy_oqimi(otgan_oy)
	# 1) hujjatli qarz: o'tgan OYLARDAN qolgan tasdiqlangan so'rovlar (chuqurlik cheksiz)
	surilgan = _otgan_navbat(oy, kurs, mop_valyuta, qoidalar)
	# 2) o'tgan oyda bajarilmagan REJA ulushi — u ham xarajat bo'lib o'tadi
	surilgan += [e for e in otgan["carry"] if e["tur"] == "reja"]
	zanjir = {
		"oy": otgan_oy,
		"qoldiq": otgan["bal"],
		"surilgan_jami": sum(flt(e["qolgan"]) for e in surilgan),
		"surilgan_n": len(surilgan),
		"surilgan_sorov": sum(flt(e["qolgan"]) for e in surilgan if e["tur"] == "sorov"),
		"surilgan_reja": sum(flt(e["qolgan"]) for e in surilgan if e["tur"] == "reja"),
		"qoldiq_ishlatildi": False,
	}
	if abs(flt(budjet.boshlangich_qoldiq)) < 0.009:
		# qo'lda boshlang'ich qoldiq kiritilmagan — oy boshiga ERP'dagi haqiqiy
		# kassa/bank qoldig'i olinadi (kiritilgan bo'lsa u ustun turadi)
		zanjir["qoldiq"] = boshlangich_qoldiq_erpdan(f"{oy}-01", kurs)["jami"]
		budjet.boshlangich_qoldiq = zanjir["qoldiq"]
		zanjir["qoldiq_ishlatildi"] = True

	days = _kunlar_engine(budjet, fakt, sorovlar, bugun, kunlar, ish_kunlari, otgan_profil,
						  plan_muhimlik=_plan_muhimlik(budjet), joylashuv=_joylashuv(budjet),
						  oldingi_carry=surilgan)
	day_map = {x["d"]: x for x in days}

	# ---- moddalar (reja + fakt) ----
	oy_otishi = min(bugun, kunlar) / kunlar * 100
	moddalar = []
	for m in budjet.moddalar:
		f = fakt["modda_jami"].get(m.name, 0)
		reja = flt(m.reja)
		keyingi = None
		if m.taqsimot == "Aniq sana" and m.sanalar:
			kelajak = [int(s) for s in str(m.sanalar).split(",") if s.strip().isdigit() and int(s) >= bugun]
			keyingi = min(kelajak) if kelajak else None
		moddalar.append(
			{
				"name": m.name, "nomi": m.nomi, "turi": m.turi,
				"kategoriya": m.kategoriya or "Operatsion",
				"katalog": m.katalog or "",
				"yillik_limit": limitlar.get(m.katalog) if m.katalog else None,
				"asos": m.asos or "",
				"taqsimot": m.taqsimot, "sanalar": m.sanalar or "",
				"valyuta_summa": flt(m.valyuta_summa),
				"reja": reja, "fakt": f, "farq": reja - f,
				"foiz": (f / reja * 100) if reja else None,
				"otgan_oy_fakt": flt(m.otgan_oy_fakt) or otgan_fakt["modda_jami"].get(m.name, 0),
				"holat": _modda_holati(m, f, oy_otishi, keyingi),
				# CoA bog'lami: fakt aynan shu qoidalar bilan Kassa'dan yig'iladi
				"bog": {
					"schyotlar": qatorlar(m.schyotlar),
					"kirim_turi": m.kirim_turi or "",
					"party_turi": m.party_turi or "",
					"kalit": m.kalit or "",
					"kassalar": qatorlar(m.kassalar),
				},
				# fakt kesimlari: pul AYNAN qaysi schyotdan va qaysi kassadan ketdi
				"fakt_schyot": fakt["modda_schyot"].get(m.name, {}),
				"fakt_mop": fakt["modda_mop"].get(m.name, {}),
			}
		)

	# ---- bog'lam auditi: reja-fakt to'g'ri yurishi uchun ----
	# Bitta schyot/kirim turi bir nechta moddaga bog'langan bo'lsa, fakt faqat
	# birinchi (hujjat tartibidagi) moddaga tushadi — qolganlari 0 ko'rinadi.
	bog_ogohlar = []
	manba_egalari = {}
	for m in budjet.moddalar:
		if m.turi == "Chiqim":
			for acc in qatorlar(m.schyotlar):
				manba_egalari.setdefault(f"schyot «{acc}»", []).append(m.name)
			if m.party_turi:
				manba_egalari.setdefault(f"kontragent turi «{m.party_turi}»", []).append(m.name)
		else:
			katlar = (
				("O'quv to'lovi", "Yotoqxona")
				if m.kirim_turi == "O'quv to'lovi va Yotoqxona"
				else ((m.kirim_turi,) if m.kirim_turi else ())
			)
			for kat in katlar:
				manba_egalari.setdefault(f"kirim turi «{kat}»", []).append(m.name)
	takror_nomlar = set()
	nom_map = {x["name"]: x["nomi"] for x in moddalar}
	for manba, egalar in manba_egalari.items():
		if len(egalar) > 1:
			takror_nomlar.update(egalar[1:])
			bog_ogohlar.append(
				{
					"tur": "takror_bog",
					"matn": f"{manba} {len(egalar)} moddaga bog'langan "
					f"({', '.join(nom_map[e] for e in egalar)}) — fakt faqat birinchisiga tushadi",
				}
			)
	for x in moddalar:
		bog = x["bog"]
		x["bog_takror"] = x["name"] in takror_nomlar
		if x["turi"] == "Chiqim":
			x["bog_yoq"] = not (bog["schyotlar"] or bog["party_turi"] or bog["kalit"])
		else:
			x["bog_yoq"] = not (bog["kirim_turi"] or bog["kalit"])
		if x["bog_yoq"] and x["reja"]:
			bog_ogohlar.append(
				{
					"tur": "bog_yoq",
					"matn": f"«{x['nomi']}» hech bir schyot/qoidaga bog'lanmagan — "
					"fakti Taqsimlanmaganga tushadi",
				}
			)

	# commitment control: band (tasdiqlangan ochiq so'rovlar) va mavjud qoldiq
	# asos = oy limiti (yillik bor bo'lsa), aks holda oylik reja
	band_map = _band_jami(oy, kurs)
	for x in moddalar:
		if x["turi"] == "Chiqim" and x["katalog"]:
			asos = x["yillik_limit"] if x["yillik_limit"] is not None else x["reja"]
			x["band"] = band_map.get(x["katalog"], 0)
			x["mavjud"] = asos - x["fakt"] - x["band"]
		else:
			x["band"] = 0
			x["mavjud"] = None

	tushum_fakt = sum(x["fakt"] for x in moddalar if x["turi"] == "Tushum") + fakt["taqsimlanmagan"]["kirim"]
	chiqim_fakt = sum(x["fakt"] for x in moddalar if x["turi"] == "Chiqim") + fakt["taqsimlanmagan"]["chiqim"]

	# DDS kategoriyalari bo'yicha jami (Operatsion / Moliyaviy / Investitsion)
	kategoriya_jami = {"Tushum": {}, "Chiqim": {}}
	for x in moddalar:
		kj = kategoriya_jami[x["turi"]].setdefault(
			x["kategoriya"], {"reja": 0.0, "fakt": 0.0}
		)
		kj["reja"] += x["reja"]
		kj["fakt"] += x["fakt"]

	# qolgan reja (modda bo'yicha 0 dan kesiladi) — prognoz formulasi
	tushum_qolgan = sum(max(0.0, x["reja"] - x["fakt"]) for x in moddalar if x["turi"] == "Tushum")
	chiqim_qolgan = sum(max(0.0, x["reja"] - x["fakt"]) for x in moddalar if x["turi"] == "Chiqim")

	# ---- KPI ----
	bugun_d = day_map.get(min(bugun, kunlar)) or days[-1]
	qizil = next((x for x in days if x["d"] >= bugun and x["bal"] < -0.009), None)
	hozirgi_qoldiq = bugun_d["open"]
	kpi = {
		"mavjud_pul": bugun_d["open"] + bugun_d["inc"],
		"bugun_tolanadi": bugun_d["paid"],
		"ertaga_suriladi": bugun_d["carried"],
		"ertaga_suriladi_n": bugun_d["carry_n"],
		"birinchi_qizil_kun": qizil["d"] if qizil else None,
		"qizil_kun_summa": abs(qizil["bal"]) if qizil else 0,
		"hozirgi_qoldiq": hozirgi_qoldiq,
		"oy_oxiri_kalendar": days[-1]["bal"] if days else 0,
		"oy_oxiri_prognoz": hozirgi_qoldiq + tushum_qolgan - chiqim_qolgan,
		"yolda": fakt["yolda"].get(min(bugun, kunlar), 0),
	}

	# ---- ogohlantirishlar ----
	alerts = []
	if qizil:
		alerts.append(
			{
				"tur": "qizil_kun",
				"matn": f"{qizil['d']}-{_oy_nomi(oy_raqam)}: pul yetmaydi — {_mln(abs(qizil['bal']))} mln minus",
			}
		)
	for x in days:
		if bugun <= x["d"] < bugun + 7:
			for r in x["rows"]:
				if r["summa"] > 100_000_000:
					alerts.append(
						{
							"tur": "katta_tolov",
							"matn": f"{x['d']}-{_oy_nomi(oy_raqam)}: {r['nomi']} — {_mln(r['summa'])} mln "
									f"(kun boshida prognoz {_mln(x['open'])} mln)",
						}
					)
	bugun_sana = date(yil, oy_raqam, min(bugun, kunlar))
	for s in sorovlar:
		if not oy_ichida:
			break  # surilgan/muddat/kirim ogohlantirishlari faqat joriy oyda ma'noli
		if s.transaction_type == "Приход":
			if s.kun < bugun:
				alerts.append(
					{
						"tur": "kirim_kelmadi",
						"matn": f"Kutilgan kirim kelmadi: {s.izoh or s.modda_nomi or s.name} "
								f"({s.kun}-kun, {_mln(s.qolgan_uzs)} mln) — kelgan bo'lsa Kassa'ga "
								f"kiritib, so'rovni yoping",
					}
				)
			continue
		if s.kun <= bugun - 3:
			alerts.append(
				{
					"tur": "surilgan",
					"matn": f"{s.izoh or s.modda_nomi or s.name}: {bugun - s.kun} kundan beri surilmoqda "
							f"({_mln(s.qolgan_uzs)} mln)",
				}
			)
		if s.muhimlik == "Muddatli" and s.muddat:
			qoldi = (getdate(s.muddat) - bugun_sana).days
			if 0 <= qoldi <= 3:
				alerts.append(
					{
						"tur": "muddat",
						"matn": f"{s.izoh or s.modda_nomi or s.name}: muddati {qoldi} kun qoldi "
								f"({_mln(s.qolgan_uzs)} mln)",
					}
				)

	# ---- CEO tasdig'i kutilayotgan so'rovlar (oyidan qat'i nazar) ----
	tasdiq_kutilmoqda = frappe.get_all(
		"Tolov Sorovi",
		filters={
			"holat": ("in", ["Navbatda", "Qisman", "Surildi"]),
			# Tasdiqlanganlar ham ro'yxatda qoladi: CEO ularning NAVBATDAGI
			# o'rnini ham o'zgartira oladi, kassir aynan shu tartibni ko'radi
			"tasdiq_holati": ("in", ["Kutilmoqda", "Rad etildi", "Tasdiqlandi"]),
		},
		fields=["name", "sana", "transaction_type", "party_type", "party",
				"expense_account", "mode_of_payment", "summa", "muhimlik", "tartib",
				"izoh", "budjet_moddasi", "tasdiq_holati", "rad_sababi", "owner",
				"tadbir"],
		order_by="sana asc, creation asc",
		limit=100,
	)
	# navbat dvigateli bilan bir xil tartib: Majburiy -> Muddatli -> Suriladigan,
	# ichida sana bo'yicha (CEO ro'yxatda ham xuddi to'lov navbatidagi o'rinni ko'radi)
	_muh_rank = {"Majburiy": 0, "Muddatli": 1, "Suriladigan": 2}
	tasdiq_kutilmoqda.sort(key=lambda r: (
		0 if cint(r.tartib) > 0 else 1,
		cint(r.tartib) if cint(r.tartib) > 0 else _muh_rank.get(r.muhimlik, 1),
		str(r.sana or ""), r.name))
	for s in tasdiq_kutilmoqda:
		s.sana = str(s.sana)

	# ---- oy qulfi ----
	from target_zenit.target_zenit.doctype.oy_yopilishi.oy_yopilishi import (
		oy_yopilganmi,
	)

	oy_yopilgan = oy_yopilganmi(oy)

	# ---- ma'lumot uchun qarzlar ----
	qarzlar = _qarzlar(company, kurs)

	return {
		"oy": oy,
		"oylar": sorted(set(oylar)),
		"bugun": bugun,
		"oy_ichida": oy_ichida,
		"kunlar": kunlar,
		"oy_otishi": oy_otishi,
		"budjet": {
			"name": budjet.name, "oy": budjet.oy, "kurs": kurs,
			"holat": budjet.holat, "docstatus": budjet.docstatus,
			"boshlangich_qoldiq": flt(budjet.boshlangich_qoldiq),
			"boshlangich_sana": str(budjet.boshlangich_sana or ""),
			"zaxira": flt(budjet.zaxira),
			"tushum_jami": flt(budjet.tushum_jami),
			"chiqim_jami": flt(budjet.chiqim_jami),
			"yakuniy_qoldiq": flt(budjet.yakuniy_qoldiq),
		},
		"moddalar": moddalar,
		"zanjir": zanjir,
		"yillik_bor": bool(limitlar),
		"kategoriya_jami": kategoriya_jami,
		"tushum_fakt": tushum_fakt,
		"chiqim_fakt": chiqim_fakt,
		"tushum_qolgan": tushum_qolgan,
		"chiqim_qolgan": chiqim_qolgan,
		"taqsimlanmagan": fakt["taqsimlanmagan"],
		"bog_ogohlar": bog_ogohlar,
		"overdraft": fakt["overdraft"],
		"days": days,
		"kpi": kpi,
		"alerts": alerts,
		"qarzlar": qarzlar,
		"tasdiq_kutilmoqda": tasdiq_kutilmoqda,
		"ceo_mi": _ceo_mi(),
		"oy_yopilgan": oy_yopilgan,
		"surilsin_map": {
			r.nomi: 1 for r in frappe.get_all(
				"Budjet Modda Katalogi", filters={"surilsin": 1}, fields=["nomi"])
		},
		"eski_qarzga": {
			k: flt(v) for k, v in (fakt.get("eski_qarzga") or {}).items() if flt(v) > 0.009
		},
		"variance": {
			"foiz": flt(frappe.db.get_single_value("Budjet Sozlamalari", "variance_foiz")) or 10,
			"summa": flt(frappe.db.get_single_value("Budjet Sozlamalari", "variance_summa")) or 5_000_000,
		},
	}


def _mln(v):
	return f"{v / 1_000_000:,.1f}".replace(",", " ").replace(".", ",")


def _oy_nomi(oy_raqam):
	return ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul",
			"avgust", "sentabr", "oktabr", "noyabr", "dekabr"][oy_raqam - 1]


def _qarzlar(company, kurs):
	"""Ma'lumot uchun qarzlar: overdraft qoldig'i va o'quvchilar qarzi."""
	natija = {"overdraft": 0.0, "oquvchilar_qarzi": 0.0}
	try:
		rows = frappe.db.sql(
			"""SELECT party, SUM(credit_in_account_currency - debit_in_account_currency) qoldiq
			   FROM `tabGL Entry`
			   WHERE is_cancelled = 0 AND company = %(c)s
				 AND party_type = 'Supplier' AND party IN %(p)s
			   GROUP BY party""",
			{"c": company, "p": OVERDRAFT_PARTIES},
			as_dict=True,
		)
		natija["overdraft"] = sum(flt(r.qoldiq) for r in rows)
		natija["oquvchilar_qarzi"] = flt(
			frappe.db.sql(
				"""SELECT SUM(outstanding_amount) FROM `tabSales Invoice`
				   WHERE docstatus = 1 AND company = %s AND outstanding_amount > 0""",
				company,
			)[0][0]
		)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "budjet _qarzlar")
	return natija


# ---------------------------------------------------------- so'rov -> modda

def sorov_moddasini_top(sorov):
	"""Tolov Sorovi validate'dan: so'rov qaysi moddaga tegishli (nomi)."""
	oy = str(sorov.sana)[:7]
	budjet = _budjetni_top(oy)
	if not budjet:
		return ""
	if sorov.katalog:
		for m in budjet.moddalar:
			if m.katalog == sorov.katalog:
				return m.nomi
	q = _yozuv_moddasi(
		{
			"transaction_type": sorov.transaction_type,
			"party_type": sorov.party_type,
			"party": sorov.party,
			"expense_account": sorov.expense_account,
			"payment_category": sorov.payment_category,
			"mode_of_payment": sorov.mode_of_payment,
			"remarks": sorov.izoh,
		},
		_qoidalar(budjet),
	)
	return q["nomi"] if q else ""


@frappe.whitelist()
def taqsimlanmagan_bogla(oy, tur, label, modda):
	"""Taqsimlanmagan Kassa yozuvlari manbasini budjet moddasiga bog'lash.

	Panel «Taqsimlanmagan» dialogidagi «Bog'lash» tugmasi. `label` —
	_fakt_yigish'dagi schyot_label: chiqimda CoA schyot nomi yoki
	"Schyotsiz · <party_type>", kirimda kirim turi (payment_category).
	Budjet submitted bo'lgani uchun qoida maydoni db orqali yoziladi
	(maydonlar allow_on_submit — bu buxgalteriya summasiga ta'sir qilmaydi,
	faqat fakt-matching qoidasi).
	"""
	if not frappe.has_permission("Oylik Budjet", "write"):
		frappe.throw(_("Oylik Budjetga yozish huquqi kerak"), frappe.PermissionError)
	budjet = _budjetni_top(oy)
	if not budjet:
		frappe.throw(_("{0} uchun budjet topilmadi").format(oy))
	qator = next((m for m in budjet.moddalar if m.name == modda), None)
	if not qator:
		frappe.throw(_("Modda topilmadi"))

	label = (label or "").strip()
	kerakli_turi = "Tushum" if tur == "kirim" else "Chiqim"
	if qator.turi != kerakli_turi:
		frappe.throw(_("«{0}» {1} moddasi — bu yozuvlar {2}").format(
			qator.nomi, qator.turi, kerakli_turi))
	if label.startswith("Kirim · "):
		frappe.throw(_(
			"Bu kirim kontragent turi bo'yicha keladi — moddaning «Kirim turi» "
			"qoidasini (masalan, Investor) formada sozlang"
		))

	if tur == "kirim":
		for m in budjet.moddalar:
			if m.turi == "Tushum" and m.name != qator.name and (
				m.kirim_turi == label
				or (m.kirim_turi == "O'quv to'lovi va Yotoqxona"
					and label in ("O'quv to'lovi", "Yotoqxona"))
			):
				frappe.throw(_("«{0}» allaqachon «{1}» moddasiga bog'langan").format(label, m.nomi))
		maydon, qiymat = "kirim_turi", label
	elif label.startswith("Schyotsiz · "):
		party = label.split("· ", 1)[1].strip()
		if party not in ("Employee", "Customer", "Supplier", "Shareholder"):
			frappe.throw(_("Kontragent turi bo'yicha bog'lab bo'lmaydi: {0}").format(party))
		for m in budjet.moddalar:
			if m.turi == "Chiqim" and m.name != qator.name and m.party_turi == party:
				frappe.throw(_("«{0}» allaqachon «{1}» moddasiga bog'langan").format(party, m.nomi))
		maydon, qiymat = "party_turi", party
	else:
		if not frappe.db.exists("Account", label):
			frappe.throw(_("Schyot topilmadi: {0}").format(label))
		for m in budjet.moddalar:
			if m.turi == "Chiqim" and label in set(qatorlar(m.schyotlar)):
				if m.name == qator.name:
					return {"modda": qator.nomi, "maydon": "schyotlar"}
				frappe.throw(_("«{0}» allaqachon «{1}» moddasiga bog'langan").format(label, m.nomi))
		maydon = "schyotlar"
		bor = (qator.schyotlar or "").rstrip()
		qiymat = (bor + "\n" if bor else "") + label

	frappe.db.set_value("Budjet Moddasi", qator.name, maydon, qiymat, update_modified=False)

	# katalogga ham aks ettirish — so'rov matching / funds check bir xil yursin
	if qator.katalog and frappe.db.exists("Budjet Modda Katalogi", qator.katalog):
		k = frappe.get_doc("Budjet Modda Katalogi", qator.katalog)
		if maydon == "schyotlar":
			if label not in set(qatorlar(k.schyotlar)):
				k_bor = (k.schyotlar or "").rstrip()
				frappe.db.set_value(
					"Budjet Modda Katalogi", k.name, "schyotlar",
					(k_bor + "\n" if k_bor else "") + label, update_modified=False,
				)
		elif not k.get(maydon):
			frappe.db.set_value("Budjet Modda Katalogi", k.name, maydon, qiymat, update_modified=False)

	return {"modda": qator.nomi, "maydon": maydon}


# ------------------------------------------- commitment control (funds check)

def _katalog_qoidalari():
	"""Faol katalog moddalaridan matching qoidalari (xuddi _qoidalar shaklida).

	Kalit (name) = katalog kodi — fakt/band shu kod bo'yicha yig'iladi.
	"""
	qoida = []
	for k in frappe.get_all(
		"Budjet Modda Katalogi",
		filters={"faol": 1},
		fields=["name", "nomi", "turi", "schyotlar", "kirim_turi", "party_turi",
				"kalit", "kassalar"],
		order_by="name",
	):
		qoida.append(
			{
				"name": k.name,
				"nomi": k.nomi,
				"turi": k.turi,
				"schyotlar": set(qatorlar(k.schyotlar)),
				"kirim_turi": k.kirim_turi or "",
				"party_turi": k.party_turi or "",
				"kalit": (k.kalit or "").strip().lower(),
				"kassalar": set(qatorlar(k.kassalar)),
			}
		)
	return qoida


def sorov_katalogini_top(sorov):
	"""So'rov qaysi KATALOG moddasiga tegishli (funds check shu limitga qaraydi)."""
	q = _yozuv_moddasi(
		{
			"transaction_type": sorov.transaction_type,
			"party_type": sorov.party_type,
			"party": sorov.party,
			"expense_account": sorov.expense_account,
			"payment_category": sorov.payment_category,
			"mode_of_payment": sorov.mode_of_payment,
			"remarks": sorov.izoh,
		},
		_katalog_qoidalari(),
	)
	return q["name"] if q else None


def _oy_kursi(oy, yillik_budjet=None):
	"""Funds check uchun kurs: oylik budjet -> yillik budjet -> 1."""
	oylik = frappe.db.get_value(
		"Oylik Budjet", {"oy": oy, "docstatus": ("<", 2)}, "kurs"
	)
	if flt(oylik):
		return flt(oylik)
	if yillik_budjet:
		return flt(frappe.db.get_value("Yillik Budjet", yillik_budjet, "kurs")) or 1
	return 1


def _band_jami(oy, kurs, istisno=None):
	"""Oy bo'yicha BAND (encumbrance): tasdiqlangan, hali to'lanmagan so'rovlar.

	Qaytaradi {katalog_kodi: band_uzs}. `istisno` — hisobdan chiqariladigan
	so'rov nomi (o'zini o'zi band deb sanamasligi uchun).
	"""
	yil, oy_raqam, kunlar = _oy_chegara(oy)
	mop_valyuta = _mop_valyutalari()
	rows = frappe.get_all(
		"Tolov Sorovi",
		filters={
			"sana": ("between", [date(yil, oy_raqam, 1), date(yil, oy_raqam, kunlar)]),
			"holat": ("in", ["Navbatda", "Qisman", "Surildi"]),
			"tasdiq_holati": "Tasdiqlandi",
			"transaction_type": "Расход",
			"katalog": ("is", "set"),
		},
		fields=["name", "katalog", "summa", "tolangan_summa", "mode_of_payment"],
	)
	band = {}
	for r in rows:
		if istisno and r.name == istisno:
			continue
		qolgan = max(0.0, flt(r.summa) - flt(r.tolangan_summa))
		uzs = _uzs(qolgan, mop_valyuta.get(r.mode_of_payment, "UZS"), kurs)
		band[r.katalog] = band.get(r.katalog, 0) + uzs
	return band


def funds_check(sorov):
	"""So'rov uchun commitment control hisobi.

	Qaytaradi: {bor, limit, band, fakt, mavjud, yetarli}
	  bor     — shu modda uchun oy limiti mavjudmi (Yillik Budjet tasdiqlanganmi)
	  mavjud  = limit − band (boshqa tasdiqlangan ochiq so'rovlar) − fakt (Kassa)
	  yetarli — so'rovning qolgan summasi mavjudga sig'adimi
	"""
	natija = {"bor": False, "limit": 0.0, "band": 0.0, "fakt": 0.0,
			  "mavjud": 0.0, "yetarli": True, "katalog": sorov.katalog}
	if not sorov.katalog or sorov.transaction_type != "Расход":
		return natija

	oy = str(sorov.sana)[:7]
	limit_row = frappe.db.get_value(
		"Budjet Oy Limiti", {"oy": oy, "modda": sorov.katalog},
		["limit", "yillik_budjet"], as_dict=True,
	)
	if not limit_row:
		return natija

	kurs = _oy_kursi(oy, limit_row.yillik_budjet)
	mop_valyuta = _mop_valyutalari()

	fakt = _fakt_yigish(oy, _katalog_qoidalari(), kurs)["modda_jami"].get(sorov.katalog, 0)
	band = _band_jami(oy, kurs, istisno=sorov.name).get(sorov.katalog, 0)

	qolgan = max(0.0, flt(sorov.summa) - flt(sorov.tolangan_summa))
	qolgan_uzs = _uzs(qolgan, mop_valyuta.get(sorov.mode_of_payment, "UZS"), kurs)

	natija.update(
		{
			"bor": True,
			"limit": flt(limit_row.limit),
			"band": band,
			"fakt": fakt,
			"mavjud": flt(limit_row.limit) - band - fakt,
			"yetarli": qolgan_uzs <= flt(limit_row.limit) - band - fakt + 0.009,
		}
	)
	return natija


@frappe.whitelist()
def modda_mavjud(oy, modda):
	"""Bitta katalog moddasining oy bo'yicha commitment holati.

	{bor, limit, band, fakt, mavjud} — virement va forma ko'rsatkichlari uchun.
	"""
	_ruxsat()
	_oy_chegara(oy)
	limit_row = frappe.db.get_value(
		"Budjet Oy Limiti", {"oy": oy, "modda": modda},
		["limit", "yillik_budjet"], as_dict=True,
	)
	kurs = _oy_kursi(oy, limit_row.yillik_budjet if limit_row else None)
	fakt = _fakt_yigish(oy, _katalog_qoidalari(), kurs)["modda_jami"].get(modda, 0)
	band = _band_jami(oy, kurs).get(modda, 0)
	limit = flt(limit_row.limit) if limit_row else 0.0
	return {
		"bor": bool(limit_row),
		"limit": limit,
		"band": band,
		"fakt": fakt,
		"mavjud": limit - band - fakt,
	}


# ------------------------------------------------------------ forma tugmalari

@frappe.whitelist()
def boshlangich_qoldiq_erpdan(sana, kurs):
	"""Barcha kassa/bank schyotlari qoldig'i (sana BOSHIGA, ya'ni sana-1 oxiriga).

	USD schyotlar berilgan kurs bilan so'mga o'giriladi.
	"""
	_ruxsat()
	company = _kompaniya()
	kurs = flt(kurs) or 1
	rows = frappe.db.sql(
		"""SELECT gle.account, a.account_currency,
				  SUM(gle.debit_in_account_currency - gle.credit_in_account_currency) qoldiq
		   FROM `tabGL Entry` gle
		   JOIN tabAccount a ON a.name = gle.account
		   WHERE gle.is_cancelled = 0 AND gle.company = %(c)s
			 AND a.account_type IN ('Cash', 'Bank') AND a.is_group = 0
			 AND gle.posting_date < %(s)s
		   GROUP BY gle.account, a.account_currency""",
		{"c": company, "s": getdate(sana)},
		as_dict=True,
	)
	hisoblar = []
	jami = 0.0
	for r in rows:
		uzs = flt(r.qoldiq) * (kurs if r.account_currency == "USD" else 1)
		if abs(uzs) < 0.009:
			continue
		hisoblar.append({"account": r.account, "valyuta": r.account_currency,
						 "qoldiq": flt(r.qoldiq), "uzs": uzs})
		jami += uzs
	return {"jami": jami, "hisoblar": hisoblar}


@frappe.whitelist()
def otgan_oy_faktini_toldir(budjet):
	"""Har moddaga o'tgan oy faktini (taklif ustunini) yozish. Faqat qoralama."""
	_ruxsat()
	doc = frappe.get_doc("Oylik Budjet", budjet)
	if doc.docstatus != 0:
		frappe.throw(_("Faqat qoralama hujjatda yangilash mumkin"))
	yil, oy_raqam, _k = _oy_chegara(doc.oy)
	otgan_oy = add_months(date(yil, oy_raqam, 1), -1).strftime("%Y-%m")
	fakt = _fakt_yigish(otgan_oy, _qoidalar(doc), flt(doc.kurs))
	for m in doc.moddalar:
		m.otgan_oy_fakt = fakt["modda_jami"].get(m.name, 0)
	doc.save()
	return {"oy": otgan_oy}


@frappe.whitelist()
def yangi_oy_rejasi(manba):
	"""Oldingi oy hujjatini keyingi oyga nusxalash.

	Moddalar va reja summalari saqlanadi (buxgalter keyin to'g'rilaydi),
	har moddaning otgan_oy_fakt ustuniga MANBA OYNING FAKTI yoziladi —
	taklif sifatida, reja ustuniga hech narsa yozilmaydi.
	"""
	_ruxsat()
	eski = frappe.get_doc("Oylik Budjet", manba)
	yil, oy_raqam, _k = _oy_chegara(eski.oy)
	yangi_oy = add_months(date(yil, oy_raqam, 1), 1).strftime("%Y-%m")

	bor = frappe.db.exists("Oylik Budjet", {"oy": yangi_oy, "docstatus": ("<", 2)})
	if bor:
		frappe.throw(_("{0} uchun budjet allaqachon bor: {1}").format(yangi_oy, bor))

	fakt = _fakt_yigish(eski.oy, _qoidalar(eski), flt(eski.kurs))

	yangi = frappe.copy_doc(eski)
	yangi.oy = yangi_oy
	yangi.holat = "Qoralama"
	yangi.boshlangich_qoldiq = 0
	yangi.boshlangich_sana = getdate(f"{yangi_oy}-01")
	yangi.amended_from = None
	for i, m in enumerate(yangi.moddalar):
		m.otgan_oy_fakt = fakt["modda_jami"].get(eski.moddalar[i].name, 0)
	yangi.insert()
	return yangi.name


# ------------------------------------------------------------- CEO tasdig'i

def _ceo_mi():
	rollar = frappe.get_roles()
	return "CEO" in rollar or "System Manager" in rollar


def _tasdiq_guard():
	if not _ceo_mi():
		frappe.throw(
			_("To'lov so'rovini tasdiqlash/rad etish faqat CEO vakolatida"),
			frappe.PermissionError,
		)


@frappe.whitelist()
def sorov_tartibini_saqla(names):
	"""CEO ro'yxatni qo'lda tartiblaganda YANGI to'liq ketma-ketlikni saqlash.

	names — JSON ro'yxat (so'rov nomlari, yangi tartibda). Har biriga 10, 20,
	30... beriladi: shu raqam to'lov navbatida hamma avtomatik qoidadan ustun.
	Faqat CEO; faqat navbatdagi so'rovlar.
	"""
	_tasdiq_guard()
	import json as _json
	royxat = _json.loads(names) if isinstance(names, str) else list(names)
	if not royxat or len(royxat) > 100:
		frappe.throw(_("Noto'g'ri ro'yxat"))
	for i, nom in enumerate(royxat, 1):
		holat_ = frappe.db.get_value("Tolov Sorovi", nom, "holat")
		if holat_ not in ("Navbatda", "Qisman", "Surildi"):
			continue
		frappe.db.set_value("Tolov Sorovi", nom, "tartib", i * 10)
	return {"ok": 1}


@frappe.whitelist()
def sorov_muhimligini_ozgartir(name, muhimlik):
	"""CEO tasdiq ro'yxatidan so'rov muhimligini o'zgartirish (tepaga chiqarish).

	Faqat CEO (tasdiq vakolati kimda bo'lsa, ustuvorlik ham o'shanda) va faqat
	hali yakunlanmagan so'rovlarda. Izoh tarixga yoziladi.
	"""
	_tasdiq_guard()
	if muhimlik not in ("Majburiy", "Muddatli", "Suriladigan"):
		frappe.throw(_("Noto'g'ri muhimlik qiymati"))
	doc = frappe.get_doc("Tolov Sorovi", name)
	if doc.holat not in ("Navbatda", "Qisman", "Surildi"):
		frappe.throw(_("Faqat navbatdagi so'rov muhimligi o'zgartiriladi"))
	eski = doc.muhimlik or "—"
	doc.db_set("muhimlik", muhimlik)
	doc.add_comment("Comment", _("Muhimlik o'zgartirildi: {0} → {1} (budjet paneli)").format(eski, muhimlik))
	return {"ok": 1}


@frappe.whitelist()
def sorovni_tasdiqla(name):
	"""CEO: so'rovni tasdiqlash — shundan keyin navbatga tushadi (band bo'ladi)."""
	_tasdiq_guard()
	sorov = frappe.get_doc("Tolov Sorovi", name)
	if sorov.holat in ("To'landi", "Bekor"):
		frappe.throw(_("So'rov allaqachon yakunlangan: {0}").format(sorov.holat))
	sorov.db_set(
		{
			"tasdiq_holati": "Tasdiqlandi",
			"tasdiqlagan": frappe.session.user,
			"tasdiq_vaqti": frappe.utils.now_datetime(),
			"rad_sababi": None,
		}
	)
	sorov.add_comment("Comment", _("CEO tasdiqladi"))
	return {"tasdiq_holati": "Tasdiqlandi"}


@frappe.whitelist()
def sorovni_rad_et(name, sabab):
	"""CEO: so'rovni rad etish (sabab majburiy). Rad etilgan so'rov navbatga kirmaydi;
	moliyachi uni o'zgartirsa — qayta tasdiqqa keladi."""
	_tasdiq_guard()
	if not (sabab or "").strip():
		frappe.throw(_("Rad sababi yozilishi shart"))
	sorov = frappe.get_doc("Tolov Sorovi", name)
	if sorov.holat in ("To'landi", "Bekor"):
		frappe.throw(_("So'rov allaqachon yakunlangan: {0}").format(sorov.holat))
	sorov.db_set(
		{
			"tasdiq_holati": "Rad etildi",
			"tasdiqlagan": frappe.session.user,
			"tasdiq_vaqti": frappe.utils.now_datetime(),
			"rad_sababi": sabab.strip(),
		}
	)
	sorov.add_comment("Comment", _("CEO rad etdi: {0}").format(sabab.strip()))
	return {"tasdiq_holati": "Rad etildi"}


def oylikni_avto_yarat():
	"""Scheduler (kunlik): joriy oy uchun Oylik Budjet bo'lmasa, tasdiqlangan
	yillik limitlardan QORALAMA yaratadi. Qarorlar odamda qoladi: buxgalter
	qoralamani ko'rib (ish haqini tabel bo'yicha to'g'rilab) tasdiqlaydi.
	Yillik yo'q/tasdiqlanmagan bo'lsa — jim o'tadi (xato ko'tarmaydi)."""
	oy = nowdate()[:7]
	if _budjetni_top(oy):
		return
	if not frappe.get_all("Budjet Oy Limiti", filters={"oy": oy}, limit=1):
		return
	try:
		frappe.flags.in_budjet_tasdiqlash = True
		nom = oylik_rejani_yillikdan_toldir(oy)
		frappe.db.commit()
		frappe.logger("budjet").info(f"Oylik qoralama avto yaratildi: {nom}")
	except Exception:
		frappe.log_error(frappe.get_traceback(), "oylikni_avto_yarat")
	finally:
		frappe.flags.in_budjet_tasdiqlash = False


@frappe.whitelist()
def oylik_rejani_yillikdan_toldir(oy):
	"""Tasdiqlangan Yillik Budjet limitlaridan oylik reja QORALAMASINI yaratish.

	Modda tarkibi va bog'lash qoidalari katalogdan, summalar oy limitlaridan
	olinadi. Hujjat QORALAMA bo'lib ochiladi — buxgalter ko'rib to'g'rilaydi,
	tasdiqlash odatdagidek (yo'nalish bir tomonlama: yillik -> oylik).
	"""
	if not frappe.has_permission("Oylik Budjet", "create"):
		frappe.throw(_("Oylik Budjet yaratish huquqi yo'q"), frappe.PermissionError)
	_oy_chegara(oy)

	if _budjetni_top(oy):
		frappe.throw(_("{0} uchun oylik budjet allaqachon bor").format(oy))

	limit_rows = frappe.get_all(
		"Budjet Oy Limiti",
		filters={"oy": oy},
		fields=["modda", "limit", "yillik_budjet"],
	)
	if not limit_rows:
		frappe.throw(
			_("{0} uchun yillik budjet limiti topilmadi — avval Yillik Budjet tasdiqlansin").format(oy)
		)

	yillik = frappe.get_doc("Yillik Budjet", limit_rows[0].yillik_budjet)
	kunlik_zaxira = flt(
		frappe.db.get_single_value("Budjet Sozlamalari", "kunlik_zaxira")
	) or 15_000_000

	doc = frappe.get_doc(
		{
			"doctype": "Oylik Budjet",
			"oy": oy,
			"kurs": flt(yillik.kurs),
			"zaxira": kunlik_zaxira,
			"boshlangich_sana": getdate(f"{oy}-01"),
			"izoh": _("Yillik budjetdan yaratilgan: {0}").format(yillik.name),
		}
	)
	for r in limit_rows:
		k = frappe.get_doc("Budjet Modda Katalogi", r.modda)
		doc.append(
			"moddalar",
			{
				"katalog": k.name,
				"nomi": k.nomi,
				"turi": k.turi,
				"kategoriya": k.dds_kategoriya,
				"reja": flt(r.limit),
				"taqsimot": k.taqsimot_default or "Ish kunlariga teng",
				"sanalar": k.sanalar,
				"schyotlar": k.schyotlar,
				"kirim_turi": k.kirim_turi,
				"party_turi": k.party_turi,
				"kalit": k.kalit,
				"kassalar": k.kassalar,
				"asos": k.izoh,
			},
		)
	doc.insert()
	return doc.name


# ------------------------------------------------- oy kunlik oqimi (yordamchi)

def _oy_oqimi(oy, boshlangich=None, oldingi_carry=None):
	"""Bitta oyning to'liq oqimi: kunlar + reja manbasi + fakt.

	Reja manbasi: oylik budjet (bor bo'lsa) -> yillik oy limitlari -> yo'q
	(reja yo'q oyda ham FAKT hisoblanadi, qoldiq zanjiri uzilmaydi).
	boshlangich berilsa oy shu qoldiqdan boshlanadi (oylar zanjiri).
	oldingi_carry — o'tgan oydan surilgan to'lanmagan navbat.

	Qaytaradi: {days, bal, manba, budjet, fakt, sorovlar, carry}
	"""
	company = _kompaniya()
	budjet = _budjetni_top(oy)
	manba = "budjet"

	if not budjet:
		limit_rows = frappe.get_all(
			"Budjet Oy Limiti", filters={"oy": oy}, fields=["modda", "limit"]
		)
		manba = "limit" if limit_rows else "yo'q"
		# reja yo'q oyda ham fakt moddalarga tushsin: katalogdan reja=0 qatorlar
		kodlar = (
			[(r.modda, flt(r.limit)) for r in limit_rows] if limit_rows
			else [(k, 0.0) for k in frappe.get_all(
				"Budjet Modda Katalogi", filters={"faol": 1}, pluck="name", order_by="name")]
		)
		moddalar = []
		for kod, limit in kodlar:
			k = frappe.db.get_value(
				"Budjet Modda Katalogi", kod,
				["nomi", "turi", "schyotlar", "kirim_turi", "party_turi", "kalit",
				 "kassalar", "taqsimot_default", "sanalar", "muhimlik_default",
				 "dds_kategoriya"],
				as_dict=True,
			)
			if not k:
				continue
			moddalar.append(frappe._dict(
				name=kod, katalog=kod, nomi=k.nomi, turi=k.turi,
				reja=limit, taqsimot=k.taqsimot_default or "Ish kunlariga teng",
				muhimlik=k.muhimlik_default, kategoriya=k.dds_kategoriya,
				sanalar=k.sanalar, schyotlar=k.schyotlar, kirim_turi=k.kirim_turi,
				party_turi=k.party_turi, kalit=k.kalit, kassalar=k.kassalar,
			))
		kurs_oy = _oy_kursi(oy)
		budjet = frappe._dict(
			oy=oy, kurs=kurs_oy,
			zaxira=flt(frappe.db.get_single_value("Budjet Sozlamalari", "kunlik_zaxira")) or 15_000_000,
			# zanjirda oldingi oy qoldig'i beriladi; yakka chaqirilganda esa
			# ERP'dagi haqiqiy kassa/bank qoldig'i olinadi (0 dan boshlanmaydi)
			boshlangich_qoldiq=(
				flt(boshlangich) if boshlangich is not None
				else boshlangich_qoldiq_erpdan(f"{oy}-01", kurs_oy)["jami"]
			),
			boshlangich_sana=f"{oy}-01",
			moddalar=moddalar,
		)
	elif boshlangich is not None:
		# zanjir: oy o'z yakorlanishi o'rniga oldingi oy oxiridan boshlanadi
		budjet.boshlangich_qoldiq = flt(boshlangich)
		budjet.boshlangich_sana = f"{oy}-01"

	yil, oy_raqam, kunlar = _oy_chegara(oy)
	bugun, _ichida = _bugun_kuni(oy)
	bayramlar = _bayramlar(oy, company)
	ish_kunlari = {
		d for d in range(1, kunlar + 1)
		if date(yil, oy_raqam, d).weekday() != 6 and d not in bayramlar
	}
	qoidalar = _qoidalar(budjet)
	kurs = flt(budjet.kurs)
	fakt = _fakt_yigish(oy, qoidalar, kurs)
	sorovlar = _sorovlar(oy, _mop_valyutalari(), kurs)
	carry_out = []
	days = _kunlar_engine(budjet, fakt, sorovlar, bugun, kunlar, ish_kunlari, {},
						  plan_muhimlik=_plan_muhimlik(budjet), joylashuv=_joylashuv(budjet),
						  oldingi_carry=oldingi_carry, carry_out=carry_out)
	if bugun > kunlar:
		# oy to'liq o'tgan — kunlar fakt bo'lgani uchun navbat tuzilmaydi:
		# hali to'lanmagan tasdiqlangan chiqim so'rovlari keyingi oyga suriladi
		sorov_qoldiq = {}
		for sr in sorovlar:
			if sr.transaction_type == "Расход" and sr.get("modda"):
				sorov_qoldiq[sr.modda] = sorov_qoldiq.get(sr.modda, 0) + sr.qolgan_uzs
		# QOIDA (2026-12-27, Abdulloh): bajarilmagan rejadan faqat HAQIQIY
		# MAJBURIYAT suriladi — Majburiy va Moliyaviy bo'lmagan moddalar
		# (ijara, oylik, soliq to'lanmagani — qarz). Qolganlari (oziq-ovqat,
		# tadbir, xo'jalik...) rejadan kam sarflansa — bu TEJALGANI, qarz emas:
		# «Bajarilmadi» hisobotida ko'rinadi va o'chadi. Moliyaviy (overdraft,
		# kredit) oqimlari bank jadvali bilan boshqariladi — ular ham surilmaydi
		# (fakti dvigatelda alohida hisobda bo'lgani uchun doim 0 ko'rinadi).
		muhimlik_map = _plan_muhimlik(budjet)
		for m in budjet.moddalar:
			if m.turi != "Chiqim" or (m.taqsimot or "") == "Bir martalik":
				continue
			# faqat katalogda "to'lanmasa qarz" deb belgilangan moddalar suriladi
			if not frappe.db.get_value("Budjet Modda Katalogi", m.get("katalog"), "surilsin"):
				continue
			qoldi = (
				flt(m.reja)
				- max(
					0.0,
					flt(fakt["modda_jami"].get(m.name, 0))
					- flt((fakt.get("eski_qarzga") or {}).get(m.nomi, 0)),
				)
				- flt(sorov_qoldiq.get(m.name, 0))
			)
			if qoldi <= 0.009:
				continue
			carry_out.append(
				{
					"tur": "reja", "sorov": None, "otgan_oy": oy, "nomi": m.nomi,
					"muhimlik": muhimlik_map.get(m.name) or "Suriladigan",
					"muddat": None, "sana": date(yil, oy_raqam, kunlar),
					"asl_kun": kunlar, "qisman": True, "qolgan": qoldi,
					"mop": "", "modda": m.nomi,
				}
			)
		for sr in sorovlar:
			if sr.transaction_type != "Расход":
				continue
			carry_out.append(
				{
					"tur": "sorov", "sorov": sr, "otgan_oy": oy,
					"nomi": sr.izoh or sr.get("modda_nomi") or sr.party
							or sr.expense_account or sr.name,
					"muhimlik": sr.muhimlik, "muddat": sr.muddat,
					"sana": getdate(sr.sana), "asl_kun": sr.kun,
					"qisman": bool(sr.qisman_mumkin), "qolgan": sr.qolgan_uzs,
					"mop": sr.mode_of_payment, "modda": sr.get("modda_nomi") or "",
				}
			)
	return {
		"days": days,
		"bal": days[-1]["bal"] if days else flt(boshlangich),
		"manba": manba,
		"budjet": budjet,
		"fakt": fakt,
		"sorovlar": sorovlar,
		"carry": carry_out,
	}


def _oy_kunlari(oy, boshlangich=None):
	"""Kassir ekrani uchun: (days | None, oxirgi_bal, manba_turi)."""
	r = _oy_oqimi(oy, boshlangich)
	if r["manba"] == "yo'q":
		return None, r["bal"], "yo'q"
	return r["days"], r["bal"], r["manba"]


# ------------------------------------------------ 12 oylik (yillik) ko'rinish

def _oy_nomi_qisqa(oy):
	return _oy_nomi(int(oy[5:7])).capitalize()


def _yil_bekor_sorovlari(oylar):
	"""Moliya yili ichida BEKOR qilingan to'lov so'rovlari — oy kesimida."""
	rows = frappe.get_all(
		"Tolov Sorovi",
		filters={
			"sana": ("between", [f"{oylar[0]}-01", _oy_oxiri(oylar[-1])]),
			"holat": "Bekor",
		},
		fields=["name", "sana", "summa", "izoh", "katalog", "transaction_type"],
		order_by="sana",
	)
	natija = {}
	for r in rows:
		natija.setdefault(str(r.sana)[:7], []).append(
			{
				"name": r.name,
				"sana": str(r.sana),
				"summa": flt(r.summa),
				"nomi": r.izoh or r.katalog or r.name,
				"katalog": r.katalog or "",
			}
		)
	return natija


def _yil_viremenlari(oylar):
	"""Tasdiqlangan virementlar — oy kesimida (reja moddadan moddaga ko'chdi)."""
	rows = frappe.get_all(
		"Virement",
		filters={"oy": ("in", oylar), "docstatus": 1},
		fields=["name", "oy", "summa", "manba_modda", "maqsad_modda", "sabab"],
		order_by="sana",
	)
	natija = {}
	for r in rows:
		natija.setdefault(r.oy, []).append(
			{
				"name": r.name, "summa": flt(r.summa),
				"manba": r.manba_modda, "maqsad": r.maqsad_modda,
				"sabab": r.sabab or "",
			}
		)
	return natija


def _oy_oxiri(oy):
	yil, oy_raqam, kunlar = _oy_chegara(oy)
	return str(date(yil, oy_raqam, kunlar))


@frappe.whitelist()
def yillik_panel(yil=None):
	"""Moliya yilining 12 oyi — oyma-oy kalendar (kunlik kalendar mantig'ida).

	Har oy katagida: kirim, chiqim, oy oxiri qoldiq. Qoldiq keyingi oyga
	O'TADI; oy oxirida pul yetmay to'lanmay qolgan xarajat ham keyingi oy
	navbatining boshiga SURILADI (kunlik kalendar kundan kunga surgani kabi).

	Reja manbasi har oy uchun: oylik budjet -> yillik oy limiti -> yo'q
	(reja yo'q oyda faqat fakt ko'rinadi). Hech narsa o'zgartirilmaydi —
	ekran faqat o'qiydi: kutilmagan xarajat To'lov So'rovi orqali, reja
	o'zgarishi esa Oylik Budjet / Virement orqali kiritiladi.
	"""
	_ruxsat()
	from target_zenit.target_zenit.doctype.yillik_budjet.yillik_budjet import (
		moliya_yili_boshi_oyi,
		yil_oylari,
	)

	bugun = getdate(nowdate())
	bosh_oy = moliya_yili_boshi_oyi()
	if not yil:
		yil = bugun.year if bugun.month >= bosh_oy else bugun.year - 1
	yil = cint(yil)
	oylar = yil_oylari(yil)
	joriy_oy = bugun.strftime("%Y-%m")

	yillik = frappe.db.get_value(
		"Yillik Budjet", {"yil": yil, "docstatus": 1},
		["name", "kurs", "holat", "tushum_jami", "chiqim_jami", "saldo"],
		as_dict=True,
	)
	bekorlar = _yil_bekor_sorovlari(oylar)
	viremenlar = _yil_viremenlari(oylar)

	oy_natija = []
	# zanjir boshi: ilk oyda oylik budjet bo'lsa u o'zini yakorlaydi, bo'lmasa
	# ERP'dagi kassa/bank qoldig'i olinadi (aks holda yil 0 dan boshlanib,
	# birinchi oy soxta minusga tushardi)
	bal = None
	boshlangich_manba = "oylik budjet"
	if not _budjetni_top(oylar[0]):
		bal = boshlangich_qoldiq_erpdan(
			f"{oylar[0]}-01", flt(yillik.kurs) if yillik else _oy_kursi(oylar[0])
		)["jami"]
		boshlangich_manba = "ERP kassa qoldig'i"
	# yil boshidan OLDIN qolib ketgan to'lanmagan to'lovlar ham zanjirga kiradi
	carry = _otgan_navbat(
		oylar[0], flt(yillik.kurs) if yillik else _oy_kursi(oylar[0]),
		_mop_valyutalari(), _katalog_qoidalari(),
	)
	for oy in oylar:
		r = _oy_oqimi(oy, boshlangich=bal, oldingi_carry=carry)
		days = r["days"]
		fakt = r["fakt"]
		otgan = oy < joriy_oy
		holat = "fakt" if otgan else ("joriy" if oy == joriy_oy else "reja")

		moddalar = []
		for m in r["budjet"].moddalar:
			moddalar.append(
				{
					"katalog": m.get("katalog") or "",
					"nomi": m.nomi,
					"turi": m.turi,
					"reja": flt(m.reja),
					"fakt": flt(fakt["modda_jami"].get(m.name, 0)),
				}
			)
		taq = fakt["taqsimlanmagan"]

		# kutilmagan: reja yo'q, lekin pul ketgan (+ moddaga bog'lanmagan fakt)
		kutilmagan = [
			x for x in moddalar
			if x["turi"] == "Chiqim" and x["reja"] < 0.009 and x["fakt"] > 0.009
		]
		# rejadan oshgan: fakt limitdan katta
		oshgan = [
			dict(x, oshdi=x["fakt"] - x["reja"]) for x in moddalar
			if x["turi"] == "Chiqim" and x["reja"] > 0.009 and x["fakt"] - x["reja"] > 0.009
		]
		# bajarilmagan (o'tgan oylarda): reja bor edi, pul ketmadi
		bajarilmagan = [
			x for x in moddalar
			if otgan and x["turi"] == "Chiqim" and x["reja"] > 0.009 and x["fakt"] < 0.009
		] if otgan else []

		surilgan_kirdi = [
			{
				"nomi": e.get("nomi") or "",
				"summa": flt(e.get("qolgan")),
				"tur": e.get("tur"),
				"modda": e.get("modda") or "",
				"otgan_oy": str(e.get("otgan_oy") or ""),
				"sorov": e["sorov"].name if e.get("sorov") is not None else None,
			}
			for e in carry if flt(e.get("qolgan")) > 0.01 * 1000000
		]
		carry = r["carry"]

		oy_natija.append(
			{
				"oy": oy,
				"nomi": _oy_nomi_qisqa(oy),
				"holat": holat,
				"manba": r["manba"],
				"ochilish": days[0]["open"] if days else flt(bal),
				"kirim": sum(x["inc"] for x in days),
				"chiqim": sum(x["paid"] for x in days),
				"qoldiq": r["bal"],
				"reja_kirim": sum(x["reja"] for x in moddalar if x["turi"] == "Tushum"),
				"reja_chiqim": sum(x["reja"] for x in moddalar if x["turi"] == "Chiqim"),
				"fakt_kirim": sum(x["fakt"] for x in moddalar if x["turi"] == "Tushum")
							  + taq["kirim"],
				"fakt_chiqim": sum(x["fakt"] for x in moddalar if x["turi"] == "Chiqim")
							   + taq["chiqim"],
				"surilgan_kirdi": surilgan_kirdi,
				"surilgan_kirdi_jami": sum(x["summa"] for x in surilgan_kirdi),
				"surilgan_chiqdi_jami": sum(flt(e.get("qolgan")) for e in carry),
				"surilgan_chiqdi_n": len(carry),
				"moddalar": moddalar,
				"kutilmagan": kutilmagan,
				"oshgan": oshgan,
				"bajarilmagan": bajarilmagan,
				"boglanmagan_chiqim": taq["chiqim"],
				"eski_qarzga": {
					k: flt(v) for k, v in (fakt.get("eski_qarzga") or {}).items()
					if flt(v) > 0.009
				},
				"bekor": bekorlar.get(oy, []),
				"virement": viremenlar.get(oy, []),
				"budjet_bor": r["manba"] == "budjet",
			}
		)
		bal = r["bal"]

	qizil = next((x for x in oy_natija if x["qoldiq"] < -0.009), None)
	yillar = sorted(
		set(frappe.get_all("Yillik Budjet", filters={"docstatus": 1}, pluck="yil"))
		| {yil}
	)
	return {
		"yil": yil,
		"yillar": yillar,
		"surilsin_map": {
			r.nomi: 1 for r in frappe.get_all(
				"Budjet Modda Katalogi", filters={"surilsin": 1}, fields=["nomi"])
		},
		# modda nomi -> kod (yil ekranida surilganlarni guruhlash uchun)
		"modda_kod": {
			r.nomi: r.kod
			for r in frappe.get_all("Budjet Modda Katalogi", fields=["nomi", "kod"])
		},
		"davr": f"{oylar[0]} … {oylar[-1]}",
		"boshlangich_manba": boshlangich_manba,
		"oylar": oy_natija,
		"yillik": yillik,
		"joriy_oy": joriy_oy,
		"jami": {
			"kirim": sum(x["kirim"] for x in oy_natija),
			"chiqim": sum(x["chiqim"] for x in oy_natija),
			"reja_kirim": sum(x["reja_kirim"] for x in oy_natija),
			"reja_chiqim": sum(x["reja_chiqim"] for x in oy_natija),
			"yil_oxiri": oy_natija[-1]["qoldiq"] if oy_natija else 0,
			"qizil_oy": qizil["oy"] if qizil else None,
			"kutilmagan_n": sum(len(x["kutilmagan"]) for x in oy_natija),
			"bekor_n": sum(len(x["bekor"]) for x in oy_natija),
		},
	}


# ------------------------------------------- 1d: kunlarga joylashtirish ekrani

@frappe.whitelist()
def joylash_malumot(oy):
	"""«Kunlarga joylashtirish» ekrani uchun to'liq ma'lumot.

	Chiqim moddalari + ularning joriy joylashuvi (saqlangan bo'lsa shu, aks
	holda taqsimot qoidasidan avto-hisob), kirim prognozi, o'tgan oy profili
	va fakt — mijoz tomonda qoldiqlar JONLI qayta hisoblanadi.
	"""
	_ruxsat()
	_oy_chegara(oy)
	budjet = _budjetni_top(oy)
	if not budjet:
		frappe.throw(_("{0} uchun oylik budjet topilmadi").format(oy))

	from target_zenit.target_zenit.doctype.oy_yopilishi.oy_yopilishi import (
		oy_yopilganmi,
	)

	yil, oy_raqam, kunlar = _oy_chegara(oy)
	bugun, oy_ichida = _bugun_kuni(oy)
	kurs = flt(budjet.kurs)
	company = _kompaniya()
	bayramlar = _bayramlar(oy, company)
	ish_kunlari = sorted(
		d for d in range(1, kunlar + 1)
		if date(yil, oy_raqam, d).weekday() != 6 and d not in bayramlar
	)
	ish_set = set(ish_kunlari)

	qoidalar = _qoidalar(budjet)
	fakt = _fakt_yigish(oy, qoidalar, kurs)
	otgan_oy = add_months(date(yil, oy_raqam, 1), -1).strftime("%Y-%m")
	otgan = _fakt_yigish(otgan_oy, qoidalar, kurs)

	saqlangan = _joylashuv(budjet)  # {modda_row: {kun: summa}}
	muhimlik = _plan_muhimlik(budjet)

	moddalar = []
	for m in budjet.moddalar:
		if m.turi != "Chiqim" or not m.get("katalog"):
			continue
		if m.name in saqlangan:
			joy = {int(k): flt(v) for k, v in saqlangan[m.name].items()}
		else:
			joy = {
				int(k): flt(v)
				for k, v in _taqsimla(m, flt(m.reja), 1, kunlar, ish_set,
									  otgan["modda_kunlik"].get(m.name)).items()
			}
		moddalar.append(
			{
				"katalog": m.katalog,
				"nomi": m.nomi,
				"oylik": flt(m.reja),
				"muhimlik": muhimlik.get(m.name, "Suriladigan"),
				"taqsimot": m.taqsimot,
				"joylashuv": joy,
				"profil": otgan["modda_kunlik"].get(m.name, {}),
			}
		)

	# kirim: kunlik prognoz (to'liq oy, qoidalar bo'yicha) + profil bo'laklari
	kirim_kunlik = {}
	for m in budjet.moddalar:
		if m.turi != "Tushum":
			continue
		for k, v in _taqsimla(m, flt(m.reja), 1, kunlar, ish_set,
							  otgan["modda_kunlik"].get(m.name)).items():
			kirim_kunlik[k] = kirim_kunlik.get(k, 0) + v

	# o'tgan oy KIRIM profili — 5 kunlik bo'laklarda (1d dizayn bloki)
	otgan_kirim = otgan["kun_kirim"]
	otgan_jami = sum(otgan_kirim.values())
	if otgan_jami < 0.01:
		# o'tgan oy fakti yo'q — profil o'rniga ish kunlari ulushi
		otgan_kirim = {k: 1.0 for k in ish_kunlari}
		otgan_jami = len(ish_kunlari) or 1
	tushum_reja = sum(flt(m.reja) for m in budjet.moddalar if m.turi == "Tushum")
	bolaklar = []
	for b_boshi in range(1, 31, 5):
		b_oxiri = min(b_boshi + 4, kunlar) if b_boshi < 26 else kunlar
		ulush = sum(v for k, v in otgan_kirim.items() if b_boshi <= k <= b_oxiri) / otgan_jami
		ish_soni = sum(1 for k in ish_kunlari if b_boshi <= k <= b_oxiri)
		bolaklar.append(
			{
				"boshi": b_boshi, "oxiri": b_oxiri,
				"foiz": round(ulush * 100, 1),
				"summa": tushum_reja * ulush,
				"ish_kunlari": ish_soni,
			}
		)
		if b_oxiri >= kunlar:
			break

	boshlanish_kuni = 1
	if budjet.boshlangich_sana:
		bs = getdate(budjet.boshlangich_sana)
		if (bs.year, bs.month) == (yil, oy_raqam):
			boshlanish_kuni = bs.day

	return {
		"oy": oy,
		"budjet": budjet.name,
		"docstatus": budjet.docstatus,
		"oy_yopilgan": oy_yopilganmi(oy),
		"kunlar": kunlar,
		"bugun": bugun,
		"oy_ichida": oy_ichida,
		"boshlanish_kuni": boshlanish_kuni,
		"boshlangich_qoldiq": flt(budjet.boshlangich_qoldiq),
		"ish_kunlari": ish_kunlari,
		"yakshanbalar": [d for d in range(1, kunlar + 1)
						 if date(yil, oy_raqam, d).weekday() == 6],
		"bayramlar": sorted(bayramlar),
		"moddalar": moddalar,
		"kirim_kunlik": kirim_kunlik,
		"kirim_bolaklar": bolaklar,
		"fakt_kunlik": {
			"kirim": fakt["kun_kirim"],
			"chiqim": fakt["kun_chiqim"],
		},
	}


@frappe.whitelist()
def joylashni_saqla(oy, taqsimot):
	"""Joylashtirishni saqlash: {katalog: {kun: summa}} — oy yozuvlari qayta yoziladi.

	Oylik summa O'ZGARMAYDI — bu faqat kunlarga bo'lish. Qoldiq (joylashtirilmagan
	qism) bilan ham saqlash mumkin — modda "tugallanmagan" sanaladi.
	"""
	if not frappe.has_permission("Oylik Budjet", "write"):
		frappe.throw(_("Joylashtirishni saqlashga ruxsat yo'q"), frappe.PermissionError)
	_oy_chegara(oy)

	from target_zenit.target_zenit.doctype.oy_yopilishi.oy_yopilishi import (
		oy_yopilganmi,
	)

	if oy_yopilganmi(oy):
		frappe.throw(_("{0} oyi YOPILGAN — joylashtirish o'zgartirilmaydi").format(oy))
	if not _budjetni_top(oy):
		frappe.throw(_("{0} uchun oylik budjet topilmadi").format(oy))

	if isinstance(taqsimot, str):
		import json

		taqsimot = json.loads(taqsimot)

	_yil, _oyr, kunlar = _oy_chegara(oy)

	for nom in frappe.get_all("Budjet Kun Taqsimoti", filters={"oy": oy}, pluck="name"):
		frappe.delete_doc("Budjet Kun Taqsimoti", nom, force=True, ignore_permissions=True)

	soni = 0
	for kod, kunlar_map in (taqsimot or {}).items():
		if not frappe.db.exists("Budjet Modda Katalogi", kod):
			frappe.throw(_("Modda katalogda topilmadi: {0}").format(kod))
		for kun, summa in (kunlar_map or {}).items():
			kun = int(kun)
			summa = flt(summa)
			if summa <= 0.009:
				continue
			if not (1 <= kun <= kunlar):
				frappe.throw(_("Kun 1–{0} oralig'ida bo'lsin: {1}").format(kunlar, kun))
			frappe.get_doc(
				{
					"doctype": "Budjet Kun Taqsimoti",
					"oy": oy,
					"katalog": kod,
					"kun": kun,
					"summa": summa,
					"manba": frappe.session.user,
				}
			).insert(ignore_permissions=True)
			soni += 1
	return {"yozuvlar": soni}


# ----------------------------------------------------------- kassir navbati

def _real_kassa_qoldiqlari(kurs):
	"""Hozirgi REAL kassa qoldiqlari (GL bo'yicha), MOP kesimida va jami (UZS).

	Kassir ekrani prognoz bilan emas, faqat haqiqiy pul bilan ishlaydi.
	"""
	company = _kompaniya()
	rows = frappe.db.sql(
		"""SELECT a.name account, a.account_currency,
				  SUM(gle.debit_in_account_currency - gle.credit_in_account_currency) qoldiq
		   FROM `tabGL Entry` gle
		   JOIN tabAccount a ON a.name = gle.account
		   WHERE gle.is_cancelled = 0 AND gle.company = %(c)s
			 AND a.account_type IN ('Cash', 'Bank') AND a.is_group = 0
		   GROUP BY a.name, a.account_currency""",
		{"c": company},
		as_dict=True,
	)
	hisob_uzs = {}
	for r in rows:
		hisob_uzs[r.account] = flt(r.qoldiq) * (kurs if r.account_currency == "USD" else 1)

	# MOP -> cash account
	mop_hisob = dict(
		frappe.db.sql(
			"SELECT parent, default_account FROM `tabMode of Payment Account`"
		)
	)
	mop_qoldiq = {
		mop: hisob_uzs.get(acc, 0.0) for mop, acc in mop_hisob.items()
	}
	return sum(hisob_uzs.values()), mop_qoldiq


@frappe.whitelist()
def kassir_navbati():
	"""Kassir ekrani: muddati o'tgan + bugungi TASDIQLANGAN so'rovlar, real pul.

	Kelgusi kunlar ko'rinmaydi; kutilayotgan kirim ko'rsatiladi, lekin hisobga
	olinmaydi — qarorlar faqat kassadagi haqiqiy pulga qarab.
	"""
	_ruxsat()
	bugun = getdate(nowdate())
	oy = bugun.strftime("%Y-%m")
	kurs = _oy_kursi(oy)
	mop_valyuta = _mop_valyutalari()

	pul_bor, mop_qoldiq = _real_kassa_qoldiqlari(kurs)

	# kun boshi qoldig'i (bugungi provodkalarsiz)
	kun_boshi = boshlangich_qoldiq_erpdan(str(bugun), kurs)["jami"]

	# tasdiqlangan ochiq so'rovlar: sana <= bugun
	rows = frappe.get_all(
		"Tolov Sorovi",
		filters={
			"sana": ("<=", bugun),
			"holat": ("in", ["Navbatda", "Qisman", "Surildi"]),
			"tasdiq_holati": "Tasdiqlandi",
			"transaction_type": "Расход",
		},
		fields=["name", "sana", "party", "party_type", "expense_account",
				"payment_category", "mode_of_payment", "summa", "tolangan_summa",
				"muhimlik", "muddat", "qisman_mumkin", "izoh", "budjet_moddasi",
				"tadbir", "linked_kassa", "tartib"],
	)
	# ochiq qoralama Kassalar — kassir «To'lash» o'rniga o'shani ochadi
	qoralama_map = {}
	kassalar_roy = [r.linked_kassa for r in rows if r.linked_kassa]
	if kassalar_roy:
		qoralama_map = {
			k.name: True
			for k in frappe.get_all(
				"Kassa", filters={"name": ("in", kassalar_roy), "docstatus": 0}, fields=["name"]
			)
		}
	for r in rows:
		r.sana = getdate(r.sana)
		r.qolgan_native = max(0.0, flt(r.summa) - flt(r.tolangan_summa))
		r.valyuta = mop_valyuta.get(r.mode_of_payment, "UZS")
		r.qolgan_uzs = _uzs(r.qolgan_native, r.valyuta, kurs)
		r.kechikdi = (bugun - r.sana).days if r.sana < bugun else 0
		# muddati kelgan Muddatli -> Majburiy
		if r.muhimlik == "Muddatli" and r.muddat and getdate(r.muddat) <= bugun:
			r.muhimlik = "Majburiy"
	rows = [r for r in rows if r.qolgan_uzs > 0.009]

	# tartib: CEO qo'lda bergan ketma-ketlik (tartib > 0) HAMMADAN USTUN —
	# panel ro'yxatida qanday tursa, kassir ham aynan shuni ko'radi.
	# Qolganlari: muddati o'tganlar tepada (eskisi avval), keyin bugun —
	# har ikkisida muhimlik -> summa (kattasi avval)
	rows.sort(
		key=lambda r: (
			0 if cint(r.tartib) > 0 else 1,
			cint(r.tartib) if cint(r.tartib) > 0 else 0,
			0 if r.kechikdi else 1,
			r.sana,
			MUHIMLIK_TARTIB.get(r.muhimlik, 3),
			-r.qolgan_uzs,
		)
	)

	# yugurik qoldiq (real pulga nisbatan) va qaror
	qoldiq = pul_bor
	navbat = []
	mop_navbat = {}
	for i, r in enumerate(rows, 1):
		if qoldiq >= r.qolgan_uzs - 0.009:
			qaror = "tolash"
		elif qoldiq > 0.009 and r.qisman_mumkin:
			qaror = "qisman"
		else:
			qaror = "pul_yoq"
		tolanadigan = min(qoldiq, r.qolgan_uzs) if qaror != "pul_yoq" else 0.0
		qoldiq = max(0.0, qoldiq - r.qolgan_uzs)
		mop_navbat[r.mode_of_payment] = mop_navbat.get(r.mode_of_payment, 0) + r.qolgan_uzs
		navbat.append(
			{
				"n": i,
				"sorov": r.name,
				"nomi": r.izoh or r.budjet_moddasi or r.party or r.expense_account or r.name,
				"modda": r.budjet_moddasi or "",
				"party": r.party or "",
				"tadbir": r.tadbir or "",
				"sana": str(r.sana),
				"kechikdi": r.kechikdi,
				"muhimlik": r.muhimlik,
				"tartib": cint(r.tartib),
				"mop": r.mode_of_payment,
				"valyuta": r.valyuta,
				"summa_uzs": r.qolgan_uzs,
				"summa_native": r.qolgan_native,
				"tolanadigan_uzs": tolanadigan,
				"qoldiq": qoldiq,
				"qaror": qaror,
				# ochiq qoralama Kassa — submit kassirda qolgan
				"qoralama": r.linked_kassa if qoralama_map.get(r.linked_kassa) else "",
			}
		)

	jami = sum(x["summa_uzs"] for x in navbat)
	kechikkanlar = [x for x in navbat if x["kechikdi"]]

	# kutilayotgan kirim (ma'lumot uchun): bugungi prognoz — engine'dan
	kutilayotgan_kirim = 0.0
	try:
		days, _bal, _m = _oy_kunlari(oy)
		if days:
			bugun_kun = next((x for x in days if x.get("bugun")), None)
			if bugun_kun:
				kutilayotgan_kirim = max(
					0.0, bugun_kun["inc"] - _fakt_yigish(oy, _katalog_qoidalari(), kurs)[
						"kun_kirim"].get(bugun.day, 0)
				)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "kassir_navbati kirim")

	# bugun to'langanlar (so'rovlardan yaratilgan Kassa yozuvlari)
	tolangan_bugun = frappe.db.sql(
		"""SELECT k.name kassa, k.amount, k.mode_of_payment, k.cash_account_currency,
				  TIME_FORMAT(k.creation, '%%H:%%i') vaqt, ts.name sorov,
				  COALESCE(NULLIF(ts.izoh, ''), ts.budjet_moddasi, ts.name) nomi
		   FROM tabKassa k
		   JOIN `tabTolov Sorovi` ts ON ts.linked_kassa = k.name
		   WHERE k.docstatus = 1 AND k.date = %(s)s
		   ORDER BY k.creation""",
		{"s": bugun},
		as_dict=True,
	)
	for t in tolangan_bugun:
		t.summa_uzs = _uzs(t.amount, t.cash_account_currency, kurs)

	kassalar = [
		{
			"mop": mop,
			"bor": mop_qoldiq.get(mop, 0.0),
			"navbatda": summa,
			"qoladi": mop_qoldiq.get(mop, 0.0) - summa,
		}
		for mop, summa in sorted(mop_navbat.items(), key=lambda x: -x[1])
	]

	return {
		"bugun": str(bugun),
		"kurs": kurs,
		"pul_bor": pul_bor,
		"kun_boshi": kun_boshi,
		"kutilayotgan_kirim": kutilayotgan_kirim,
		"navbat": navbat,
		"jami": jami,
		"yetmaydi": max(0.0, jami - pul_bor),
		"kechikkan_soni": len(kechikkanlar),
		"kechikkan_summa": sum(x["summa_uzs"] for x in kechikkanlar),
		"kassalar": kassalar,
		"tolangan_bugun": tolangan_bugun,
		"tolangan_jami": sum(t.summa_uzs for t in tolangan_bugun),
	}


@frappe.whitelist()
def sorovni_tola(name, summa=None):
	"""Kassir: BITTA tasdiqlangan so'rov uchun QORALAMA Kassa yaratish.

	summa — kassa valyutasida; berilmasa qolgan to'liq summa. Kassa qoralama
	bo'lib ochiladi: schyot/kassani kassir hujjatda tekshirib O'ZI submit
	qiladi — so'rov holati shunda yangilanadi. Ochiq qoralama bor bo'lsa,
	yangisini yaratmay o'shanisi qaytariladi.
	"""
	if not frappe.has_permission("Kassa", "create"):
		frappe.throw(_("To'lash uchun Kassa yaratish huquqi kerak"), frappe.PermissionError)

	sorov = frappe.get_doc("Tolov Sorovi", name)
	if sorov.tasdiq_holati != "Tasdiqlandi":
		frappe.throw(_("So'rov CEO tomonidan tasdiqlanmagan — to'lab bo'lmaydi"))
	if sorov.holat in ("To'landi", "Bekor"):
		frappe.throw(_("So'rov allaqachon yakunlangan: {0}").format(sorov.holat))
	if sorov.transaction_type != "Расход":
		frappe.throw(_("Faqat chiqim so'rovi to'lanadi"))

	qolgan = max(0.0, flt(sorov.summa) - flt(sorov.tolangan_summa))
	tolov = flt(summa) if summa not in (None, "") else qolgan
	if tolov <= 0.009:
		frappe.throw(_("To'lov summasi 0 dan katta bo'lsin"))
	if tolov > qolgan + 0.009:
		frappe.throw(_("To'lov qolgan summadan katta: {0} > {1}").format(tolov, qolgan))
	if tolov < qolgan - 0.009 and not sorov.qisman_mumkin:
		frappe.throw(_("Bu so'rovda qisman to'lash ruxsat etilmagan"))

	kassa_nomi, mavjud = _sorovdan_kassa(sorov, tolov, getdate(nowdate()), _kompaniya())
	sorov.reload()
	return {"kassa": kassa_nomi, "qoralama": 1, "mavjud": 1 if mavjud else 0,
			"holat": sorov.holat, "tolangan_summa": sorov.tolangan_summa}


def _sorov_schyoti(sorov, company):
	"""Qoralama Kassa uchun xarajat schyoti TAKLIFI (CoA).

	So'rov yozuvchi (CEO, ta'minotchi...) schyotni bilmaydi — katalogdagi
	birinchi schyot faqat oldindan to'ldirib qo'yiladi. Topilmasa — bo'sh
	qoladi: YAKUNIY tanlov baribir kassirniki, u Kassa hujjatida tekshirib/
	tanlab submit qiladi (schyotsiz xarajatni Kassa'ning o'zi submit paytida
	to'xtatadi).
	"""
	if sorov.expense_account or sorov.transaction_type != "Расход":
		return sorov.expense_account
	if sorov.katalog:
		roy = qatorlar(
			frappe.db.get_value("Budjet Modda Katalogi", sorov.katalog, "schyotlar") or ""
		)
		if roy:
			return roy[0]
	return None


def _sorovdan_kassa(sorov, tolov_native, sana, company):
	"""Bitta so'rovdan QORALAMA Kassa yaratish — submit KASSIRDA.

	QAROR (2026-12-19): avto-submit YO'Q. Kassir «To'lash»ni bosganda faqat
	qoralama Kassa ochiladi (so'rovdan to'ldirilgan, schyot — katalogdan
	taklif); kassir schyot/kassani tekshirib O'ZI submit qiladi. So'rovning
	tolangan_summa/holati Kassa SUBMIT bo'lganda yangilanadi
	(kassa.py -> tolov_sorovini_yangilash), cancel'da qaytadi.
	"""
	# ochiq qoralama turgan bo'lsa — ikkinchisini yaratmaymiz
	if sorov.linked_kassa and frappe.db.get_value("Kassa", sorov.linked_kassa, "docstatus") == 0:
		return sorov.linked_kassa, True

	kassa = frappe.get_doc(
		{
			"doctype": "Kassa",
			"naming_series": "KASSA-.YYYY.-",
			"date": sana,
			"company": company,
			"transaction_type": sorov.transaction_type,
			# SIYOSAT (2026-12-26): kassa hisobini FAQAT kassir Kassa hujjatida
			# tanlaydi — so'rovdan avto ko'chirilmaydi (CEO kassani belgilamaydi)
			"mode_of_payment": None,
			"party_type": sorov.party_type,
			"party": sorov.party,
			"expense_account": _sorov_schyoti(sorov, company),
			"payment_category": sorov.payment_category
			if (sorov.transaction_type == "Приход" and sorov.party_type == "Customer")
			else None,
			"amount": tolov_native,
			# Tadbir so'rovi bo'lsa — to'lov avtomatik tadbirga biriktiriladi
			# (tadbir fakti/qarzi Kassa.on_submit'da o'zi qayta hisoblanadi)
			"tadbir": sorov.tadbir,
			"remarks": sorov.izoh or f"To'lov so'rovi {sorov.name}",
		}
	)
	kassa.insert()

	frappe.flags.in_budjet_tasdiqlash = True
	try:
		sorov.db_set("linked_kassa", kassa.name)
	finally:
		frappe.flags.in_budjet_tasdiqlash = False
	return kassa.name, False


# ---------------------------------------------------------------- tasdiqlash

@frappe.whitelist()
def tasdiqlash(oy, kun=None):
	"""Bugungi navbatdagi "to'lanadi/qisman" so'rovlardan Kassa yozuvlari yaratish.

	Navbat server tomonda qayta hisoblanadi (mijoz yuborgan ro'yxatga ishonilmaydi).
	Hammasi bitta tranzaksiyada: birortasi xato bersa — hech narsa yozilmaydi.
	"""
	if not (frappe.has_permission("Kassa", "submit") or frappe.has_permission("Kassa", "create")):
		frappe.throw(_("Tasdiqlash uchun Kassa yaratish huquqi kerak"), frappe.PermissionError)

	panel = get_panel(oy)
	if not panel.get("budjet"):
		frappe.throw(_("{0} uchun budjet topilmadi").format(oy))

	bugun = panel["bugun"]
	kun = int(kun) if kun else min(bugun, panel["kunlar"])
	if kun != min(bugun, panel["kunlar"]):
		frappe.throw(_("Faqat bugungi navbatni tasdiqlash mumkin"))

	kun_data = next((x for x in panel["days"] if x["d"] == kun), None)
	if not kun_data or not kun_data["rows"]:
		frappe.throw(_("Bu kunda navbat bo'sh"))

	kurs = panel["budjet"]["kurs"]
	company = _kompaniya()
	mop_valyuta = _mop_valyutalari()
	sana = _sana(oy, kun)

	yaratilgan = []
	savepoint = "budjet_tasdiqlash"
	frappe.db.savepoint(savepoint)
	try:
		for r in kun_data["rows"]:
			if r["tolanadi"] <= 0.009 or not r.get("sorov"):
				continue  # reja ulushlari Kassa yaratmaydi — faqat so'rovlar
			sorov = frappe.get_doc("Tolov Sorovi", r["sorov"])
			valyuta = mop_valyuta.get(sorov.mode_of_payment, "UZS")
			# navbat so'mda hisoblangan — USD kassa bo'lsa valyutaga qaytariladi
			tolov_native = round(r["tolanadi"] / kurs, 2) if valyuta == "USD" else round(r["tolanadi"], 2)
			qolgan_native = max(0.0, flt(sorov.summa) - flt(sorov.tolangan_summa))
			tolov_native = min(tolov_native, qolgan_native)
			if tolov_native <= 0.009:
				continue

			kassa_nomi, _mavjud = _sorovdan_kassa(sorov, tolov_native, sana, company)
			yaratilgan.append({"kassa": kassa_nomi, "sorov": sorov.name, "summa": tolov_native})
	except Exception:
		frappe.db.rollback(save_point=savepoint)
		raise

	return {"yaratilgan": yaratilgan}
