# Copyright (c) 2026, Target Zenit
"""Budjet Kun Taqsimoti — buxgalter kunlarga QO'LDA joylashtirgan reja ulushi.

1d «Kunlarga joylashtirish» ekranidan yoziladi (api.budjet.joylashni_saqla).
Mavjud bo'lsa engine qoidaviy taqsimot o'rniga shu ulushlarni ishlatadi.
Oylik summa O'ZGARMAYDI — faqat kunlarga bo'linadi (yo'nalish bir tomonlama).
"""

from frappe.model.document import Document


class BudjetKunTaqsimoti(Document):
	def autoname(self):
		self.name = f"{self.oy}·{self.katalog}·{int(self.kun):02d}"
