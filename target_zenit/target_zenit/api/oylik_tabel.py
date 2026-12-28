# Copyright (c) 2026, Target Zenit
"""Oylik tabel — xodimlar stavka-kunlik davomat jadvali va oylik hisobi.

Old tomoni: Page "oylik-tabel" (jadval-ekran, katak bosib tahrirlash).
Orqa tomonda HRMS'ning haqiqiy hujjatlari ma'lumot yig'adi:
  - kunlik koeffitsient -> Attendance (custom_koef maydoni bilan)
  - oylik (baza) summa  -> "Tabel Oylik" (HAR OYga alohida qotirilgan qiymat;
    bo'lmasa Salary Structure Assignment, "Target Oylik" strukturasi) —
    o'zgarish SHU OYdan amal qiladi: keyingi (o'zi alohida o'zgartirilmagan)
    oylar yangi qiymatni DEFAULT qilib meros qiladi, O'TGAN oylar esa o'z
    qiymatida qoladi; Employee.custom_oylik'da oxirgi kelishilgan oylik turadi
  - bonus/jarima        -> Additional Salary (musbat — "Bonus" Earning,
    manfiy — "Jarima" Deduction komponenti; tabelda jarima ayirib hisoblanadi)

Hisob — to'lov turi bo'yicha. Tur OY KESIMIDA aniqlanadi ("Tabel Tolov Turi"
yozuvi: shu oy -> eng yaqin oldingi oy -> Employee.custom_tolov_turi), shuning
uchun xodim o'rtada soatbayga o'tkazilsa eski oylari kunbay holida qoladi:
  - Kunbay (default): kunlik narx = oylik / SHU OYDAGI norma ish kuni
    (Tabel Ish Kuni yozuvi -> Employee.custom_ish_kuni -> default 21/26),
    jami = kunlik narx * kelgan kunlar (0/1) + bonus.
  - Soatbay (o'qituvchilar): kataklarga SOAT yoziladi (0-24), shartnoma
    summasi (custom_oylik/SSA base) = SOAT NARXI,
    jami = soat narxi * oyda ishlagan soatlar + bonus.
JAMI ming so'mga PASTGA yaxlitlanadi (1 600 500 -> 1 600 000) —
nachisleniya/to'lov uchun aniq, tekis summa (amaldagi to'lov odati bilan mos).

Yo'qlama: barcha kunlar default 0 — har kuni zam direktor belgilaydi,
kim kelgan bo'lsa 1 qilinadi (faqat 0/1: keldi yoki kelmadi).
Belgilanmagan kun = kelmagan.

Oy yopilganda: belgilangan qoralamalar submit qilinadi (0 kunlarga yozuv
yaratilmaydi), tabel qulflanadi.
"""

import calendar
from datetime import date, timedelta

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, now_datetime, nowdate

SAHIFA = "oylik-tabel"
STRUKTURA = "Target Oylik"
BONUS_KOMPONENT = "Bonus"
JARIMA_KOMPONENT = "Jarima"          # manfiy "bonus" — Deduction komponenti

OY_NOMLARI = {
    1: "Yanvar", 2: "Fevral", 3: "Mart", 4: "Aprel", 5: "May", 6: "Iyun",
    7: "Iyul", 8: "Avgust", 9: "Sentabr", 10: "Oktabr", 11: "Noyabr", 12: "Dekabr",
}

STATUS_KOEF = {"Present": 1.0, "Work From Home": 1.0, "Half Day": 0.5, "Absent": 0.0, "On Leave": 0.0}

# Norma ish kuni (oyiga) — HAR OY UCHUN ALOHIDA bo'lishi mumkin (sentabr 26,
# avgust 5 ...). Qidiruv tartibi: (1) "Tabel Ish Kuni" yozuvi (xodim+yil+oy),
# (2) Employee.custom_ish_kuni (doimiy norma), (3) default: o'qituvchi 21,
# qolgan barcha xodimlar 26.
DEFAULT_ISH_KUNI = 26
OQITUVCHI_ISH_KUNI = 21

# Hisoblangan oylik (JAMI) ming so'mga PASTGA yaxlitlanadi (kesiladi) —
# nachisleniya/to'lov uchun tekis summa. Foydalanuvchi amaliyoti: 445 3xx
# chiqsa 445 000 beriladi, 1 600 500 chiqsa ham 1 600 000 — doim pastga.
JAMI_YAXLITLASH = 1000

# Pitaniya (ovqat) — kelgan KUN uchun ushlab qolinadi: kelgan kun x shu narx.
# Soatbayda ham KUNLAR soni olinadi (soati > 0 bo'lgan kunlar), soatlar emas.
# Hisoblangan qiymat ustidan qo'lda ham yozish mumkin ("Tabel Pitaniya").
PITANIYA_KUNLIK = 25000


def _jami_yaxlitla(summa):
    """Ming so'mga pastga kesish: 1 600 999 -> 1 600 000."""
    return int(flt(summa) / JAMI_YAXLITLASH) * JAMI_YAXLITLASH


def _default_ish_kuni(lavozim):
    l = (lavozim or "").lower()
    if "teacher" in l or "o'qituvchi" in l or "oqituvchi" in l or "o‘qituvchi" in l or "o’qituvchi" in l:
        return OQITUVCHI_ISH_KUNI
    return DEFAULT_ISH_KUNI


def _oy_ish_kuni_map(yil, oy, emp_ids):
    """Shu oy uchun qo'lda kiritilgan norma ish kunlari: {xodim: kun}."""
    if not emp_ids:
        return {}
    return {r.xodim: cint(r.kun) for r in frappe.get_all(
        "Tabel Ish Kuni",
        filters={"yil": cint(yil), "oy": cint(oy), "xodim": ["in", emp_ids]},
        fields=["xodim", "kun"],
    )}


def _oy_oylik_map(yil, oy, emp_ids):
    """Shu oy uchun OYga qotirilgan oylik ish haqi: {xodim: summa} ("Tabel Oylik").
    Yozuvi bor oy — boshqa oylardagi o'zgarishlardan ta'sirlanmaydi."""
    if not emp_ids:
        return {}
    return {r.xodim: flt(r.summa) for r in frappe.get_all(
        "Tabel Oylik",
        filters={"yil": cint(yil), "oy": cint(oy), "xodim": ["in", emp_ids]},
        fields=["xodim", "summa"],
    )}


def _oy_oylik_yoz(xodim, yil, oy, summa):
    """Xodimning SHU OY uchun oylik yozuvini yaratish/yangilash ("Tabel Oylik").
    Qaytadi: eski qiymat (yozuv bo'lmagan bo'lsa None)."""
    yil, oy = cint(yil), cint(oy)
    mavjud = frappe.db.get_value(
        "Tabel Oylik", {"xodim": xodim, "yil": yil, "oy": oy}, ["name", "summa"], as_dict=True
    )
    if mavjud:
        frappe.db.set_value("Tabel Oylik", mavjud.name, "summa", flt(summa))
        return flt(mavjud.summa)
    frappe.get_doc({
        "doctype": "Tabel Oylik",
        "xodim": xodim, "yil": yil, "oy": oy, "summa": flt(summa),
    }).insert(ignore_permissions=True)
    return None


def _oldingi_oylik_map(yil, oy, emp_ids):
    """Eng yaqin OLDINGI oyga qotirilgan oylik ("Tabel Oylik" yozuvlaridan):
    {xodim: (summa, o'sha oyning oxirgi kuni)}. Yangi oy uchun DEFAULT —
    oxirgi oyda belgilangan oylik shu yerdan meros bo'lib o'tadi (har oy
    o'z yozuvi bilan mustaqil o'zgartiriladi — oldingi oy o'zgarmaydi)."""
    if not emp_ids:
        return {}
    kalit = cint(yil) * 100 + cint(oy)
    eng, out = {}, {}
    for r in frappe.get_all(
        "Tabel Oylik",
        filters={"xodim": ["in", list(emp_ids)]},
        fields=["xodim", "yil", "oy", "summa"],
        limit_page_length=0,
    ):
        k = cint(r.yil) * 100 + cint(r.oy)
        if k < kalit and (r.xodim not in eng or k > eng[r.xodim]):
            eng[r.xodim] = k
            oxiri = date(cint(r.yil), cint(r.oy), calendar.monthrange(cint(r.yil), cint(r.oy))[1])
            out[r.xodim] = (flt(r.summa), oxiri)
    return out


def _oylik_default_tanla(oldingi, ssa):
    """(summa, manba) — oldingi oy pin'i va SSA'dan YANGIROG'I g'olib:
    SSA faqat pin oyidan KEYIN yozilgan bo'lsa ustun keladi (ataylab
    oshirilgan oylik), aks holda oxirgi oyda belgilangan qiymat default.

    oldingi: (summa, pin oyining oxirgi kuni) | None;
    ssa: (summa, from_date) | None."""
    if oldingi and (not ssa or getdate(ssa[1]) <= oldingi[1]):
        return oldingi[0], "oldingi"
    if ssa:
        return flt(ssa[0]), "ssa"
    return None, None


def _oy_amaldagi_oylik(xodim, yil, oy):
    """Oy uchun HOZIR amal qilayotgan oylik: "Tabel Oylik" yozuvi ->
    oldingi oy pin'i / SSA (qaysi biri yangiroq bo'lsa).
    Hech biri yo'q bo'lsa None."""
    rec = frappe.db.get_value(
        "Tabel Oylik", {"xodim": xodim, "yil": cint(yil), "oy": cint(oy)}, "summa"
    )
    if rec is not None:
        return flt(rec)
    oy_oxiri = _oy_chegara(yil, oy)[1]
    r = frappe.get_all(
        "Salary Structure Assignment",
        filters={"employee": xodim, "docstatus": 1, "from_date": ["<=", oy_oxiri]},
        fields=["base", "from_date"], order_by="from_date desc", limit=1,
    )
    ssa = (flt(r[0].base), r[0].from_date) if r else None
    oldingi = _oldingi_oylik_map(yil, oy, [xodim]).get(xodim)
    summa, _manba = _oylik_default_tanla(oldingi, ssa)
    return summa


def _oxirgi_tabel_oyi():
    """Eng so'nggi ochilgan tabel oyi: (yil, oy) yoki None."""
    oylar = [(cint(t.yil), cint(t.oy))
             for t in frappe.get_all("Tabel Oyi", fields=["yil", "oy"])]
    return max(oylar) if oylar else None


def _oy_jami_map(yil, oy, emp_ids):
    """Shu oy uchun QO'LDA kiritilgan yakuniy JAMI summalar: {xodim: summa}.
    Bor bo'lsa avtomatik hisob o'rniga shu summa (bonus ham ichida) olinadi."""
    if not emp_ids:
        return {}
    return {r.xodim: flt(r.summa) for r in frappe.get_all(
        "Tabel Jami",
        filters={"yil": cint(yil), "oy": cint(oy), "xodim": ["in", emp_ids]},
        fields=["xodim", "summa"],
    )}


def _oy_nalog_map(yil, oy, emp_ids):
    """Shu oy uchun QO'LDA kiritilgan nalog summalari: {xodim: summa} ("Tabel Nalog").
    Nalog avtomatik hisoblanmaydi — faqat qo'lda yoziladi, jamidan ayriladi."""
    if not emp_ids:
        return {}
    return {r.xodim: flt(r.summa) for r in frappe.get_all(
        "Tabel Nalog",
        filters={"yil": cint(yil), "oy": cint(oy), "xodim": ["in", emp_ids]},
        fields=["xodim", "summa"],
    )}


