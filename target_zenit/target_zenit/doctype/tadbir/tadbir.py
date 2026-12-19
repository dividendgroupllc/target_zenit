# Copyright (c) 2026, Target Zenit
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt

HOLAT_TOLANMAGAN = "To'lanmagan"
HOLAT_QISMAN = "Qisman to'langan"
HOLAT_TOLANGAN = "To'langan"
HOLAT_BEKOR = "Bekor qilindi"

# Yaxlitlash chegarasi (so'm): shundan kichik farq to'liq to'langan hisoblanadi
EPSILON = 0.5

# Tadbir summalari DOIM so'mda. Kompaniya bazaviy valyutasi USD (GL ham USD'da),
# lekin tadbir narxlari hayotda so'mda aytiladi — shuning uchun to'langan summa
# GL'dan emas, Kassa hujjatlaridan so'mda yig'iladi (USD kassa kursda keltiriladi).
TADBIR_VALYUTA = "UZS"

# Moliyalashtirish turlari (moliya_turi Select qiymatlari bilan bir xil)
MOLIYA_MAKTAB = "Maktab to'laydi"
MOLIYA_ARALASH = "Aralash (ota-ona + maktab)"
MOLIYA_OTA_ONA = "Ota-ona to'laydi"

OTA_YIGILMAGAN = "Yig'ilmagan"
OTA_QISMAN = "Qisman"
OTA_YIGILDI = "Yig'ildi"


