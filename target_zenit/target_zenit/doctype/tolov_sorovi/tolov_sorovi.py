# Copyright (c) 2026, Target Zenit
"""Tolov Sorovi — rejadagi bitta to'lov yoki kutilayotgan kirim.

Maydonlar ataylab Kassa hujjatidagidek: panelda "Tasdiqlash" bosilganda shu
maydonlardan Kassa yozuvi yaratiladi (Kassa o'zi Payment Entry / Journal Entry
chiqaradi). Muhimlik va "qisman mumkin" — faqat navbat hisobi uchun, Kassaga
o'tmaydi.

Hujjat submittable EMAS: navbatda holati har kuni o'zgaradi (Surildi/Qisman),
summa-sanani buxgalter erkin to'g'rilashi kerak. To'langan so'rov esa
validate'da qulflanadi.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from target_zenit.target_zenit.doctype.kassa.kassa import (
	BASE_PARTY_TYPES,
	is_expense_party_type,
)


class TolovSorovi(Document):
	def validate(self):
		if flt(self.summa) <= 0:
			frappe.throw(_("Summa 0 dan katta bo'lsin"))

		self.tolanganini_qulfla()
		self.kontragentni_tekshir()
		self.moddaga_bogla()

	def tolanganini_qulfla(self):
		"""To'langan so'rovning asosiy maydonlarini o'zgartirib bo'lmaydi."""
		if self.is_new() or frappe.flags.in_budjet_tasdiqlash:
			return
		eski = self.get_doc_before_save()
		if not eski or eski.holat != "To'landi":
			return
		for maydon in ("summa", "sana", "transaction_type", "party_type", "party",
					   "expense_account", "mode_of_payment", "holat"):
			if str(self.get(maydon) or "") != str(eski.get(maydon) or ""):
				frappe.throw(
					_("So'rov to'langan — {0} maydonini o'zgartirib bo'lmaydi").format(maydon)
				)

	def kontragentni_tekshir(self):
		pt = self.party_type
		if self.transaction_type == "Приход":
			if pt == "Customer" and not self.party:
				frappe.throw(_("Kirimda kontragent (o'quvchi) tanlanishi kerak"))
			return

		# Расход
		if pt in BASE_PARTY_TYPES:
			if not self.party:
				frappe.throw(_("Kontragent tanlanishi kerak ({0})").format(pt))
			if pt in ("Supplier", "Shareholder") and not self.expense_account:
				frappe.throw(_("{0} uchun xarajat schyoti tanlanishi kerak").format(pt))
		else:
			# xarajat guruhi (papka) — schyot shart, kontragent so'ralmaydi
			if not is_expense_party_type(pt, self.company):
				frappe.throw(
					_("Tip kontragenta noto'g'ri: {0} (Kassa'dagidek bo'lishi kerak)").format(pt)
				)
			if not self.expense_account:
				frappe.throw(_("Xarajat schyoti tanlanishi kerak"))
			guruh = frappe.db.get_value("Account", self.expense_account, "parent_account")
			if guruh != pt:
				frappe.throw(
					_("Schyot {0} \"{1}\" guruhiga tegishli emas").format(self.expense_account, pt)
				)

	def moddaga_bogla(self):
		"""Budjet moddasini avtomatik topish (xatoga yo'l qo'ymaslik uchun jim)."""
		try:
			from target_zenit.target_zenit.api.budjet import sorov_moddasini_top

			self.budjet_moddasi = sorov_moddasini_top(self) or ""
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Tolov Sorovi moddaga_bogla")

	@property
	def qolgan_summa(self):
		return max(0.0, flt(self.summa) - flt(self.tolangan_summa))
