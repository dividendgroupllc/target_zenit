# Copyright (c) 2026, Target Zenit
# Yo'qlamadagi sabab belgisi: kelmagan / erta ketgan xodimning sababi.
# Oylik hisobiga TA'SIR QILMAYDI — Attendance (tasdiq) zanjiri alohida.
from frappe.model.document import Document


class DavomatSabab(Document):
	def validate(self):
		# Sababsiz default — tushuntirish YOZMAGAN (keyin topshirsa Yozgan qilinadi)
		if self.sabab == "Sababsiz" and not self.tushuntirish:
			self.tushuntirish = "Yozmagan"
		if self.sabab != "Sababsiz":
			self.tushuntirish = None
