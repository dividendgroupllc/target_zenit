# Investor paneli: "O'quvchi qarzi va tushum" — arxitektura

**Holat:** v2.0 (2026-12-05). MUHIM BURILISH: foydalanuvchi birinchi Debitorka tabini rad etdi
("hammasi xato") — etalon «Оплаты учеников» reporti bo'ldi. Yangi Debitorka tabi REPLAY'dan emas,
**qarzdorlik engine'ning `Tolov Rejasi` jadvallaridan** o'qiydi (`debitorka.py`, formulalar
tolov_dashboard'dan import) — raqamlar report bilan tiyinigacha mos (421 916 886,60 tekshirildi).
Quyidagi replay-arxitektura endi FAQAT "Kassaga tushum" tabiga xizmat qiladi (kassaga kelgan real
pul oqimi); Debitorka uchun amal qilmaydi.

Eski holat (v1.2, 2026-12-04): Replay yadrosi (`qarz_tushum.py`), **Debitorka tabi** va
**Kassaga tushum tabi QURILDI** — ikkala tab bitta `get_qarz_tushum` payload'idan (kesh v2),
davr tanlovi umumiy (`qtPeriod`). Lokal testlar o'tdi (GL bilan farq 0,00%, tushum 0,0000).
Bitta farq arxitekturadan: ikkala panel bitta tab ichida segment emas, IKKITA ALOHIDA TAB
(dizayndagi kabi alohida sahifa hissi). Taqsimot qoidasi: to'lov ortig'i avansga tushishdan
OLDIN o'quvchining boshqa kategoriyadagi ochiq hisoblarini ham yopadi (GL semantikasi, aks
holda jami GL'dan ~59% oshib ketadi). Payload v2 qo'shimchalari: `flow[oy].avans_soni`,
`boshqa_mijozlar` (o'quvchi bo'lmagan mijozlar oylik sof kirimi — flow 4-segmenti).
Qolgan bosqich: prod deploy va prod raqamlari bilan solishtirish.
**Manba dizaynlar:** Design canvas artifactlari (2026-11-29, real prod ma'lumoti bilan chizilgan):
- Debitorka — o'quvchilar qarzi: `claude.ai/code/artifact/9cbf2bd8-a23d-4c24-8133-dab4d623c206`
- Kassaga tushum: `claude.ai/code/artifact/4d785ddc-b096-492a-92ee-569e543b214f`
- (To'lov kalendari va Reja va fakt — keyingi bosqich, foydalanuvchi hali ishlamoqda)

Maqsad: investor `/app/investor-dashboard` ichida o'quvchi pullarining to'liq hikoyasini ko'radi —
qancha hisoblandi (nachisleniya), qancha qarz turibdi (kategoriya kesimida, kunma-kun), pul qachon
va qaysi hisobni yopib tushdi, oy oxirigacha prognoz.

---

## 1. Asosiy tamoyil: BITTA data-layer, IKKI ko'rinish

Debitorka paneli ham, Kassaga tushum paneli ham bitta ma'lumot olamidan yashaydi:
o'quvchi Sales Invoice'lari (nachisleniya) + Payment Entry'lar (tushum), bir xil 4 kategoriya.
Shuning uchun **bitta hisob-kitob yadrosi (replay)** quriladi, ikkala panel uning natijasini
turlicha render qiladi. Ikkita mustaqil endpoint YO'Q — bitta endpoint, bitta kesh.

```
                    ┌──────────────────────────────────────────┐
  Sales Invoice ──▶ │  REPLAY YADROSI (qarz_tushum.py)         │
  Payment Entry ──▶ │  kun-bakun, o'quvchi-bao'quvchi          │ ──▶ redis kesh (TTL)
  Kassa (cat)   ──▶ │  FIFO taqsimot + per-student clamp       │
                    └──────────────────────────────────────────┘
                                      │ get_qarz_tushum()
                      ┌───────────────┴────────────────┐
                      ▼                                ▼
            Tab ko'rinishi "Debitorka"      Tab ko'rinishi "Kassaga tushum"
            (kunlik qarz + bridge + aging)  (kunlik tushum + flow + prognoz)
```

---

## 2. Nega replay (va nega GL/SI'dan to'g'ridan-to'g'ri emas)

Lokal bazada tekshirildi (2026-12-03, target.local):

| Fakt | Qiymat | Xulosa |
|---|---|---|
| Receive PE (01.09 dan) | 733 ta | |
| ...shundan SI reference'li | 330 ta (45%) | PE→SI bog'lanishga tayanib bo'lmaydi |
| ...unallocated qoldiqli | 419 ta | avans/taqsimot o'zimizda hisoblanadi |
| Ochiq SI outstanding | 596 ta, 2 540 mln | ERPNext outstanding ISHONCHSIZ (to'lovlar bog'lanmagan) |
| Real clamp'langan qarz (per-student GL) | 119 o'quvchi, 389 mln | dizayn ko'rsatadigan "haqiqiy" raqam shu modelda |
| Avansdagilar | 66 o'quvchi, 1 864 mln | manfiy qoldiq = avans, qarzga aralashmaydi |

Ya'ni `SI.outstanding_amount` ham, oddiy GL SUM ham dizayn talab qilgan raqamni bermaydi.
Qarzdorlik CRM engine (`qarzdorlik/engine.py`) buni o'quvchi darajasida allaqachon to'g'ri yechgan
(FIFO, bog'langan to'lov qoidalari) — lekin u "hozirgi holat" uchun. Dashboard'ga **kunlik TARIX**
kerak, shuning uchun soddalashtirilgan replay quriladi, qoidalari engine bilan BIR XIL.

## 3. Kategoriya modeli (tasdiqlangan, lokal bazadan)

Nachisleniya tomoni — SI item_code bo'yicha (barcha o'quvchi SI'lari UZS):

| Kategoriya | item_code | Eslatma |
|---|---|---|
| `oquv` | O'qitish xizmati | oylik nachisleniya (516 SI) |
| `kitob` | Kitob | bir martalik, 31-avgust (272 SI) |
| `forma` | Forma | bir martalik, 31-avgust (256 SI) |
| `yotoq` | Yotoqxona to'lovi | oylik (43 SI) |

To'lov tomoni — **Kassa.payment_category** (PE.reference_no → Kassa.name):
"O'quv to'lovi" (5374) / "Kitob" (100) / "Forma" (28) / "Yotoqxona" (6) / NULL (134).
NULL va "O'quv to'lovi" → o'quv oqimi deb qaraladi (engine qoidasi bilan mos:
kitob/forma FAQAT aniq belgilangan to'lov bilan yopiladi).

Konstantalar `tolov_dashboard.py`dagi FORMA_ITEM/KITOB_ITEM/YOTOQXONA bilan BIR joydan olinishi
kerak — umumiy modul `target_zenit/moliya_kategoriya.py` ga chiqariladi (ikkala sahifa import
qiladi), nom dublikati qolmasin.

## 4. Replay algoritmi

Kirish: davr boshi = eng birinchi o'quvchi SI sanasi (2026-08-31), oxiri = bugun.
Hodisalar ketma-ketligi (hammasi UZS, is_cancelled/docstatus filtrlangan):

1. **SI** (posting_date bo'yicha): har item kategoriyasiga `+net_amount` ochiq hisob sifatida
   (per-student per-SI residual saqlanadi). SI return → manfiy (o'z kategoriyasidan ayiriladi).
2. **PE Receive** (posting_date): summa = `received_amount` (kassaga tushgan real so'm —
   USD to'lovlar ham kassaga so'mda tushadi, hech qanday kurs kerak emas; dizayn mock'idagi
   12 000 kurs ISHLATILMAYDI). Taqsimot tartibi:
   - Kassa.payment_category = Kitob/Forma/Yotoqxona → o'sha kategoriyaning ochiq SI'lariga FIFO;
   - aks holda → o'quv kategoriyasining ochiq SI'lariga FIFO (eskisi birinchi);
   - ortgan qism → o'sha o'quvchining **avans** hisobiga.
3. **PE Pay** (qaytim) → manfiy tushum, avansdan/oxirgi yopilgandan qaytariladi.
4. **Nachisleniya kuni** (yangi SI tushganda): avval o'quvchining avansi bor bo'lsa — avtomatik
   yopiladi (`avansdan_yopildi` hisoblagichiga tushadi, bridge uchun).
5. Har kun oxirida agregat: `qarz[kat] = Σ max(0, student_balance[kat])` har kategoriya bo'yicha,
   `qarzdor_soni = |{student: Σkat balance > 0.01}|`, `tushum[kat]`, `tolov_soni`.

   MUHIM: clamp o'quvchi darajasida — bitta o'quvchining o'quv avansi boshqa o'quvchining
   forma qarzini "yemasin".

**Aniqlik kelishuvi:** bu investor-agregat, Qarzdorlik CRM emas — tiyin mosligi shart emas,
lekin ikkita nazorat nuqtasi MAJBURIY test:
- bugungi `Σ qarz` ≈ GL per-student clamp (yuqoridagi 389 mln usuli) — farq < 1%;
- davr `Σ tushum` == `_student_payments` jami (investor "O'quvchilar to'lovi" tabi bilan bir raqam).

## 5. Ishlash tezligi: kesh, doctype EMAS

Hajm kichik: chorakda ~600 SI + ~2 000 PE, replay Python'da soniya atrofida. Shuning uchun:

- **Yangi doctype YO'Q** (snapshot jadvali keyinroq, faqat prod sekin bo'lsa).
- Natija `frappe.cache()` da: kalit `tz_qarz_tushum:{company}:{sana}`, TTL 15 daqiqa.
- Tab lazy-load (mavjud naqsh: loadKontragent/loadBs kabi) — sahifa ochilishini sekinlashtirmaydi.
- O'tgan kunlar tarixi o'zgarmas, lekin backdated hujjat kiritilishi mumkin → kesh butun seriyani
  qamraydi (kun-kun alohida keshlanmaydi), TTL tugashi bilan to'liq qayta hisoblanadi.
- Agar prod'da sekinlasa: 2-bosqich sifatida nightly snapshot (bitta JSON Singles yoki kichik
  doctype) — arxitektura bunga tayyor, replay funksiyasi o'zgarmaydi.

## 6. Backend: fayllar va endpoint

```
target_zenit/
  moliya_kategoriya.py                 # umumiy konstantalar (item→kat, kassa cat→kat, ranglar nomi)
  target_zenit/page/investor_dashboard/
    investor_dashboard.py              # TEGILMAYDI (3115 qator — yangi kod bu yerga QO'SHILMAYDI)
    qarz_tushum.py                     # YANGI: replay yadrosi + whitelisted endpoint
    investor_dashboard.js              # yangi tab render metodlari qo'shiladi
    investor_dashboard.css             # .qt-* bloklari
```

Bitta whitelisted metod (guard — mavjud `_guard()` bilan bir xil rollar):

```python
@frappe.whitelist()
def get_qarz_tushum(to_date=None):
    """Butun seriya (birinchi SI'dan to_date gacha) + hosila agregatlar."""
```

Javob tuzilishi (frontend hech narsani qayta so'ramaydi, davr filtrlash client-side —
dizayndagi Hammasi/Sentyabr/Oktyabr/Noyabr tugmalari refetch'siz ishlaydi):

```jsonc
{
  "meta":   { "asof": "2026-12-03", "boshlanish": "2026-08-31", "oylar": ["2026-09", ...] },
  "kunlik": [ { "sana": "2026-11-26", "qarz": {"oquv":0,"forma":0,"kitob":0,"yotoq":0},
                "qarzdor_soni": 0, "tushum": {...}, "tolov_soni": 0, "nach": null } ],
                // nach != null bo'lgan kun — nachisleniya kuni; nach = bridge:
                // {"otgan_oy": x, "nachisleniya": x, "avansdan": x, "boshqa": x}
  "avans":  { "shu_oy_yopildi": 0, "shu_oy_soni": 0, "kelgusi": 0, "kelgusi_soni": 0,
              "undirilmaydigan": 0, "undirilmaydigan_soni": 0 },
  "aging":  { "oquv": [b0,b1,b2,b3], "forma": [...], "kitob": [...], "yotoq": [...] },
              // bucketlar replay'dagi ochiq SI residuallaridan (SI sanasi bo'yicha):
              // 0-30 / 31-60 / 61-90 / 90+ — "har tur o'z to'lovi bilan, eskisi birinchi"
  "sinflar": [ { "sinf": "1-sinf", "qarz": 0, "soni": 0 } ],       // Student.custom_sinf_guruh
  "top":     [ { "ism": "...", "sinf": "...", "oquv": 0, "forma": 0, "kitob": 0, "yotoq": 0,
                 "jami": 0, "kechikish": 86, "oylik": 0, "oxirgi_tolov": "2026-10-14" } ],
  "flow":    { "2026-11": { "eski_qarz": 0, "shu_oy": 0, "avans": 0 } },
              // "Tushum nimani yopdi": replay taqsimotidan to'g'ridan-to'g'ri chiqadi
  "boshqa_mijozlar": { "2026-11": 0 }   // customer_group != Student kassaga kirimi (flow 4-segmenti)
}
```

Frontend hisoblaydigan narsalar (backend'ga KIRMAYDI, dizayn JS'ida formulalar tayyor):
oy oxiri prognozi (oktyabr dumi sur'ati), "kuniga kerak" maqsad kartasi (qolgan ish kunlari,
yakshanba ish kuni emas), 5 kunlik bucketlar, undirish %, shkala/▲ clip (ikkinchi eng katta
kun bo'yicha shkala), dekabr prognoz taqsimoti.

## 7. UI: investor sahifasida qanday ko'rinadi

**Yangi BITTA tab** `{ key: "oquvchi", label: "O'quvchi qarzi va tushum" }` — "Qarzdorlik" tabidan
keyin. Mavjud tablar TEGILMAYDI ("Qarzdorlik" kontragent jadvali, "Kunlik kassa" — o'z o'rnida
qoladi; bu tab o'quvchi hikoyasi, ular umumiy moliya).

Tab ichida segment-toggle (mavjud `.tz-seg` naqshi, tuition tabidagidek):
**[ Debitorka | Kassaga tushum ]** — dizayndagi ikki canvas = ikki sub-ko'rinish.
Davr tanlagich (Hammasi / oylar) ikkala ko'rinish uchun umumiy, `this.qtPeriod` holatida.

Dizayndan birebir olinadigan bloklar:

| Sub-ko'rinish | Blok | Izoh |
|---|---|---|
| Debitorka | KPI qatori (ikki rejim: Hammasi/oy) | dizayndagi 6+6 karta |
| Debitorka | "Oy oxirigacha maqsad" + "Avans" kartalari | faqat joriy oyda |
| Debitorka | Kunlik qarz grafigi + tushum mini-grafigi | qo'lda div-bar (sahifada chart lib yo'q, naqsh bor) |
| Debitorka | Tooltip: kategoriya + bridge (1-sana) + o'tgan oy taqqosi | `nach` bridge'dan |
| Debitorka | Undirish % / Aging (kategoriya switcheri) | `aging` + kunlik seriyadan |
| Debitorka | Sinflar + Top qarzdorlar jadvali | `sinflar`, `top` |
| Tushum | KPI + kunlik bar + yig'ma chiziq (SVG polyline) | kunlik seriyadan |
| Tushum | 5 kunlik bucketlar + "Tushum nimani yopdi" | client-side + `flow` |
| Tushum | Oylar jadvali + Dekabr prognozi | client-side |

Ranglar (dizayn bilan bir xil, CSS o'zgaruvchi qilib): o'quv `#2490EF`, forma `#E86C13`,
kitob `#30A66D`, yotoqxona `#743EE2`. Light/dark — mavjud `.tz-inv` scope qoidalari.
**Raqamlar yaxlitlanmaydi** degan investor talabi bu tabda ham amal qiladi: KPI'larda mln
ko'rinishi dizayndagidek (`238,4 mln`), lekin tooltip/jadvalda to'liq son (`bsFmt`).

## 8. Maxsus holatlar va qarorlar

1. **"Undirilmaydigan qarz"** — ERP'da maxsus belgi yo'q. v1: `Student.enabled=0` bo'lgan
   qarzdorlar shu kartaga tushadi (dizayn ham "faol emas" deb izohlagan). Keyin xohlansa
   alohida check-field.
2. **"Boshqa mijozlar"** (tushum flow 4-segmenti) — `customer_group != 'Student'` bo'lgan
   Customer'lardan kassa hisoblariga Receive. Faqat flow'da ko'rsatiladi, qarz seriyasiga
   kirmaydi.
3. **25-sentyabr 671 mln kabi anomal kunlar** — shkala ikkinchi eng katta kun bo'yicha, ▲ belgi
   (dizayn yechimi). Ma'lumot "tuzatilmaydi" — bor holicha.
4. **Valyuta**: faqat UZS receivable oqimi (barcha o'quvchi SI'lari UZS — tekshirildi).
   USD kassaga tushgan kam sonli to'lovlar `received_amount`/deposit hisobi orqali
   so'm ekvivalentida emas — bunday PE uchraganda `base` summadan olinadi va alohida testda
   nazorat qilinadi.
5. **Kech kiritilgan (backdated) hujjatlar** tarixni o'zgartiradi — bu TO'G'RI xatti-harakat
   (replay har safar hujjatlardan quriladi), kesh TTL bilan yangilanadi. "O'sha kuni qanday
   ko'ringan edi" tarixi saqlanmaydi (kerak emas).
6. **Prod/lokal farqi**: lokal restore eski (SI'lar 01.10 gacha), dizayn raqamlari prod'niki.
   Lokal test o'z bazasi raqamlariga qarshi yoziladi, prod'da deploy'dan keyin dizayn
   raqamlari bilan solishtiriladi (26-noyabr: 238,4 mln / 99 qarzdor bo'lishi kutiladi).

## 9. Qurilish tartibi (bosqichlar)

1. **Yadro**: `moliya_kategoriya.py` + `qarz_tushum.py` replay — UI'siz, bench execute bilan
   2 ta nazorat testi (GL clamp mosligi, tushum jami mosligi).
2. **Debitorka ko'rinishi**: tab + KPI + kunlik grafik + tooltip/bridge + aging/sinf/top.
3. **Tushum ko'rinishi**: kunlik bar+chiziq, bucketlar, flow, prognozlar.
4. Lokal qabul: raqamlar Qarzdorlik tabi / O'quvchilar to'lovi tabi bilan o'zaro mos.
5. Prod deploy (foydalanuvchi o'zi commit/push qiladi): `git pull` → migrate shart emas
   (yangi doctype yo'q) → `bench build --app target_zenit` → restart. Tab JSON o'zgarmaydi —
   Page allaqachon ro'yxatda.

Keyingi bosqich (bu hujjatdan tashqarida): "To'lov kalendari" va "Reja va fakt" panellari —
foydalanuvchi dizaynni tugatgach, xuddi shu data-layer ustiga qo'shiladi (kalendarga `kunlik`
seriya yetarli; reja-fakt uchun Student.custom_monthly_payment / shartnoma rejasi kerak bo'ladi).