def _oy_pitaniya_map(yil, oy, emp_ids):
    """Shu oy uchun pitaniya QO'LDA override'lari: {xodim: summa} ("Tabel Pitaniya").
    Yozuvi bo'lmagan xodimda pitaniya avtomatik: kelgan kun x PITANIYA_KUNLIK."""
    if not emp_ids:
        return {}
    return {r.xodim: flt(r.summa) for r in frappe.get_all(
        "Tabel Pitaniya",
        filters={"yil": cint(yil), "oy": cint(oy), "xodim": ["in", emp_ids]},
        fields=["xodim", "summa"],
    )}


def _oy_pitaniyasiz_map(yil, oy, emp_ids):
    """"Pitaniyasiz" bayrog'i: {xodim: 0/1}. Qoida — oyning O'Z yozuvi bo'lsa
    o'sha; bo'lmasa ENG YAQIN OLDINGI oy yozuvi DEFAULT bo'lib o'tadi
    (kelajak oylar oldingi oyning holatini meros qiladi, lekin har oy o'z
    yozuvi bilan mustaqil o'zgartiriladi — boshqa oy o'zgarmaydi)."""
    if not emp_ids:
        return {}
    kalit = cint(yil) * 100 + cint(oy)
    out, eng = {}, {}
    for r in frappe.get_all(
        "Tabel Pitaniyasiz",
        filters={"xodim": ["in", list(emp_ids)]},
        fields=["xodim", "yil", "oy", "holat"],
        limit_page_length=0,
    ):
        k = cint(r.yil) * 100 + cint(r.oy)
        if k <= kalit and (r.xodim not in eng or k > eng[r.xodim]):
            eng[r.xodim] = k
            out[r.xodim] = cint(r.holat)
    return out


def _pitaniyasizmi(xodim, yil, oy) -> bool:
    return bool(_oy_pitaniyasiz_map(yil, oy, [xodim]).get(xodim))


# ------------------------------------------------- to'lov turi (oy kesimida)

TOLOV_TURLARI = ("Kunbay", "Soatbay")


def _oy_tolov_turi_map(yil, oy, emp_ids):
    """To'lov turi (Kunbay/Soatbay): {xodim: turi} — "Tabel Tolov Turi".
    Qoida pitaniyasiz bilan bir xil: oyning O'Z yozuvi bo'lsa o'sha; bo'lmasa
    ENG YAQIN OLDINGI oy yozuvi DEFAULT bo'lib o'tadi. Yozuvi umuman yo'q
    xodim map'ga kirmaydi — Employee.custom_tolov_turi amal qiladi.

    Shu tufayli xodim o'rtada soatbayga o'tkazilsa, o'tish OYIDAN boshlab
    soatbay bo'ladi — OLDINGI oylar o'z (to'liq stavka) holida qoladi."""
    if not emp_ids:
        return {}
    kalit = cint(yil) * 100 + cint(oy)
    out, eng = {}, {}
    for r in frappe.get_all(
        "Tabel Tolov Turi",
        filters={"xodim": ["in", list(emp_ids)]},
        fields=["xodim", "yil", "oy", "turi"],
        limit_page_length=0,
    ):
        k = cint(r.yil) * 100 + cint(r.oy)
        if k <= kalit and (r.xodim not in eng or k > eng[r.xodim]):
            eng[r.xodim] = k
            out[r.xodim] = (r.turi or "").strip()
    return out


def _oy_tolov_turi(xodim, yil, oy, emp_turi=None):
    """Bitta xodimning SHU OYdagi amaldagi to'lov turi."""
    t = _oy_tolov_turi_map(yil, oy, [xodim]).get(xodim)
    if t:
        return t
    if emp_turi is None:
        emp_turi = frappe.db.get_value("Employee", xodim, "custom_tolov_turi")
    return (emp_turi or "").strip() or "Kunbay"


def _tt_yoz(xodim, yil, oy, turi):
    """Xodimning SHU OY uchun to'lov turi yozuvini yaratish/yangilash."""
    yil, oy = cint(yil), cint(oy)
    mavjud = frappe.db.get_value(
        "Tabel Tolov Turi", {"xodim": xodim, "yil": yil, "oy": oy},
        ["name", "turi"], as_dict=True,
    )
    if mavjud:
        if (mavjud.turi or "").strip() != turi:
            frappe.db.set_value("Tabel Tolov Turi", mavjud.name, "turi", turi)
        return
    frappe.get_doc({
        "doctype": "Tabel Tolov Turi",
        "xodim": xodim, "yil": yil, "oy": oy, "turi": turi,
    }).insert(ignore_permissions=True)


def _oldingi_oylarni_tt_muzlat(xodim, yil, oy, emp_turi):
    """Shu oydan OLDINGI ochilgan (Tabel Oyi mavjud) oylarda xodimning o'z
    "Tabel Tolov Turi" yozuvi bo'lmasa — hozirgi amaldagi turini qotirib
    qo'yadi. Shunda keyinroq Employee maydoni (yoki shu oy) o'zgarsa ham
    o'tgan oylar avvalgi (to'liq stavka/kunbay) holida ko'rinib turaveradi."""
    yil, oy = cint(yil), cint(oy)
    default = (emp_turi or "").strip() or "Kunbay"
    recs = {
        (cint(r.yil), cint(r.oy)): (r.turi or "").strip()
        for r in frappe.get_all(
            "Tabel Tolov Turi", filters={"xodim": xodim},
            fields=["yil", "oy", "turi"], limit_page_length=0,
        )
    }
    for y, o in sorted((cint(t.yil), cint(t.oy))
                       for t in frappe.get_all("Tabel Oyi", fields=["yil", "oy"])):
        if (y, o) >= (yil, oy) or (y, o) in recs:
            continue
        oldingi = [recs[k] for k in sorted(recs) if k < (y, o)]
        joriy = oldingi[-1] if oldingi else default
        _tt_yoz(xodim, y, o, joriy)
        recs[(y, o)] = joriy


# ---------------------------------------------------------------- ruxsat

# Bu rollar tabelni faqat KO'RADI — hech narsani o'zgartira olmaydi
FAQAT_OQISH_ROLLARI = {"investor"}

# Tahrirlanadigan "maydonlar" (har bir yozuvchi endpoint bittasiga tegishli)
MAYDONLAR = ("koef", "oylik", "ish_kuni", "jami", "bonus", "nalog", "pitaniya", "oy_yopish")

# QISMAN tahrir rollari: rol -> faqat shu maydonlarni o'zgartira oladi.
# Moliya bo'limi boshlig'i (Nigora) ushlov/bonus bilan ishlaydi: yo'qlamaga
# (keldi/kelmadi) va ish haqi summalariga (oylik, norma ish kuni, jami)
# TEGA OLMAYDI, oyni yopa/ocha olmaydi.
QISMAN_TAHRIR_ROLLARI = {
    "nigora_moliya": {"nalog", "pitaniya", "bonus"},
}


def _ruxsat_rollari():
    """Kirish huquqi sahifaning (Page) role ro'yxatidan olinadi —
    egasi Page hujjatida rol qo'shsa/olib tashlasa, shu yerda ham amal qiladi."""
    rollar = frappe.get_all(
        "Has Role",
        filters={"parent": SAHIFA, "parenttype": "Page"},
        pluck="role",
    )
    return rollar or ["System Manager"]


def _rol_tekshir():
    """O'qish huquqi: sahifa rollaridan bittasi bo'lsa yetarli."""
    if not set(_ruxsat_rollari()) & set(frappe.get_roles()):
        frappe.throw(_("Oylik tabelga ruxsatingiz yo'q"), frappe.PermissionError)


def _tahrir_maydonlari():
    """Foydalanuvchi o'zgartira oladigan maydonlar to'plami.

    Sahifa rollari bo'yicha: faqat-o'qish roli hech narsa bermaydi, qisman
    tahrir roli (masalan Nigora_Moliya) o'z ro'yxatini beradi, qolgan har
    qanday rol — HAMMASI. Bir nechta rol bo'lsa ruxsatlar BIRLASHTIRILADI."""
    rollar = set(_ruxsat_rollari()) & set(frappe.get_roles())
    ruxsat = set()
    for r in rollar:
        kalit = r.strip().lower()
        if kalit in FAQAT_OQISH_ROLLARI:
            continue
        if kalit in QISMAN_TAHRIR_ROLLARI:
            ruxsat |= QISMAN_TAHRIR_ROLLARI[kalit]
        else:
            return set(MAYDONLAR)          # to'liq huquqli rol topildi
    return ruxsat


def _tahrir_mumkinmi():
    """Hech bo'lmasa bitta maydonni o'zgartira oladimi (investor — False)."""
    return bool(_tahrir_maydonlari())


def _tahrir_tekshir(maydon=None):
    """maydon berilsa — AYNAN shu maydonga huquq tekshiriladi."""
    _rol_tekshir()
    ruxsat = _tahrir_maydonlari()
    if not ruxsat:
        frappe.throw(_("Oylik tabel siz uchun faqat o'qish rejimida — o'zgartirish mumkin emas"),
                     frappe.PermissionError)
    if maydon and maydon not in ruxsat:
        xabar = (_("Sizning rolingizda oyni yopish/qayta ochish mumkin emas")
                 if maydon == "oy_yopish"
                 else _("Sizning rolingizda bu ustunni o'zgartirish mumkin emas"))
        frappe.throw(xabar, frappe.PermissionError)


# ---------------------------------------------------------------- yordamchi

def _oy_chegara(yil, oy):
    yil, oy = cint(yil), cint(oy)
    if not (1 <= oy <= 12) or yil < 2020 or yil > 2100:
        frappe.throw(_("Oy/yil noto'g'ri"))
    kun_soni = calendar.monthrange(yil, oy)[1]
    return date(yil, oy, 1), date(yil, oy, kun_soni), kun_soni


def _tabel_doc(yil, oy):
    """Oy uchun Oylik Tabel hujjatini olish (bo'lmasa yaratish)."""
    nom = frappe.db.get_value("Tabel Oyi", {"yil": cint(yil), "oy": cint(oy)})
    if nom:
        return frappe.get_doc("Tabel Oyi", nom)
    doc = frappe.get_doc({"doctype": "Tabel Oyi", "yil": cint(yil), "oy": cint(oy), "holat": "Ochiq"})
    doc.insert(ignore_permissions=True)
    return doc


def _ochiq_tekshir(yil, oy):
    holat = frappe.db.get_value("Tabel Oyi", {"yil": cint(yil), "oy": cint(oy)}, "holat") or "Ochiq"
    if holat != "Ochiq":
        frappe.throw(_("{0} {1} tabeli yopiq — tahrirlab bo'lmaydi").format(OY_NOMLARI[cint(oy)], yil))


def _jurnal(xodim, xodim_ismi, oy_str, maydon, eski, yangi, sana=None):
    frappe.get_doc({
        "doctype": "Tabel Ozgarish Jurnali",
        "xodim": xodim,
        "xodim_ismi": xodim_ismi,
        "oy": oy_str,
        "sana": sana,
        "maydon": maydon,
        "eski": eski if eski is not None else "",
        "yangi": yangi if yangi is not None else "",
        "kim": frappe.session.user,
    }).insert(ignore_permissions=True)


def _kompaniya():
    return frappe.defaults.get_global_default("company")


