# Copyright (c) 2026, Target Zenit
"""Oylik Budjet — oyga bitta reja hujjati (tushum/chiqim moddalari bilan).

Qoidalar (texnik topshiriqdan):
  - HAR BIR reja summasi qo'lda kiritiladi; ERP faqat taklif beradi
    (otgan_oy_fakt ustuni yonma-yon turadi, reja ustuniga hech qachon yozilmaydi).
  - Dollarli modda: valyuta_summa to'ldirilsa reja = valyuta_summa × kurs
    (qolda belgilanmaguncha); kurs o'zgarsa qayta hisoblanadi.
  - Yo'nalish bir tomonlama: oylik summa ustun, kunlik kalendar undan hosil
    bo'ladi — kunlik hech narsa oylik rejani o'zgartirmaydi.
  - Submit = tasdiqlash (hujjat qulflanadi); o'zgartirish amend orqali,
    eski versiya saqlanib qoladi (holat: "Qayta ko'rilgan").
"""

import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, get_first_day, getdate


class OylikBudjet(Document):
	def validate(self):
		self.oy_formatini_tekshir()
		self.dublikat_oyni_tekshir()
		if not self.boshlangich_sana:
			self.boshlangich_sana = get_first_day(f"{self.oy}-01")
		self.moddalarni_hisobla()
		self.jamini_hisobla()

	def oy_formatini_tekshir(self):
		if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", self.oy or ""):
			frappe.throw(_("Oy YYYY-MM ko'rinishida bo'lsin, masalan 2026-12"))

	def dublikat_oyni_tekshir(self):
		"""Oyga bitta amaldagi hujjat (bekor qilinganlar hisobga olinmaydi).

		is_new'da nom bo'yicha istisno qilinmaydi — autoname mavjud hujjat
		bilan bir xil nom berib, tekshiruvni chetlab o'tardi.
		"""
		filtr = {"oy": self.oy, "docstatus": ("<", 2)}
		if not self.is_new():
			filtr["name"] = ("!=", self.name)
		boshqa = frappe.db.exists("Oylik Budjet", filtr)
		if boshqa:
			frappe.throw(
				_("{0} oyi uchun budjet allaqachon bor: {1}").format(self.oy, boshqa)
			)

	def moddalarni_hisobla(self):
		"""$ moddalar: reja = valyuta_summa × kurs (foydalanuvchi qulfni ochmagan bo'lsa)."""
		for m in self.moddalar:
			if flt(m.valyuta_summa) and not m.qolda:
				m.reja = flt(m.valyuta_summa) * flt(self.kurs)
			if m.taqsimot == "Aniq sana" and m.sanalar:
				self.sanalarni_tekshir(m)
			if not m.kategoriya:
				m.kategoriya = kategoriya_taxmini(m)

	def sanalarni_tekshir(self, m):
		for qism in str(m.sanalar).split(","):
			qism = qism.strip()
			if qism and not (qism.isdigit() and 1 <= int(qism) <= 31):
				frappe.throw(
					_("{0}: \"Sanalar\" oy kunlari vergul bilan bo'lsin (masalan 14,16), topildi: {1}")
					.format(m.nomi, qism)
				)

	def jamini_hisobla(self):
		self.tushum_jami = sum(flt(m.reja) for m in self.moddalar if m.turi == "Tushum")
		self.chiqim_jami = sum(flt(m.reja) for m in self.moddalar if m.turi == "Chiqim")
		self.yakuniy_qoldiq = flt(self.boshlangich_qoldiq) + self.tushum_jami - self.chiqim_jami

	def before_submit(self):
		# Bo'sh reja (fakt taklifi bor bo'lsa ham) ruxsat etiladi, faqat ogohlantiramiz
		bosh = [m.nomi for m in self.moddalar if not flt(m.reja) and flt(m.otgan_oy_fakt)]
		if bosh:
			frappe.msgprint(
				_("Reja kiritilmagan moddalar (o'tgan oy fakti bor): {0}").format(", ".join(bosh)),
				indicator="orange",
			)
		self.holat = "Qayta ko'rilgan" if self.amended_from else "Tasdiqlangan"

	def on_cancel(self):
		self.db_set("holat", "Qoralama")


# DDS klassifikatsiyasi bo'yicha avtomatik taklif: nomi/schyoti/kontragent turidan.
# Buxgalter har doim qo'lda o'zgartira oladi (maydon submit'dan keyin ham ochiq).
MOLIYAVIY_KALITLAR = ("kredit", "foiz", "overdraft", "investor", "ta'sischi",
					  "tasischi", "dividend", "zayom", "qarz foizi")
INVESTITSION_KALITLAR = ("jihoz", "texnika", "qurilish", "kapital", "invest",
						 "mebel", "uskuna")


def kategoriya_taxmini(m):
	"""Modda uchun DDS kategoriyasini taxmin qilish (bo'sh qoldirilganda).

	Faqat modda NOMI va kontragent turiga qaraladi — schyotlar ro'yxati emas
	(aralash ro'yxatda "Oshxona jihozlari" kabi nomlar chalg'itadi).
	"""
	matn = (m.nomi or "").lower()
	if m.party_turi == "Shareholder" or any(k in matn for k in MOLIYAVIY_KALITLAR):
		return "Moliyaviy"
	if any(k in matn for k in INVESTITSION_KALITLAR):
		return "Investitsion"
	return "Operatsion"
