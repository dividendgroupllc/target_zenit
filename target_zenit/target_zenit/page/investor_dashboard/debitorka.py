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
# (SI item ulushiga proportsional; yotoqxona SI'lari ham oylik — alohida
# oyma-oy kesim beriladi). Qarzdor = qator outstanding yig'indisi.
#
# KUNLIK seriya: reja qatorlarining BUGUNGI holati (engine haqiqati)
# o'quvchining real to'lov sanalari bo'ylab taqsimlanadi — har qator o'z
# to'langanini to'lovlar xronologiyasida oladi, yetmay qolgani oxirgi to'lov
# sanasiga yoziladi. Natija: bugungi va har qatorning yakuniy qiymati report
# bilan AYNAN mos, kun ichi dinamika esa to'lov sanalariga asoslangan.

from collections import defaultdict

import frappe
from frappe.utils import add_days, flt, getdate, now_datetime, nowdate

from target_zenit.target_zenit.page.tolov_dashboard.tolov_dashboard import (
    QOSHIMCHA_KALIT,
    _item_ulushlari,
    _oy_kalit,
    _sinf_tartib,
)

KATLAR = ("oquv", "kitob", "forma", "yotoqxona")
OY_UZ = ["Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun",
         "Iyul", "Avgust", "Sentabr", "Oktabr", "Noyabr", "Dekabr"]
# Kassa.payment_category -> kategoriya (qolgani umumiy oqim = o'quv FIFO)
KASSA_KAT = {"Kitob": "kitob", "Forma": "forma", "Yotoqxona": "yotoqxona"}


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


def _oy_label_uz(kalit):
    y, m = kalit.split("-")
    return f"{OY_UZ[int(m) - 1]} {y}"


