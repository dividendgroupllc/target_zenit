# Copyright (c) 2026, Target Zenit
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

HOLAT_TOLANMAGAN = "To'lanmagan"
HOLAT_QISMAN = "Qisman to'langan"
HOLAT_TOLANGAN = "To'langan"

# Yaxlitlash chegarasi (so'm): shundan kichik farq to'liq to'langan hisoblanadi
EPSILON = 0.5

# Tadbir summalari DOIM so'mda. Kompaniya bazaviy valyutasi USD (GL ham USD'da),
# lekin tadbir narxlari hayotda so'mda aytiladi — shuning uchun to'langan summa
# GL'dan emas, Kassa hujjatlaridan so'mda yig'iladi (USD kassa kursda keltiriladi).
TADBIR_VALYUTA = "UZS"


class Tadbir(Document):
	def validate(self):
		jami = 0.0
		for qator in self.xarajatlar or []:
			qator.umumiy_narx = flt(qator.soni) * flt(qator.narx)
			jami += qator.umumiy_narx
		self.umumiy_summa = jami
		self.tolovlarni_hisobla()
		self.ogohlantir_summa_kichraysa()

	def tolovlarni_hisobla(self):
		"""tolangan/qoldiq/holatni GL'dagi joriy holatdan hisoblaydi (saqlamaydi)."""
		paid = 0.0 if self.is_new() else tolangan_summa(self.name)
		self.tolangan_summa = paid
		self.qoldiq_summa = max(flt(self.umumiy_summa) - paid, 0.0)
		if paid <= EPSILON:
			self.holat = HOLAT_TOLANMAGAN
		elif paid >= flt(self.umumiy_summa) - EPSILON:
			self.holat = HOLAT_TOLANGAN
		else:
			self.holat = HOLAT_QISMAN

	def ogohlantir_summa_kichraysa(self):
		"""To'lov boshlangan tadbirda umumiy summa to'langandan pastga tushsa — ogohlantirish.

		Bloklamaymiz: hayotda xarajat qatori bekor bo'lishi mumkin; lekin ortiqcha
		to'langan pul kassaga qaytarilishi (Приход + tadbir) kerakligini eslatamiz.
		"""
		if flt(self.tolangan_summa) - flt(self.umumiy_summa) > EPSILON:
			frappe.msgprint(
				_(
					"Diqqat: kassadan ajratilgan {0} tadbirning yangi umumiy summasidan {1} ko'p. "
					"Ortiqcha pul kassaga qaytarilsa — Kassa'da Приход + shu tadbir bilan yozing."
				).format(
					frappe.utils.fmt_money(self.tolangan_summa, currency=TADBIR_VALYUTA),
					frappe.utils.fmt_money(self.umumiy_summa, currency=TADBIR_VALYUTA),
				),
				indicator="orange",
			)


def tolangan_summa(tadbir_name):
	"""Kassadan shu tadbirga ajratilgan jami — so'mda (TADBIR_VALYUTA).

	Manba — submitted Kassa hujjatlari: UZS kassada `amount` aynan so'm,
	boshqa valyutada hujjat sanasidagi kurs bilan so'mga keltiriladi
	(GL ishlatilmaydi — u kompaniya valyutasida, ya'ni USD'da).
	Cancel docstatus filtri bilan chiqib ketadi (bog'langan JE kassa bilan
	birga cancel bo'ladi), Приход (qaytarma) ayirib boriladi.
	"""
	from target_zenit.target_zenit.doctype.kassa.kassa import get_exchange_rate

	jami = 0.0
	for r in frappe.get_all(
		"Kassa",
		filters={
			"tadbir": tadbir_name,
			"docstatus": 1,
			"transaction_type": ["in", ["Приход", "Расход"]],
		},
		fields=[
			"name",
			"transaction_type",
			"amount",
			"tadbir_ulushi",
			"cash_account_currency",
			"date",
		],
	):
		# tadbir_ulushi — Payment Entry'dagi allocated_amount analogi: chiqimning
		# faqat bir qismi tadbirga tegishli bo'lsa o'sha qism sanaladi (bo'sh — to'liq)
		summa = flt(r.tadbir_ulushi) or flt(r.amount)
		valyuta = r.cash_account_currency or TADBIR_VALYUTA
		if valyuta != TADBIR_VALYUTA:
			rate = get_exchange_rate(valyuta, TADBIR_VALYUTA, r.date)
			if not rate:
				frappe.throw(
					_("{0} → {1} kursi topilmadi ({2}, {3})").format(
						valyuta, TADBIR_VALYUTA, r.date, r.name
					)
				)
			summa *= flt(rate)
		jami += summa if r.transaction_type == "Расход" else -summa
	return jami


