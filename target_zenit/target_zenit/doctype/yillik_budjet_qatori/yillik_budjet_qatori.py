# Copyright (c) 2026, Target Zenit
"""Yillik Budjet Qatori — bitta modda: yillik summa + 12 oyga taqsimot.

Oy maydonlari moliya yili TARTIBIDA: 1-oy = moliya yili boshi (Sentabr).
Kalendar oyga aylantirish yillik_budjet.py dagi yordamchilarda.
"""

from frappe.model.document import Document

OY_MAYDONLARI = [f"oy_{i:02d}" for i in range(1, 13)]


class YillikBudjetQatori(Document):
	pass
