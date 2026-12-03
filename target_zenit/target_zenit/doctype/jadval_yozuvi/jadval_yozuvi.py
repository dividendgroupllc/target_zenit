# Copyright (c) 2026, Target Zenit
# Jadval Yozuvi — haftalik shablonning bitta katagi (kun x dars x guruh).
# Hard cheklovlar shu yerda tekshiriladi: guruh/o'qituvchi/sinf/xona bandligi.
import frappe
from frappe import _
from frappe.model.document import Document

KUNLAR = ["Dushanba", "Seshanba", "Chorshanba", "Payshanba", "Juma", "Shanba"]


def _soniya(v):
	"""Time qiymatini (timedelta, 'HH:MM:SS' yoki 'HH:MM') kun boshidan soniyaga
	aylantiradi. Bo'sh/noto'g'ri bo'lsa None."""
	if v is None or v == "":
		return None
	if hasattr(v, "total_seconds"):
		return int(v.total_seconds())
	qism = str(v).split(":")
	try:
		h = int(qism[0])
		m = int(qism[1]) if len(qism) > 1 else 0
		s = int(qism[2]) if len(qism) > 2 else 0
		return h * 3600 + m * 60 + s
	except (ValueError, IndexError):
		return None


class JadvalYozuvi(Document):
	def validate(self):
		if self.joylanmagan:
			# Lagandadagi karta: slotga bog'lanmagan, konflikt tekshirilmaydi
			self.kun, self.dars_raqami, self.kun_raqami = "", 0, 0
			self.boshlanish = self.tugash = None
			self._sinflarni_toldir()
			return
		if not self.kun or not self.dars_raqami:
			frappe.throw(_("Kun va dars raqami shart (yoki «Joylanmagan» belgilang)."))
		self.kun_raqami = KUNLAR.index(self.kun) + 1 if self.kun in KUNLAR else 0
		self._sinflarni_toldir()
		self._vaqtni_toldir()
		self._konflikt_tekshir()

	def _sinflarni_toldir(self):
		self.sinflar = ", ".join(guruh_sinflari(self.guruh, self.blok))

	def _vaqtni_toldir(self):
		from target_zenit.target_zenit.doctype.qongiroq_jadvali.qongiroq_jadvali import vaqt

		sinflar = (self.sinflar or "").split(", ")
		b, t = vaqt(sinflar[0] if sinflar and sinflar[0] else self.guruh, self.dars_raqami)
		# Qo'ng'iroq jadvalida bu dars raqami bo'lsa — o'sha vaqt (manba shu).
		# Kechki (qo'shimcha) darslarda qo'ng'iroq jadvalida bo'lmaydi — zavuch
		# qo'lda kiritgan boshlanish/tugash saqlanadi.
		if b or t:
			self.boshlanish, self.tugash = b, t

	def _konflikt_tekshir(self):
		"""Shu versiya + kun + dars bo'yicha bandlikni tekshiradi."""
		boshqalar = frappe.get_all(
			"Jadval Yozuvi",
			filters={
				"versiya": self.versiya,
				"kun": self.kun,
				"dars_raqami": self.dars_raqami,
				"name": ["!=", self.name or ""],
			},
			fields=["name", "guruh", "guruh_nomi", "oqituvchi", "oqituvchi_nomi", "xona",
			        "sinflar", "fan", "blok", "boshlanish", "tugash"],
		)
		men_sinflar = set((self.sinflar or "").split(", ")) - {""}

		for b in boshqalar:
			# Kichik (1A-5A) va katta (5B-11B) sinflar BIR XIL dars raqamida ham
			# har xil VAQTda o'qiydi (5-dars: kichiklarda 12:45 boshlanadi, kattalarda
			# 12:40 tugaydi). Haqiqiy vaqt kesishmasa — bu konflikt EMAS.
			if not self._vaqt_kesishadimi(b):
				continue
			# 1) Bitta guruh ikki darsda
			if b.guruh == self.guruh:
				yashirin = "" if (b.sinflar or "").strip() else (
					" — ⚠ u dars jadvalda KO'RINMAYAPTI (sinflar maydoni bo'sh). "
					"Jadval Yozuvi ro'yxatidan topib qayta saqlang yoki o'chiring: "
					f"«{b.name}»."
				)
				frappe.throw(
					_("Konflikt: «{0}» guruhida {1} {2}-darsda allaqachon dars bor ({3}){4}").format(
						b.guruh_nomi or b.guruh, self.kun, self.dars_raqami, b.fan, yashirin
					)
				)
			# 2) O'qituvchi bir vaqtda ikki joyda
			if self.oqituvchi and b.oqituvchi == self.oqituvchi:
				frappe.throw(
					_("Konflikt: {0} {1} {2}-darsda «{3}» guruhida band.").format(
						self.oqituvchi_nomi or self.oqituvchi, self.kun, self.dars_raqami,
						b.guruh_nomi or b.guruh,
					)
				)
			# 3) Sinf bir vaqtda ikki guruhda (blok ichidagi guruhlar — istisno)
			b_sinflar = set((b.sinflar or "").split(", ")) - {""}
			kesishma = men_sinflar & b_sinflar
			if kesishma and not (self.blok and b.get("blok") == self.blok):
				frappe.throw(
					_("Konflikt: {0} sinf(lar)i {1} {2}-darsda «{3}» guruhida ham bor.").format(
						", ".join(sorted(kesishma)), self.kun, self.dars_raqami,
						b.guruh_nomi or b.guruh,
					)
				)
			# 4) Xona bandligi
			if self.xona and b.xona == self.xona:
				frappe.throw(
					_("Konflikt: «{0}» xonasi {1} {2}-darsda band.").format(
						self.xona, self.kun, self.dars_raqami
					)
				)

	def _vaqt_kesishadimi(self, b) -> bool:
		"""self va b darslari AYNI VAQTDA bo'ladimi?

		Ikkalasida ham haqiqiy vaqt (boshlanish/tugash) bo'lsa — interval
		kesishishi bo'yicha hal qilamiz: kichik va katta sinflar bir xil dars
		RAQAMIda ham har xil VAQTda bo'lishi mumkin (5-dars farq qiladi), kesishmasa
		konflikt yo'q. Vaqt bo'lmasa (qo'ng'iroq jadvalida yo'q) — eski mantiq:
		bir xil dars raqami = ayni vaqt deb qaraymiz."""
		s_b, s_t = _soniya(self.boshlanish), _soniya(self.tugash)
		o_b, o_t = _soniya(b.get("boshlanish")), _soniya(b.get("tugash"))
		if None in (s_b, s_t, o_b, o_t):
			return True  # vaqt noma'lum — ehtiyot uchun konflikt deb qaraymiz
		return s_b < o_t and o_b < s_t


def guruh_sinflari(guruh: str, blok: str | None = None) -> list[str]:
	"""Guruhga tegishli sinflar ro'yxati.
	- Sinf guruhi bo'lsa: o'zi
	- Daraja/tanlov guruhi bo'lsa: blokdagi sinflar (yoki custom_azo_sinflar)"""
	if not guruh:
		return []
	tur = frappe.db.get_value("Student Group", guruh, "custom_guruh_turi")
	if tur in (None, "", "Sinf"):
		return [guruh]
	natija = []
	if blok:
		natija = frappe.get_all(
			"Dars Bloki Sinfi", filters={"parent": blok}, pluck="sinf", order_by="idx"
		)
	# Blok bo'sh/sinfsiz bo'lsa — guruhning a'zo sinflariga tayanamiz, aks holda
	# `sinflar` bo'sh qoladi va dars jadvalda ko'rinmay qoladi (yashirin konflikt).
	if not natija:
		azo = frappe.db.get_value("Student Group", guruh, "custom_azo_sinflar")
		natija = [s.strip() for s in (azo or "").split(",") if s.strip()]
	return natija