def holatni_yangilash(tadbir_name):
	"""Kassa submit/cancel'dan keyin tadbir holat maydonlarini yangilash (db_set)."""
	doc = frappe.get_doc("Tadbir", tadbir_name)
	doc.tolovlarni_hisobla()
	doc.db_set(
		{
			"tolangan_summa": doc.tolangan_summa,
			"qoldiq_summa": doc.qoldiq_summa,
			"holat": doc.holat,
		},
		update_modified=False,
	)


@frappe.whitelist()
def get_tadbir_malumot(tadbir, company=None):
	"""Kassa formasi uchun: tadbir kartochkasi + to'lov uchun default hisoblar."""
	doc = frappe.get_doc("Tadbir", tadbir)
	if not doc.has_permission("read"):
		frappe.throw(_("Tadbirni o'qishga ruxsat yo'q"), frappe.PermissionError)

	doc.tolovlarni_hisobla()  # jonli qiymat (saqlanganidan farq qilishi mumkin)

	company = company or frappe.defaults.get_global_default("company")

	from target_zenit.setup.tadbir_account import get_tadbir_account

	expense_account = get_tadbir_account(company)
	party_type = (
		frappe.db.get_value("Account", expense_account, "parent_account")
		if expense_account
		else None
	)

	return {
		"tadbir_nomi": doc.tadbir_nomi,
		"sana": doc.sana,
		"holat": doc.holat,
		"umumiy_summa": flt(doc.umumiy_summa),
		"tolangan_summa": flt(doc.tolangan_summa),
		"qoldiq_summa": flt(doc.qoldiq_summa),
		"expense_account": expense_account,
		"party_type": party_type,
		"valyuta": TADBIR_VALYUTA,
	}


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def tadbir_qidiruv(doctype, txt, searchfield, start, page_len, filters):
	"""Kassa'dagi Tadbir linki uchun qidiruv: to'lanmaganlar birinchi.

	To'langan tadbirlar yashirilmaydi (qo'shimcha to'lov bo'lishi mumkin),
	faqat ro'yxat oxiriga tushadi.
	"""
	return frappe.db.sql(
		"""
		SELECT name, tadbir_nomi, CONCAT(sana, ' · ', holat)
		FROM `tabTadbir`
		WHERE name LIKE %(txt)s OR tadbir_nomi LIKE %(txt)s
		ORDER BY (holat = %(tolangan)s) ASC, sana DESC
		LIMIT %(start)s, %(page_len)s
		""",
		{
			"txt": f"%{txt}%",
			"tolangan": HOLAT_TOLANGAN,
			"start": start,
			"page_len": page_len,
		},
	)


# =============================================================================
# Mavjud (submit bo'lgan) kassa chiqimlarini tadbirga biriktirish
# =============================================================================
# Nega kerak: tadbir o'tib ketgan, pul kassadan allaqachon chiqqan va provodka
# yozilgan. Sales Invoice'dagi "payment references" mexanizmini ishlatib
# bo'lmaydi (ERPNext'da u faqat ledger hujjatlari uchun, ro'yxati yadroda
# qattiq yozilgan), shuning uchun bog'lanish Kassa.tadbir orqali — hujjatni
# cancel qilmasdan, GL'ga umuman tegmasdan.