class Tadbir(Document):
	def validate(self):
		jami = 0.0
		for qator in self.xarajatlar or []:
			qator.umumiy_narx = flt(qator.soni) * flt(qator.narx)
			jami += qator.umumiy_narx
		self.umumiy_summa = jami
		self.moliyani_hisobla()
		self.tolovlarni_hisobla()
		self.ogohlantir_summa_kichraysa()
		self.sorovni_moslash()

	def on_trash(self):
		"""O'chirishdan oldin bog'lanishlarni tozalash.

		Frappe Link bo'lgan hujjatni o'chirtirmaydi ("Tolov Sorovi ... ga
		bog'langan"). Bu yerda so'rov BEKOR qilinib, tadbir havolasi uziladi —
		so'rov yozuvi tarixda qoladi, tadbir esa o'chadi. Pul chiqqan bo'lsa
		o'chirish bloklanadi: GL'dagi xarajatning egasi yo'qolmasin.
		"""
		kassalar = frappe.get_all(
			"Kassa", filters={"tadbir": self.name, "docstatus": ("<", 2)}, pluck="name"
		)
		if kassalar:
			frappe.throw(
				_("Bu tadbirga kassa hujjatlari biriktirilgan ({0}) — avval ularni "
				  "tadbirdan uzing yoki tadbirni o'chirish o'rniga «Bekor qilish»dan "
				  "foydalaning").format(", ".join(kassalar[:5]))
			)

		for s in _ochiq_sorovlar(self.name):
			if flt(s.tolangan_summa) > EPSILON:
				frappe.throw(
					_("{0} so'rovi bo'yicha to'lov bo'lgan — tadbirni o'chirib bo'lmaydi").format(
						s.name
					)
				)
			sorov = frappe.get_doc("Tolov Sorovi", s.name)
			sorov.holat = "Bekor"
			sorov.tadbir = None
			sorov.izoh = (sorov.izoh or "") + _(" | Tadbir o'chirildi: {0}").format(self.name)
			sorov.save(ignore_permissions=True)

	def moliyani_hisobla(self):
		"""Ota-ona / maktab ulushini taqsimlash va tekshirish.

		Ota-onadan yig'ilgan pul KASSADAN O'TMAYDI — u buxgalteriyaga yozilmaydi,
		shunchaki tadbirda qayd etiladi. Maktab ulushi esa pul chiqimi: CEO
		tasdig'iga va kassir navbatiga aynan shu summa boradi.
		"""
		self.moliya_turi = self.moliya_turi or MOLIYA_MAKTAB
		jami = flt(self.umumiy_summa)

		if self.moliya_turi == MOLIYA_MAKTAB:
			self.ota_ona_summasi = 0
			self.ota_ona_yigilgan = 0
		elif self.moliya_turi == MOLIYA_OTA_ONA:
			self.ota_ona_summasi = jami
		elif flt(self.ota_ona_summasi) <= EPSILON:
			frappe.throw(
				_("Aralash moliyalashtirishda «Ota-ona ulushi»ni kiriting "
				  "(0 bo'lsa — «{0}» ni tanlang)").format(MOLIYA_MAKTAB)
			)

		if flt(self.ota_ona_summasi) - jami > EPSILON:
			frappe.throw(
				_("Ota-ona ulushi ({0}) tadbirning umumiy summasidan ({1}) ko'p bo'lishi mumkin emas").format(
					frappe.utils.fmt_money(self.ota_ona_summasi, currency=TADBIR_VALYUTA),
					frappe.utils.fmt_money(jami, currency=TADBIR_VALYUTA),
				)
			)
		if flt(self.ota_ona_yigilgan) < -EPSILON:
			frappe.throw(_("Yig'ilgan summa manfiy bo'lishi mumkin emas"))
		if flt(self.ota_ona_yigilgan) - flt(self.ota_ona_summasi) > EPSILON:
			frappe.throw(
				_("Yig'ilgan summa ({0}) ota-ona ulushidan ({1}) ko'p — ulushni to'g'rilang").format(
					frappe.utils.fmt_money(self.ota_ona_yigilgan, currency=TADBIR_VALYUTA),
					frappe.utils.fmt_money(self.ota_ona_summasi, currency=TADBIR_VALYUTA),
				)
			)

		self.maktab_summasi = max(jami - flt(self.ota_ona_summasi), 0.0)

		yigilgan = flt(self.ota_ona_yigilgan)
		if yigilgan <= EPSILON:
			self.ota_ona_holati = OTA_YIGILMAGAN
		elif yigilgan >= flt(self.ota_ona_summasi) - EPSILON:
			self.ota_ona_holati = OTA_YIGILDI
		else:
			self.ota_ona_holati = OTA_QISMAN

	def _maktab_ulushi(self):
		"""Maktab zimmasidagi summa. Eski yozuvlarda (maydon paydo bo'lishidan
		oldingi tadbirlar) moliya_turi bo'sh — ularda hammasini maktab to'lagan."""
		if not self.moliya_turi:
			return flt(self.umumiy_summa)
		return flt(self.maktab_summasi)

	def tolovlarni_hisobla(self):
		"""tolangan/qarz/qoldiq/holatni joriy holatdan hisoblaydi (saqlamaydi)."""
		paid = 0.0 if self.is_new() else tolangan_summa(self.name)
		maktab = self._maktab_ulushi()
		yigilgan = flt(self.ota_ona_yigilgan)

		self.tolangan_summa = paid
		if cint(self.bekor_qilindi):
			# Bekor qilingan tadbir qarz sanalmaydi (to'langani tarix uchun qoladi)
			self.maktab_qarzi = 0
			self.qoldiq_summa = 0
			self.holat = HOLAT_BEKOR
			return
		# Kassirga/CEOga ko'rinadigan qarzdorlik — faqat maktab ulushining to'lanmagani
		self.maktab_qarzi = max(maktab - paid, 0.0)
		# Umumiy yopilmagan qism: ota-onadan yig'ilgani ham qoplanish hisoblanadi
		self.qoldiq_summa = max(flt(self.umumiy_summa) - paid - yigilgan, 0.0)

		if flt(self.umumiy_summa) <= EPSILON:
			# Xarajat yozilmagan (yoki hammasi o'chirilgan) tadbir — to'lanadigan
			# narsa yo'q, "To'lanmagan" deb turishi qarz bordek ko'rinadi
			self.holat = HOLAT_TOLANGAN
		elif paid + yigilgan <= EPSILON:
			self.holat = HOLAT_TOLANMAGAN
		elif self.maktab_qarzi <= EPSILON and self.qoldiq_summa <= EPSILON:
			self.holat = HOLAT_TOLANGAN
		else:
			self.holat = HOLAT_QISMAN

	def sorovni_moslash(self):
		"""Maktab ulushi o'zgarsa — ochiq to'lov so'rovini ham yangilash.

		So'rov summasi o'zgarishi Tolov Sorovi'da tasdiqni avtomatik
		«Kutilmoqda» ga qaytaradi (TASDIQ_MAYDONLARI) — CEO qayta ko'radi.
		"""
		if self.is_new() or not self.tolov_sorovi or cint(self.bekor_qilindi):
			return
		if not frappe.db.exists("Tolov Sorovi", self.tolov_sorovi):
			self.tolov_sorovi = None
			return

		sorov = frappe.get_doc("Tolov Sorovi", self.tolov_sorovi)
		if sorov.holat in ("To'landi", "Bekor"):
			return

		kerak = flt(self.maktab_summasi)
		if abs(flt(sorov.summa) - kerak) <= EPSILON:
			return

		if flt(sorov.tolangan_summa) > EPSILON:
			frappe.msgprint(
				_("So'rov {0} bo'yicha qisman to'lov bo'lgan — summani buxgalter qo'lda to'g'rilaydi").format(
					sorov.name
				),
				indicator="orange",
			)
			return

		if kerak <= EPSILON:
			sorov.holat = "Bekor"
		else:
			sorov.summa = kerak
		sorov.save(ignore_permissions=True)
		frappe.msgprint(
			_("To'lov so'rovi {0} yangilandi — CEO qayta tasdiqlaydi").format(sorov.name),
			indicator="orange",
		)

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
			"maktab_qarzi": doc.maktab_qarzi,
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
		kalit = (q.item_nomi or "").strip() or _("Nomsiz xarajat")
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


