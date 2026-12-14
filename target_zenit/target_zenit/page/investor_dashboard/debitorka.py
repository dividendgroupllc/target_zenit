# Investor paneli "Debitorka" tabi — engine qatorlari + BUXGALTERIYA STANDARTI.
#
# Tuzilish (oylar/kategoriyalar/sinflar) qarzdorlik engine tayyorlab turadigan
# `Tolov Rejasi` (+ `Tolov Rejasi Oyi`) qatorlaridan olinadi — xuddi
# tolov_dashboard (Оплаты учеников) kabi, formulalar ham o'shaniki
# (`_item_ulushlari`, `_oy_kalit` import qilinadi); engine har to'lov/SI/JE'da
# va har kecha rejani yangilab turadi (hooks) — panel doim jonli.
#
# LEKIN summalar debitorka hisoblash STANDARTI bo'yicha (2026-12-07,
# foydalanuvchi talabi): o'quvchining qarzi GL Receivable sof MUSBAT
# qoldig'idan (Accounts Receivable hisobotidagi raqam) oshmaydi, avans esa sof
# MANFIY qoldiq. Engine qoidasi (bog'lanmagan kitob/forma to'lovi = to'lanmagan)
# qarzni oshirib ko'rsatardi — `_standart_netting` ortiqcha qismini eng eski
# qatordan «to'langan»ga singdiradi. Shu sababli jami endi «Оплаты учеников»
# bilan EMAS, AR standarti bilan mos (farq = schyotga bog'lanmagan to'lovlar).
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


# ===========================================================================
# Buxgalteriya standarti: qarz = GL Receivable sof MUSBAT qoldig'i
# ===========================================================================
def _gl_balanslar(customers):
    """customer -> GL Receivable sof qoldig'i (UZS, bugungacha).

    Accounts Receivable hisoboti bilan bir manba: musbat = haqiqiy qarz,
    manfiy = avans (o'quvchi oldindan to'lagan)."""
    if not customers:
        return {}
    return dict(frappe.db.sql(
        """SELECT ge.party,
                  SUM(ge.debit_in_account_currency - ge.credit_in_account_currency)
           FROM `tabGL Entry` ge
           JOIN `tabAccount` a ON a.name = ge.account AND a.account_type = 'Receivable'
           WHERE ge.is_cancelled = 0 AND ge.account_currency = 'UZS'
             AND ge.party_type = 'Customer' AND ge.party IN %s
           GROUP BY ge.party""", (tuple(customers),)))