# Kontragentli to'lovlar (Payment Entry) xarajat emas — biriktirilmaydi
NOXARAJAT_PARTY = ("Customer", "Supplier", "Shareholder", "Employee")

# Dialog default'i: tadbir sanasidan oldin/keyin shuncha kun
QIDIRUV_ORALIGI_KUN = 45


def _biriktirish_ruxsati(tadbir_name):
	"""Biriktirish ruxsati — Tadbir hujjatiga `write`.

	Kassa hujjati `ignore_permissions` bilan saqlanadi: event manager'da
	kassani tahrirlash huquqi yo'q va bo'lmasligi ham kerak, lekin bu metod
	faqat `tadbir`/`tadbir_ulushi` maydonlarini o'zgartiradi — pul summasiga,
	hisobga, provodkaga tegmaydi.
	"""
	doc = frappe.get_doc("Tadbir", tadbir_name)
	if not doc.has_permission("write"):
		frappe.throw(
			_("Tadbirga chiqim biriktirish uchun ruxsat yo'q"), frappe.PermissionError
		)
	return doc


def _summa_uzs(amount, valyuta, sana):
	"""Kassa summasini so'mga keltirish (dialogda ko'rsatish uchun)."""
	from target_zenit.target_zenit.doctype.kassa.kassa import get_exchange_rate

	if not valyuta or valyuta == TADBIR_VALYUTA:
		return flt(amount)
	rate = get_exchange_rate(valyuta, TADBIR_VALYUTA, sana)
	return flt(amount) * flt(rate or 0)


@frappe.whitelist()
def biriktirish_uchun_chiqimlar(
	tadbir, boshlanish=None, tugash=None, qidiruv=None, barcha_hisoblar=0, limit=200
):
	"""Tadbirga biriktirish mumkin bo'lgan submitted kassa chiqimlari.

	Payment Entry'dagi "Get Outstanding Invoices" ning analogi: boshqa tadbirga
	band bo'lmagan xarajat hujjatlari qaytariladi (shu tadbirga allaqachon
	biriktirilganlari ham — ular dialogda belgilangan holda ko'rinadi).
	"""
	tadbir_doc = frappe.get_doc("Tadbir", tadbir)
	if not tadbir_doc.has_permission("read"):
		frappe.throw(_("Tadbirni o'qishga ruxsat yo'q"), frappe.PermissionError)

	if not boshlanish:
		boshlanish = frappe.utils.add_days(tadbir_doc.sana, -QIDIRUV_ORALIGI_KUN)
	if not tugash:
		tugash = frappe.utils.add_days(tadbir_doc.sana, QIDIRUV_ORALIGI_KUN)

	shartlar = [
		"k.docstatus = 1",
		"k.transaction_type IN ('Приход', 'Расход')",
		"(k.tadbir IS NULL OR k.tadbir = '' OR k.tadbir = %(tadbir)s)",
		"k.date BETWEEN %(boshlanish)s AND %(tugash)s",
		# Xarajat operatsiyasi: kontragentli to'lov emas va xarajat hisobi bor
		"IFNULL(k.party_type, '') NOT IN %(noxarajat)s",
		"IFNULL(k.expense_account, '') != ''",
	]
	qiymatlar = {
		"tadbir": tadbir,
		"boshlanish": boshlanish,
		"tugash": tugash,
		"noxarajat": NOXARAJAT_PARTY,
		"limit": frappe.utils.cint(limit) or 200,
	}

	# Tadbir'da company maydoni yo'q — global default ishlatiladi
	from target_zenit.setup.tadbir_account import get_tadbir_account

	qiymatlar["hisob"] = get_tadbir_account(frappe.defaults.get_global_default("company")) or ""

	# Default — faqat "Tadbirlar" hisobi: boshqa xarajat hisoblarida minglab
	# chiqim bor va kerakli hujjat ro'yxatga sig'may qoladi. Kassir tarixiy
	# chiqimni boshqa hisobga yozgan bo'lsa — dialogdagi belgi bilan kengaytiradi.
	if not frappe.utils.cint(barcha_hisoblar):
		shartlar.append("k.expense_account = %(hisob)s")

	if qidiruv:
		qiymatlar["qidiruv"] = f"%{qidiruv}%"
		shartlar.append("(k.remarks LIKE %(qidiruv)s OR k.name LIKE %(qidiruv)s)")

	rows = frappe.db.sql(
		"""
		SELECT k.name, k.date, k.transaction_type, k.amount, k.tadbir_ulushi,
		       k.cash_account_currency, k.expense_account, k.party_type,
		       k.remarks, k.tadbir
		FROM `tabKassa` k
		WHERE {shartlar}
		ORDER BY (k.expense_account = %(hisob)s) DESC, k.date DESC, k.name DESC
		LIMIT %(limit)s
		""".format(shartlar=" AND ".join(shartlar)),
		qiymatlar,
		as_dict=True,
	)

	for r in rows:
		r["summa_uzs"] = _summa_uzs(
			flt(r.tadbir_ulushi) or flt(r.amount), r.cash_account_currency, r.date
		)
		r["biriktirilgan"] = 1 if r.tadbir else 0

	return {
		"chiqimlar": rows,
		# Ro'yxat limitga tiqilgan bo'lsa — qolgan qatorlar ko'rinmayapti.
		# Dialog buni aytadi, aks holda "chiqim yo'q ekan" degan xato xulosa chiqadi.
		"kesilgan": len(rows) >= qiymatlar["limit"],
		"limit": qiymatlar["limit"],
		"boshlanish": boshlanish,
		"tugash": tugash,
		"umumiy_summa": flt(tadbir_doc.umumiy_summa),
		"tolangan_summa": flt(tadbir_doc.tolangan_summa),
		"qoldiq_summa": flt(tadbir_doc.qoldiq_summa),
		"valyuta": TADBIR_VALYUTA,
	}