def _valyuta(company=None):
    """Maosh hujjatlari (SSA, Additional Salary, struktura) DOIM UZS'da.
    Kompaniya valyutasi USD — uni ishlatmaymiz: maoshlar so'mda kelishilgan,
    Kassa/nachisleniya oqimi ham o'z UZS logikasida ishlayveradi."""
    return "UZS"


def _bonus_komponent_ta_minla():
    """Bonus (Earning) va Jarima (Deduction) komponentlari mavjud bo'lsin.
    HRMS Additional Salary manfiy summa qabul qilmaydi — shuning uchun jarima
    alohida Deduction komponentida MUSBAT summa sifatida saqlanadi."""
    if not frappe.db.exists("Salary Component", BONUS_KOMPONENT):
        frappe.get_doc({
            "doctype": "Salary Component",
            "salary_component": BONUS_KOMPONENT,
            "salary_component_abbr": "BON",
            "type": "Earning",
        }).insert(ignore_permissions=True)
    if not frappe.db.exists("Salary Component", JARIMA_KOMPONENT):
        frappe.get_doc({
            "doctype": "Salary Component",
            "salary_component": JARIMA_KOMPONENT,
            "salary_component_abbr": "JAR",
            "type": "Deduction",
        }).insert(ignore_permissions=True)


def _struktura_ta_minla():
    """"Target Oylik" Salary Structure (Basic = base formulasi bilan)."""
    company = _kompaniya()
    if not frappe.db.exists("Salary Structure", STRUKTURA):
        doc = frappe.get_doc({
            "doctype": "Salary Structure",
            "name": STRUKTURA,
            "company": company,
            "payroll_frequency": "Monthly",
            "currency": _valyuta(company),
            "earnings": [{
                "salary_component": "Basic",
                "amount_based_on_formula": 1,
                "formula": "base",
            }],
        })
        doc.flags.ignore_permissions = True
        doc.insert(ignore_permissions=True)
        doc.submit()
    else:
        doc = frappe.get_doc("Salary Structure", STRUKTURA)
        if doc.docstatus == 0:
            doc.flags.ignore_permissions = True
            doc.submit()
    return STRUKTURA


def _kassa_taklif(emp_ids, oy_boshi):
    """Har xodim uchun default oylik taklifi — Kassa'da xodimga qilingan
    to'lovlarning eng oxirgi to'liq oyi yig'indisi (joriy tabel oyidan oldingi)."""
    if not emp_ids:
        return {}
    chegara = oy_boshi.strftime("%Y-%m")
    rows = frappe.db.sql(
        """select party, date_format(`date`, '%%Y-%%m') as oy, sum(amount) as summa
           from `tabKassa`
           where docstatus = 1 and party_type = 'Employee'
             and transaction_type = 'Расход' and party in %(emps)s
             and date_format(`date`, '%%Y-%%m') < %(chegara)s
           group by party, oy""",
        {"emps": emp_ids, "chegara": chegara},
        as_dict=True,
    )
    eng_oxirgi = {}
    for r in rows:
        if r.party not in eng_oxirgi or r.oy > eng_oxirgi[r.party][0]:
            eng_oxirgi[r.party] = (r.oy, flt(r.summa))
    return {p: v[1] for p, v in eng_oxirgi.items()}


def _oylik_maydon_yoz(xodim, summa):
    """SSA yozilganda Employee.custom_oylik ("Oylik ish haqi (shartnoma)",
    Overview tabida) ham sinxron yangilanadi (db.set_value — hook qayta
    ishga tushmaydi)."""
    frappe.db.set_value("Employee", xodim, "custom_oylik", flt(summa), update_modified=False)


# ---------------------------------------------------------------- Employee hook

def employee_oylik_ssa(doc, method=None):
    """Employee saqlanganda: custom_oylik ("Oylik ish haqi (shartnoma)",
    Overview tabida) to'ldirilgan/o'zgartirilgan bo'lsa — Salary Structure
    Assignment avto-yaratiladi.

    from_date = saqlangan kun (bugun), xodim keyinroq ishga kirsa — kirish
    sanasi. Tabel va payroll SSA'dan o'qiyveradi."""
    if doc.flags.get("tabel_ssa_yaratilmasin"):
        return
    summa = flt(doc.get("custom_oylik"))
    if summa <= 0:
        return

    old = doc.get_doc_before_save()
    if old is not None and flt(old.get("custom_oylik")) == summa:
        return  # oylik o'zgarmagan — boshqa maydon saqlangan

    # amaldagi eng oxirgi SSA allaqachon shu summa bo'lsa — takror yozmaymiz
    joriy = frappe.get_all(
        "Salary Structure Assignment",
        filters={"employee": doc.name, "docstatus": 1},
        fields=["base"],
        order_by="from_date desc",
        limit=1,
    )
    if joriy and flt(joriy[0].base) == summa:
        return

    _bonus_komponent_ta_minla()
    _struktura_ta_minla()

    from_date = getdate(nowdate())
    if doc.date_of_joining and getdate(doc.date_of_joining) > from_date:
        from_date = getdate(doc.date_of_joining)

    # yangi qiymat shu sanadan g'olib bo'lishi uchun shu (va undan keyingi)
    # from_date'li eski SSA'lar bekor qilinadi — tabel set_oylik bilan
    # (from_date = oy boshi) aralashganda eski yozuv "yashirib" qo'ymasin
    eski = None
    for r in frappe.get_all(
        "Salary Structure Assignment",
        filters={"employee": doc.name, "from_date": [">=", from_date], "docstatus": 1},
        pluck="name",
    ):
        s = frappe.get_doc("Salary Structure Assignment", r)
        eski = flt(s.base)
        s.flags.ignore_permissions = True
        s.cancel()

    company = doc.company or _kompaniya()
    ssa = frappe.get_doc({
        "doctype": "Salary Structure Assignment",
        "employee": doc.name,
        "salary_structure": STRUKTURA,
        "from_date": from_date,
        "company": company,
        "currency": _valyuta(company),
        "base": summa,
    })
    ssa.flags.ignore_permissions = True
    ssa.insert(ignore_permissions=True)
    ssa.submit()

    _jurnal(doc.name, doc.employee_name, f"{from_date.year}-{from_date.month:02d}",
            "Oylik summa (Employee'dan)",
            str(eski) if eski is not None else "", str(summa))
    frappe.msgprint(
        _("Oylik {0} so'm — {1} dan amal qiladi (Salary Structure Assignment yaratildi)").format(
            frappe.format_value(summa, {"fieldtype": "Currency"}), from_date
        ),
        alert=True, indicator="green",
    )


# ---------------------------------------------------------------- asosiy hisob