def _standart_netting(rows, rmap, gl_bal, si_sana):
    """Qatorlarni buxgalteriya standartiga keltiradi: o'quvchining ko'rsatiladigan
    qarzi GL sof qoldig'idan OSHMAYDI.

    Engine qoidasi bo'yicha qator ochiq turishi mumkin (masalan kitob/forma
    to'lovi schyotga bog'lanmagan), lekin GL'da shu o'quvchining yetarli krediti
    (bog'lanmagan to'lov yoki avans) bo'lsa — standart bo'yicha bu qarz emas.
    Ortiqcha qism eng eski qatordan boshlab (FIFO) «to'langan»ga o'tkaziladi,
    shunda jami/oylar/kategoriyalar/sinflar/top — hamma kesim standart raqamni
    beradi va amount = paid + qaytim + outstanding tengligi buzilmaydi."""
    by_reja = defaultdict(list)
    for r in rows:
        by_reja[r.parent].append(r)

    def _start(r):
        if r.manba_hujjat:
            return str(si_sana.get(r.manba_hujjat) or "9999")[:10]
        k = _oy_kalit(r.oy_label)
        return f"{k[0]}-01" if k else "9999"

    for reja, rlist in by_reja.items():
        pr = rmap.get(reja)
        cust = pr.customer if pr else None
        ost = sum(flt(r.outstanding) for r in rlist)
        if ost <= 0.01 or not cust or cust not in gl_bal:
            continue
        surplus = ost - max(0.0, flt(gl_bal[cust]))
        if surplus <= 0.01:
            continue
        for r in sorted(rlist, key=_start):
            if surplus <= 0.01:
                break
            take = min(flt(r.outstanding), surplus)
            if take <= 0.01:
                continue
            r.outstanding = flt(r.outstanding) - take
            r.paid_amount = flt(r.paid_amount) + take
            surplus -= take
    return rows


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

    # STANDART: qarz GL (Accounts Receivable) sof qoldig'idan oshmaydi —
    # bog'lanmagan to'lov/avans bilan yopilgan qism «to'langan» hisoblanadi
    gl_bal = _gl_balanslar({r.customer for r in rmap.values() if r.customer})
    rows = _standart_netting(rows, rmap, gl_bal, si_sana)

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

    # ---- kunlik seriya + AVANS (faqat real oldindan to'lovlar, investor JE kirmaydi) ----
    av = None
    try:
        bo["kunlik"], bo["kunlik_oy"], av = _kunlik_seriya(rmap, rows, si_itemlar, si_sana)
    except Exception:
        frappe.log_error(frappe.get_traceback(), "debitorka: kunlik seriya")
        bo["kunlik"], bo["kunlik_oy"] = [], {}
    # BUGUNGI avans — STANDART: GL Receivable sof MANFIY qoldig'i (o'quvchi
    # oldindan to'lagan pul), AR hisoboti bilan bir manba. Qarz tomoni ham shu
    # qoldiq bilan cheklangani uchun qarz+avans o'zaro zid chiqmaydi.
    avans_gl = {nom: max(0.0, -flt(gl_bal.get(r.customer or "", 0.0)))
                for nom, r in rmap.items()}
    if av:
        # GL avansidan ishlatilmay qolgan INVESTOR mablag'i ayiriladi
        # (foydalanuvchi talabi: investor puli avans kartasiga kirmaydi).
        # Oy kesimi — to'lov sanalari bo'yicha (simulyator).
        inv = av.get("inv_left") or {}
        royxat = []
        for nom, r in rmap.items():
            real = avans_gl.get(nom, 0.0) - flt(inv.get(nom, 0))
            if real > 0.01:
                royxat.append({"ism": r.student_name or r.student,
                               "sinf": (r.sinf or "").strip() or "Sinfsiz",
                               "summa": round(real, 2)})
        royxat.sort(key=lambda x: -x["summa"])
        bo["avanslar"] = royxat
        bo["avanslar_oy"] = av["oy_royxat"]
        bo["avans_oy"] = av["oylar"]
        bo["meta"]["avans"] = round(sum(a["summa"] for a in royxat), 2)
        bo["meta"]["avans_soni"] = len(royxat)
        bo["meta"]["avans_inv"] = round(sum(inv.values()), 2)  # ayirilgan investor qismi
    else:
        # zaxira: GL avansi (investor mablag'lari ham ichida bo'ladi)
        avv = sorted(((nom, v) for nom, v in avans_gl.items() if v > 0.01),
                     key=lambda x: -x[1])
        bo["avanslar"] = [{"ism": rmap[nom].student_name or rmap[nom].student,
                           "sinf": (rmap[nom].sinf or "").strip() or "Sinfsiz",
                           "summa": round(v, 2)} for nom, v in avv]
        bo["avanslar_oy"] = {}
        bo["avans_oy"] = {}
        bo["meta"]["avans"] = round(sum(a["summa"] for a in bo["avanslar"]), 2)
        bo["meta"]["avans_soni"] = len(bo["avanslar"])

    # ---- investorlarga chiqqan to'lovlar (kassasiz, JE orqali) ----
    try:
        bo["je_chiqim"] = _je_chiqimlar(rmap)
    except Exception:
        frappe.log_error(frappe.get_traceback(), "debitorka: je chiqimlar")
        bo["je_chiqim"] = {"jami": 0.0, "soni": 0, "kategoriyalar": [], "royxat": []}
    return bo


# ===========================================================================
# Investorlarga chiqqan to'lovlar — o'quvchi qarzini KASSASIZ yopgan JE'lar
# ===========================================================================
# kursni yaxlitlash JE'lari (tiyin-so'm) bu bo'limga kirmasin
JE_MIN = 1000.0
OILA_KAT = "Oilaviy o'tkazma (o'quvchi -> o'quvchi)"