@frappe.whitelist()
def chiqimlarni_biriktir(tadbir, kassalar, ulushlar=None, uziladiganlar=None):
	"""Belgilangan kassa hujjatlarini tadbirga biriktirish (submitdan keyin).

	`ulushlar` — {kassa_nomi: summa} (ixtiyoriy): chiqimning faqat bir qismi
	tadbirga tegishli bo'lsa. Bo'sh bo'lsa to'liq summa hisobga olinadi.
	`uziladiganlar` — dialogda belgisi olib tashlangan hujjatlar: havola uziladi.
	Ikkalasi bitta chaqiruvda bajariladi — dialog bir marta yopiladi.
	"""
	_biriktirish_ruxsati(tadbir)

	if isinstance(kassalar, str):
		kassalar = frappe.parse_json(kassalar)
	if isinstance(ulushlar, str):
		ulushlar = frappe.parse_json(ulushlar)
	if isinstance(uziladiganlar, str):
		uziladiganlar = frappe.parse_json(uziladiganlar)
	ulushlar = ulushlar or {}

	biriktirildi, otkazildi, uzildi = [], [], []

	for nomi in uziladiganlar or []:
		doc = frappe.get_doc("Kassa", nomi)
		if doc.tadbir != tadbir:
			otkazildi.append((nomi, _("bu tadbirga biriktirilmagan")))
			continue
		doc.tadbir = None
		doc.tadbir_ulushi = 0
		doc.save(ignore_permissions=True)
		uzildi.append(nomi)

	for nomi in kassalar or []:
		doc = frappe.get_doc("Kassa", nomi)
		if doc.docstatus != 1:
			otkazildi.append((nomi, _("hujjat submit qilinmagan")))
			continue
		if doc.tadbir and doc.tadbir != tadbir:
			otkazildi.append((nomi, _("boshqa tadbirga biriktirilgan: {0}").format(doc.tadbir)))
			continue

		doc.tadbir = tadbir
		doc.tadbir_ulushi = flt(ulushlar.get(nomi)) or 0
		doc.save(ignore_permissions=True)   # ruxsat yuqorida Tadbir bo'yicha tekshirildi
		biriktirildi.append(nomi)

	return _natija(tadbir, biriktirildi, otkazildi, uzildi)