def _tabel_hisobla(yil, oy, hamma_kunlar=False):
    """Tabelning to'liq holatini hisoblaydi (get_tabel ham, oy yopish ham ishlatadi).

    hamma_kunlar=True — oyning barcha kunlari (yopishda backfill uchun),
    aks holda faqat bugungacha bo'lgan kunlar ko'rsatiladi.
    """
    yil, oy = cint(yil), cint(oy)
    bugun = getdate(nowdate())
    oy_boshi, oy_oxiri, kun_soni = _oy_chegara(yil, oy)

    if oy_boshi > bugun:
        frappe.throw(_("Kelajak oy uchun tabel ochilmaydi"))

    if hamma_kunlar or oy_oxiri <= bugun:
        korinadigan = kun_soni
    else:
        korinadigan = bugun.day

    kunlar = []
    yakshanbalar = set()
    for k in range(1, kun_soni + 1):
        if date(yil, oy, k).weekday() == 6:
            yakshanbalar.add(k)
    for k in range(1, korinadigan + 1):
        kunlar.append({"kun": k, "sana": str(date(yil, oy, k)), "yakshanba": k in yakshanbalar})

    ish_kunlari = kun_soni - len(yakshanbalar)

    # Faqat "Oylik tabelda" belgisi qo'yilgan xodimlar — Active'lar ko'p (180+),
    # tabelga esa faqat hozir real ishlayotganlar kiradi.
    # Ishdan KETGANLAR (status=Left + relieving_date) ketgan OYIGACHA ko'rinadi:
    # o'sha oyda ketgan kunigacha ishlagan — undan keyingi kunlar "—" bo'ladi,
    # keyingi oylardan esa butunlay chiqib ketadi (belgini olish ham shart emas).
    xodimlar = frappe.get_all(
        "Employee",
        filters={"custom_tabelda": 1, "date_of_joining": ["<=", oy_oxiri]},
        fields=["name", "employee_name", "designation", "custom_ish_kuni",
                "custom_tolov_turi", "custom_ish_haqi_kategoriya",
                "date_of_joining", "status", "relieving_date"],
        order_by="employee_name asc",
    )
    saralangan = []
    for x in xodimlar:
        ketgan = getdate(x.relieving_date) if x.relieving_date else None
        if x.status != "Active" and (not ketgan or ketgan < oy_boshi):
            continue                   # ketgan sanasi yo'q yoki bu oydan oldin ketgan
        if ketgan and ketgan < oy_boshi:
            continue                   # sana qo'yilgan, status hali almashmagan bo'lsa ham
        saralangan.append(x)
    xodimlar = saralangan
    emp_ids = [x.name for x in xodimlar]

    # Shu oy uchun qo'lda kiritilgan norma ish kunlari, oylik va jami summalar
    oy_ish_kuni = _oy_ish_kuni_map(yil, oy, emp_ids)
    oy_oylik = _oy_oylik_map(yil, oy, emp_ids)
    oy_jami = _oy_jami_map(yil, oy, emp_ids)
    oy_nalog = _oy_nalog_map(yil, oy, emp_ids)
    oy_pitaniya = _oy_pitaniya_map(yil, oy, emp_ids)
    oy_pitsiz = _oy_pitaniyasiz_map(yil, oy, emp_ids)
    oy_tt = _oy_tolov_turi_map(yil, oy, emp_ids)

    # Oylik (baza): avval SHU OYga qotirilgan "Tabel Oylik" yozuvi, bo'lmasa
    # OXIRGI OYda belgilangan oylik (eng yaqin oldingi oy pin'i) DEFAULT bo'lib
    # keladi (SSA undan keyinroq yozilgan bo'lsa — SSA); bo'lmasa Kassa taklifi
    base_map = {}
    if emp_ids:
        for r in frappe.get_all(
            "Salary Structure Assignment",
            filters={"employee": ["in", emp_ids], "docstatus": 1, "from_date": ["<=", oy_oxiri]},
            fields=["employee", "base", "from_date"],
            order_by="from_date asc",
        ):
            base_map[r.employee] = (flt(r.base), r.from_date)  # keyingi from_date ustun keladi
    oldingi_oylik = _oldingi_oylik_map(yil, oy, emp_ids)
    kassa_map = _kassa_taklif(emp_ids, oy_boshi)

    # Kunlik koeffitsientlar: Attendance
    davomat = {}
    if emp_ids:
        for r in frappe.get_all(
            "Attendance",
            filters={
                "employee": ["in", emp_ids],
                "docstatus": ["<", 2],
                "attendance_date": ["between", [oy_boshi, oy_oxiri]],
            },
            fields=["employee", "attendance_date", "custom_koef", "status", "docstatus"],
        ):
            koef = flt(r.custom_koef) if r.custom_koef is not None else STATUS_KOEF.get(r.status, 1.0)
            davomat[(r.employee, getdate(r.attendance_date).day)] = koef

    # Bonus/jarima: Additional Salary (Bonus — qo'shiladi, Jarima — ayriladi)
    bonus_map = {}
    if emp_ids:
        for r in frappe.get_all(
            "Additional Salary",
            filters={
                "employee": ["in", emp_ids],
                "docstatus": ["<", 2],
                "salary_component": ["in", [BONUS_KOMPONENT, JARIMA_KOMPONENT]],
                "payroll_date": ["between", [oy_boshi, oy_oxiri]],
            },
            fields=["employee", "amount", "salary_component"],
        ):
            qiymat = flt(r.amount) if r.salary_component == BONUS_KOMPONENT else -flt(r.amount)
            bonus_map[r.employee] = bonus_map.get(r.employee, 0) + qiymat

    qatorlar = []
    for x in xodimlar:
        kirgan = getdate(x.date_of_joining) if x.date_of_joining else None
        # To'lov turi OY KESIMIDA: shu/oldingi oyga qotirilgan yozuv ->
        # Employee maydoni. Xodim o'rtada soatbayga o'tgan bo'lsa, eski
        # oylari kunbay (to'liq stavka) holida ko'rinaveradi.
        tolov_turi = oy_tt.get(x.name) or (x.custom_tolov_turi or "").strip() or "Kunbay"
        soatbay = tolov_turi == "Soatbay"
        if x.name in oy_oylik:
            # shu oyga qotirilgan qiymat — boshqa oylar o'zgarsa ham o'zgarmaydi
            oylik = {"summa": oy_oylik[x.name], "manba": "oy"}
        else:
            # oxirgi oyda belgilangan oylik default; SSA undan yangi bo'lsa — SSA
            summa, manba = _oylik_default_tanla(
                oldingi_oylik.get(x.name), base_map.get(x.name))
            if manba:
                oylik = {"summa": summa, "manba": manba}
            elif x.name in kassa_map and not soatbay:
                # Kassa taklifi oylik summa — soatbayning SOAT NARXI sifatida yaroqsiz
                oylik = {"summa": kassa_map[x.name], "manba": "kassa"}
            else:
                oylik = {"summa": 0.0, "manba": "yoq"}

        ketgan = getdate(x.relieving_date) if x.relieving_date else None
        kun_qatori = []
        koef_yigindi = 0.0
        kelgan_kun = 0               # pitaniya uchun: ishlagan KUNLAR soni
        for kd in kunlar:
            k = kd["kun"]
            sana_k = date(yil, oy, k)
            if kirgan and sana_k < kirgan:
                kun_qatori.append({"koef": None, "holat": "kirmagan"})
                continue
            if ketgan and sana_k > ketgan:
                # ishdan ketgan kundan keyingi kunlar — xuddi kirishdan oldingidek "—"
                kun_qatori.append({"koef": None, "holat": "ketgan"})
                continue
            if (x.name, k) in davomat:
                koef = davomat[(x.name, k)]
                holat = "saqlangan"
            else:
                # yo'qlama belgilanmagan kun = kelmagan (zam direktor kelganlarni 1 qiladi)
                koef = 0.0
                holat = "default"
            koef_yigindi += koef
            if koef > 0:
                kelgan_kun += 1      # soatbayda ham: soati bor kun = kelgan kun
            kun_qatori.append({"koef": koef, "holat": holat})

        bonus = bonus_map.get(x.name, 0.0)
        if soatbay:
            # Soatbay: kataklarda SOATLAR, shartnoma summasi = SOAT NARXI,
            # jami = soat narxi * ishlagan soatlar. Norma ish kuni qatnashmaydi.
            ish_kuni, ik_manba = 0, "soat"
            kunlik_narx = flt(oylik["summa"])          # bu yerda: 1 soat narxi
        else:
            # Kunbay: kunlik narx xodimning SHU OYDAGI norma ish kuniga bo'linadi:
            # oy uchun kiritilgani -> xodimning doimiy normasi -> default
            if x.name in oy_ish_kuni:
                ish_kuni, ik_manba = oy_ish_kuni[x.name], "oy"
            elif cint(x.custom_ish_kuni):
                ish_kuni, ik_manba = cint(x.custom_ish_kuni), "xodim"
            else:
                ish_kuni, ik_manba = _default_ish_kuni(x.designation), "default"
            kunlik_narx = (oylik["summa"] / ish_kuni) if ish_kuni else 0.0
        # Hisoblangan ish haqi — ming so'mga pastga yaxlitlanadi;
        # qo'lda kiritilgan jami bo'lsa — o'sha ustun keladi (bonus ham ichida)
        hisob_avto = _jami_yaxlitla(kunlik_narx * koef_yigindi + bonus)
        if x.name in oy_jami:
            hisob, hisob_manba = oy_jami[x.name], "qolda"
        else:
            hisob, hisob_manba = hisob_avto, "avto"

        # Ushlovlar: nalog (faqat qo'lda) va pitaniya (kelgan kun x narx,
        # qo'lda override qilinishi mumkin) — yaxlitlashdan KEYIN ayriladi.
        # "Pitaniyasiz" belgisi qo'yilgan xodimda pitaniya DOIM 0 — avto ham,
        # qo'lda ham hisoblanmaydi/yozilmaydi.
        nalog = flt(oy_nalog.get(x.name, 0.0))
        pitaniyasiz = cint(oy_pitsiz.get(x.name, 0))
        pitaniya_avto = 0.0 if pitaniyasiz else flt(kelgan_kun * PITANIYA_KUNLIK)
        if pitaniyasiz:
            pitaniya, pitaniya_manba = 0.0, "yoq"
        elif x.name in oy_pitaniya:
            pitaniya, pitaniya_manba = flt(oy_pitaniya[x.name]), "qolda"
        else:
            pitaniya, pitaniya_manba = pitaniya_avto, "avto"
        ushlov = nalog + pitaniya
        jami = max(0.0, hisob - ushlov)
        jami_manba = hisob_manba
        jami_avto = max(0.0, hisob_avto - ushlov)

        qatorlar.append({
            "xodim": x.name,
            "ismi": x.employee_name,
            "lavozim": x.designation or "",
            # filtr/nachisleniya bilan BIR XIL qoida: aniq tanlov -> lavozimdan taxmin
            "kategoriya": _ish_haqi_kategoriya(
                x.custom_ish_haqi_kategoriya, x.designation, tolov_turi),
            "tolov_turi": "soat" if soatbay else "kun",
            "ish_kuni": ish_kuni,
            "ish_kuni_manba": ik_manba,
            "kirgan_sana": str(kirgan) if kirgan else None,
            "ketgan_sana": str(ketgan) if ketgan else None,
            "oylik": oylik,
            "kunlar": kun_qatori,
            "koef_yigindi": koef_yigindi,
            "kunlik_narx": kunlik_narx,
            "bonus": bonus,
            "kelgan_kun": kelgan_kun,
            "nalog": nalog,
            "pitaniya": pitaniya,
            "pitaniya_avto": pitaniya_avto,
            "pitaniya_manba": pitaniya_manba,
            "pitaniya_kunlik": PITANIYA_KUNLIK,
            "pitaniyasiz": pitaniyasiz,
            "hisob": hisob,
            "hisob_avto": hisob_avto,
            "jami": jami,
            "jami_avto": jami_avto,
            "jami_manba": jami_manba,
        })

    return {
        "yil": yil,
        "oy": oy,
        "oy_nomi": OY_NOMLARI[oy],
        "bugun": str(bugun),
        "kun_soni": kun_soni,
        "ish_kunlari": ish_kunlari,
        "kunlar": kunlar,
        "qatorlar": qatorlar,
        "jami_oylik": sum(q["jami"] for q in qatorlar),
        "jami_bonus": sum(q["bonus"] for q in qatorlar),
        "jami_nalog": sum(q["nalog"] for q in qatorlar),
        "jami_pitaniya": sum(q["pitaniya"] for q in qatorlar),
        "pitaniya_kunlik": PITANIYA_KUNLIK,
    }


# ---------------------------------------------------------------- whitelisted

@frappe.whitelist()
def get_tabel(yil=None, oy=None):
    _rol_tekshir()                     # o'qish — investor ham ko'radi
    bugun = getdate(nowdate())
    yil = cint(yil) or bugun.year
    oy = cint(oy) or bugun.month

    natija = _tabel_hisobla(yil, oy)
    tabel = _tabel_doc(yil, oy)
    oy_oxiri = _oy_chegara(yil, oy)[1]

    ruxsat = _tahrir_maydonlari()      # investor kabi faqat-o'qish rollarida bo'sh
    tahrir = bool(ruxsat)
    natija["holat"] = tabel.holat
    natija["faqat_oqish"] = not tahrir
    natija["tahrir_mumkin"] = tahrir and tabel.holat == "Ochiq"
    # qaysi ustunlar tahrirlanadi (JS kliklarni shu bo'yicha yoqadi/o'chiradi)
    natija["tahrir_maydonlar"] = sorted(ruxsat)
    natija["qisman_tahrir"] = tahrir and ruxsat != set(MAYDONLAR)
    natija["yopish_mumkin"] = ("oy_yopish" in ruxsat) and tabel.holat == "Ochiq" and bugun >= oy_oxiri
    natija["ochish_mumkin"] = ("oy_yopish" in ruxsat) and tabel.holat == "Yopiq"
    return natija


@frappe.whitelist()
def set_koef(xodim, sana, koef):
    """Bitta kun katakchasini o'zgartirish -> Attendance yoziladi."""
    _tahrir_tekshir("koef")
    sana = getdate(sana)
    koef = flt(koef)
    if sana > getdate(nowdate()):
        frappe.throw(_("Kelajak kunga yozib bo'lmaydi"))
    _ochiq_tekshir(sana.year, sana.month)

    emp = frappe.db.get_value(
        "Employee", xodim,
        ["name", "employee_name", "company", "date_of_joining", "relieving_date",
         "custom_tolov_turi"], as_dict=True
    )
    if not emp:
        frappe.throw(_("Xodim topilmadi"))

    # Kunbay: faqat 0/1 (keldi/kelmadi). Soatbay: kunlik ishlagan SOATLARI (0-24).
    # Tur OY KESIMIDA olinadi — o'rtada soatbayga o'tgan xodimning eski
    # oylari kunbay qoidasida qolaveradi
    if _oy_tolov_turi(xodim, sana.year, sana.month, emp.custom_tolov_turi) == "Soatbay":
        if koef < 0 or koef > 24:
            frappe.throw(_("Soat 0 dan 24 gacha bo'lishi kerak"))
    elif koef not in (0.0, 1.0):
        frappe.throw(_("Faqat 0 (kelmadi) yoki 1 (keldi) kiritiladi"))
    if emp.date_of_joining and sana < getdate(emp.date_of_joining):
        frappe.throw(_("Xodim {0} da ishga kirgan — undan oldingi kunga yozib bo'lmaydi").format(emp.date_of_joining))
    if emp.relieving_date and sana > getdate(emp.relieving_date):
        frappe.throw(_("Xodim {0} da ishdan ketgan — undan keyingi kunga yozib bo'lmaydi").format(emp.relieving_date))

    status = "Present" if koef else "Absent"

    mavjud = frappe.get_all(
        "Attendance",
        filters={"employee": xodim, "attendance_date": sana, "docstatus": ["<", 2]},
        fields=["name", "docstatus", "custom_koef", "status"],
        limit=1,
    )
    eski = None
    if mavjud:
        eski_r = mavjud[0]
        eski = flt(eski_r.custom_koef) if eski_r.custom_koef is not None else STATUS_KOEF.get(eski_r.status)
        doc = frappe.get_doc("Attendance", eski_r.name)
        doc.flags.ignore_permissions = True
        if doc.docstatus == 1:
            # yopilib qayta ochilgan oy — eskisi bekor qilinib yangisi yoziladi
            doc.cancel()
            mavjud = None
        else:
            doc.status = status
            doc.custom_koef = koef
            doc.save(ignore_permissions=True)

    if not mavjud:
        doc = frappe.get_doc({
            "doctype": "Attendance",
            "naming_series": "HR-ATT-.YYYY.-",
            "employee": xodim,
            "attendance_date": sana,
            "status": status,
            "custom_koef": koef,
            "company": emp.company or _kompaniya(),
        })
        doc.flags.ignore_permissions = True
        doc.insert(ignore_permissions=True)

    _jurnal(xodim, emp.employee_name, f"{sana.year}-{sana.month:02d}", "Kun koeffitsienti",
            "default" if eski is None else str(eski), str(koef), sana=sana)
    return {"ok": True, "koef": koef}


