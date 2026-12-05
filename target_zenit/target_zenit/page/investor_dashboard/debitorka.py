# Investor paneli "Debitorka" tabi — "Оплаты учеников" bilan BIR MANBA.
#
# Hech narsa o'zi hisoblamaydi: qarzdorlik engine tayyorlab turadigan
# `Tolov Rejasi` (+ `Tolov Rejasi Oyi`) qatorlarini o'qiydi va guruhlaydi —
# xuddi tolov_dashboard (Оплаты учеников) kabi, formulalar ham o'shaniki
# (`_item_ulushlari`, `_oy_kalit` import qilinadi). Shuning uchun raqamlar
# report bilan TIYINIGACHA mos; engine har to'lov/SI/JE'da va har kecha
# rejani yangilab turadi (hooks) — panel doim jonli.
#
# Guruhlar: o'quv (oylik qatorlar, oyma-oy) · kitob · forma · yotoqxona
# (SI item ulushiga proportsional). Qarzdor = qator outstanding yig'indisi.

from collections import defaultdict

import frappe
from frappe.utils import flt, now_datetime

from target_zenit.target_zenit.page.tolov_dashboard.tolov_dashboard import (
    QOSHIMCHA_KALIT,
    _item_ulushlari,
    _oy_kalit,
    _sinf_tartib,
)

KATLAR = ("oquv", "kitob", "forma", "yotoqxona")


def _guard():
    from target_zenit.target_zenit.page.investor_dashboard.investor_dashboard import _guard as g
    g()


def _bosh():
    return {"nach": 0.0, "paid": 0.0, "qaytim": 0.0, "ost": 0.0}


def _acc(d, r, ulush=1.0):
    d["nach"] += flt(r.amount) * ulush
    d["paid"] += flt(r.paid_amount) * ulush
    d["qaytim"] += flt(r.qaytim) * ulush
    d["ost"] += flt(r.outstanding) * ulush


@frappe.whitelist()
def get_debitorka():
    _guard()
    rejalar = frappe.get_all(
        "Tolov Rejasi", filters={"holat": "Faol"},
        fields=["name", "student", "student_name", "sinf", "avans_summa"],
        limit_page_length=0)
    rmap = {r.name: r for r in rejalar}
    bo = {
        "meta": {"asof": str(now_datetime())[:16], "faol": len(rejalar),
                 "qarzdor_soni": 0, "jami_ost": 0.0, "avans": 0.0, "avans_soni": 0},
        "jami": {k: _bosh() for k in KATLAR},
        "oylar": [], "sinflar": [], "guruhlar": [], "top": [],
    }
    if not rmap:
        return bo

    rows = frappe.db.sql(
        """SELECT parent, oy_label, amount, paid_amount, qaytim, outstanding, manba_hujjat
           FROM `tabTolov Rejasi Oyi`
           WHERE parent IN %s AND IFNULL(holat,'') <> 'Bekor'""",
        (tuple(rmap),), as_dict=True)
    si_itemlar = _item_ulushlari({r.manba_hujjat for r in rows if r.manba_hujjat})

    jami = bo["jami"]
    oylar = {}                                               # kalit -> agregat
    st_cat = defaultdict(lambda: dict.fromkeys(KATLAR, 0.0))  # reja -> kategoriya qarzi
    st_oy = defaultdict(list)                                 # reja -> [(kalit, label, ost)]
    oy_qarzdor = defaultdict(set)                             # kalit -> qarzdor rejalar

    for r in rows:
        if not r.manba_hujjat:
            # oylik qator — o'quv to'lovi, har oy o'z qatori
            k = _oy_kalit(r.oy_label)
            if not k:
                continue
            o = oylar.setdefault(k[0], {"kalit": k[0], "label": str(r.oy_label).strip(),
                                        "qarzdor": 0, **_bosh()})
            _acc(o, r)
            _acc(jami["oquv"], r)
            if flt(r.outstanding) > 0.01:
                st_cat[r.parent]["oquv"] += flt(r.outstanding)
                st_oy[r.parent].append((k[0], str(r.oy_label).strip(), flt(r.outstanding)))
                oy_qarzdor[k[0]].add(r.parent)
            continue
        # qo'shimcha qator — SI item ulushiga proportsional (report bilan bir xil)
        lst = si_itemlar.get(r.manba_hujjat) or []
        tot = sum(a for _, a in lst)
        if not tot:
            continue
        for item, a in lst:
            kal = QOSHIMCHA_KALIT.get(item)
            if not kal:
                continue
            u = a / tot
            _acc(jami[kal], r, u)
            if flt(r.outstanding) * u > 0.01:
                st_cat[r.parent][kal] += flt(r.outstanding) * u

    # ---- oylar (faqat nachisleniya qilinganlari), qarzdor soni bilan ----
    for k in sorted(oylar):
        o = oylar[k]
        if o["nach"] <= 0.005:
            continue
        o["qarzdor"] = len(oy_qarzdor.get(k, ()))
        for p in ("nach", "paid", "qaytim", "ost"):
            o[p] = round(o[p], 2)
        bo["oylar"].append(o)

    # ---- o'quvchi/sinf kesimi ----
    sinf_agg = defaultdict(lambda: {"ost": dict.fromkeys(KATLAR, 0.0), "soni": 0, "jami_oquvchi": 0})
    qarzdorlar = defaultdict(list)
    for nom, r in rmap.items():
        sinf = (r.sinf or "").strip() or "Sinfsiz"
        sinf_agg[sinf]["jami_oquvchi"] += 1
        cats = st_cat.get(nom)
        tot = sum(cats.values()) if cats else 0.0
        if tot <= 0.01:
            continue
        sinf_agg[sinf]["soni"] += 1
        for k in KATLAR:
            sinf_agg[sinf]["ost"][k] += cats[k]
        oy_list = sorted(st_oy.get(nom, ()), key=lambda x: x[0])
        qarzdorlar[sinf].append({
            "ism": r.student_name or r.student, "student": r.student, "sinf": sinf,
            "jami": round(tot, 2),
            **{k: round(cats[k], 2) for k in KATLAR},
            "oylar": [{"label": lab, "ost": round(v, 2)} for _, lab, v in oy_list],
        })

    tartib = sorted(sinf_agg, key=_sinf_tartib)
    for s in tartib:
        a = sinf_agg[s]
        if a["soni"] == 0 and sum(a["ost"].values()) <= 0.01:
            continue
        bo["sinflar"].append({
            "sinf": s, "soni": a["soni"], "jami_oquvchi": a["jami_oquvchi"],
            "jami": round(sum(a["ost"].values()), 2),
            **{k: round(a["ost"][k], 2) for k in KATLAR},
        })
        bo["guruhlar"].append({
            "sinf": s,
            "qarzdorlar": sorted(qarzdorlar.get(s, ()), key=lambda x: -x["jami"]),
        })

    hamma = [q for g in bo["guruhlar"] for q in g["qarzdorlar"]]
    bo["top"] = sorted(hamma, key=lambda x: -x["jami"])[:10]

    for k in KATLAR:
        for p in ("nach", "paid", "qaytim", "ost"):
            jami[k][p] = round(jami[k][p], 2)
    bo["meta"]["qarzdor_soni"] = len(hamma)
    bo["meta"]["jami_ost"] = round(sum(jami[k]["ost"] for k in KATLAR), 2)
    bo["meta"]["avans"] = round(sum(flt(r.avans_summa) for r in rejalar if flt(r.avans_summa) > 0.01), 2)
    bo["meta"]["avans_soni"] = sum(1 for r in rejalar if flt(r.avans_summa) > 0.01)
    return bo
