# O'quvchi qarzi (Debitorka tabi) — kunlik replay yadrosi.
#
# Nega replay: to'lovlarning ko'pi SI'ga bog'lanmagan (lokalda 733 PE'dan faqat
# 330 tasida reference) — ERPNext'ning SI.outstanding_amount'i ishonchsiz.
# Shuning uchun qarz SI/PE/JE hodisalarini kun-bakun qayta o'ynab hisoblanadi,
# taqsimot qoidalari qarzdorlik CRM engine bilan bir xil:
#   * to'lov avval Kassa.payment_category ko'rsatgan kategoriyani (bo'sh = o'quv)
#     FIFO yopadi, ortgani o'quvchining BOSHQA ochiq hisoblarini yopadi (GL
#     semantikasi: pul kategoriya tanlamaydi — shu tufayli jami qarz GL'ning
#     per-student sof qoldig'i bilan aynan mos), faqat shundan keyin AVANSga;
#   * keyingi nachisleniya avval avansdan yopiladi;
#   * JE (Receivable'dagi Journal Entry) — kassaga tegmagan harakat: kredit
#     qarzni kamaytiradi (bridge'da "boshqa" bo'lib ko'rinadi), debet oshiradi.
# Qarz = har o'quvchining ochiq qoldig'i (per-student clamp) — avans qarzga
# aralashmaydi, bir o'quvchining avansi boshqasining qarzini "yemaydi".
#
# Natija frappe.cache'da (TTL) — yangi doctype YO'Q, tarix hujjatlardan har
# safar quriladi (backdated kiritishlar o'z-o'zidan to'g'ri aks etadi).

from collections import defaultdict

import frappe
from frappe.utils import add_days, flt, getdate, today

from target_zenit.moliya_kategoriya import KATEGORIYALAR, item_kat, kassa_kat

CACHE_KEY = "tz_qarz_tushum_v3"
CACHE_TTL = 600  # 10 daqiqa


def _guard():
    from target_zenit.target_zenit.page.investor_dashboard.investor_dashboard import _guard as g
    g()


def _company():
    from target_zenit.target_zenit.page.investor_dashboard.investor_dashboard import _default_company
    return _default_company()


@frappe.whitelist()
def get_qarz_tushum():
    _guard()
    cached = frappe.cache().get_value(CACHE_KEY)
    if cached:
        return cached
    data = _hisobla()
    frappe.cache().set_value(CACHE_KEY, data, expires_in_sec=CACHE_TTL)
    return data


# ---------------------------------------------------------------- ma'lumot yig'ish

def _co(company, alias="x"):
    return f" AND {alias}.company=%(company)s" if company else ""


def _oquvchilar():
    """customer -> o'quvchi ma'lumoti (ism, sinf, oylik, faollik)."""
    rows = frappe.get_all(
        "Student",
        fields=["name", "customer", "student_name", "first_name",
                "custom_sinf_guruh", "custom_monthly_payment", "enabled"])
    out = {}
    for r in rows:
        if not r.customer:
            continue
        out[r.customer] = {
            "ism": r.student_name or r.first_name or r.name,
            "sinf_guruh": r.custom_sinf_guruh or "",
            "sinf": _sinf_label(r.custom_sinf_guruh),
            "oylik": flt(r.custom_monthly_payment),
            "faol": bool(r.enabled),
        }
    return out


def _sinf_label(sinf_guruh):
    s = (sinf_guruh or "").strip()
    digits = ""
    for ch in s:
        if ch.isdigit():
            digits += ch
        else:
            break
    return f"{int(digits)}-sinf" if digits else "Sinfi yo'q"


def _si_events(company):
    """(sana, customer, 'charge', kategoriya, summa, si_name) — nachisleniya."""
    rows = frappe.db.sql(
        f"""SELECT si.name, si.customer, si.posting_date, sii.item_code,
                   SUM(sii.net_amount) amt
            FROM `tabSales Invoice Item` sii
            JOIN `tabSales Invoice` si ON si.name = sii.parent
            JOIN `tabCustomer` c ON c.name = si.customer AND c.customer_group = 'Student'
            WHERE si.docstatus = 1 AND si.currency = 'UZS' {_co(company, 'si')}
            GROUP BY si.name, sii.item_code""",
        {"company": company}, as_dict=True)
    agg = defaultdict(float)  # (date, customer, si, cat) -> amt
    for r in rows:
        agg[(str(r.posting_date), r.customer, r.name, item_kat(r.item_code))] += flt(r.amt)
    return [(d, c, "charge", cat, a, si) for (d, c, si, cat), a in agg.items() if abs(a) > 0.005]