def _je_chiqimlar(rmap):
    """Nachisleniyadan keyin Journal Entry bilan investor hisobiga o'tkazilgan
    (investor farzandlari, yordam pullari va h.k.) summalar.

    Mexanizm: JE o'quvchi Receivable'ini KREDITLAYDI (qarz yopiladi, kassaga pul
    tushmaydi) va qarshi DEBET investor mijoz hisobiga tushadi. Yo'nalish =
    qarshi oyoqning kontragenti (yoki hisobi); bir JE'da bir nechta qarshi oyoq
    bo'lsa, summa debet ulushiga proportsional bo'linadi.

    Shovqin filtrlari (2026-12-14):
      * JE_MIN dan kichik kredit — valyuta kursi YAXLITLASH yozuvi, hisobga
        olinmaydi (5219 Exchange Gain/Loss va "Aniqlanmagan" bo'laklari shundan
        chiqardi: summalari 18-500 so'm edi);
      * partiyasiz DAROMAD/XARAJAT oyog'i (5219 kabi) yo'nalish bo'la olmaydi;
      * qarshi tomoni O'QUVCHI (customer_group='Student') bo'lsa — bu investor
        emas, oilaviy o'tkazma (investor hisoblari alohida guruhlarda:
        "Investor ..." bilan boshlanadi)."""
    bosh = {"jami": 0.0, "soni": 0, "kategoriyalar": [], "royxat": []}
    kredit = frappe.db.sql(
        """SELECT je.name, je.posting_date, je.user_remark, jea.party,
                  SUM(jea.credit_in_account_currency - jea.debit_in_account_currency) net
           FROM `tabJournal Entry Account` jea
           JOIN `tabJournal Entry` je ON je.name = jea.parent AND je.docstatus = 1
           JOIN `tabAccount` a ON a.name = jea.account AND a.account_type = 'Receivable'
           JOIN `tabCustomer` c ON c.name = jea.party AND c.customer_group = 'Student'
           WHERE jea.party_type = 'Customer' AND jea.account_currency = 'UZS'
           GROUP BY je.name, jea.party HAVING net >= %s""", (JE_MIN,), as_dict=True)
    if not kredit:
        return bosh
    jes = tuple({r.name for r in kredit})
    legs = frappe.db.sql(
        """SELECT jea.parent, jea.account, jea.party_type, jea.party,
                  SUM(jea.debit_in_account_currency - jea.credit_in_account_currency) dr
           FROM `tabJournal Entry Account` jea
           LEFT JOIN `tabAccount` a ON a.name = jea.account
           WHERE jea.parent IN %s
             AND NOT (COALESCE(jea.party, '') = ''
                      AND a.root_type IN ('Income', 'Expense'))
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
    cust_nom, cust_guruh = {}, {}
    if kerak:
        for nm, c_nom, c_gr in frappe.db.sql(
                """SELECT name, customer_name, customer_group FROM `tabCustomer`
                   WHERE name IN %s""", (tuple(kerak),)):
            cust_nom[nm] = c_nom
            cust_guruh[nm] = c_gr

    def _yonalish(leg):
        if leg.party_type == "Customer" and leg.party:
            return cust_nom.get(leg.party) or leg.party
        if leg.party:
            return f"{leg.party_type}: {leg.party}"
        import re
        return re.sub(r"\s*-\s*[A-Z]{1,5}$", "", leg.account or "")

    # Guruhlar — qarshi tomondagi investor HISOBI (Customer) nomi bilan.
    # Jalilov B bo'yicha foydalanuvchi rasmda belgilagan IKKITA hisob ko'rinadi:
    # "Investor Jalilov B investor farzandlari" va "Investor Jalilov B yordami" —
    # barcha jalilov yozuvlari shu ikkisiga jamlanadi ("yordam" belgisi hisob
    # nomida yoki JE izohida bo'lsa — yordami, aks holda farzandlari).
    def _guruh(nom, izoh="", oilaviy=False):
        """Foydalanuvchi belgilagan 4 ta qat'iy kategoriya."""
        if oilaviy:
            # qarshi tomoni ham O'QUVCHI — investor emas, ota-ona/oila o'tkazmasi
            return OILA_KAT
        t = (nom or "").lower()
        if "kamoliddin" in t:
            return "Investor Kamoliddin farzandlari"
        if "xusniddin" in t or "husniddin" in t:
            return "Investor Xusniddin farzandlari"
        yordam = "yordam" in t or "yordam" in (izoh or "").lower()
        if "jalilov" in t or yordam:
            return "Investor Jalilov yordami" if yordam else "Investor Jalilov farzandlari"
        return nom  # kutilmagan yangi hisob — o'z nomi bilan ko'rinadi

    yon = defaultdict(lambda: {"jami": 0.0, "soni": 0})
    # bir JE'ning bir nechta oyog'i BITTA kategoriyaga tushsa — bitta qator
    # bo'lib birlashadi (aks holda bir o'quvchi bir sanada takror ko'rinardi)
    qator = {}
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
            oilaviy = (leg.party_type == "Customer" and leg.party
                       and cust_guruh.get(leg.party) == "Student")
            kat = _guruh(nom, r.user_remark, oilaviy)
            yon[kat]["jami"] += summa
            kalit = (r.name, r.party, kat)
            q = qator.get(kalit)
            if q:
                q["summa"] += summa
                if summa > q["_max"]:  # yo'nalish = eng katta ulushli oyoq
                    q["_max"], q["yonalish"] = summa, nom
            else:
                yon[kat]["soni"] += 1
                qator[kalit] = {"sana": str(r.posting_date), "oquvchi": inf["ism"],
                                "sinf": inf["sinf"], "kategoriya": kat, "yonalish": nom,
                                "izoh": (r.user_remark or "").strip()[:140],
                                "summa": summa, "je": r.name, "_max": summa}
    royxat = []
    for q in qator.values():
        q.pop("_max", None)
        q["summa"] = round(q["summa"], 2)
        royxat.append(q)
    royxat.sort(key=lambda x: (x["sana"], x["je"]), reverse=True)
    bosh["royxat"] = royxat[:800]
    bosh["kategoriyalar"] = sorted(
        ({"nom": n, "jami": round(v["jami"], 2), "soni": v["soni"]} for n, v in yon.items()),
        key=lambda x: -x["jami"])
    bosh["jami"] = round(sum(v["jami"] for v in yon.values()), 2)
    bosh["soni"] = len(royxat)
    return bosh


# ===========================================================================
# Kunlik seriya — reja qatorlari + real to'lov sanalari
# ===========================================================================
def _tolovlar(customers):
    """customer -> [(sana, summa UZS, kategoriya|None, tur)] xronologik.
    tur: 'pe' = kassa to'lovi; 'fam' = JE lekin qarshi tomoni ham O'QUVCHI
    (oilaviy o'tkazma — real ota-ona puli); 'inv' = JE qarshi tomoni investor
    mijoz/hisob (investor mablag'i — avansga KIRMAYDI); 'qaytim' = Pay (qaytim),
    avans navbatini kamaytiradi."""
    out = defaultdict(list)
    if not customers:
        return out
    for r in frappe.db.sql(
        """SELECT pe.party, pe.posting_date, pe.payment_type,
                  pe.paid_amount, pe.received_amount,
                  pe.paid_from_account_currency f, pe.paid_to_account_currency t,
                  k.payment_category
           FROM `tabPayment Entry` pe
           LEFT JOIN `tabKassa` k ON k.name = pe.reference_no
           WHERE pe.docstatus = 1 AND pe.party_type = 'Customer'
             AND pe.payment_type IN ('Receive', 'Pay') AND pe.party IN %s""",
        (tuple(customers),), as_dict=True,
    ):
        uzs = flt(r.paid_amount) if r.f == "UZS" else flt(r.received_amount)
        if uzs <= 0.005:
            continue
        if r.payment_type == "Pay":
            out[r.party].append((str(r.posting_date), uzs, None, "qaytim"))
        else:
            out[r.party].append((str(r.posting_date), uzs,
                                 KASSA_KAT.get(r.payment_category or ""), "pe"))

    je_rows = frappe.db.sql(
        """SELECT je.name jnom, jea.party, je.posting_date,
                  SUM(jea.credit_in_account_currency - jea.debit_in_account_currency) net
           FROM `tabJournal Entry Account` jea
           JOIN `tabJournal Entry` je ON je.name = jea.parent AND je.docstatus = 1
           JOIN `tabAccount` a ON a.name = jea.account AND a.account_type = 'Receivable'
           WHERE jea.party_type = 'Customer' AND jea.account_currency = 'UZS'
             AND jea.party IN %s
           GROUP BY je.name, jea.party""",
        (tuple(customers),), as_dict=True)
    kreditlar = [r for r in je_rows if flt(r.net) > 0.005]
    inv_je = set()
    if kreditlar:
        studentlar = set(frappe.get_all(
            "Customer", filters={"customer_group": "Student"}, pluck="name"))
        legs = frappe.db.sql(
            """SELECT jea.parent, jea.party_type, jea.party,
                      SUM(jea.debit_in_account_currency - jea.credit_in_account_currency) dr
               FROM `tabJournal Entry Account` jea
               WHERE jea.parent IN %s
               GROUP BY jea.parent, jea.party_type, jea.party HAVING dr > 0.01""",
            (tuple({r.jnom for r in kreditlar}),), as_dict=True)
        # investor JE = birorta qarshi debet oyog'i O'QUVCHI bo'lmagan JE
        for leg in legs:
            if not (leg.party_type == "Customer" and leg.party in studentlar):
                inv_je.add(leg.parent)
    for r in kreditlar:
        out[r.party].append((str(r.posting_date), flt(r.net), None,
                             "inv" if r.jnom in inv_je else "fam"))
    for v in out.values():
        v.sort(key=lambda x: (x[0], 0 if x[3] != "qaytim" else 1))
    return out


def _kunlik_seriya(rmap, rows, si_itemlar, si_sana):
    """Har kun uchun kategoriya kesimida qarz qoldig'i + AVANS hisobi.

    Har reja qatorining bugungi (engine) holati qat'iy nishon: target = amount −
    outstanding. O'quvchining to'lovlari (PE=naqd, JE=investor o'tkazmasi)
    XRONOLOGIK qayta o'ynaladi:
      * to'lov BOSHLANGAN qatorlarni yopadi (avval o'z turi, keyin o'quv);
      * ortgani NAVBATGA (avans) tushadi — PE ortig'i = ota-onaning REAL
        oldindan to'lovi (oy bo'yicha qayd etiladi: "Sentabrda avansga tushdi"),
        JE ortig'i = investor mablag'i (avans kartasiga KIRMAYDI);
      * yangi oy nachisleniyasi kelganda navbatdagi avans FIFO ishlatiladi;
      * yetmay qolgani oxirgi hodisa sanasiga yoziladi — seriya oxiri va har
        qator «Оплаты учеников» bilan AYNAN tenglashadi.
    """
    cust_of = {nom: r.customer for nom, r in rmap.items() if r.customer}
    tolovlar = _tolovlar(set(cust_of.values()))

    # reja -> qatorlar (hamma kategoriya bitta ro'yxatda, start bo'yicha)
    qatorlar = defaultdict(list)
    for r in rows:
        if not r.manba_hujjat:
            k = _oy_kalit(r.oy_label)
            if not k or flt(r.amount) <= 0.005:
                continue
            target = max(0.0, min(flt(r.amount), flt(r.amount) - flt(r.outstanding)))
            qatorlar[r.parent].append(
                {"start": f"{k[0]}-01", "oy": k[0], "cat": "oquv", "amount": flt(r.amount),
                 "target": target, "alloc": 0.0, "events": []})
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
            qatorlar[r.parent].append(
                {"start": start, "oy": start[:7], "cat": kal, "amount": amount,
                 "target": target, "alloc": 0.0, "events": []})

    delta = {k: defaultdict(float) for k in KATLAR}
    delta_oy = defaultdict(lambda: {k: defaultdict(float) for k in KATLAR})
    oy_boshi = {}
    min_sana = None
    # avans hisobi (faqat real pul — pe/fam)
    # avans_oy semantikasi (foydalanuvchi talabi): tanlangan OY HISOBINING qancha
    # qismi OLDINGI oylarda oldindan to'lab qo'yilgan edi — ya'ni nachisleniya
    # kelganda avans navbatidan ishlatilgan, qabul oyi < hisob oyi bo'lgan pul.
    avans_oy = defaultdict(float)       # hisob oyi -> avvaldan to'langan qismi (hammasi)
    avans_oy_inv = defaultdict(float)   # hisob oyi -> shundan investor mablag'i
    avans_oy_studs = defaultdict(set)
    avans_detail = defaultdict(float)   # (reja, hisob oyi) -> summa
    avans_now = defaultdict(float)      # reja -> bugungi real avans (simulyator)
    inv_left = defaultdict(float)       # reja -> ishlatilmay qolgan INVESTOR mablag'i

    for reja, rlist in qatorlar.items():
        rlist.sort(key=lambda q: q["start"])
        for q in rlist:
            delta[q["cat"]][q["start"]] += q["amount"]
            delta_oy[q["oy"]][q["cat"]][q["start"]] += q["amount"]
            if q["oy"] not in oy_boshi or q["start"] < oy_boshi[q["oy"]]:
                oy_boshi[q["oy"]] = q["start"]
            if min_sana is None or q["start"] < min_sana:
                min_sana = q["start"]

        evs = [(q["start"], 0, "acc", q) for q in rlist]
        for sana, summa, kat, kind in tolovlar.get(cust_of.get(reja), ()):
            evs.append((sana, 1, "pay", (summa, kat, kind)))
        evs.sort(key=lambda e: (e[0], e[1]))

        navbat = []   # [{kind, amt}] — FIFO avans navbati
        oxirgi = None

        def _ol(q, sana, take):
            q["alloc"] += take
            q["events"].append((sana, take))

        def _navbatdan(q, sana):
            need = q["target"] - q["alloc"]
            while need > 0.005 and navbat:
                e = navbat[0]
                take = min(e["amt"], need)
                e["amt"] -= take
                need -= take
                _ol(q, sana, take)
                # oldingi oyda qabul qilingan pul shu oy hisobini yopdi —
                # "avvaldan to'langan" (foydalanuvchi talabi: investor mablag'i
                # HAM kiradi, lekin ulushi alohida ko'rsatiladi)
                if e["oy"] < q["oy"]:
                    avans_oy[q["oy"]] += take
                    avans_oy_studs[q["oy"]].add(reja)
                    avans_detail[(reja, q["oy"])] += take
                    if e["kind"] == "inv":
                        avans_oy_inv[q["oy"]] += take
                if e["amt"] <= 0.005:
                    navbat.pop(0)

        for sana, _tr, tur, data in evs:
            oxirgi = sana
            if tur == "acc":
                _navbatdan(data, sana)
                continue
            summa, kat, kind = data
            if kind == "qaytim":
                # qaytim avval avans navbatini kamaytiradi (ortig'i engine
                # qatorlarida aks etgan — final moslik baribir saqlanadi)
                rem = summa
                while rem > 0.005 and navbat:
                    e = navbat[0]
                    take = min(e["amt"], rem)
                    e["amt"] -= take
                    rem -= take
                    if e["amt"] <= 0.005:
                        navbat.pop(0)
                continue
            rem = summa

            def _yop(cats, rem, sana=sana):
                for q in rlist:
                    if rem <= 0.005:
                        break
                    if q["cat"] not in cats or q["start"] > sana:
                        continue
                    cap = q["target"] - q["alloc"]
                    if cap <= 0.005:
                        continue
                    take = min(cap, rem)
                    _ol(q, sana, take)
                    rem -= take
                return rem

            if kat:
                rem = _yop((kat,), rem)
            rem = _yop(("oquv",), rem)
            if rem > 0.005:
                navbat.append({"kind": kind, "amt": rem, "oy": sana[:7]})

        # yakuniy moslashtirish: avval navbatdagi avansdan, so'ng qat'iy
        for q in rlist:
            if q["target"] - q["alloc"] > 0.005:
                sana = max(oxirgi or q["start"], q["start"])
                _navbatdan(q, sana)
                farq = q["target"] - q["alloc"]
                if farq > 0.005:
                    _ol(q, sana, farq)

        pe_left = sum(e["amt"] for e in navbat if e["kind"] in ("pe", "fam"))
        if pe_left > 0.01:
            avans_now[reja] = pe_left
        iv = sum(e["amt"] for e in navbat if e["kind"] == "inv")
        if iv > 0.01:
            inv_left[reja] = iv

        for q in rlist:
            for sana, take in q["events"]:
                delta[q["cat"]][sana] -= take
                delta_oy[q["oy"]][q["cat"]][sana] -= take

    if not min_sana:
        return [], {}, None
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

    def _inf(reja):
        r = rmap.get(reja)
        return {"ism": (r.student_name or r.student) if r else reja,
                "sinf": ((r.sinf or "").strip() or "Sinfsiz") if r else "—"}

    oy_royxat = defaultdict(list)
    for (reja, oy), v in avans_detail.items():
        oy_royxat[oy].append({**_inf(reja), "summa": round(v, 2)})
    for lst in oy_royxat.values():
        lst.sort(key=lambda x: -x["summa"])
    avans = {
        "hozir": round(sum(avans_now.values()), 2),
        "hozir_soni": len(avans_now),
        "oylar": {oy: {"jami": round(v, 2), "soni": len(avans_oy_studs[oy]),
                       "inv": round(avans_oy_inv.get(oy, 0.0), 2)}
                  for oy, v in avans_oy.items()},
        "royxat": sorted(({**_inf(reja), "summa": round(v, 2)}
                          for reja, v in avans_now.items()), key=lambda x: -x["summa"]),
        "oy_royxat": dict(oy_royxat),
        "inv_left": {reja: round(v, 2) for reja, v in inv_left.items()},
    }
    return kunlik, kunlik_oy, avans