# ------------------------------------------------------- maktab ulushi -> CEO

@frappe.whitelist()
def sorov_yaratish(tadbir, mode_of_payment=None, muddat=None, muhimlik=None, izoh=None):
	"""Maktab ulushini CEO tasdig'iga yuborish — Tolov Sorovi yaratadi.

	Zanjir: Tadbir (event manager) -> Tolov Sorovi (CEO tasdig'i) ->
	kassir navbati -> Kassa (GL) -> Tadbir fakti avto yangilanadi.

	Ota-onadan yig'iladigan ulush bu yerga KIRMAYDI: u pul kassadan o'tmaydi,
	faqat tadbirda qayd etiladi. So'rovga faqat maktab zimmasidagi summa tushadi.

	`mode_of_payment` (qaysi kassadan) — KASSIRNING ishi, event manager tanlamaydi:
	berilmasa UZS kassa avto olinadi, kassir to'lash paytida o'zgartira oladi.
	"""
	_biriktirish_ruxsati(tadbir)
	doc = frappe.get_doc("Tadbir", tadbir)
	if cint(doc.bekor_qilindi):
		frappe.throw(_("Tadbir bekor qilingan — to'lov so'rovi yuborib bo'lmaydi"))
	doc.tolovlarni_hisobla()

	if doc.tolov_sorovi and frappe.db.exists("Tolov Sorovi", doc.tolov_sorovi):
		mavjud = frappe.db.get_value(
			"Tolov Sorovi", doc.tolov_sorovi, ["holat", "tasdiq_holati"], as_dict=True
		)
		if mavjud.holat not in ("To'landi", "Bekor"):
			frappe.throw(
				_("Bu tadbirda ochiq so'rov bor: {0} ({1}, {2}). Summa o'zgarsa u avtomatik yangilanadi.").format(
					doc.tolov_sorovi, mavjud.holat, mavjud.tasdiq_holati
				)
			)

	summa = flt(doc.maktab_qarzi)
	if summa <= EPSILON:
		frappe.throw(_("Maktab ulushi bo'yicha to'lanmagan qarz yo'q — so'rov kerak emas"))

	company = frappe.defaults.get_global_default("company")

	from target_zenit.setup.tadbir_account import get_tadbir_account

	expense_account = get_tadbir_account(company)
	if not expense_account:
		frappe.throw(_("«Tadbirlar» xarajat hisobi topilmadi — buxgalter bilan bog'laning"))
	party_type = frappe.db.get_value("Account", expense_account, "parent_account")

	sorov = frappe.get_doc(
		{
			"doctype": "Tolov Sorovi",
			"naming_series": "TS-.YYYY.-",
			"sana": _sorov_sanasi(doc.sana),
			"transaction_type": "Расход",
			"company": company,
			"mode_of_payment": mode_of_payment or _default_mop(company),
			"party_type": party_type,
			"expense_account": expense_account,
			"summa": summa,
			"muhimlik": muhimlik or "Muddatli",
			"muddat": muddat or doc.sana,
			"qisman_mumkin": 1,
			"tadbir": tadbir,
			"izoh": (izoh or "").strip()
			or _("Tadbir: {0} ({1})").format(doc.tadbir_nomi, tadbir),
		}
	)
	# Event manager'da Tolov Sorovi huquqi yo'q — ruxsat yuqorida Tadbir bo'yicha tekshirildi
	sorov.insert(ignore_permissions=True)

	doc.db_set("tolov_sorovi", sorov.name, update_modified=False)
	doc.add_comment(
		"Comment",
		_("Maktab ulushi CEO tasdig'iga yuborildi: {0} — {1}").format(
			frappe.utils.fmt_money(summa, currency=TADBIR_VALYUTA), sorov.name
		),
	)
	return {
		"sorov": sorov.name,
		"summa": summa,
		"tasdiq_holati": sorov.tasdiq_holati,
		"valyuta": TADBIR_VALYUTA,
	}


