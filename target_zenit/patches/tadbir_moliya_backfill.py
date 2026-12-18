# Copyright (c) 2026, Target Zenit
"""Eski tadbirlarda moliyalashtirish maydonlarini to'ldirish.

«Kim to'laydi» maydoni 2026-12-18 da qo'shildi. Undan oldingi tadbirlarning
hammasini maktab to'lagan — shuning uchun moliya_turi = "Maktab to'laydi",
maktab ulushi = umumiy summa, qarz = ulush − to'langan.

Bu to'ldirish SHART: aks holda maktab_summasi 0 bo'lib qoladi va eski tadbir
«qarzi yo'q» ko'rinadi.
"""

import frappe
from frappe.utils import flt

MAKTAB = "Maktab to'laydi"


def execute():
	if not frappe.db.has_column("Tadbir", "moliya_turi"):
		return

	# TUZOQ: moliya_turi ustuni DB default'i bilan ("Maktab to'laydi") eski
	# qatorlarga o'zi tushadi — shuning uchun "moliya_turi bo'shmi" emas,
	# "ulushlar yig'indisi umumiy summaga mosmi" deb tekshiramiz.
	for t in frappe.get_all(
		"Tadbir",
		fields=["name", "umumiy_summa", "tolangan_summa", "moliya_turi",
				"ota_ona_summasi", "maktab_summasi"],
	):
		umumiy = flt(t.umumiy_summa)
		if abs(flt(t.maktab_summasi) + flt(t.ota_ona_summasi) - umumiy) <= 0.5:
			continue
		if flt(t.ota_ona_summasi) > 0.5:
			# Ota-ona ulushi qo'lda kiritilgan — tegmaymiz (faqat to'ldirilmaganlari)
			continue
		frappe.db.set_value(
			"Tadbir",
			t.name,
			{
				"moliya_turi": MAKTAB,
				"ota_ona_summasi": 0,
				"ota_ona_yigilgan": 0,
				"ota_ona_holati": "Yig'ilmagan",
				"maktab_summasi": umumiy,
				"maktab_qarzi": max(umumiy - flt(t.tolangan_summa), 0.0),
			},
			update_modified=False,
		)
