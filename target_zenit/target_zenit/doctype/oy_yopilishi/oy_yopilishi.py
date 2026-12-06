# Copyright (c) 2026, Target Zenit
"""Oy Yopilishi — oylik nazorat marosimi va OY QULFI.

Jahon kadansi: oy yopiladi -> har jiddiy og'ishga egasidan sabab/chora ->
xulosalar keyingi oyga. Submit = qulf: shu oyga yangi to'lov so'rovi
kiritilmaydi, mavjudlari tahrirlanmaydi (Kassa/buxgalteriya oqimiga tegilmaydi).

QAROR: qulf QAYTA OCHILADI — «Oyni qayta ochish» (sabab majburiy, cancel orqali,
iz versiyada qoladi); tahrirdan keyin amend bilan qayta yopiladi.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from target_zenit.target_zenit.api.budjet import (
	_budjetni_top,
	_fakt_yigish,
	_oy_chegara,
	_qoidalar,
)


class OyYopilishi(Document):
	def validate(self):
		_oy_chegara(self.oy)  # format tekshiruvi
		# yangi hujjatda autoname mavjud hujjat bilan BIR XIL nom beradi —
		# shuning uchun is_new'da nom bo'yicha istisno qilinmaydi
		filtr = {"oy": self.oy, "docstatus": ("<", 2)}
		if not self.is_new():
			filtr["name"] = ("!=", self.name)
		boshqa = frappe.db.exists("Oy Yopilishi", filtr)
		if boshqa:
			frappe.throw(_("{0} uchun yopilish hujjati allaqachon bor: {1}").format(self.oy, boshqa))

	@frappe.whitelist()
	def hisobla(self):
		"""Og'ishlar jadvalini oylik budjet + Kassa faktidan to'ldirish.

		Mavjud sabab/chora matnlari saqlanadi (modda bo'yicha), raqamlar yangilanadi.
		"""
		budjet = _budjetni_top(self.oy)
		if not budjet:
			frappe.throw(_("{0} uchun oylik budjet topilmadi").format(self.oy))

		fakt = _fakt_yigish(self.oy, _qoidalar(budjet), flt(budjet.kurs))

		foiz_chegara = flt(
			frappe.db.get_single_value("Budjet Sozlamalari", "variance_foiz")
		) or 10
		summa_chegara = flt(
			frappe.db.get_single_value("Budjet Sozlamalari", "variance_summa")
		) or 5_000_000

		eski_izohlar = {
			(v.katalog or v.nomi): (v.sabab, v.chora) for v in self.variance
		}
		self.set("variance", [])

		for m in budjet.moddalar:
			reja = flt(m.reja)
			f = flt(fakt["modda_jami"].get(m.name, 0))
			farq = reja - f
			foiz = (abs(farq) / reja * 100) if reja else (100 if f else 0)
			shart = abs(farq) > summa_chegara and foiz > foiz_chegara
			egasi = (
				frappe.db.get_value("Budjet Modda Katalogi", m.katalog, "egasi")
				if m.katalog else None
			)
			sabab, chora = eski_izohlar.get(m.katalog or m.nomi, (None, None))
			self.append(
				"variance",
				{
					"katalog": m.katalog,
					"nomi": m.nomi,
					"turi": m.turi,
					"reja": reja,
					"fakt": f,
					"farq": farq,
					"foiz": foiz,
					"izoh_shart": 1 if shart else 0,
					"egasi": egasi,
					"sabab": sabab,
					"chora": chora,
				},
			)

		t = fakt["taqsimlanmagan"]
		self.taqsimlanmagan_soni = len(t["yozuvlar"]) if (
			t["kirim"] > 0.009 or t["chiqim"] > 0.009
		) else 0

		self.ochiq_sorovlar_soni = frappe.db.count(
			"Tolov Sorovi",
			{
				"sana": ("like", f"{self.oy}-%"),
				"holat": ("in", ["Navbatda", "Qisman", "Surildi"]),
			},
		)
		return {
			"moddalar": len(self.variance),
			"izoh_shart": sum(1 for v in self.variance if v.izoh_shart),
			"taqsimlanmagan": self.taqsimlanmagan_soni,
			"ochiq_sorovlar": self.ochiq_sorovlar_soni,
		}

	def before_submit(self):
		self.hisobla()  # eng so'nggi raqamlar bilan yopamiz

		if self.taqsimlanmagan_soni:
			frappe.throw(
				_("Taqsimlanmagan yozuvlar bor ({0} ta) — oy yopilmaydi. "
				  "Katalog moddalarining bog'lash qoidalarini to'ldiring.")
				.format(self.taqsimlanmagan_soni)
			)
		if not self.kassa_tekshirildi:
			frappe.throw(_("«Kassa qoldig'i solishtirildi» belgisi qo'yilmagan"))

		bosh = [
			v.nomi for v in self.variance
			if v.izoh_shart and not (v.sabab or "").strip()
		]
		if bosh:
			frappe.throw(
				_("Quyidagi og'ishlarga sabab yozilmagan: {0}").format(", ".join(bosh))
			)

		if self.ochiq_sorovlar_soni:
			frappe.msgprint(
				_("Diqqat: {0} ta ochiq so'rov shu oyda qoldi — ularni keyingi oyga "
				  "ko'chirish yoki bekor qilish tavsiya etiladi").format(self.ochiq_sorovlar_soni),
				indicator="orange",
			)
		self.holat = "Yopilgan"

	def on_submit(self):
		frappe.msgprint(
			_("{0} oyi YOPILDI — endi bu oyga so'rov kiritilmaydi/tahrirlanmaydi. "
			  "Qayta ochish: «Oyni qayta ochish» tugmasi.").format(self.oy),
			indicator="green",
		)

	def on_cancel(self):
		self.db_set("holat", "Ochiq")


def oy_yopilganmi(oy):
	"""Berilgan oy (YYYY-MM) qulflanganmi."""
	return bool(
		frappe.db.exists("Oy Yopilishi", {"oy": oy, "docstatus": 1})
	)


QAYTA_OCHISH_ROLLARI = ("System Manager", "CEO", "Nigora_Moliya", "Accounts Manager")


@frappe.whitelist()
def oyni_qayta_och(name, sabab):
	"""Yopilgan oyni qayta ochish — sabab majburiy, iz versiya tarixida qoladi."""
	if not set(frappe.get_roles()) & set(QAYTA_OCHISH_ROLLARI):
		frappe.throw(_("Oyni qayta ochish vakolati yo'q"), frappe.PermissionError)
	if not (sabab or "").strip():
		frappe.throw(_("Qayta ochish sababi yozilishi shart"))

	doc = frappe.get_doc("Oy Yopilishi", name)
	if doc.docstatus != 1:
		frappe.throw(_("Hujjat yopilgan holatda emas"))
	doc.add_comment("Comment", _("Oy qayta ochildi. Sabab: {0}").format(sabab.strip()))
	doc.cancel()
	frappe.msgprint(
		_("{0} oyi QAYTA OCHILDI (sabab: {1}). Tahrirdan keyin hujjatni amend "
		  "qilib qayta yoping.").format(doc.oy, sabab.strip()),
		indicator="orange",
	)
	return {"oy": doc.oy, "holat": "Ochiq"}