def _pe_events(company):
    """(sana, customer, 'pay', kategoriya_hint, summa UZS, pe_name).
    Summa = receivable'ni yopgan qiymat (paid_from UZS -> paid_amount);
    Pay (qaytim) manfiy bo'lib keladi — qarzni oshiradi."""
    rows = frappe.db.sql(
        f"""SELECT pe.name, pe.posting_date, pe.party,
                   pe.payment_type, pe.paid_amount, pe.received_amount,
                   pe.paid_from_account_currency f, pe.paid_to_account_currency t,
                   k.payment_category
            FROM `tabPayment Entry` pe
            JOIN `tabCustomer` c ON c.name = pe.party AND c.customer_group = 'Student'
            LEFT JOIN `tabKassa` k ON k.name = pe.reference_no
            WHERE pe.docstatus = 1 AND pe.party_type = 'Customer'
              AND pe.payment_type IN ('Receive', 'Pay') {_co(company, 'pe')}""",
        {"company": company}, as_dict=True)
    out = []
    for r in rows:
        if r.f == "UZS":
            uzs = flt(r.paid_amount)
        elif r.t == "UZS":
            uzs = flt(r.received_amount)
        else:
            uzs = flt(r.paid_amount)  # student PE'lar hammasi UZS (tekshirilgan); zaxira
        if r.payment_type == "Pay":
            uzs = -uzs
        if abs(uzs) > 0.005:
            out.append((str(r.posting_date), r.party, "pay", kassa_kat(r.payment_category), uzs, r.name))
    return out


def _je_events(company):
    """Receivable'dagi JE harakatlari (kassasiz): kredit>0 = qarzni yopdi,
    debet = qarz qo'shdi. (sana, customer, 'je', None, net, je_name)."""
    rows = frappe.db.sql(
        f"""SELECT je.name, je.posting_date, jea.party,
                   SUM(jea.credit_in_account_currency - jea.debit_in_account_currency) net
            FROM `tabJournal Entry Account` jea
            JOIN `tabJournal Entry` je ON je.name = jea.parent AND je.docstatus = 1
            JOIN `tabAccount` a ON a.name = jea.account AND a.account_type = 'Receivable'
            JOIN `tabCustomer` c ON c.name = jea.party AND c.customer_group = 'Student'
            WHERE jea.party_type = 'Customer' AND jea.account_currency = 'UZS' {_co(company, 'je')}
            GROUP BY je.name, jea.party""",
        {"company": company}, as_dict=True)
    return [(str(r.posting_date), r.party, "je", None, flt(r.net), r.name)
            for r in rows if abs(flt(r.net)) > 0.005]


def _boshqa_mijozlar(company):
    """O'quvchi BO'LMAGAN mijozlardan (investor guruhlari va h.k.) oylik sof kirim —
    tushum panelining "boshqa mijozlar" segmenti. Replay'ga kirmaydi."""
    rows = frappe.db.sql(
        f"""SELECT DATE_FORMAT(pe.posting_date, '%%Y-%%m') oy,
                   pe.payment_type, pe.paid_amount, pe.received_amount, pe.base_paid_amount,
                   pe.paid_from_account_currency f, pe.paid_to_account_currency t
            FROM `tabPayment Entry` pe
            JOIN `tabCustomer` c ON c.name = pe.party AND c.customer_group != 'Student'
            WHERE pe.docstatus = 1 AND pe.party_type = 'Customer'
              AND pe.payment_type IN ('Receive', 'Pay') {_co(company, 'pe')}""",
        {"company": company}, as_dict=True)
    out = defaultdict(float)
    for r in rows:
        if r.f == "UZS":
            uzs = flt(r.paid_amount)
        elif r.t == "UZS":
            uzs = flt(r.received_amount)
        else:
            uzs = flt(r.base_paid_amount)  # prod'da kompaniya valyutasi UZS
        out[r.oy] += -uzs if r.payment_type == "Pay" else uzs
    return {oy: round(v, 2) for oy, v in out.items()}


# ---------------------------------------------------------------- replay

