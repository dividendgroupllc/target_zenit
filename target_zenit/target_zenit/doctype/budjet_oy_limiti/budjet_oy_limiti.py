# Copyright (c) 2026, Target Zenit
"""Budjet Oy Limiti — modda × oy operatsion limiti (commitment control o'qiydi).

Qo'lda tahrir YO'Q (in_create + read_only): yozuvlar faqat kod orqali —
Yillik Budjet submit'i yaratadi, Virement/Amendment o'zgartiradi (kelgusi
bosqich). Formula: Sarflash mumkin = limit − band − fakt.
"""

import frappe
from frappe.model.document import Document


class BudjetOyLimiti(Document):
	def autoname(self):
		self.name = f"{self.oy}·{self.modda}"


def oy_limitlari(oy):
	"""Berilgan kalendar oy (YYYY-MM) uchun {modda_kodi: limit}."""
	rows = frappe.get_all(
		"Budjet Oy Limiti", filters={"oy": oy}, fields=["modda", "limit"]
	)
	return {r.modda: r.limit for r in rows}
