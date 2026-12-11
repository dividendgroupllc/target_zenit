# Copyright (c) 2026, Target Zenit
"""Turniket o'tish rasmlarini saqlash muddati bo'yicha o'chirish (kunlik scheduler).

NEGA KERAK: har bir kirdi-chiqdi uchun terminal rasm yuboradi va u File sifatida
`private/files` da saqlanadi. 4 oyda 232 mingta rasm ~10 GB joy egalladi va
har bir `--with-files` backup shuncha o'sardi. Rasm — dalil sifatida faqat
qisqa muddat kerak (yo'qlama↔turniket tasdiqlash bahsida), shuning uchun
30 kundan eski rasmlar o'chiriladi.

FAQAT RASM o'chadi: Terminal Checkin / Turniket Checkin yozuvining o'zi
(kim, qachon, qaysi eshik) hisobotlar va oylik uchun to'liq qoladi.
Turniket Yuz (ro'yxatga olingan yuz rasmlari) ATAYLAB tegilmaydi — ular
terminalga qayta yuklash uchun doimiy saqlanishi shart.

Ishlatish (qo'lda, oldin quruq rejimda):
    bench --site <sayt> execute target_zenit.integrations.hikvision_tozalash.eski_rasmlarni_ochir \
        --kwargs "{'dry_run': 1}"
    bench --site <sayt> execute target_zenit.integrations.hikvision_tozalash.eski_rasmlarni_ochir
"""

import frappe
from frappe.utils import add_days, cint, nowdate

SAQLASH_KUNI = 30

# Faqat o'tish hodisalarining rasmlari. Turniket Yuz bu ro'yxatga KIRMAYDI.
DOCTYPELAR = ("Terminal Checkin", "Turniket Checkin")


def eski_rasmlarni_ochir(kun=SAQLASH_KUNI, limit=30000, dry_run=0):
	"""`kun` kundan eski checkin-rasmlarini (File + diskdagi fayl) o'chiradi.

	`delete_permanently=True` muhim: 230 ming o'chirilgan File uchun
	"Deleted Document" jurnali to'lib, bir muammo o'rniga boshqasi chiqardi.
	"""
	kun, limit, dry_run = cint(kun), cint(limit), cint(dry_run)
	if kun <= 0:
		return

	chegara = add_days(nowdate(), -kun)
	jami_ochirildi = 0

	for doctype in DOCTYPELAR:
		qatorlar = frappe.get_all(
			"File",
			filters={"attached_to_doctype": doctype, "creation": ["<", chegara]},
			fields=["name", "attached_to_name"],
			limit=limit,
			order_by="creation asc",
		)
		if not qatorlar:
			continue

		if dry_run:
			hajm = frappe.db.sql(
				"""select round(coalesce(sum(file_size),0)/1024/1024, 1) from `tabFile`
				where attached_to_doctype=%s and creation < %s""",
				(doctype, chegara),
			)[0][0]
			print(f"[quruq] {doctype}: {len(qatorlar)} ta rasm (~{hajm} MB) o'chiriladi (chegara: {chegara})")
			continue

		ochirildi = 0
		hujjatlar = set()
		for q in qatorlar:
			try:
				# File.on_trash diskdagi faylni ham o'chiradi
				frappe.delete_doc(
					"File", q.name,
					ignore_permissions=True, force=True, delete_permanently=True,
				)
				if q.attached_to_name:
					hujjatlar.add(q.attached_to_name)
				ochirildi += 1
			except Exception:
				frappe.logger("turniket").warning(
					f"File {q.name} o'chmadi: {frappe.get_traceback()}"
				)
			if ochirildi % 500 == 0:
				frappe.db.commit()

		# Hujjatdagi Attach maydoni endi yo'q faylga ko'rsatmasin (siniq rasm)
		hujjatlar = list(hujjatlar)
		for i in range(0, len(hujjatlar), 1000):
			frappe.db.sql(
				f"update `tab{doctype}` set picture=null where name in %(nomlar)s",
				{"nomlar": hujjatlar[i : i + 1000]},
			)
		frappe.db.commit()
		jami_ochirildi += ochirildi
		frappe.logger("turniket").info(f"{doctype}: {ochirildi} ta eski rasm o'chirildi")

	if dry_run:
		print("Hech narsa o'chirilmadi. Rostdan o'chirish uchun dry_run'siz chaqiring.")
	return jami_ochirildi