@frappe.whitelist()
def chiqimni_uzish(tadbir, kassa):
	"""Xato biriktirilgan chiqimni tadbirdan uzish."""
	_biriktirish_ruxsati(tadbir)

	doc = frappe.get_doc("Kassa", kassa)
	if doc.tadbir != tadbir:
		frappe.throw(_("{0} bu tadbirga biriktirilmagan").format(kassa))

	doc.tadbir = None
	doc.tadbir_ulushi = 0
	doc.save(ignore_permissions=True)

	return _natija(tadbir, [], [], [kassa])


def _natija(tadbir, biriktirildi, otkazildi, uzildi=None):
	doc = frappe.get_doc("Tadbir", tadbir)
	doc.tolovlarni_hisobla()
	return {
		"biriktirildi": biriktirildi,
		"uzildi": uzildi or [],
		"otkazildi": [{"kassa": k, "sabab": s} for k, s in otkazildi],
		"holat": doc.holat,
		"tolangan_summa": flt(doc.tolangan_summa),
		"qoldiq_summa": flt(doc.qoldiq_summa),
	}


@frappe.whitelist()
def reja_fakt(tadbir):
	"""Tadbir formasi uchun: reja (xarajat turi bo'yicha) va fakt (to'lovlar).

	Reja — `xarajatlar` jadvalidan tur kesimida; fakt — biriktirilgan submitted
	kassa chiqimlaridan xarajat hisobi kesimida. Ikki kesim ataylab har xil:
	rejani event manager tur bilan yozadi, faktni esa buxgalteriya hisobi
	belgilaydi (tarixiy chiqimlar turli hisoblarda yotibdi).
	"""
	doc = frappe.get_doc("Tadbir", tadbir)
	if not doc.has_permission("read"):
		frappe.throw(_("Tadbirni o'qishga ruxsat yo'q"), frappe.PermissionError)

	reja = {}
	for q in doc.xarajatlar or []:
		kalit = q.xarajat_turi or _("Tur ko'rsatilmagan")
		reja[kalit] = reja.get(kalit, 0.0) + flt(q.umumiy_narx)

	fakt, tolovlar = {}, []
	for r in frappe.get_all(
		"Kassa",
		filters={
			"tadbir": tadbir,
			"docstatus": 1,
			"transaction_type": ["in", ["Приход", "Расход"]],
		},
		fields=[
			"name",
			"date",
			"transaction_type",
			"amount",
			"tadbir_ulushi",
			"cash_account_currency",
			"expense_account",
			"remarks",
		],
		order_by="date asc",
	):
		summa = _summa_uzs(
			flt(r.tadbir_ulushi) or flt(r.amount), r.cash_account_currency, r.date
		)
		if r.transaction_type == "Приход":
			summa = -summa
		kalit = r.expense_account or _("Hisob yo'q")
		fakt[kalit] = fakt.get(kalit, 0.0) + summa
		tolovlar.append(
			{
				"kassa": r.name,
				"sana": r.date,
				"summa": summa,
				"hisob": r.expense_account,
				"izoh": (r.remarks or "").strip(),
				"qisman": 1 if flt(r.tadbir_ulushi) else 0,
			}
		)

	return {
		"reja": [{"nomi": k, "summa": v} for k, v in sorted(reja.items(), key=lambda x: -x[1])],
		"fakt": [{"nomi": k, "summa": v} for k, v in sorted(fakt.items(), key=lambda x: -x[1])],
		"tolovlar": tolovlar,
		"valyuta": TADBIR_VALYUTA,
	}
