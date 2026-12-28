# To'lov turi (Kunbay/Soatbay) oy kesimiga o'tdi ("Tabel Tolov Turi").
#
# Backfill: MAVJUD barcha tabel oylari (Tabel Oyi yozuvi borlar) har bir
# xodim uchun uning HOZIRGI turida qotiriladi — tarix aynan hozir
# ko'rinayotgan holida muzlaydi. Shundan keyin xodimni soatbayga o'tkazish
# (tabel dialogi yoki Employee kartochkasi orqali) faqat belgilangan/joriy
# oydan boshlab amal qiladi, eski oylar o'zgarmaydi.
import frappe
from frappe.utils import cint


def execute():
    frappe.reload_doc("target_zenit", "doctype", "tabel_tolov_turi")

    oylar = [(cint(t.yil), cint(t.oy))
             for t in frappe.get_all("Tabel Oyi", fields=["yil", "oy"])]
    if not oylar:
        return

    mavjud = {
        (r.xodim, cint(r.yil), cint(r.oy))
        for r in frappe.get_all("Tabel Tolov Turi",
                                fields=["xodim", "yil", "oy"],
                                limit_page_length=0)
    }
    # Barcha xodimlar (ishdan ketganlar ham) — eski oylarda ko'ringan bo'lishi
    # mumkin; ortiqcha yozuv zarar qilmaydi, yetishmagani tarixni buzadi
    for e in frappe.get_all("Employee", fields=["name", "custom_tolov_turi"],
                            limit_page_length=0):
        turi = (e.custom_tolov_turi or "").strip() or "Kunbay"
        for yil, oy in oylar:
            if (e.name, yil, oy) in mavjud:
                continue
            frappe.get_doc({
                "doctype": "Tabel Tolov Turi",
                "xodim": e.name, "yil": yil, "oy": oy, "turi": turi,
            }).insert(ignore_permissions=True)

    frappe.db.commit()