@frappe.whitelist()
def set_oylik(xodim, yil, oy, summa):
    """Kelishilgan oylikni SHU OYDAN BOSHLAB o'rnatish -> "Tabel Oylik" (+ SSA).

    Qoida (to'lov turi/pitaniyasiz bilan bir xil — oldinga meros):
      * qiymat "Tabel Oylik" yozuvi bilan OYga qotiriladi;
      * KEYINGI oylar (o'zi alohida o'zgartirilmaguncha) shu qiymatni
        DEFAULT sifatida meros qiladi — noyabrda kelishilgan oylik
        dekabrga, dekabrda o'zgartirilsa yanvarga o'tadi;
      * O'TGAN oylar o'zgarmaydi: meros faqat ORQAGA qaraydi (har oy o'z
        yozuvini yoki undan OLDINGI eng yaqin yozuvni oladi), yopilgan oy
        esa yopilishda qotirilgan;
      * Employee.custom_oylik'da doim OXIRGI KELISHILGAN oylik saqlanadi
        (eng so'nggi tabel oyining amaldagi qiymati);
      * SSA ham oy boshidan yoziladi (HRMS/payroll mosligi uchun), lekin
        faqat SHU OY ichidagi eski SSA'lar bekor qilinadi — keyingi
        oylarning SSA'lariga tegilmaydi."""
    _tahrir_tekshir("oylik")
    yil, oy = cint(yil), cint(oy)
    summa = flt(summa)
    if summa < 0:
        frappe.throw(_("Oylik manfiy bo'lmaydi"))
    _ochiq_tekshir(yil, oy)
    oy_boshi, oy_oxiri, _kun = _oy_chegara(yil, oy)

    emp = frappe.db.get_value(
        "Employee", xodim, ["name", "employee_name", "company", "date_of_joining"], as_dict=True
    )
    if not emp:
        frappe.throw(_("Xodim topilmadi"))

    _bonus_komponent_ta_minla()
    _struktura_ta_minla()

    # 1) Qiymatni shu OYga qotirish. Keyingi (o'z yozuvisiz) oylar buni
    # DEFAULT sifatida meros qiladi — ataylab muzlatilmaydi; o'tgan oylarga
    # esa ta'sir yo'q (meros faqat orqaga qaraydi, yopilganlari qotirilgan)
    eski = _oy_amaldagi_oylik(xodim, yil, oy)
    _oy_oylik_yoz(xodim, yil, oy, summa)

    # 2) SSA (HRMS/payroll o'qiydi): from_date xodim kirgan kunidan oldin bo'lolmaydi
    from_date = oy_boshi
    if emp.date_of_joining and getdate(emp.date_of_joining) > oy_boshi:
        from_date = getdate(emp.date_of_joining)

    # faqat SHU OY ichidagi eski SSA'lar bekor qilinadi (Employee hook'i yozgani
    # ham shu oyda bo'lsa) — keyingi oylarning SSA'lari o'z joyida qoladi
    for r in frappe.get_all(
        "Salary Structure Assignment",
        filters={"employee": xodim, "docstatus": 1,
                 "from_date": ["between", [from_date, oy_oxiri]]},
        pluck="name",
    ):
        doc = frappe.get_doc("Salary Structure Assignment", r)
        doc.flags.ignore_permissions = True
        doc.cancel()

    company = emp.company or _kompaniya()
    doc = frappe.get_doc({
        "doctype": "Salary Structure Assignment",
        "employee": xodim,
        "salary_structure": STRUKTURA,
        "from_date": from_date,
        "company": company,
        "currency": _valyuta(company),
        "base": summa,
    })
    doc.flags.ignore_permissions = True
    doc.insert(ignore_permissions=True)
    doc.submit()

    # Employee.custom_oylik — doim OXIRGI KELISHILGAN oylik: eng so'nggi
    # tabel oyining amaldagi qiymati. Eski oy tahrirlansa-yu keyingi oy o'z
    # qiymatiga ega bo'lsa — o'sha (eng so'nggi kelishuv) saqlanib qoladi;
    # keyingi oy merosda bo'lsa — yangi qiymat unga ham o'tgani uchun
    # Employee ham yangilanadi
    oxirgi = _oxirgi_tabel_oyi() or (yil, oy)
    if oxirgi <= (yil, oy):
        _oylik_maydon_yoz(xodim, summa)
    else:
        joriy = _oy_amaldagi_oylik(xodim, oxirgi[0], oxirgi[1])
        if joriy is not None:
            _oylik_maydon_yoz(xodim, joriy)

    _jurnal(xodim, emp.employee_name, f"{yil}-{oy:02d}", "Oylik summa",
            str(eski) if eski is not None else "", str(summa))
    return {"ok": True, "summa": summa}


@frappe.whitelist()
def set_tolov_turi(xodim, yil, oy, turi):
    """To'lov turini (Kunbay/Soatbay) SHU OYDAN BOSHLAB o'zgartirish.

    O'tish oyga qotiriladi ("Tabel Tolov Turi"):
      * OLDINGI ochilgan oylar avval amaldagi turida MUZLATILADI — xodim
        o'tgan oylarda to'liq stavkada (kunbay) ishlagani o'z holicha
        ko'rinib turadi, hech narsa qayta talqin qilinmaydi;
      * shu va KEYINGI (o'z yozuvisiz) oylar yangi turda davom etadi;
      * eng so'nggi tabel oyi tahrirlanganda Employee.custom_tolov_turi ham
        sinxronlanadi (yoqlama sahifasi va kadrlar kartochkasi mos bo'lsin).

    DIQQAT: soatbayga o'tganda "Oylik" katagidagi summa endi SOAT NARXI
    ma'nosini oladi — yangi qiymatni set_oylik bilan alohida kiritish kerak
    (UI dialogi ikkalasini birga so'raydi)."""
    _tahrir_tekshir("oylik")
    yil, oy = cint(yil), cint(oy)
    turi = (turi or "").strip()
    if turi not in TOLOV_TURLARI:
        frappe.throw(_("To'lov turi faqat Kunbay yoki Soatbay bo'ladi"))
    _ochiq_tekshir(yil, oy)
    _oy_chegara(yil, oy)   # yil/oy validatsiyasi

    emp = frappe.db.get_value(
        "Employee", xodim, ["name", "employee_name", "custom_tolov_turi"], as_dict=True
    )
    if not emp:
        frappe.throw(_("Xodim topilmadi"))

    eski = _oy_tolov_turi(xodim, yil, oy, emp.custom_tolov_turi)

    # 1) Oldingi ochilgan oylarni amaldagi turida muzlatish (tarix o'zgarmasin)
    _oldingi_oylarni_tt_muzlat(xodim, yil, oy, emp.custom_tolov_turi)

    # 2) Yangi turni shu OYga qotirish — keyingi oylarga default bo'lib o'tadi
    _tt_yoz(xodim, yil, oy, turi)

    # 3) Employee maydonida doim ENG SO'NGGI oyning amaldagi turi saqlanadi
    # (db.set_value — Employee hook'lari qayta ishga tushmaydi)
    oxirgi = _oxirgi_tabel_oyi() or (yil, oy)
    joriy_turi = turi if oxirgi <= (yil, oy) else _oy_tolov_turi(
        xodim, oxirgi[0], oxirgi[1], emp.custom_tolov_turi)
    frappe.db.set_value("Employee", xodim, "custom_tolov_turi", joriy_turi,
                        update_modified=False)

    if eski != turi:
        _jurnal(xodim, emp.employee_name, f"{yil}-{oy:02d}", "To'lov turi", eski, turi)
    return {"ok": True, "turi": turi}


def employee_tolov_turi(doc, method=None):
    """Employee on_update hook: kartochkada custom_tolov_turi o'zgartirilsa —
    o'zgarish FAQAT JORIY OYdan boshlab amal qiladi. Oldingi ochilgan oylar
    avvalgi turida muzlatiladi (xodim to'liq stavkada ishlagan oylari
    o'zgarmaydi), joriy oyga yangi tur qotiriladi."""
    old = doc.get_doc_before_save()
    if old is None:
        return   # yangi xodim — tarix yo'q
    yangi = (doc.get("custom_tolov_turi") or "").strip() or "Kunbay"
    eski = (old.get("custom_tolov_turi") or "").strip() or "Kunbay"
    if yangi == eski:
        return
    bugun = getdate(nowdate())
    _oldingi_oylarni_tt_muzlat(doc.name, bugun.year, bugun.month, eski)
    _tt_yoz(doc.name, bugun.year, bugun.month, yangi)
    _jurnal(doc.name, doc.employee_name, f"{bugun.year}-{bugun.month:02d}",
            "To'lov turi (Employee'dan)", eski, yangi)
    frappe.msgprint(
        _("To'lov turi {0} — {1} {2} oyidan boshlab amal qiladi (oldingi oylar o'zgarmaydi)")
        .format(yangi, OY_NOMLARI[bugun.month], bugun.year),
        alert=True, indicator="green",
    )


@frappe.whitelist()
def set_ish_kuni(xodim, yil, oy, kun):
    """Xodimning norma ish kunini FAQAT SHU OY uchun o'rnatish -> "Tabel Ish Kuni".

    Har oyning normasi har xil bo'lishi mumkin (sentabr 26, avgust 5 ...),
    shuning uchun qiymat oyga biriktiriladi. Yozuv bo'lmagan oylarda xodimning
    doimiy normasi (Employee.custom_ish_kuni) yoki default (21/26) amal qiladi."""
    _tahrir_tekshir("ish_kuni")
    yil, oy = cint(yil), cint(oy)
    kun = cint(kun)
    if not (1 <= kun <= 31):
        frappe.throw(_("Ish kuni 1 dan 31 gacha bo'lishi kerak"))
    _ochiq_tekshir(yil, oy)

    emp = frappe.db.get_value(
        "Employee", xodim,
        ["name", "employee_name", "designation", "custom_ish_kuni"], as_dict=True,
    )
    if not emp:
        frappe.throw(_("Xodim topilmadi"))

    mavjud = frappe.db.get_value(
        "Tabel Ish Kuni", {"xodim": xodim, "yil": yil, "oy": oy}, ["name", "kun"], as_dict=True
    )
    if mavjud:
        eski = cint(mavjud.kun)
        frappe.db.set_value("Tabel Ish Kuni", mavjud.name, "kun", kun)
    else:
        eski = cint(emp.custom_ish_kuni) or _default_ish_kuni(emp.designation)
        doc = frappe.get_doc({
            "doctype": "Tabel Ish Kuni",
            "xodim": xodim, "yil": yil, "oy": oy, "kun": kun,
        })
        doc.insert(ignore_permissions=True)

    _jurnal(xodim, emp.employee_name, f"{yil}-{oy:02d}", "Ish kuni (oy)",
            str(eski), str(kun))
    return {"ok": True, "kun": kun}


