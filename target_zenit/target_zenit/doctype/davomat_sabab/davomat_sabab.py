# Copyright (c) 2026, Target Zenit
# Yo'qlamadagi sabab belgisi: kelmagan / erta ketgan xodimning sababi.
# Oylik hisobiga TA'SIR QILMAYDI — Attendance (tasdiq) zanjiri alohida.
import frappe
from frappe.model.document import Document


class DavomatSabab(Document):
	def validate(self):
		if self.sabab == "Sababsiz" and not self.tushuntirish:
			frappe.throw("Sababsiz bo'lsa tushuntirish xati holati (yozgan/yozmagan) tanlanishi shart")
		if self.sabab != "Sababsiz":
			self.tushuntirish = None
