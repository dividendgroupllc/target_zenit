# Copyright (c) 2026, Target Zenit
"""Budjet Sozlamalari — budjet aylanmasining dinamik parametrlari (Single).

Hammasi keyinchalik kod o'zgartirmasdan sozlanadi (CEO/foydalanuvchi qarori):
  - moliya yili boshi: SENTABR (o'quv yili)
  - ceo_tasdiq_chegarasi = 0: har bir to'lov so'rovi CEO tasdig'iga boradi
  - contingency / variance / kunlik zaxira — dinamik chegaralar
"""

import frappe
from frappe.model.document import Document


class BudjetSozlamalari(Document):
	pass


def sozlama(maydon, default=None):
	"""Bitta sozlamani olish (kesh bilan)."""
	qiymat = frappe.db.get_single_value("Budjet Sozlamalari", maydon)
	return qiymat if qiymat is not None else default