def _default_mop(company):
	"""So'rov uchun default kassa (UZS): naqd ustun, keyin nomi bo'yicha.

	Kassir to'lash paytida boshqa kassani tanlashi mumkin — bu faqat so'rov
	navbatga tushishi uchun kerak bo'lgan boshlang'ich qiymat.
	"""
	# Hamma MOP "Cash" turida yozilgan, shuning uchun tur bo'yicha ajratib
	# bo'lmaydi: naqd kassa nomi bo'yicha afzal ko'riladi. Terminal/Payme/Click
	# — "yo'ldagi pul", ulardan xarajat to'lanmaydi.
	rows = frappe.db.sql(
		"""
		SELECT mpa.parent AS mop
		FROM `tabMode of Payment Account` mpa
		JOIN `tabMode of Payment` mop ON mop.name = mpa.parent
		LEFT JOIN `tabAccount` a ON a.name = mpa.default_account
		WHERE mpa.company = %s AND IFNULL(mop.enabled, 1) = 1
		  AND IFNULL(a.account_currency, 'UZS') = 'UZS'
		  AND mop.name NOT LIKE 'Terminal%%' AND mop.name NOT IN ('Payme', 'Click')
		ORDER BY (mop.name LIKE 'Наличый%%') DESC, (mop.name = 'Xazna') DESC, mop.name
		""",
		company,
		as_dict=True,
	)
	if not rows:
		frappe.throw(
			_("So'm (UZS) kassasi topilmadi — buxgalter «Mode of Payment» sozlashi kerak")
		)
	return rows[0].mop


def _sorov_sanasi(tadbir_sanasi):
	"""So'rov sanasi — navbat qaysi oyga tushishini belgilaydi.

	O'tib ketgan tadbir uchun bugungi sana (yopilgan oyga so'rov kiritib
	bo'lmaydi), kelgusi tadbir uchun tadbir sanasi.
	"""
	bugun = frappe.utils.nowdate()
	if not tadbir_sanasi:
		return bugun
	return max(str(tadbir_sanasi), bugun)


