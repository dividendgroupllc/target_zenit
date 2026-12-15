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
from frappe.utils import flt, now_datetime

from target_zenit.target_zenit.api.budjet import _mln
from target_zenit.target_zenit.doctype.kassa.kassa import (
	BASE_PARTY_TYPES,
	is_expense_party_type,
)

# Tahriri so'rovni qayta CEO ko'rigiga qaytaradigan maydonlar
TASDIQ_MAYDONLARI = ("summa", "sana", "transaction_type", "party_type", "party",
					 "expense_account", "mode_of_payment", "muhimlik")


class TolovSorovi(Document):
	def validate(self):
		if flt(self.summa) <= 0:
			frappe.throw(_("Summa 0 dan katta bo'lsin"))

		self.oy_qulfini_tekshir()
		self.tolanganini_qulfla()
		self.kontragentni_tekshir()
		self.moddaga_bogla()
		self.funds_check_qil()
		self.tasdiqni_boshqar()

	def on_trash(self):
		self.oy_qulfini_tekshir()

	def oy_qulfini_tekshir(self):
		"""Yopilgan oyga so'rov kiritilmaydi, tahrirlanmaydi, o'chirilmaydi."""
		if frappe.flags.in_budjet_tasdiqlash:
			return
		from target_zenit.target_zenit.doctype.oy_yopilishi.oy_yopilishi import (
			oy_yopilganmi,
		)

		oylar = {str(self.sana)[:7]}
		eski = None if self.is_new() else self.get_doc_before_save()
		if eski and eski.sana:
			oylar.add(str(eski.sana)[:7])
		for oy in oylar:
			if oy_yopilganmi(oy):
				frappe.throw(
					_("{0} oyi YOPILGAN — so'rov kiritib/o'zgartirib bo'lmaydi. "
					  "Kerak bo'lsa Oy Yopilishi hujjatida «Oyni qayta ochish».").format(oy)
				)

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

		# Расход. Schyot (CoA) so'rovda MAJBURIY EMAS — so'rov yozuvchi (CEO,
		# ta'minotchi) schyotni bilmaydi; to'lov paytida kassir uchun schyot
		# modda katalogidan avto olinadi (_sorov_schyoti). Yozilgan bo'lsa —
		# papkaga mosligi tekshiriladi.
		if pt in BASE_PARTY_TYPES:
			if not self.party:
				frappe.throw(_("Kontragent tanlanishi kerak ({0})").format(pt))
		else:
			# xarajat guruhi (papka) — kontragent so'ralmaydi
			if not is_expense_party_type(pt, self.company):
				frappe.throw(
					_("Tip kontragenta noto'g'ri: {0} (Kassa'dagidek bo'lishi kerak)").format(pt)
				)
			if self.expense_account:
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

	def funds_check_qil(self):
		"""Commitment control: so'rov oy limitiga sig'adimi (limit − band − fakt).

		Rejim (Budjet Sozlamalari):
		  Qattiq        — sig'masa so'rov UMUMAN saqlanmaydi;
		  Ogohlantirish — saqlanadi, lekin «budjetdan tashqari» belgisi bilan
		                  (bunday so'rov DOA'dan qat'i nazar CEO'ga boradi).
		Limit umuman yo'q bo'lsa (yillik tasdiqlanmagan / modda topilmagan) —
		bloklanmaydi, belgi ham qo'yilmaydi: limit qatlami hali ishga tushmagan.
		"""
		if frappe.flags.in_budjet_tasdiqlash:
			return
		from target_zenit.target_zenit.api.budjet import (
			funds_check,
			sorov_katalogini_top,
		)

		# QO'LDA tanlangan modda ustun: so'rov yozuvchi (CEO, ta'minotchi) schyotni
		# bilmaydi, u faqat «nima uchun»ni (moddani) tanlaydi; bo'sh bo'lsa — avto.
		if not (self.katalog and frappe.db.exists("Budjet Modda Katalogi", self.katalog)):
			self.katalog = sorov_katalogini_top(self)
		self.budjetdan_tashqari = 0
		if self.transaction_type != "Расход" or self.holat in ("To'landi", "Bekor"):
			return

		if not self.katalog and not self.expense_account:
			frappe.msgprint(
				_(
					"So'rov hech bir budjet moddasiga bog'lanmadi — «Xarajat moddasi»ni "
					"tanlang: funds check va to'lovdagi schyot shu moddadan olinadi"
				),
				indicator="orange",
			)

		natija = funds_check(self)
		if not natija["bor"]:
			return

		if natija["yetarli"]:
			return

		xabar = _(
			"Budjet limiti yetarli emas — {0}, {1}: limit {2}, band {3}, fakt {4}, "
			"mavjud {5} mln so'm"
		).format(
			self.katalog, str(self.sana)[:7],
			_mln(natija["limit"]), _mln(natija["band"]),
			_mln(natija["fakt"]), _mln(natija["mavjud"]),
		)
		rejim = frappe.db.get_single_value("Budjet Sozlamalari", "funds_check_rejimi")
		if rejim == "Qattiq":
			frappe.throw(xabar)
		self.budjetdan_tashqari = 1
		frappe.msgprint(
			xabar + " — " + _("so'rov «budjetdan tashqari» belgisi bilan CEO'ga boradi"),
			indicator="orange",
		)

	def tasdiqni_boshqar(self):
		"""CEO tasdig'i holatini yuritish (maker-checker).

		QAROR: har bir CHIQIM so'rovini CEO ko'radi (chegara sozlamada, hozir 0).
		  - yangi chiqim so'rovi: chegaradan kichik UZS so'rov -> avto Tasdiqlandi,
		    aks holda Kutilmoqda;
		  - Приход (kutilayotgan kirim) tasdiq talab qilmaydi — prognoz xolos;
		  - TASDIQLANGAN so'rovning muhim maydoni o'zgarsa -> qayta Kutilmoqda;
		  - RAD etilgani o'zgartirilsa -> qayta Kutilmoqda (qayta topshirildi).
		"""
		if frappe.flags.in_budjet_tasdiqlash:
			return

		if self.transaction_type == "Приход":
			if self.tasdiq_holati != "Tasdiqlandi":
				self.tasdiq_holati = "Tasdiqlandi"
				self.tasdiq_vaqti = now_datetime()
			return

		if self.is_new():
			self._avto_tasdiq()
			return

		eski = self.get_doc_before_save()
		if not eski:
			return
		ozgardi = any(
			str(self.get(m) or "") != str(eski.get(m) or "") for m in TASDIQ_MAYDONLARI
		)
		if not ozgardi:
			return
		if eski.tasdiq_holati == "Tasdiqlandi":
			self.tasdiq_holati = "Kutilmoqda"
			self.tasdiqlagan = None
			self.tasdiq_vaqti = None
			frappe.msgprint(
				_("So'rov o'zgartirildi — qayta CEO tasdig'iga yuborildi"),
				indicator="orange",
			)
		elif eski.tasdiq_holati == "Rad etildi":
			self.rad_sababi = None
			self._avto_tasdiq()

	def _uzs_kassami(self):
		acc = frappe.db.get_value(
			"Mode of Payment Account", {"parent": self.mode_of_payment}, "default_account"
		)
		valyuta = frappe.db.get_value("Account", acc, "account_currency") if acc else "UZS"
		return valyuta != "USD"

	def _avto_tasdiq(self):
		chegara = flt(
			frappe.db.get_single_value("Budjet Sozlamalari", "ceo_tasdiq_chegarasi")
		)
		# USD so'rov summasi valyutada — chegara (so'mda) bilan solishtirilmaydi,
		# bunday so'rov har doim CEO'ga boradi. Budjetdan tashqari so'rov ham
		# DOA chegarasidan qat'i nazar CEO'ga boradi.
		if (chegara and flt(self.summa) <= chegara and self._uzs_kassami()
				and not self.budjetdan_tashqari):
			self.tasdiq_holati = "Tasdiqlandi"
			self.tasdiqlagan = None  # avto (DOA chegarasi ichida)
			self.tasdiq_vaqti = now_datetime()
		else:
			self.tasdiq_holati = "Kutilmoqda"
			self.tasdiqlagan = None
			self.tasdiq_vaqti = None

	@property
	def qolgan_summa(self):
		return max(0.0, flt(self.summa) - flt(self.tolangan_summa))
