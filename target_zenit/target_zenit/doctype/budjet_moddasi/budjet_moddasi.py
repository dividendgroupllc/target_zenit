# Copyright (c) 2026, Target Zenit
"""Budjet Moddasi — Oylik Budjet ichidagi bitta qator (tushum yoki chiqim).

Fakt bilan bog'lash qoidasi qator ichida saqlanadi:
  schyotlar  — chiqim: Kassa.expense_account shu ro'yxatda bo'lsa
  kirim_turi — tushum: Kassa.payment_category (Customer kirimi) yoki
               Investor (Shareholder kirimi) / Boshqa (qolgan kirimlar)
  party_turi — chiqim: schyot topilmasa Kassa.party_type bo'yicha
  kalit      — izohdagi kalit so'z (oxirgi imkoniyat)

Eslatma: child table ichida Table MultiSelect bo'lmaydi (Frappe cheklovi),
shuning uchun schyotlar/kassalar Small Text — har qatorda bitta nom.
"""

from frappe.model.document import Document


class BudjetModdasi(Document):
	pass


def qatorlar(matn):
	"""Small Text maydonini nomlar ro'yxatiga aylantirish (bo'sh qatorlar tashlanadi).

	Faqat yangi qator bo'yicha bo'linadi — schyot nomlarida vergul bor
	("Kommunal (elektr, gaz, suv, chiqindi) - TZ").
	"""
	if not matn:
		return []
	return [q.strip() for q in str(matn).split("\n") if q.strip()]