@frappe.whitelist()
def set_bonus(xodim, yil, oy, summa):
    """Oy oxiridagi bonus/jarima -> Additional Salary (qoralama).

    Musbat summa — Bonus (Earning), MANFIY summa — JARIMA: HRMS manfiy
    Additional Salary'ga yo'l qo'ymagani uchun "Jarima" (Deduction)
    komponentida musbat summa sifatida saqlanadi; tabel hisobida esa
    ayirib hisoblanadi. 0 — bonus/jarima olib tashlanadi."""
    _tahrir_tekshir("bonus")
    yil, oy = cint(yil), cint(oy)
    summa = flt(summa)
    _ochiq_tekshir(yil, oy)
    oy_boshi, oy_oxiri, _kun = _oy_chegara(yil, oy)

    emp = frappe.db.get_value(
        "Employee", xodim,
        ["name", "employee_name", "company", "date_of_joining"], as_dict=True,
    )
    if not emp:
        frappe.throw(_("Xodim topilmadi"))

    _bonus_komponent_ta_minla()
    _struktura_ta_minla()

    # HRMS Additional Salary xodimda SSA bo'lishini talab qiladi — yo'q bo'lsa,
    # tabelda ko'rinib turgan qiymat (Kassa taklifi yoki 0) bilan yaratib qo'yamiz
    if not frappe.db.exists(
        "Salary Structure Assignment", {"employee": xodim, "docstatus": 1}
    ):
        from_date = oy_boshi
        if emp.date_of_joining and getdate(emp.date_of_joining) > oy_boshi:
            from_date = getdate(emp.date_of_joining)
        company = emp.company or _kompaniya()
        taklif = _kassa_taklif([xodim], oy_boshi).get(xodim, 0.0)
        ssa = frappe.get_doc({
            "doctype": "Salary Structure Assignment",
            "employee": xodim,
            "salary_structure": STRUKTURA,
            "from_date": from_date,
            "company": company,
            "currency": _valyuta(company),
            "base": flt(taklif),
        })
        ssa.flags.ignore_permissions = True
        ssa.insert(ignore_permissions=True)
        ssa.submit()
        _oylik_maydon_yoz(xodim, flt(taklif))

    mavjud = frappe.get_all(
        "Additional Salary",
        filters={
            "employee": xodim,
            "salary_component": ["in", [BONUS_KOMPONENT, JARIMA_KOMPONENT]],
            "payroll_date": ["between", [oy_boshi, oy_oxiri]],
            "docstatus": ["<", 2],
        },
        fields=["name", "docstatus", "amount", "salary_component"],
    )
    # eski qiymat tabel ko'rinishida: bonus musbat, jarima manfiy
    eski = sum(
        flt(r.amount) if r.salary_component == BONUS_KOMPONENT else -flt(r.amount)
        for r in mavjud
    ) if mavjud else None

    for r in mavjud:
        doc = frappe.get_doc("Additional Salary", r.name)
        doc.flags.ignore_permissions = True
        if doc.docstatus == 1:
            doc.cancel()
        else:
            frappe.delete_doc("Additional Salary", r.name, ignore_permissions=True, force=True)

    if summa != 0:
        company = emp.company or _kompaniya()
        doc = frappe.get_doc({
            "doctype": "Additional Salary",
            "employee": xodim,
            "company": company,
            # manfiy — jarima: Deduction komponenti, summa musbat saqlanadi
            "salary_component": BONUS_KOMPONENT if summa > 0 else JARIMA_KOMPONENT,
            "currency": _valyuta(company),
            "amount": abs(summa),
            "payroll_date": oy_oxiri,
            # Bonus/Jarima "Target Oylik" strukturasiga kirmaydi — u ustidan
            # yozish emas, QO'SHIMCHA qator; aks holda HRMS xato beradi
            "overwrite_salary_structure_amount": 0,
        })
        doc.flags.ignore_permissions = True
        doc.insert(ignore_permissions=True)

    _jurnal(xodim, emp.employee_name, f"{yil}-{oy:02d}",
            "Bonus" if summa >= 0 else "Jarima",
            str(eski) if eski is not None else "", str(summa))
    return {"ok": True, "summa": summa}


@frappe.whitelist()
def set_jami(xodim, yil, oy, summa):
    """Yakuniy JAMI oylikni qo'lda o'rnatish (FAQAT shu oy uchun) -> "Tabel Jami".

    Qo'lda kiritilgan summa avtomatik hisob o'rnini bosadi (bonus ham ichida
    hisoblanadi) — bu HISOBLANGAN (brutto) summa: ustidan nalog va pitaniya
    ushlovlari baribir ayriladi. 0 yoki bo'sh kiritilsa — qo'lda qiymat
    O'CHIRILADI va avtomatik hisobga qaytadi."""
    _tahrir_tekshir("jami")
    yil, oy = cint(yil), cint(oy)
    summa = flt(summa)
    if summa < 0:
        frappe.throw(_("Summa manfiy bo'lmaydi"))
    _ochiq_tekshir(yil, oy)

    emp = frappe.db.get_value("Employee", xodim, ["name", "employee_name"], as_dict=True)
    if not emp:
        frappe.throw(_("Xodim topilmadi"))

    mavjud = frappe.db.get_value(
        "Tabel Jami", {"xodim": xodim, "yil": yil, "oy": oy}, ["name", "summa"], as_dict=True
    )
    eski = flt(mavjud.summa) if mavjud else None

    if summa == 0:
        # qo'lda qiymatni olib tashlash — avtomatik hisobga qaytadi
        if mavjud:
            frappe.delete_doc("Tabel Jami", mavjud.name, ignore_permissions=True, force=True)
            _jurnal(xodim, emp.employee_name, f"{yil}-{oy:02d}", "Jami (qo'lda)",
                    str(eski), "avto hisobga qaytarildi")
        return {"ok": True, "summa": 0, "avto": True}

    if mavjud:
        frappe.db.set_value("Tabel Jami", mavjud.name, "summa", summa)
    else:
        frappe.get_doc({
            "doctype": "Tabel Jami",
            "xodim": xodim, "yil": yil, "oy": oy, "summa": summa,
        }).insert(ignore_permissions=True)

    _jurnal(xodim, emp.employee_name, f"{yil}-{oy:02d}", "Jami (qo'lda)",
            str(eski) if eski is not None else "avto", str(summa))
    return {"ok": True, "summa": summa}


def _oy_yozuv_set(doctype, xodim, yil, oy, summa, maydon, ochir_nol=True):
    """Oyga bog'langan bitta summa yozuvini (Tabel Nalog / Tabel Pitaniya)
    o'rnatish/o'chirish. ochir_nol=True bo'lsa 0 — yozuvni O'CHIRADI.
    Qaytadi: (eski qiymat yoki None, yangi holat matni)."""
    _tahrir_tekshir(maydon.lower())
    yil, oy = cint(yil), cint(oy)
    summa = flt(summa)
    if summa < 0:
        frappe.throw(_("Summa manfiy bo'lmaydi"))
    _ochiq_tekshir(yil, oy)

    emp = frappe.db.get_value("Employee", xodim, ["name", "employee_name"], as_dict=True)
    if not emp:
        frappe.throw(_("Xodim topilmadi"))

    mavjud = frappe.db.get_value(
        doctype, {"xodim": xodim, "yil": yil, "oy": oy}, ["name", "summa"], as_dict=True
    )
    eski = flt(mavjud.summa) if mavjud else None

    if ochir_nol and summa == 0:
        if mavjud:
            frappe.delete_doc(doctype, mavjud.name, ignore_permissions=True, force=True)
        yangi_matn = "o'chirildi"
    elif mavjud:
        frappe.db.set_value(doctype, mavjud.name, "summa", summa)
        yangi_matn = str(summa)
    else:
        frappe.get_doc({
            "doctype": doctype,
            "xodim": xodim, "yil": yil, "oy": oy, "summa": summa,
        }).insert(ignore_permissions=True)
        yangi_matn = str(summa)

    _jurnal(xodim, emp.employee_name, f"{yil}-{oy:02d}", maydon,
            str(eski) if eski is not None else "", yangi_matn)
    return eski, yangi_matn


@frappe.whitelist()
def set_nalog(xodim, yil, oy, summa):
    """Nalog (soliq) summasini QO'LDA o'rnatish — FAQAT shu oy uchun.
    Jamidan ayriladi. 0 kiritilsa yozuv o'chadi (nalog yo'q)."""
    _oy_yozuv_set("Tabel Nalog", xodim, yil, oy, summa, "Nalog")
    return {"ok": True, "summa": flt(summa)}


@frappe.whitelist()
def set_pitaniya(xodim, yil, oy, summa=0, avto=0):
    """Pitaniya (ovqat) ushlovini qo'lda o'rnatish — FAQAT shu oy uchun.

    Odatda avtomatik: kelgan kun x PITANIYA_KUNLIK. Shu endpoint bilan
    ustidan yozib qo'yish mumkin (0 ham haqiqiy qiymat — "ushlanmaydi").
    avto=1 bo'lsa qo'lda qiymat O'CHIRILADI va avtomatik hisobga qaytadi."""
    if _pitaniyasizmi(xodim, cint(yil), cint(oy)):
        frappe.throw(_("Bu xodimga shu oyda «pitaniyasiz» belgisi qo'yilgan — "
                       "pitaniya yozib bo'lmaydi. Avval Ish kuni ustunidagi "
                       "belgini olib tashlang."))
    if cint(avto):
        _oy_yozuv_set("Tabel Pitaniya", xodim, yil, oy, 0, "Pitaniya", ochir_nol=True)
        return {"ok": True, "avto": True}
    # 0 ham saqlanadi — "bu oyda pitaniya ushlanmaydi" degani
    _oy_yozuv_set("Tabel Pitaniya", xodim, yil, oy, summa, "Pitaniya", ochir_nol=False)
    return {"ok": True, "summa": flt(summa)}