# --------------------------------------------------- bekor qilish / o'chirish

def _ochiq_sorovlar(tadbir):
	"""Tadbirga bog'langan to'lov so'rovlari (hammasi, holatidan qat'i nazar)."""
	return frappe.get_all(
		"Tolov Sorovi",
		filters={"tadbir": tadbir},
		fields=["name", "holat", "tasdiq_holati", "summa", "tolangan_summa"],
	)


@frappe.whitelist()
def bekor_qilish(tadbir, sabab):
	"""Tadbirni bekor qilish — navbatga yuborilgan so'rov ham bekor bo'ladi.

	O'chirish o'rniga shu amal ishlatiladi: hujjat tarixda qoladi (kim, qachon,
	nega bekor qilgani ko'rinib turadi), lekin qarz, navbat va panel
	hisob-kitoblaridan chiqadi.

	Pul allaqachon chiqib ketgan bo'lsa bekor qilinmaydi — avval pul kassaga
	qaytarilishi kerak (Kassa'da Приход + shu tadbir).
	"""
	doc = _biriktirish_ruxsati(tadbir)
	sabab = (sabab or "").strip()
	if not sabab:
		frappe.throw(_("Bekor qilish sababini yozing"))
	if cint(doc.bekor_qilindi):
		frappe.throw(_("Tadbir allaqachon bekor qilingan"))

	doc.tolovlarni_hisobla()
	if flt(doc.tolangan_summa) > EPSILON:
		frappe.throw(
			_("Bu tadbirga kassadan {0} to'langan — avval pulni qaytaring "
			  "(Kassa'da Приход + shu tadbir), keyin bekor qiling").format(
				frappe.utils.fmt_money(doc.tolangan_summa, currency=TADBIR_VALYUTA)
			)
		)

	bekor_qilingan_sorovlar = []
	for s in _ochiq_sorovlar(tadbir):
		if s.holat in ("To'landi", "Bekor"):
			continue
		if flt(s.tolangan_summa) > EPSILON:
			frappe.throw(
				_("{0} so'rovi bo'yicha to'lov bo'lgan — bekor qilishdan oldin "
				  "buxgalter bilan hal qiling").format(s.name)
			)
		sorov = frappe.get_doc("Tolov Sorovi", s.name)
		sorov.holat = "Bekor"
		sorov.izoh = (sorov.izoh or "") + _(" | Tadbir bekor qilindi: {0}").format(sabab)
		sorov.save(ignore_permissions=True)
		sorov.add_comment("Comment", _("Tadbir bekor qilindi: {0}").format(sabab))
		bekor_qilingan_sorovlar.append(s.name)

	doc.db_set(
		{
			"bekor_qilindi": 1,
			"bekor_sababi": sabab,
			"holat": HOLAT_BEKOR,
			"maktab_qarzi": 0,
			"qoldiq_summa": 0,
		}
	)
	doc.add_comment("Comment", _("Tadbir bekor qilindi: {0}").format(sabab))
	return {"bekor_qilindi": 1, "sorovlar": bekor_qilingan_sorovlar}


@frappe.whitelist()
def qayta_ochish(tadbir):
	"""Xato bekor qilingan tadbirni qaytarish (so'rov qayta yaratiladi)."""
	doc = _biriktirish_ruxsati(tadbir)
	if not cint(doc.bekor_qilindi):
		frappe.throw(_("Tadbir bekor qilinmagan"))

	doc.db_set({"bekor_qilindi": 0, "bekor_sababi": None, "tolov_sorovi": None})
	holatni_yangilash(tadbir)
	doc.add_comment("Comment", _("Tadbir qayta ochildi"))
	return {"bekor_qilindi": 0}