def _hisobla():
    company = _company()
    info = _oquvchilar()
    events = _si_events(company) + _pe_events(company) + _je_events(company)
    if not events:
        return {"meta": {"asof": today(), "start": today(), "months": []}, "kunlik": []}

    # kun ichida tartib: nachisleniya (charge) -> to'lov -> JE
    kind_ord = {"charge": 0, "pay": 1, "je": 2}
    events.sort(key=lambda e: (e[0], kind_ord[e[2]]))
    by_date = defaultdict(list)
    for e in events:
        by_date[e[0]].append(e)

    start = getdate(events[0][0])
    asof = getdate(today())

    # holat
    open_inv = defaultdict(lambda: defaultdict(list))  # cust -> cat -> [[sana, qoldiq], ...] FIFO
    advance = defaultdict(float)                       # cust -> avans
    debt = defaultdict(float)                          # cust -> jami ochiq qarz
    tot = dict.fromkeys(KATEGORIYALAR, 0.0)            # kategoriya jami (running)
    oy_tot = defaultdict(float)                        # (cat, hisob OYI) -> ochiq qoldiq:
    #   oy ko'rinishida "shu oyning o'z qarzi"ni ko'rsatish uchun (eski oylar alohida)
    last_pay = {}                                      # cust -> oxirgi to'lov sanasi

    # davriy hisoblagichlar
    months_nach = defaultdict(lambda: dict.fromkeys(KATEGORIYALAR, 0.0))
    avans_cover = defaultdict(lambda: {"amt": 0.0, "studs": set()})   # oy -> avansdan yopilgan
    flow = defaultdict(lambda: {"eski": 0.0, "shu_oy": 0.0, "avans": 0.0})  # oy -> PE taqsimoti
    avans_studs = defaultdict(set)  # oy -> shu oyda avans qoldirgan o'quvchilar

    def charge(cust, cat, amt, sana):
        """Nachisleniya: avval avansdan yopiladi, qolgani ochiq hisob. Avansdan
        yopilgan qismi qaytariladi (bridge uchun)."""
        cover = min(advance[cust], amt)
        if cover > 0.005:
            advance[cust] -= cover
            oy = sana[:7]
            avans_cover[oy]["amt"] += cover
            avans_cover[oy]["studs"].add(cust)
        rem = amt - cover
        if rem > 0.005:
            open_inv[cust][cat].append([sana, rem])
            debt[cust] += rem
            tot[cat] += rem
            oy_tot[(cat, sana[:7])] += rem
        return cover

    def allocate(cust, cat, amt, sana, to_flow):
        """To'lovni kategoriya FIFO bo'yicha yopish; ortgani avans."""
        oy = sana[:7]
        for inv in open_inv[cust][cat]:
            if amt <= 0.005:
                break
            take = min(inv[1], amt)
            inv[1] -= take
            amt -= take
            debt[cust] -= take
            tot[cat] -= take
            oy_tot[(cat, inv[0][:7])] -= take
            if to_flow:
                flow[oy]["shu_oy" if inv[0][:7] == oy else "eski"] += take
        open_inv[cust][cat] = [v for v in open_inv[cust][cat] if v[1] > 0.005]
        return amt  # yopilmay qolgani

    kunlik = []
    d = start
    while d <= asof:
        sana = str(d)
        day_charge = dict.fromkeys(KATEGORIYALAR, 0.0)
        day_pay = dict.fromkeys(KATEGORIYALAR, 0.0)
        day_cover = 0.0
        pay_cnt = 0
        prev_end = round(sum(tot.values()), 2)  # kun boshidagi (kechagi) qarz

        for _, cust, kind, cat, amt, _name in by_date.get(sana, ()):
            if kind == "charge":
                day_charge[cat] += amt
                months_nach[sana[:7]][cat] += amt
                day_cover += charge(cust, cat, amt, sana)
            elif kind == "pay":
                if amt > 0:
                    last_pay[cust] = sana
                    day_pay[cat] += amt
                    pay_cnt += 1
                    rem = allocate(cust, cat, amt, sana, to_flow=True)
                    for c2 in KATEGORIYALAR:
                        if rem > 0.005 and c2 != cat:
                            rem = allocate(cust, c2, rem, sana, to_flow=True)
                    if rem > 0.005:
                        advance[cust] += rem
                        flow[sana[:7]]["avans"] += rem
                        avans_studs[sana[:7]].add(cust)
                else:  # qaytim — qarz sifatida qaytadi (avans yetsa, avansdan)
                    back = -amt
                    day_pay[cat] += amt
                    use = min(advance[cust], back)
                    advance[cust] -= use
                    if back - use > 0.005:
                        open_inv[cust][cat].append([sana, back - use])
                        debt[cust] += back - use
                        tot[cat] += back - use
                        oy_tot[(cat, sana[:7])] += back - use
            else:  # je
                if amt > 0:  # kredit — qarzni yopadi (kassasiz): o'quv FIFO, ortgani avans
                    rem = allocate(cust, "oquv", amt, sana, to_flow=False)
                    for c2 in ("kitob", "forma", "yotoq"):
                        if rem > 0.005:
                            rem = allocate(cust, c2, rem, sana, to_flow=False)
                    if rem > 0.005:
                        advance[cust] += rem
                else:  # debet — qarz qo'shadi
                    day_charge["oquv"] += -amt
                    months_nach[sana[:7]]["oquv"] += -amt
                    day_cover += charge(cust, "oquv", -amt, sana)

        row = {
            "s": sana,
            "q": {c: round(tot[c], 2) for c in KATEGORIYALAR},
            # shu oy hisoblaridan qolgan qarz (oy ko'rinishi "faqat shu oy"ni ko'rsatadi)
            "qo": {c: round(max(0.0, oy_tot[(c, sana[:7])]), 2) for c in KATEGORIYALAR},
            "n": sum(1 for v in debt.values() if v > 0.01),
            "p": {c: round(day_pay[c], 2) for c in KATEGORIYALAR},
            "pc": pay_cnt,
        }
        ch_tot = sum(day_charge.values())
        if ch_tot > 0.005:
            row["ch"] = {c: round(day_charge[c], 2) for c in KATEGORIYALAR}
            row["bridge"] = {"prev": prev_end, "nach": round(ch_tot, 2),
                             "avans": round(day_cover, 2)}
        kunlik.append(row)
        d = add_days(d, 1)

    # -------- asof holatidan hosilalar --------
    aging = {c: [0.0, 0.0, 0.0, 0.0] for c in KATEGORIYALAR}
    oldest = {}
    for cust, cats in open_inv.items():
        for cat, invs in cats.items():
            for inv_date, resid in invs:
                age = (asof - getdate(inv_date)).days
                b = 0 if age <= 30 else 1 if age <= 60 else 2 if age <= 90 else 3
                aging[cat][b] += resid
                if cust not in oldest or inv_date < oldest[cust]:
                    oldest[cust] = inv_date
    for c in aging:
        aging[c] = [round(v, 2) for v in aging[c]]

    def _info(cust):
        return info.get(cust) or {"ism": cust, "sinf": "Sinfi yo'q", "sinf_guruh": "",
                                  "oylik": 0.0, "faol": True}

    # sinflar kesimi
    sinf_agg = defaultdict(lambda: {"qarz": 0.0, "soni": 0})
    bad = {"amt": 0.0, "soni": 0}
    for cust, v in debt.items():
        if v <= 0.01:
            continue
        inf = _info(cust)
        sinf_agg[inf["sinf"]]["qarz"] += v
        sinf_agg[inf["sinf"]]["soni"] += 1
        if not inf["faol"]:
            bad["amt"] += v
            bad["soni"] += 1

    def _sinf_key(label):
        return (0, int(label.split("-")[0])) if label[:1].isdigit() else (1, 0)

    sinflar = [{"sinf": k, "qarz": round(v["qarz"], 2), "soni": v["soni"]}
               for k, v in sorted(sinf_agg.items(), key=lambda x: _sinf_key(x[0]))]

    # eng katta qarzdorlar
    top = []
    for cust, v in sorted(debt.items(), key=lambda x: -x[1])[:12]:
        if v <= 0.01:
            break
        inf = _info(cust)
        cats = {c: round(sum(r[1] for r in open_inv[cust].get(c, ())), 2) for c in KATEGORIYALAR}
        top.append({
            "ism": inf["ism"], "sinf": inf["sinf_guruh"] or inf["sinf"],
            "oylik": inf["oylik"], "oxirgi": last_pay.get(cust),
            "kechikish": (asof - getdate(oldest[cust])).days if cust in oldest else 0,
            "faol": inf["faol"], "jami": round(v, 2), **cats,
        })

    adv_students = [c for c, v in advance.items() if v > 0.01]
    months = sorted(months_nach.keys())
    cur_oy = str(asof)[:7]

    return {
        "meta": {
            "asof": str(asof), "start": str(start), "company": company,
            "months": months,
            "qarzdor_soni": sum(1 for v in debt.values() if v > 0.01),
        },
        "kunlik": kunlik,
        "months_nach": {oy: {c: round(v[c], 2) for c in KATEGORIYALAR}
                        for oy, v in months_nach.items()},
        "avans": {
            "cover_oy": round(avans_cover[cur_oy]["amt"], 2),
            "cover_soni": len(avans_cover[cur_oy]["studs"]),
            "cover_oylar": {oy: {"amt": round(v["amt"], 2), "soni": len(v["studs"])}
                            for oy, v in avans_cover.items()},
            "kelgusi": round(sum(advance[c] for c in adv_students), 2),
            "kelgusi_soni": len(adv_students),
            "bad": round(bad["amt"], 2), "bad_soni": bad["soni"],
        },
        "aging": aging,
        "sinflar": sinflar,
        "top": top,
        "flow": {oy: {"eski": round(v["eski"], 2), "shu_oy": round(v["shu_oy"], 2),
                      "avans": round(v["avans"], 2), "avans_soni": len(avans_studs.get(oy, ()))}
                 for oy, v in flow.items()},
        "boshqa_mijozlar": _boshqa_mijozlar(company),
    }