@frappe.whitelist()
def get_debitorka():
    _guard()
    rejalar = frappe.get_all(
        "Tolov Rejasi", filters={"holat": "Faol"},
        fields=["name", "student", "student_name", "sinf", "customer", "avans_summa"],
        limit_page_length=0)
    rmap = {r.name: r for r in rejalar}
    bo = {
        "meta": {"asof": str(now_datetime())[:16], "faol": len(rejalar),
                 "qarzdor_soni": 0, "jami_ost": 0.0, "avans": 0.0, "avans_soni": 0},
        "jami": {k: _bosh() for k in KATLAR},
        "oylar": [], "oylar_kat": {}, "kunlik": [], "kunlik_oy": {},
        "sinflar": [], "guruhlar": [], "top": [], "avanslar": [],
    }
    if not rmap:
        return bo

    rows = frappe.db.sql(
        """SELECT parent, oy_label, amount, paid_amount, qaytim, outstanding, manba_hujjat
           FROM `tabTolov Rejasi Oyi`
           WHERE parent IN %s AND IFNULL(holat,'') <> 'Bekor'""",
        (tuple(rmap),), as_dict=True)
    si_set = {r.manba_hujjat for r in rows if r.manba_hujjat}
    si_itemlar = _item_ulushlari(si_set)
    si_sana = {}
    if si_set:
        si_sana = dict(frappe.db.sql(
            "SELECT name, posting_date FROM `tabSales Invoice` WHERE name IN %s", (tuple(si_set),)))

    jami = bo["jami"]
    oylar = {}                                                # kalit -> o'quv oy agregati
    oylar_q = {k: {} for k in ("kitob", "forma", "yotoqxona")}  # SI oyi bo'yicha
    st_cat = defaultdict(lambda: dict.fromkeys(KATLAR, 0.0))  # reja -> kategoriya qarzi
    st_oy = defaultdict(list)                                 # reja -> [(kalit, label, ost)]
    oy_qarzdor = defaultdict(set)
    oy_q_qarzdor = defaultdict(set)                           # (kat, kalit) -> qarzdor rejalar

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
            # kitob/forma/yotoqxona — SI sanasi bo'yicha oy kesimi
            sana = si_sana.get(r.manba_hujjat)
            if sana:
                ok = str(sana)[:7]
                oy = oylar_q[kal].setdefault(ok, {"kalit": ok, "label": _oy_label_uz(ok),
                                                  "qarzdor": 0, **_bosh()})
                _acc(oy, r, u)
                if flt(r.outstanding) * u > 0.01:
                    oy_q_qarzdor[(kal, ok)].add(r.parent)

    # ---- oylar: har kategoriya + "Hammasi" (birlashma) ----
    # O'quv: BUTUN o'quv yili (rejada qatori bor har oy) — nachisleniya hali
    # qilinmaganlar bo'sh ustun bo'lib chiqadi. Kitob/forma/yotoqxona: SI oylari.
    def _oy_royxat(src, qset, hammasi=False):
        out = []
        for k in sorted(src):
            o = src[k]
            if not hammasi and o["nach"] <= 0.005:
                continue
            o["qarzdor"] = len(qset(k))
            for p in ("nach", "paid", "qaytim", "ost"):
                o[p] = round(o[p], 2)
            out.append(o)
        return out

    oylar_kat = {"oquv": _oy_royxat(oylar, lambda k: oy_qarzdor.get(k, ()), hammasi=True)}
    for kal in ("kitob", "forma", "yotoqxona"):
        oylar_kat[kal] = _oy_royxat(
            oylar_q[kal], lambda k, kal=kal: oy_q_qarzdor.get((kal, k), ()))
    # "Hammasi" — oylar birlashmasi, kategoriya kesimi (tooltip uchun) bilan
    all_map = {}
    for kal in KATLAR:
        for o in oylar_kat[kal]:
            m = all_map.setdefault(o["kalit"], {"kalit": o["kalit"], "label": o["label"],
                                                "qarzdor": 0, "cats": {}, **_bosh()})
            for p in ("nach", "paid", "qaytim", "ost"):
                m[p] += o[p]
            m["cats"][kal] = {"nach": o["nach"], "ost": o["ost"]}
    all_qset = defaultdict(set)
    for k, s in oy_qarzdor.items():
        all_qset[k].update(s)
    for (_kal, k), s in oy_q_qarzdor.items():
        all_qset[k].update(s)
    oylar_kat["all"] = []
    for k in sorted(all_map):
        m = all_map[k]
        m["qarzdor"] = len(all_qset.get(k, ()))
        for p in ("nach", "paid", "qaytim", "ost"):
            m[p] = round(m[p], 2)
        oylar_kat["all"].append(m)
    bo["oylar_kat"] = oylar_kat
    bo["oylar"] = oylar_kat["oquv"]   # moslik (chips/yil aniqlash uchun)
    # oy -> qarzdor rejalar ro'yxati (frontend tanlangan oylar UNIONini sanaydi,
    # bir o'quvchi ikki oyda qarzdor bo'lsa ikki marta sanalmasin)
    bo["oy_qarzdor"] = {k: sorted(all_qset.get(k, ())) for k in all_map}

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

    for s in sorted(sinf_agg, key=_sinf_tartib):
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

    # ---- avanslar: kim kelasi oylar uchun oldindan to'lagan ----
    av = sorted((r for r in rejalar if flt(r.avans_summa) > 0.01),
                key=lambda r: -flt(r.avans_summa))
    bo["avanslar"] = [{"ism": r.student_name or r.student, "sinf": (r.sinf or "").strip() or "Sinfsiz",
                       "summa": round(flt(r.avans_summa), 2)} for r in av]
    bo["meta"]["avans"] = round(sum(a["summa"] for a in bo["avanslar"]), 2)
    bo["meta"]["avans_soni"] = len(bo["avanslar"])

    # ---- kunlik seriya (umumiy + har oy o'z nachisleniyasi kesimida) ----
    try:
        bo["kunlik"], bo["kunlik_oy"] = _kunlik_seriya(rmap, rows, si_itemlar, si_sana)
    except Exception:
        frappe.log_error(frappe.get_traceback(), "debitorka: kunlik seriya")
        bo["kunlik"], bo["kunlik_oy"] = [], {}

    # ---- investorlarga chiqqan to'lovlar (kassasiz, JE orqali) ----
    try:
        bo["je_chiqim"] = _je_chiqimlar(rmap)
    except Exception:
        frappe.log_error(frappe.get_traceback(), "debitorka: je chiqimlar")
        bo["je_chiqim"] = {"jami": 0.0, "soni": 0, "yonalishlar": [], "royxat": []}
    return bo