@frappe.whitelist()
def set_pitaniyasiz(xodim, yil, oy, holat):
    """"Pitaniyasiz" belgisi — FAQAT shu oy uchun yoziladi.

    Belgilangan xodimga pitaniya avto 0 bo'ladi va qo'lda ham yozilmaydi.
    O'z yozuvi bo'lmagan KEYINGI oylarga shu holat DEFAULT bo'lib o'tadi
    (har oyda mustaqil o'zgartirsa bo'ladi — oldingi oylar o'zgarmaydi)."""
    _tahrir_tekshir("pitaniya")
    yil, oy = cint(yil), cint(oy)
    holat = 1 if cint(holat) else 0
    _ochiq_tekshir(yil, oy)
    emp = frappe.db.get_value("Employee", xodim, ["name", "employee_name"], as_dict=True)
    if not emp:
        frappe.throw(_("Xodim topilmadi"))

    eski = 1 if _pitaniyasizmi(xodim, yil, oy) else 0
    mavjud = frappe.db.get_value(
        "Tabel Pitaniyasiz", {"xodim": xodim, "yil": yil, "oy": oy}, "name")
    if mavjud:
        frappe.db.set_value("Tabel Pitaniyasiz", mavjud, "holat", holat)
    else:
        frappe.get_doc({
            "doctype": "Tabel Pitaniyasiz",
            "xodim": xodim, "yil": yil, "oy": oy, "holat": holat,
        }).insert(ignore_permissions=True)

    if holat:
        # belgisi qo'yildi — shu oyning qo'lda pitaniya override'i ham o'chadi
        nom = frappe.db.get_value("Tabel Pitaniya", {"xodim": xodim, "yil": yil, "oy": oy})
        if nom:
            frappe.delete_doc("Tabel Pitaniya", nom, ignore_permissions=True, force=True)

    _jurnal(xodim, emp.employee_name, f"{yil}-{oy:02d}", "Pitaniyasiz",
            "ha" if eski else "yo'q", "ha" if holat else "yo'q")
    return {"ok": True, "holat": holat}


# ---------------------------------------------------------------- avto-nachisleniya

# Ish haqi kategoriyalari — xodimlar ro'yxati (Excel registri) varaqlari
# bilan bir xil 6 ta. Xarajat hisobi mapping'i: O'QITUVCHI va TUTOR oyligi
# sebestoimost hisobiga (P&L TANNARXI — Себестоимость), qolgan 4 kategoriya
# "Ish haqi — admin xodimlar" (operatsion xarajat) hisobiga tushadi.
ISH_HAQI_KATEGORIYALARI = ("Admin oylik", "O'qituvchi", "Tutor", "Oshxona",
                           "Texnik xodimlar", "Qorovullash xizmati")
KATEGORIYA_HISOB_TURI = {
    "Admin oylik": "admin",
    "O'qituvchi": "sebest",
    "Tutor": "sebest",
    "Oshxona": "admin",
    "Texnik xodimlar": "admin",
    "Qorovullash xizmati": "admin",
    # eski qiymat (ma'lumot hali yangilanmagan bo'lsa) — avvalgidek sebest
    "Xodimlar": "sebest",
}

# Lavozimdan kategoriya taxmini (Employee.custom_ish_haqi_kategoriya bo'sh
# bo'lsa). Istisnolar Employee'dagi maydonda aniq belgilanadi.
TUTOR_KALITLARI = ("tutor", "tyutor")
TEXNIK_KALITLARI = ("tozalik", "komendant", "supuruvchi", "farrosh",
                    "bog'bon", "bogbon", "bog`bon", "tarmoq",
                    "santexnik", "elektrik")
QOROVUL_KALITLARI = ("qo'riqchi", "qoriqchi", "qo`riqchi", "qo’riqchi",
                     "qorovul", "soqchi")
OQITUVCHI_KALITLARI = ("teacher", "techer", "o'qituvchi", "oqituvchi", "o‘qituvchi",
                       "o’qituvchi", "assistant", "assistent", "pre school",
                       "preschool", "primary", "mental", "mathematic",
                       "matematika", "math", "science", "biology", "physics",
                       "history", "tarix", "geograf", "geography",
                       "chess", "ethics", "musiqa", "music",
                       "uzbek language", "uzbek tili", "english", "russian",
                       "rus tili", "chinese", "chines",
                       "informatika", "informatics", "it teacher",
                       "robotics", "ai teacher", "sat ", "sat/",
                       "karate", "murabbiy", "economics", "chemistry",
                       "kimyo", "personal development", "global perspective",
                       "biznes", "business", "gimnastika", "p.e.")


def _ish_haqi_kategoriya(tanlov, lavozim, tolov_turi=None):
    """Xodimning ish haqi kategoriyasi: avval Employee'dagi aniq tanlov,
    bo'sh bo'lsa lavozim va to'lov turidan taxmin."""
    t = (tanlov or "").strip()
    if t in ISH_HAQI_KATEGORIYALARI:
        return t
    if t == "Xodimlar":
        # eski kategoriya: lavozimdan yangi 6 talikka ajratamiz
        t = ""
    l = (lavozim or "").lower()
    if "oshpaz" in l or "oshxona" in l or "salat" in l:
        return "Oshxona"
    if any(k in l for k in TUTOR_KALITLARI):
        return "Tutor"
    if any(k in l for k in QOROVUL_KALITLARI):
        return "Qorovullash xizmati"
    if any(k in l for k in TEXNIK_KALITLARI):
        return "Texnik xodimlar"
    if (tolov_turi or "").strip() == "Soatbay" or any(k in l for k in OQITUVCHI_KALITLARI):
        return "O'qituvchi"
    return "Admin oylik"


def set_ish_haqi_kategoriya(doc, method=None):
    """Employee doc_events(validate) hook: ish haqi kategoriyasi bo'sh bo'lsa,
    lavozimdan (va to'lov turidan) avtomat to'ldiradi. Qo'lda tanlangan qiymat
    o'zgartirilmaydi — shuning uchun istisnolarni (masalan Admin oylik bo'lgan
    oshxona yordamchisi) qo'lda belgilab qo'yish mumkin."""
    if (doc.get("custom_ish_haqi_kategoriya") or "").strip():
        return
    if not (doc.get("designation") or "").strip():
        return
    doc.custom_ish_haqi_kategoriya = _ish_haqi_kategoriya(
        None, doc.get("designation"), doc.get("custom_tolov_turi"))


def _ish_haqi_hisoblari(company):
    """Ikkala ish haqi xarajat hisobi: {"admin": ..., "sebest": ...}.
    Hisob nomi bo'yicha topiladi (CoA'dagi mavjud hisoblar)."""
    admin = frappe.db.get_value(
        "Account", {"company": company, "is_group": 0, "root_type": "Expense",
                    "name": ["like", "Ish haqi%admin%"]})
    sebest = frappe.db.get_value(
        "Account", {"company": company, "is_group": 0, "root_type": "Expense",
                    "name": ["like", "Ish haqi%sebest%"]})
    if not (admin and sebest):
        frappe.throw(_("Ish haqi xarajat hisoblari topilmadi (admin/sebestoimost) — "
                       "CoA'da 'Ish haqi — ...' hisoblarini tekshiring"))
    return {"admin": admin, "sebest": sebest}


def _nachisleniya_je_yarat(yil, oy, natija):
    """Oy yopilganda tabel JAMI'lari bo'yicha QORALAMA nachisleniya JE.

    Tuzilishi buxgalterning qo'lda yozadigan oylik JE'si bilan bir xil
    (masalan ACC-JV-2026-00411): kredit — har xodimga alohida qator, UZS
    payable hisobi (kurs bilan); debet — ikkita xarajat hisobi (kompaniya
    valyutasida): Учебный -> sebestoimost, Офис -> admin.

    JE QORALAMA holda qoladi — buxgalter tekshirib submit qiladi; submit
    bo'lganda shu oy uchun Kassa'dan qilingan (hali bog'lanmagan) to'lovlar
    mavjud on_submit hook'i orqali nachisleniyaga AVTOMATIK ulanadi.

    Qaytadi: (je_nomi yoki None, xabar)."""
    oy_str = f"{yil}-{oy:02d}"
    marker = f"Oylik tabel avto-nachisleniya {oy_str}"

    # Takror yopishda: submit bo'lgan avto-JE bor — tegmaymiz (dublikat bo'lmasin);
    # qoralama bo'lsa — o'chirib, yangi summalar bilan qayta yozamiz
    for b in frappe.get_all("Journal Entry",
                            filters={"user_remark": ["like", marker + "%"],
                                     "docstatus": ["<", 2]},
                            fields=["name", "docstatus"]):
        if cint(b.docstatus) == 1:
            return None, _("{0} uchun avto-nachisleniya allaqachon tasdiqlangan: {1}").format(
                oy_str, b.name)
        frappe.delete_doc("Journal Entry", b.name, ignore_permissions=True, force=True)

    qatorlar = [q for q in natija["qatorlar"] if flt(q["jami"]) > 0]
    if not qatorlar:
        return None, _("Nachisleniya uchun summa yo'q (hamma JAMI = 0)")

    company = _kompaniya()
    ccy = frappe.db.get_value("Company", company, "default_currency")
    _oy_boshi, oy_oxiri, _kun = _oy_chegara(yil, oy)

    from target_zenit.target_zenit.doctype.kassa.kassa import get_employee_payable_account
    payable = get_employee_payable_account(company)
    if not payable:
        frappe.throw(_("Xodimlar qarz (payable) hisobi topilmadi"))
    pay_ccy = frappe.db.get_value("Account", payable, "account_currency") or ccy

    kurs = 1.0
    if pay_ccy != ccy:
        from erpnext.setup.utils import get_exchange_rate
        kurs = flt(get_exchange_rate(pay_ccy, ccy, str(oy_oxiri)))
        if not kurs:
            frappe.throw(_("{0}->{1} kursi topilmadi ({2})").format(pay_ccy, ccy, oy_oxiri))

    hisoblar = _ish_haqi_hisoblari(company)

    # Xodimlarning ish haqi kategoriyasi — tabel qatorlarining o'zidan:
    # _tabel_hisobla aynan shu oyning amaldagi to'lov turi bilan hisoblagan
    # (o'rtada soatbayga o'tgan xodimda ham oy o'z kategoriyasida qoladi)
    accounts = []
    exp_base = {"admin": 0.0, "sebest": 0.0}   # xarajat (kompaniya valyutasida)
    for q in qatorlar:
        summa = flt(q["jami"])
        kat = q.get("kategoriya") or "Admin oylik"
        exp_base[KATEGORIYA_HISOB_TURI[kat]] += flt(summa * kurs, 9)
        accounts.append({
            "account": payable,
            "party_type": "Employee",
            "party": q["xodim"],
            "credit_in_account_currency": summa,
            "exchange_rate": kurs,
            "user_remark": f"{q['ismi']} — {OY_NOMLARI[oy]} {yil} oyligi (tabel, {kat})",
        })

    # Debet qatorlari — hisob turi bo'yicha; kredit bilan aynan tenglashtiriladi
    exp_rows = []
    for tur in ("admin", "sebest"):
        if flt(exp_base[tur], 9) > 0:
            exp_rows.append({
                "account": hisoblar[tur],
                "debit_in_account_currency": flt(exp_base[tur], 9),
                "exchange_rate": 1,
            })
    # mayda float farqi bo'lsa — birinchi xarajat qatoriga tuzatamiz
    farq = flt(sum(flt(a["credit_in_account_currency"]) * kurs for a in accounts), 9) \
        - flt(sum(r["debit_in_account_currency"] for r in exp_rows), 9)
    if exp_rows and abs(farq) > 1e-9:
        exp_rows[0]["debit_in_account_currency"] = flt(
            exp_rows[0]["debit_in_account_currency"] + farq, 9)

    je = frappe.get_doc({
        "doctype": "Journal Entry",
        "voucher_type": "Journal Entry",
        "company": company,
        "posting_date": str(oy_oxiri),
        "multi_currency": 1 if pay_ccy != ccy else 0,
        "custom_payment_month": oy_str,
        "user_remark": f"{marker} — tabel JAMI summalari bo'yicha. "
                       f"Tekshirib submit qiling; submit bo'lganda {oy_str} "
                       f"to'lovlari avtomatik bog'lanadi.",
        "accounts": exp_rows + accounts,
    })
    je.flags.ignore_permissions = True
    je.insert(ignore_permissions=True)   # QORALAMA — submit buxgalterda

    _jurnal(None, "", oy_str, "Avto-nachisleniya (qoralama)", "",
            f"{je.name}: {len(qatorlar)} xodim")
    return je.name, _("Nachisleniya qoralamasi yaratildi: {0} ({1} xodim)").format(
        je.name, len(qatorlar))


