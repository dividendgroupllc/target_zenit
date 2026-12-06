# Copyright (c) 2026, Target Zenit
"""Virement — oy limitida moddadan moddaga hujjatli ko'chirish (NOL-SUM).

IMF/korporativ qoidalar:
  - jami budjet o'zgarmaydi: manba limiti kamayadi, maqsad limiti oshadi;
  - manbada BO'SH (ishlatilmagan) qoldiq yetarli bo'lishi shart:
    mavjud = limit − band − fakt ≥ summa;
  - zaxira (contingency) moddasiga QO'SHIB bo'lmaydi — undan faqat olinadi;
  - DOA: sozlamadagi chegaradan katta virement faqat CEO/System Manager
    tomonidan tasdiqlanadi (chegara hozir 0 — hammasi CEO'da);
  - yopilgan oyga virement kiritilmaydi;
  - bekor qilish teskari yozadi, lekin maqsadda ko'chirilgan pul allaqachon
    ishlatilgan/band bo'lsa — bekor qilib bo'lmaydi.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from target_zenit.target_zenit.api.budjet import _mln, _oy_chegara, modda_mavjud


class Virement(Document):
	def validate(self):
		_oy_chegara(self.oy)
		if flt(self.summa) <= 0:
			frappe.throw(_("Summa 0 dan katta bo'lsin"))
		if self.manba_modda == self.maqsad_modda:
			frappe.throw(_("Manba va maqsad bir xil bo'lishi mumkin emas"))
		if not (self.sabab or "").strip():
			frappe.throw(_("Sabab yozilishi shart"))

		self.oy_qulfini_tekshir()

		manba = frappe.db.get_value(
			"Budjet Modda Katalogi", self.manba_modda,
			["turi", "faol", "contingency"], as_dict=True,
		)
		maqsad = frappe.db.get_value(
			"Budjet Modda Katalogi", self.maqsad_modda,
			["turi", "faol", "contingency"], as_dict=True,
		)
		if not manba or not maqsad:
			frappe.throw(_("Modda katalogda topilmadi"))
		if not manba.faol or not maqsad.faol:
			frappe.throw(_("Nofaol modda bilan virement qilinmaydi"))
		if manba.turi != maqsad.turi:
			frappe.throw(
				_("Faqat bir xil turdagi moddalar o'rtasida ko'chiriladi "
				  "({0} ↔ {1} emas)").format(manba.turi, maqsad.turi)
			)
		if maqsad.contingency:
			frappe.throw(
				_("Zaxira (contingency) moddasiga QO'SHIB bo'lmaydi — undan faqat olinadi")
			)

		# manba limiti mavjud bo'lishi shart (yillik tasdiqlangan)
		if not frappe.db.exists(
			"Budjet Oy Limiti", {"oy": self.oy, "modda": self.manba_modda}
		):
			frappe.throw(
				_("{0} / {1} uchun oy limiti yo'q — avval Yillik Budjet tasdiqlansin")
				.format(self.oy, self.manba_modda)
			)

		holati = modda_mavjud(self.oy, self.manba_modda)
		if flt(self.summa) > flt(holati["mavjud"]) + 0.009:
			frappe.throw(
				_("Manbada bo'sh qoldiq yetarli emas: limit {0}, band {1}, fakt {2} — "
				  "mavjud {3} mln, so'ralgan {4} mln").format(
					_mln(holati["limit"]), _mln(holati["band"]),
					_mln(holati["fakt"]), _mln(holati["mavjud"]), _mln(self.summa),
				)
			)

	def oy_qulfini_tekshir(self):
		from target_zenit.target_zenit.doctype.oy_yopilishi.oy_yopilishi import (
			oy_yopilganmi,
		)

		if oy_yopilganmi(self.oy):
			frappe.throw(_("{0} oyi YOPILGAN — virement kiritilmaydi").format(self.oy))

	def before_submit(self):
		# DOA: chegaradan katta virement faqat CEO/System Manager
		chegara = flt(
			frappe.db.get_single_value("Budjet Sozlamalari", "virement_chegarasi")
		)
		if flt(self.summa) > chegara:
			rollar = set(frappe.get_roles())
			if not rollar & {"CEO", "System Manager"}:
				frappe.throw(
					_("Bu hajmdagi virement ({0} mln > chegara {1} mln) faqat CEO "
					  "tomonidan tasdiqlanadi").format(_mln(self.summa), _mln(chegara)),
					frappe.PermissionError,
				)
		self.holat = "Tasdiqlangan"

	def on_submit(self):
		self._limitga_yoz(-flt(self.summa), self.manba_modda)
		self._limitga_yoz(+flt(self.summa), self.maqsad_modda)

	def on_cancel(self):
		self.oy_qulfini_tekshir()
		# maqsadda ko'chirilgan pul band/sarflangan bo'lsa qaytarib bo'lmaydi
		holati = modda_mavjud(self.oy, self.maqsad_modda)
		if flt(self.summa) > flt(holati["mavjud"]) + 0.009:
			frappe.throw(
				_("Bekor qilib bo'lmaydi: maqsad moddada ko'chirilgan puldan "
				  "foydalanilgan (mavjud {0} mln < {1} mln)").format(
					_mln(holati["mavjud"]), _mln(self.summa),
				)
			)
		self._limitga_yoz(+flt(self.summa), self.manba_modda)
		self._limitga_yoz(-flt(self.summa), self.maqsad_modda)
		self.db_set("holat", "Qoralama")

	def _limitga_yoz(self, ozgarish, modda):
		mavjud = frappe.db.get_value(
			"Budjet Oy Limiti", {"oy": self.oy, "modda": modda}, ["name", "limit"],
			as_dict=True,
		)
		if mavjud:
			frappe.db.set_value(
				"Budjet Oy Limiti", mavjud.name,
				{"limit": flt(mavjud.limit) + ozgarish, "manba_hujjat": self.name},
			)
		else:
			# maqsad modda yillikda bo'lmagan — yangi limit qatori ochiladi
			frappe.get_doc(
				{
					"doctype": "Budjet Oy Limiti",
					"oy": self.oy,
					"modda": modda,
					"limit": ozgarish,
					"manba_hujjat": self.name,
				}
			).insert(ignore_permissions=True)


def virement_effekti(oy, modda):
	"""Tasdiqlangan virementlarning (oy, modda) limitiga jami ta'siri.

	Yillik Budjet amend qilinib qayta submit bo'lganda limitlar bazadan qayta
	yozilADI — shu funksiya virementlar ta'sirini qayta qo'shib qo'yadi.
	"""
	keldi = frappe.get_all(
		"Virement", filters={"oy": oy, "maqsad_modda": modda, "docstatus": 1},
		pluck="summa",
	)
	ketdi = frappe.get_all(
		"Virement", filters={"oy": oy, "manba_modda": modda, "docstatus": 1},
		pluck="summa",
	)
	return sum(flt(s) for s in keldi) - sum(flt(s) for s in ketdi)