# ===========================================================================
# Investorlarga chiqqan to'lovlar — o'quvchi qarzini KASSASIZ yopgan JE'lar
# ===========================================================================
def _je_chiqimlar(rmap):
    """Nachisleniyadan keyin Journal Entry bilan investor hisobiga o'tkazilgan
    (investor farzandlari, yordam pullari va h.k.) summalar.

    Mexanizm: JE o'quvchi Receivable'ini KREDITLAYDI (qarz yopiladi, kassaga pul
    tushmaydi) va qarshi DEBET investor mijoz hisobiga tushadi. Yo'nalish =
    qarshi oyoqning kontragenti (yoki hisobi); bir JE'da bir nechta qarshi oyoq
    bo'lsa, summa debet ulushiga proportsional bo'linadi."""
    bosh = {"jami": 0.0, "soni": 0, "yonalishlar": [], "royxat": []}
    kredit = frappe.db.sql(
        """SELECT je.name, je.posting_date, je.user_remark, jea.party,
                  SUM(jea.credit_in_account_currency - jea.debit_in_account_currency) net
           FROM `tabJournal Entry Account` jea
           JOIN `tabJournal Entry` je ON je.name = jea.parent AND je.docstatus = 1
           JOIN `tabAccount` a ON a.name = jea.account AND a.account_type = 'Receivable'
           JOIN `tabCustomer` c ON c.name = jea.party AND c.customer_group = 'Student'
           WHERE jea.party_type = 'Customer' AND jea.account_currency = 'UZS'
           GROUP BY je.name, jea.party HAVING net > 0.01""", as_dict=True)
    if not kredit:
        return bosh
    jes = tuple({r.name for r in kredit})
    legs = frappe.db.sql(
        """SELECT jea.parent, jea.account, jea.party_type, jea.party,
                  SUM(jea.debit_in_account_currency - jea.credit_in_account_currency) dr
           FROM `tabJournal Entry Account` jea
           WHERE jea.parent IN %s
           GROUP BY jea.parent, jea.account, jea.party_type, jea.party
           HAVING dr > 0.01""", (jes,), as_dict=True)
    legs_by_je = defaultdict(list)
    counter_cust = set()
    for leg in legs:
        legs_by_je[leg.parent].append(leg)
        if leg.party_type == "Customer" and leg.party:
            counter_cust.add(leg.party)

    # nomlar: o'quvchi (faol reja -> ism/sinf, bo'lmasa Customer nomi) va yo'nalish
    cust_info = {}
    for r in rmap.values():
        if r.customer:
            cust_info[r.customer] = {"ism": r.student_name or r.student,
                                     "sinf": (r.sinf or "").strip() or "Sinfsiz"}
    kerak = ({r.party for r in kredit} - set(cust_info)) | counter_cust
    cust_nom = {}
    if kerak:
        cust_nom = dict(frappe.db.sql(
            "SELECT name, customer_name FROM `tabCustomer` WHERE name IN %s", (tuple(kerak),)))

    def _yonalish(leg):
        if leg.party_type == "Customer" and leg.party:
            return cust_nom.get(leg.party) or leg.party
        if leg.party:
            return f"{leg.party_type}: {leg.party}"
        import re
        return re.sub(r"\s*-\s*[A-Z]{1,5}$", "", leg.account or "")

    yon = defaultdict(lambda: {"jami": 0.0, "soni": 0})
    royxat = []
    for r in kredit:
        inf = cust_info.get(r.party) or {"ism": cust_nom.get(r.party) or r.party, "sinf": "—"}
        lst = legs_by_je.get(r.name) or []
        tot = sum(flt(x.dr) for x in lst)
        taqsim = ([(x, flt(x.dr) / tot) for x in lst] if tot > 0.01
                  else [(frappe._dict(party_type="", party="", account="Aniqlanmagan"), 1.0)])
        for leg, u in taqsim:
            summa = flt(r.net) * u
            if summa <= 0.01:
                continue
            nom = _yonalish(leg)
            yon[nom]["jami"] += summa
            yon[nom]["soni"] += 1
            royxat.append({"sana": str(r.posting_date), "oquvchi": inf["ism"], "sinf": inf["sinf"],
                           "yonalish": nom, "izoh": (r.user_remark or "").strip()[:140],
                           "summa": round(summa, 2), "je": r.name})
    royxat.sort(key=lambda x: (x["sana"], x["je"]), reverse=True)
    bosh["royxat"] = royxat[:500]
    bosh["yonalishlar"] = sorted(
        ({"nom": n, "jami": round(v["jami"], 2), "soni": v["soni"]} for n, v in yon.items()),
        key=lambda x: -x["jami"])
    bosh["jami"] = round(sum(v["jami"] for v in yon.values()), 2)
    bosh["soni"] = len(royxat)
    return bosh


