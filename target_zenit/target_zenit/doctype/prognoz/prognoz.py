# Copyright (c) 2026, Target Zenit
"""Prognoz — dumalab (rolling) yillik prognoz: fakt oylar + prognoz oylar.

Jahon amaliyoti (1+11, 2+10...): budjet QULFLANGANCHA qoladi (javobgarlik
o'lchovi), unga parallel «hozirgi eng yaxshi baho» yuritiladi — operatsion
boshqaruv signali. Prognoz hech narsani o'zgartirmaydi: limitlarga, navbatga,
funds check'ka ta'sir qilmaydi.

«Hisoblash»: versiya oyidan OLDINGI fiskal oylar Kassa FAKTI bilan to'ldiriladi
(katalog qoidalari bo'yicha), qolgan oylar — mavjud prognoz qiymati saqlanadi,
bo'sh bo'lsa oy limiti qo'yiladi. Keyin moliyachi kelgusi oylarni qo'lda
to'g'rilaydi.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt

from target_zenit.target_zenit.api.budjet import (
	_fakt_yigish,
	_katalog_qoidalari,
	_oy_chegara,
	_oy_kursi,
)
from target_zenit.target_zenit.doctype.yillik_budjet.yillik_budjet import (
	moliya_yili_boshi_oyi,
	yil_oylari,
)
from target_zenit.target_zenit.doctype.yillik_budjet_qatori.yillik_budjet_qatori import (
	OY_MAYDONLARI,
)


def fiskal_yil(oy):
	"""Kalendar oy (YYYY-MM) qaysi moliya yiliga tegishli (boshlanish yili)."""
	y, m = int(oy[:4]), int(oy[5:7])
	bosh = moliya_yili_boshi_oyi()
	return y if m >= bosh else y - 1


class Prognoz(Document):
	def validate(self):
		_oy_chegara(self.versiya_oyi)
		self.yil = fiskal_yil(self.versiya_oyi)
		filtr = {"versiya_oyi": self.versiya_oyi}
		if not self.is_new():
			filtr["name"] = ("!=", self.name)
		if frappe.db.exists("Prognoz", filtr):
			frappe.throw(
				_("{0} versiyasi uchun prognoz allaqachon bor").format(self.versiya_oyi)
			)
		self.jamini_hisobla()

	def jamini_hisobla(self):
		oylar = yil_oylari(cint(self.yil))
		fakt_soni = oylar.index(self.versiya_oyi) if self.versiya_oyi in oylar else 0
		self.korinish = f"{fakt_soni}+{12 - fakt_soni}"
		for q in self.qatorlar:
			q.yillik_prognoz = sum(flt(q.get(m)) for m in OY_MAYDONLARI)
			q.farq = flt(q.yillik_prognoz) - flt(q.limit_jami)
		self.tushum_prognoz = sum(
			flt(q.yillik_prognoz) for q in self.qatorlar if q.turi == "Tushum"
		)
		self.chiqim_prognoz = sum(
			flt(q.yillik_prognoz) for q in self.qatorlar if q.turi == "Chiqim"
		)
		self.tushum_limit = sum(
			flt(q.limit_jami) for q in self.qatorlar if q.turi == "Tushum"
		)
		self.chiqim_limit = sum(
			flt(q.limit_jami) for q in self.qatorlar if q.turi == "Chiqim"
		)

	@frappe.whitelist()
	def hisobla(self):
		"""Fakt oylarni Kassa'dan, bo'sh prognoz oylarni limitdan to'ldirish."""
		oylar = yil_oylari(cint(fiskal_yil(self.versiya_oyi)))
		if self.versiya_oyi not in oylar:
			frappe.throw(_("Versiya oyi moliya yiliga tushmadi"))
		fakt_soni = oylar.index(self.versiya_oyi)

		qoidalar = _katalog_qoidalari()

		# fakt oylar bo'yicha bitta martadan yig'amiz
		fakt_oylik = {}
		for oy in oylar[:fakt_soni]:
			fakt_oylik[oy] = _fakt_yigish(oy, qoidalar, _oy_kursi(oy))["modda_jami"]

		# limitlar (fiskal yil bo'yicha barcha moddalar ro'yxati ham shundan)
		limitlar = {}
		for r in frappe.get_all(
			"Budjet Oy Limiti", filters={"oy": ("in", oylar)},
			fields=["oy", "modda", "limit"],
		):
			limitlar.setdefault(r.modda, {})[r.oy] = flt(r.limit)

		moddalar = sorted(set(limitlar) | {q.katalog for q in self.qatorlar if q.katalog})
		eski = {q.katalog: q for q in self.qatorlar}
		self.set("qatorlar", [])

		for kod in moddalar:
			k = frappe.db.get_value(
				"Budjet Modda Katalogi", kod, ["nomi", "turi"], as_dict=True
			)
			if not k:
				continue
			q = {"katalog": kod, "nomi": k.nomi, "turi": k.turi}
			limit_jami = 0.0
			for i, oy in enumerate(oylar):
				limit = limitlar.get(kod, {}).get(oy, 0.0)
				limit_jami += limit
				if i < fakt_soni:
					# FAKT — har hisoblashda yangilanadi
					q[OY_MAYDONLARI[i]] = flt(fakt_oylik.get(oy, {}).get(kod, 0))
				else:
					# PROGNOZ — qo'lda kiritilgani saqlanadi, bo'sh bo'lsa limit
					eski_qiymat = flt(eski[kod].get(OY_MAYDONLARI[i])) if kod in eski else 0
					q[OY_MAYDONLARI[i]] = eski_qiymat if eski_qiymat else limit
			q["limit_jami"] = limit_jami
			self.append("qatorlar", q)

		self.jamini_hisobla()
		self.save()
		return {"moddalar": len(self.qatorlar), "korinish": self.korinish}
