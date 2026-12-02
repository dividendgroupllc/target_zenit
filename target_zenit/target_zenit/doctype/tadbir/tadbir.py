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
		fields=["name", "transaction_type", "amount", "cash_account_currency", "date"],
	):
		summa = flt(r.amount)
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