# ===========================================================================
# Kunlik seriya — reja qatorlari + real to'lov sanalari
# ===========================================================================
def _tolovlar(customers):
    """customer -> [(sana, summa UZS, kategoriya|None)] — PE (Receive) + JE kredit.
    Qaytimlar kiritilmaydi: yakuniy moslik baribir reja qatoriga qotiriladi."""
    out = defaultdict(list)
    if not customers:
        return out
    for r in frappe.db.sql(
        """SELECT pe.party, pe.posting_date, pe.paid_amount, pe.received_amount,
                  pe.paid_from_account_currency f, pe.paid_to_account_currency t,
                  k.payment_category
           FROM `tabPayment Entry` pe
           LEFT JOIN `tabKassa` k ON k.name = pe.reference_no
           WHERE pe.docstatus = 1 AND pe.party_type = 'Customer'
             AND pe.payment_type = 'Receive' AND pe.party IN %s""",
        (tuple(customers),), as_dict=True,
    ):
        uzs = flt(r.paid_amount) if r.f == "UZS" else flt(r.received_amount)
        if uzs > 0.005:
            out[r.party].append((str(r.posting_date), uzs, KASSA_KAT.get(r.payment_category or "")))
    for r in frappe.db.sql(
        """SELECT jea.party, je.posting_date,
                  SUM(jea.credit_in_account_currency - jea.debit_in_account_currency) net
           FROM `tabJournal Entry Account` jea
           JOIN `tabJournal Entry` je ON je.name = jea.parent AND je.docstatus = 1
           JOIN `tabAccount` a ON a.name = jea.account AND a.account_type = 'Receivable'
           WHERE jea.party_type = 'Customer' AND jea.account_currency = 'UZS'
             AND jea.party IN %s
           GROUP BY je.name, jea.party""",
        (tuple(customers),), as_dict=True,
    ):
        if flt(r.net) > 0.005:
            out[r.party].append((str(r.posting_date), flt(r.net), None))
    for v in out.values():
        v.sort(key=lambda x: x[0])
    return out


