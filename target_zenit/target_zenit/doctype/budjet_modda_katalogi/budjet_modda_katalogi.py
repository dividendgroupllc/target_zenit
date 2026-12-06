# Copyright (c) 2026, Target Zenit
"""Budjet Modda Katalogi — moddalarning DOIMIY ro'yxati (chart of budget lines).

Jahon standartida moddalar oylik hujjat ichida emas, katalogda yashaydi:
yillik/oylik budjetlar katalogga havola qiladi, fakt bog'lash qoidalari va
modda EGASI bir joyda turadi. Modda o'chirilmaydi — nofaol qilinadi.
"""

import frappe
from frappe import _
from frappe.model.document import Document


class BudjetModdaKatalogi(Document):
	def validate(self):
		self.kod = (self.kod or "").strip().upper()
		if self.turi == "Tushum" and not (self.kirim_turi or self.kalit or self.party_turi):
			frappe.msgprint(
				_("Tushum moddasida bog'lash qoidasi yo'q — fakt «Taqsimlanmagan»ga tushadi"),
				indicator="orange",
			)

	def on_trash(self):
		# faqat Administrator (texnik tozalash) o'chira oladi
		if frappe.session.user != "Administrator":
			frappe.throw(
				_("Katalog moddasi o'chirilmaydi — «Faol» belgisini oling (tarix saqlanadi)")
			)