@frappe.whitelist()
def oy_yop(yil, oy):
    """Oyni yopish: bo'sh kunlar Attendance bilan to'ldiriladi (default),
    hammasi submit bo'ladi, oylik summalar SSA sifatida saqlanadi, tabel qulflanadi.
    Og'ir ish — fonda (background job) bajariladi."""
    _tahrir_tekshir("oy_yopish")
    yil, oy = cint(yil), cint(oy)
    _ochiq_tekshir(yil, oy)
    oy_oxiri = _oy_chegara(yil, oy)[1]
    if getdate(nowdate()) < oy_oxiri:
        frappe.throw(_("Oy hali tugamagan — {0} dan keyin yopish mumkin").format(oy_oxiri))

    tabel = _tabel_doc(yil, oy)
    tabel.db_set("holat", "Yopilmoqda")
    frappe.enqueue(
        "target_zenit.target_zenit.api.oylik_tabel._oy_yop_job",
        queue="long",
        timeout=7200,
        yil=yil,
        oy=oy,
        foydalanuvchi=frappe.session.user,
    )
    return {"ok": True, "holat": "Yopilmoqda"}


def _oy_yop_job(yil, oy, foydalanuvchi):
    try:
        _bonus_komponent_ta_minla()
        _struktura_ta_minla()
        natija = _tabel_hisobla(yil, oy, hamma_kunlar=True)
        oy_boshi, oy_oxiri, _kun = _oy_chegara(yil, oy)

        for q in natija["qatorlar"]:
            emp = q["xodim"]
            company = frappe.db.get_value("Employee", emp, "company") or _kompaniya()

            # 0) Oylik va ish kunini OYga qotirish — yopilgan oy keyinchalik
            # boshqa oylardagi (yoki Employee'dagi) o'zgarishlardan ta'sirlanmasin
            if q["oylik"]["manba"] != "oy" and flt(q["oylik"]["summa"]) > 0:
                _oy_oylik_yoz(emp, yil, oy, q["oylik"]["summa"])
            if q["tolov_turi"] == "kun" and q["ish_kuni_manba"] != "oy" and cint(q["ish_kuni"]):
                frappe.get_doc({
                    "doctype": "Tabel Ish Kuni",
                    "xodim": emp, "yil": yil, "oy": oy, "kun": cint(q["ish_kuni"]),
                }).insert(ignore_permissions=True)
            # "pitaniyasiz" belgisi ham OYga qotiriladi — yopilgan oy keyin
            # boshqa oylardagi belgi o'zgarishidan ta'sirlanmasin
            if not frappe.db.exists("Tabel Pitaniyasiz",
                                    {"xodim": emp, "yil": yil, "oy": oy}):
                frappe.get_doc({
                    "doctype": "Tabel Pitaniyasiz",
                    "xodim": emp, "yil": yil, "oy": oy,
                    "holat": cint(q.get("pitaniyasiz")),
                }).insert(ignore_permissions=True)
            # to'lov turi (Kunbay/Soatbay) ham OYga qotiriladi — xodim keyin
            # soatbayga o'tkazilsa, yopilgan oy kunbay holida qolaveradi
            if not frappe.db.exists("Tabel Tolov Turi",
                                    {"xodim": emp, "yil": yil, "oy": oy}):
                _tt_yoz(emp, yil, oy,
                        "Soatbay" if q["tolov_turi"] == "soat" else "Kunbay")

            # 1) Oylik summa SSA'da yo'q bo'lsa — ko'rsatilgan qiymat bilan saqlab qo'yamiz
            if q["oylik"]["manba"] != "ssa":
                from_date = oy_boshi
                kirgan = getdate(q["kirgan_sana"]) if q["kirgan_sana"] else None
                if kirgan and kirgan > oy_boshi:
                    from_date = kirgan
                if not frappe.db.exists(
                    "Salary Structure Assignment",
                    {"employee": emp, "from_date": from_date, "docstatus": 1},
                ):
                    ssa = frappe.get_doc({
                        "doctype": "Salary Structure Assignment",
                        "employee": emp,
                        "salary_structure": STRUKTURA,
                        "from_date": from_date,
                        "company": company,
                        "currency": _valyuta(company),
                        "base": q["oylik"]["summa"],
                    })
                    ssa.flags.ignore_permissions = True
                    ssa.insert(ignore_permissions=True)
                    ssa.submit()
                    _oylik_maydon_yoz(emp, q["oylik"]["summa"])

            # 2) Belgilanmagan kunlar 0 (kelmagan) — yozuv yaratilmaydi,
            # hisobda baribir 0 bo'lib qoladi

        # 3) Qoralama Attendance'larni submit qilish — FAQAT TABELDAGI xodimlar.
        #
        # NEGA FILTR (2026-11-05): avval oydagi HAMMA qoralama olinardi va
        # tabelga umuman kirmaydigan odamning bitta yozuvi butun oyni yopishni
        # to'xtatib qo'yardi. Real holat: ishdan ketgan (Inactive) ikki xodimga
        # ketganidan KEYINGI kunga davomat yozilib qolgan edi — HRMS nofaol
        # xodimga hujjat yaratishga ruxsat bermaydi
        # (InactiveEmployeeStatusError) va yopish "jurnalni ko'ring" degan
        # tushunarsiz xabar bilan yiqilardi.
        #
        # Tabelda yo'q odamning yozuvi O'CHIRILMAYDI ham: u qoralama bo'lib
        # qoladi (oylikka kirmaydi) va kadrlar bo'limi o'zi hal qiladi —
        # oylik hisob-kitobida ma'lumotni jimgina o'chirish mumkin emas.
        tabel_xodimlar = {q["xodim"] for q in natija["qatorlar"]}
        otkazilgan = []
        for nom, emp in frappe.get_all(
            "Attendance",
            filters={"docstatus": 0, "attendance_date": ["between", [oy_boshi, oy_oxiri]]},
            fields=["name", "employee"],
            as_list=True,
        ):
            if emp not in tabel_xodimlar:
                otkazilgan.append(emp)
                continue
            doc = frappe.get_doc("Attendance", nom)
            doc.flags.ignore_permissions = True
            doc.submit()
        if otkazilgan:
            _jurnal(None, "", f"{yil}-{oy:02d}", "Davomat o'tkazib yuborildi", "",
                    f"{len(otkazilgan)} yozuv — tabelda yo'q xodimlar: "
                    + ", ".join(sorted(set(otkazilgan))[:10]))

        # 4) Bonus/jarima qoralamalarini submit qilish
        for nom, emp in frappe.get_all(
            "Additional Salary",
            filters={
                "docstatus": 0,
                "salary_component": ["in", [BONUS_KOMPONENT, JARIMA_KOMPONENT]],
                "payroll_date": ["between", [oy_boshi, oy_oxiri]],
            },
            fields=["name", "employee"],
            as_list=True,
        ):
            # Davomat bilan bir xil qoida: tabelda yo'q xodim oyni to'xtatmaydi
            if emp not in tabel_xodimlar:
                continue
            doc = frappe.get_doc("Additional Salary", nom)
            doc.flags.ignore_permissions = True
            doc.submit()

        # 5) Oy nachisleniyasi — tabelning yakuniy JAMI summalari bilan
        # qoralama Journal Entry (buxgalter tekshirib submit qiladi; submit
        # bo'lganda shu oy to'lovlari avto bog'lanadi)
        je_nom, je_xabar = _nachisleniya_je_yarat(yil, oy, natija)

        tabel = _tabel_doc(yil, oy)
        tabel.db_set("holat", "Yopiq")
        tabel.db_set("yopgan_kim", foydalanuvchi)
        tabel.db_set("yopilgan_vaqt", now_datetime())
        _jurnal(None, "", f"{yil}-{oy:02d}", "Oy holati", "Ochiq", "Yopiq")
        frappe.db.commit()
        frappe.publish_realtime(
            "tabel_update",
            {"yil": yil, "oy": oy, "holat": "Yopiq", "je": je_nom,
             "xabar": f"{OY_NOMLARI[oy]} {yil} tabeli yopildi ✅ {je_xabar}"},
        )
    except Exception as e:
        frappe.db.rollback()
        tabel = _tabel_doc(yil, oy)
        tabel.db_set("holat", "Ochiq")
        frappe.db.commit()
        frappe.log_error(title="Oylik tabel yopishda xato", message=frappe.get_traceback())
        # XABARDA SABAB BO'LSIN (2026-11-05): avval faqat "tizim jurnalini
        # ko'ring" deyilardi va foydalanuvchi Error Log'ni qayerdan izlashni
        # bilmay, Journal Entry'ni ochib bo'sh ekanini ko'rardi. Endi xatoning
        # o'zi ko'rinadi — ko'p holatda shuning o'zi yetarli.
        sabab = frappe.utils.strip_html(str(e) or type(e).__name__).strip()
        frappe.publish_realtime(
            "tabel_update",
            {"yil": yil, "oy": oy, "holat": "Ochiq",
             "xabar": f"Oy yopilmadi ❌ Sabab: {sabab[:300]}"},
        )


@frappe.whitelist()
def oy_och(yil, oy):
    """Yopiq oyni qayta ochish (sahifaga ruxsati bor rollar).

    Oy yopilganda yaratilgan avto-nachisleniya JE'si ham qaytariladi:
    submit qilingani BEKOR qilinadi (unga ulangan to'lovlar avtomatik
    yechiladi va yana avans bo'lib qoladi), qoralama esa o'chiriladi.
    Oy qayta yopilganda yangi summalar bilan yangi JE yaratiladi."""
    _tahrir_tekshir("oy_yopish")
    yil, oy = cint(yil), cint(oy)
    tabel = _tabel_doc(yil, oy)
    if tabel.holat != "Yopiq":
        frappe.throw(_("Bu oy yopiq emas"))

    marker = f"Oylik tabel avto-nachisleniya {yil}-{oy:02d}"
    je_xabar = ""
    for b in frappe.get_all("Journal Entry",
                            filters={"user_remark": ["like", marker + "%"],
                                     "docstatus": ["<", 2]},
                            fields=["name", "docstatus"]):
        doc = frappe.get_doc("Journal Entry", b.name)
        doc.flags.ignore_permissions = True
        if doc.docstatus == 1:
            doc.cancel()
            je_xabar = _("Avto-nachisleniya bekor qilindi: {0}").format(b.name)
        else:
            frappe.delete_doc("Journal Entry", b.name, ignore_permissions=True, force=True)
            je_xabar = _("Avto-nachisleniya qoralamasi o'chirildi: {0}").format(b.name)
        _jurnal(None, "", f"{yil}-{oy:02d}", "Avto-nachisleniya",
                b.name, "bekor qilindi" if cint(b.docstatus) == 1 else "o'chirildi")

    tabel.db_set("holat", "Ochiq")
    _jurnal(None, "", f"{yil}-{oy:02d}", "Oy holati", "Yopiq", "Ochiq")
    if je_xabar:
        frappe.msgprint(je_xabar, alert=True, indicator="orange")
    return {"ok": True, "je_xabar": je_xabar}