def _kunlik_seriya(rmap, rows, si_itemlar, si_sana):
    """Har kun uchun kategoriya kesimida qarz qoldig'i.

    Har reja qatorining bugungi (engine) holati qat'iy: target = amount − outstanding.
    To'lovlar xronologik taqsimlanadi (kassa kategoriyasi bo'lsa — o'sha turga,
    aks holda o'quv qatorlariga, eskisi birinchi), har qator o'z targetidan
    oshmaydi; yetmay qolgani oxirgi to'lov sanasiga yoziladi — shunda seriya
    oxiri report bilan aynan tenglashadi."""
    cust_of = {nom: r.customer for nom, r in rmap.items() if r.customer}
    tolovlar = _tolovlar(set(cust_of.values()))

    # reja -> kategoriya bo'yicha qatorlar: [start, amount, target, alloc, events]
    qatorlar = defaultdict(lambda: {k: [] for k in KATLAR})
    for r in rows:
        if not r.manba_hujjat:
            k = _oy_kalit(r.oy_label)
            if not k or flt(r.amount) <= 0.005:
                continue
            target = max(0.0, min(flt(r.amount), flt(r.amount) - flt(r.outstanding)))
            qatorlar[r.parent]["oquv"].append(
                {"start": f"{k[0]}-01", "oy": k[0], "amount": flt(r.amount), "target": target,
                 "alloc": 0.0, "events": []})
            continue
        lst = si_itemlar.get(r.manba_hujjat) or []
        tot = sum(a for _, a in lst)
        if not tot:
            continue
        start = str(si_sana.get(r.manba_hujjat) or "")[:10] or None
        for item, a in lst:
            kal = QOSHIMCHA_KALIT.get(item)
            if not kal or not start:
                continue
            u = a / tot
            amount = flt(r.amount) * u
            if amount <= 0.005:
                continue
            target = max(0.0, min(amount, amount - flt(r.outstanding) * u))
            qatorlar[r.parent][kal].append(
                {"start": start, "oy": start[:7], "amount": amount, "target": target,
                 "alloc": 0.0, "events": []})

    delta = {k: defaultdict(float) for k in KATLAR}   # kategoriya -> sana -> o'zgarish
    # oy kesimi: oy -> kategoriya -> sana -> o'zgarish ("Sentabr qarzi kunma-kun")
    delta_oy = defaultdict(lambda: {k: defaultdict(float) for k in KATLAR})
    oy_boshi = {}                                      # oy -> eng birinchi hodisa sanasi
    min_sana = None

    def _yut(qlist, sana, summa):
        for q in qlist:
            if summa <= 0.005:
                break
            cap = q["target"] - q["alloc"]
            if cap <= 0.005 or sana < q["start"]:
                continue
            take = min(cap, summa)
            q["alloc"] += take
            q["events"].append((sana, take))
            summa -= take
        return summa

    for reja, cats in qatorlar.items():
        for k in KATLAR:
            cats[k].sort(key=lambda q: q["start"])
            for q in cats[k]:
                delta[k][q["start"]] += q["amount"]
                delta_oy[q["oy"]][k][q["start"]] += q["amount"]
                if q["oy"] not in oy_boshi or q["start"] < oy_boshi[q["oy"]]:
                    oy_boshi[q["oy"]] = q["start"]
        cust = cust_of.get(reja)
        pays = tolovlar.get(cust, ()) if cust else ()
        oxirgi = pays[-1][0] if pays else None
        for sana, summa, kat in pays:
            rem = summa
            if kat:
                rem = _yut(cats[kat], sana, rem)
            rem = _yut(cats["oquv"], sana, rem)
            # ortgani — avans (seriyada ko'rinmaydi)
        # yetmay qolganini yopish: seriya oxiri engine bilan aynan tenglashsin
        for k in KATLAR:
            for q in cats[k]:
                farq = q["target"] - q["alloc"]
                if farq > 0.005:
                    sana = max(oxirgi or q["start"], q["start"])
                    q["events"].append((sana, farq))
                    q["alloc"] += farq
        for k in KATLAR:
            for q in cats[k]:
                if min_sana is None or q["start"] < min_sana:
                    min_sana = q["start"]
                for sana, take in q["events"]:
                    delta[k][sana] -= take
                    delta_oy[q["oy"]][k][sana] -= take

    if not min_sana:
        return [], {}
    oxir = getdate(nowdate())

    def _qur(dl, boshlanish):
        out = []
        joriy = dict.fromkeys(KATLAR, 0.0)
        d = getdate(boshlanish)
        while d <= oxir:
            s = str(d)
            for k in KATLAR:
                joriy[k] += dl[k].get(s, 0.0)
            out.append({"s": s, **{k: round(max(0.0, joriy[k]), 2) for k in KATLAR}})
            d = add_days(d, 1)
        return out

    kunlik = _qur(delta, min_sana)
    kunlik_oy = {oy: _qur(delta_oy[oy], oy_boshi[oy])
                 for oy in delta_oy if oy in oy_boshi}
    return kunlik, kunlik_oy
