# Copyright (c) 2026, Target Zenit
"""Yillik Budjet — moliya yili (SENTABR–AVGUST) uchun reja hujjati.

Sikldagi o'rni (BUDJET_ARXITEKTURA.md):
  Moliyachi tuzadi (Qoralama -> Ko'rikda) -> CEO submit qiladi (Tasdiqlangan)
  -> har qator uchun 12 ta `Budjet Oy Limiti` yozuvi generatsiya qilinadi.
  Oylik panel va funds check limitni SHU jadvaldan o'qiydi.

Phasing: «Teng taqsim» — yillik summa 12 ga bo'linadi; «Qo'lda» — har oy
qo'lda yoziladi, yillik = yig'indi. Dollarli qator: yillik = $ × kurs.
O'zgartirish faqat cancel + amend (Qayta ko'rilgan) — eski versiya saqlanadi.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt

from target_zenit.target_zenit.doctype.yillik_budjet_qatori.yillik_budjet_qatori import (
	OY_MAYDONLARI,
)


def moliya_yili_boshi_oyi():
	"""Sozlamadan moliya yili boshlanish oyi raqami (Sentabr=9, Yanvar=1)."""
	qiymat = frappe.db.get_single_value("Budjet Sozlamalari", "moliya_yili_boshi")
	return 1 if qiymat == "Yanvar" else 9


def yil_oylari(yil):
	"""Moliya yili oylari KALENDAR ko'rinishida: ['2026-09', ..., '2027-08']."""
	bosh = moliya_yili_boshi_oyi()
	natija = []
	for i in range(12):
		oy = bosh + i
		y = yil + (1 if oy > 12 else 0)
		natija.append(f"{y}-{(oy - 1) % 12 + 1:02d}")
	return natija


class YillikBudjet(Document):
	def validate(self):
		self.davrni_yoz()
		self.dublikatni_tekshir()
		self.qatorlarni_hisobla()
		self.jamini_hisobla()

	def davrni_yoz(self):
		oylar = yil_oylari(cint(self.yil))
		self.davr = f"{oylar[0]} … {oylar[-1]}"

	def dublikatni_tekshir(self):
		# is_new'da nom bo'yicha istisno qilinmaydi — autoname mavjud hujjat
		# bilan bir xil nom berib, tekshiruvni chetlab o'tardi
		filtr = {"yil": self.yil, "docstatus": ("<", 2)}
		if not self.is_new():
			filtr["name"] = ("!=", self.name)
		boshqa = frappe.db.exists("Yillik Budjet", filtr)
		if boshqa:
			frappe.throw(_("{0} yili uchun budjet allaqachon bor: {1}").format(self.yil, boshqa))

		korilgan = set()
		for q in self.qatorlar:
			if q.katalog in korilgan:
				frappe.throw(_("Modda ikki marta kiritilgan: {0}").format(q.katalog))
			korilgan.add(q.katalog)

	def qatorlarni_hisobla(self):
		for q in self.qatorlar:
			# dollarli qator: yillik = $ × kurs (qulf ochilmagan bo'lsa)
			if flt(q.valyuta_summa) and not q.qolda:
				q.yillik_summa = flt(q.valyuta_summa) * flt(self.kurs)

			if q.phasing == "Qo'lda":
				# yillik = oylar yig'indisi
				q.yillik_summa = sum(flt(q.get(m)) for m in OY_MAYDONLARI)
			else:
				# Teng taqsim: har oyga 1/12 (qoldiq oxirgi oyga)
				oyiga = round(flt(q.yillik_summa) / 12, 2)
				for m in OY_MAYDONLARI[:-1]:
					q.set(m, oyiga)
				q.set(OY_MAYDONLARI[-1], round(flt(q.yillik_summa) - oyiga * 11, 2))

	def jamini_hisobla(self):
		self.tushum_jami = sum(
			flt(q.yillik_summa) for q in self.qatorlar if q.turi == "Tushum"
		)
		self.chiqim_jami = sum(
			flt(q.yillik_summa) for q in self.qatorlar if q.turi == "Chiqim"
		)
		self.saldo = self.tushum_jami - self.chiqim_jami

	def before_submit(self):
		bosh = [q.nomi or q.katalog for q in self.qatorlar if not flt(q.yillik_summa)]
		if bosh:
			frappe.msgprint(
				_("Summasi kiritilmagan qatorlar: {0}").format(", ".join(bosh)),
				indicator="orange",
			)
		self.holat = "Qayta ko'rilgan" if self.amended_from else "Tasdiqlangan"

	def on_submit(self):
		self.limitlarni_yoz()

	def on_cancel(self):
		self.db_set("holat", "Qoralama")
		self.limitlarni_ochir()

	# ---------------------------------------------------------- oy limitlari

	def limitlarni_yoz(self):
		"""Har qator × 12 oy uchun Budjet Oy Limiti (bor bo'lsa yangilanadi).

		Amend qilib qayta submit bo'lganda baza limitlar qayta yoziladi —
		tasdiqlangan virementlar ta'siri yo'qolmasligi uchun qayta qo'shiladi.
		"""
		from target_zenit.target_zenit.doctype.virement.virement import virement_effekti

		oylar = yil_oylari(cint(self.yil))
		for q in self.qatorlar:
			for i, oy in enumerate(oylar):
				limit = flt(q.get(OY_MAYDONLARI[i])) + virement_effekti(oy, q.katalog)
				mavjud = frappe.db.exists("Budjet Oy Limiti", {"oy": oy, "modda": q.katalog})
				if mavjud:
					frappe.db.set_value(
						"Budjet Oy Limiti", mavjud,
						{"limit": limit, "manba_hujjat": self.name, "yillik_budjet": self.name},
					)
				else:
					frappe.get_doc(
						{
							"doctype": "Budjet Oy Limiti",
							"oy": oy,
							"modda": q.katalog,
							"limit": limit,
							"manba_hujjat": self.name,
							"yillik_budjet": self.name,
						}
					).insert(ignore_permissions=True)

	def limitlarni_ochir(self):
		"""Bekor qilinganda shu hujjat yaratgan limitlar olib tashlanadi."""
		for nom in frappe.get_all(
			"Budjet Oy Limiti", filters={"yillik_budjet": self.name}, pluck="name"
		):
			frappe.delete_doc("Budjet Oy Limiti", nom, force=True, ignore_permissions=True)
