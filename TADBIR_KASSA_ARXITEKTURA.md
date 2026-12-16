# Tadbir ↔ Kassa integratsiyasi — arxitektura

Sana: 2026-12-02 · Holat: AMALGA OSHIRILDI, lokalda 9 stsenariy testi o'tdi (prod qolgan)

> Amalga oshirishda bitta qaror o'zgardi (4-bo'lim): kompaniya bazaviy
> valyutasi **USD** ekan (GL ham USD'da) — shuning uchun to'langan summa
> GL Entry'dan emas, Kassa hujjatlaridan **so'mda** yig'iladi.

Maqsad: event manager kiritgan **Tadbir** hujjati uchun pul **Kassa** orqali
xarajat sifatida ajratiladi; to'lov kassaning mavjud xarajat oqimidan o'tadi
(xarajatlar bo'limida, kunlik kassada, DDS va investor dashboardda avtomatik
ko'rinadi); tadbir to'liq to'langanda hujjat holati **«To'langan»** bo'ladi —
xuddi Sales Invoice to'lovi kabi.

---

## 1. Tadqiqot xulosalari (mavjud tizim qanday ishlaydi)

### 1.1 Kassaning xarajat oqimi (allaqachon bor)

`Kassa` doctype (submittable) — barcha pul harakati shu yerdan o'tadi:

- `transaction_type = Расход` + `party_type = <xarajat papkasi>` bo'lsa,
  bu **xarajat operatsiyasi** (`is_expense_entry()`).
- Xarajat papkalari — CoA'dagi `5200 - Indirect Expenses - TZ` ichidagi
  **guruh** accountlar: `Xarajatlar - TZ`, `Budget xarajati - TZ`,
  `5230 - Oshxona - TZ`. Ular Kassa `party_type` select'iga
  `setup/kassa_party_types.py` orqali Property Setter bilan sinxronlanadi.
- Kassir papka ichidan **leaf** `expense_account` tanlaydi
  (`get_expense_accounts` query).
- Submit'da `create_expense_journal_entry()` → **Journal Entry**:
  `xarajat Dt / kassa Kt` (Приход-qaytarmada teskari). Multivalyuta
  (USD kassa) qo'llab-quvvatlanadi: JE kompaniya valyutasiga (UZS)
  kurs bilan yozadi. JE nomi `linked_doctype/linked_entry` ga saqlanadi.
- Cancel'da bog'langan JE ham cancel bo'ladi (`cancel_linked_entries`).

### 1.2 Sales Invoice to'lovi qanday «Paid» bo'ladi (namuna oqim)

Customer to'lovida Kassa Payment Entry yaratadi va uni ochiq Sales
Invoice'larga `references` orqali bog'laydi — SI holatini ERPNext'ning o'zi
(outstanding bo'yicha) Paid'ga o'tkazadi. **Tadbir ledger hujjati emas**
(party emas, invoice emas), shuning uchun bu mexanizmni to'g'ridan-to'g'ri
ishlatib bo'lmaydi — holatni o'zimiz hisoblaymiz (2.4-bo'lim), lekin naqsh
o'sha: *to'lov hujjati manba hujjatga bog'lanadi → manba hujjat holati
to'lovlar yig'indisidan avtomatik kelib chiqadi*.

### 1.3 Muhim topilma: hisob allaqachon bor va ishlatilmoqda

CoA'da **`Tadbirlar - TZ`** leaf account (parent: `Budget xarajati - TZ`;
kod papkani qattiq yozmaydi — hisobning haqiqiy parent'idan oladi) mavjud
va unda 2026-07-16 dan beri **17 ta GL yozuv** bor — kassir tadbir
xarajatlarini hozir ham shu hisobga qo'lda yozyapti, faqat ular hech qanday
Tadbir hujjatiga bog'lanmagan. Demak **yangi account yaratish shart emas** —
mavjudini rasmiy «tadbir hisobi» qilamiz (yo'q bo'lsa setup o'zi yaratadi,
3.3-bo'lim). Eski 17 yozuv tegilmaydi (ular Tadbirsiz umumiy xarajat bo'lib
qoladi).

### 1.4 «Xarajatlar bo'limida ko'rinishi» — qo'shimcha ish kerak emas

Kunlik kassa paneli, DDS hisoboti va investor dashboard xarajatlari **Kassa
hujjatlari + GL Entry** dan o'qiydi. Tadbir to'lovi oddiy Kassa «Расход»
bo'lgani uchun bularning hammasida avtomatik ko'rinadi.

---

## 2. Arxitektura qarori

**Minimal-invaziv yo'l: mavjud kassa xarajat oqimiga bitta havola qo'shamiz.**
Yangi to'lov doctype'i, yangi provodka turi, parallel oqim YO'Q.

```
Event manager                      Kassir                         Buxgalteriya (avto)
─────────────                      ──────                         ───────────────────
Tadbir yaratadi                    Kassa: Расход
 ├ xarajat itemlari                 ├ party_type: Xarajatlar - TZ
 ├ umumiy_summa (avto)              ├ expense_account: Tadbirlar - TZ
 └ holat: To'lanmagan               ├ tadbir: TDB-2026-00001  ◄── YANGI maydon
          │                         └ amount: 2 200 000
          │                                submit
          │                                  │
          │                                  ▼
          │                        Journal Entry (avto):
          │                          Tadbirlar - TZ   Dt 2 200 000
          │                          Kassa account    Kt 2 200 000
          │                                  │
          ▼                                  ▼
Tadbir.holat ◄──── qayta hisob ──── kassa.on_submit / on_cancel
 To'lanmagan → Qisman to'langan → To'langan
```

Nega shunday:
- Kassir uchun hech narsa o'zgarmaydi — o'rganib qolgan formasi, faqat
  «Tadbir» degan bitta yangi maydon (va u faqat Tadbirlar hisobida chiqadi).
- Buxgalteriya 100% mavjud JE yo'lidan yuradi — multivalyuta, cost center,
  cancel/amend, P&L, DDS hammasi tekinga ishlayveradi.
- Tadbir tomoni esa to'lov holatini o'zi kuzatadi.

---

## 3. Ma'lumotlar modeli o'zgarishlari

### 3.1 `Tadbir` doctype — yangi maydonlar

| Maydon | Turi | Izoh |
|---|---|---|
| `holat` | Select, read_only, in_list_view, in_standard_filter | `To'lanmagan` (default) \| `Qisman to'langan` \| `To'langan` |
| `tolangan_summa` | Currency, read_only | Kassadan ajratilgan jami (UZS, kompaniya valyutasida) |
| `qoldiq_summa` | Currency, read_only | `umumiy_summa − tolangan_summa` (manfiy bo'lsa 0 — ortiqcha to'lov holati izohda) |

Joylashuv: `section_jami` ichida `umumiy_summa` yonida (column break bilan).

Qo'shimcha:
- `links` bo'limiga Kassa connection: Tadbir formasining «Connections»
  panelida shu tadbirga yozilgan kassa hujjatlari ro'yxati ko'rinadi
  (`link_doctype: Kassa, link_fieldname: tadbir`).
- List view indikatorlari (`tadbir_list.js`): To'lanmagan=qizil,
  Qisman=sariq, To'langan=yashil.

### 3.2 `Kassa` doctype — yangi maydon

| Maydon | Turi | Izoh |
|---|---|---|
| `tadbir` | Link → Tadbir | `expense_account` dan keyin. `depends_on`: xarajat operatsiyasi va `expense_account` = tadbir hisobi. **`mandatory_depends_on`: expense_account = tadbir hisobi bo'lsa majburiy** — Tadbirlar hisobiga endi «egasiz» chiqim yozib bo'lmaydi (ma'lumot tozaligi; eski 17 yozuvga ta'sir qilmaydi, ular submitted) |
| `tadbir_info_html` | HTML | tanlangan tadbirning umumiy / to'langan / qoldiq kartochkasi (nachisleniya_html naqshi) |

JE'ga iz: `create_expense_journal_entry` da `je.user_remark` ga tadbir nomi
qo'shiladi (`Tadbir: TDB-2026-00001 — Konstitutsiya kuni`). GL darajasida
qo'shimcha maydon KERAK EMAS — bog'lanish Kassa.tadbir orqali.

### 3.3 Hisob (Account) — find-or-create setup

`target_zenit/setup/tadbir_account.py`:

```
get_tadbir_account(company) -> str
  1. account_name = "Tadbirlar", root_type = Expense, is_group = 0 → topilsa qaytaradi
  2. topilmasa: "Xarajatlar - <abbr>" papkasi ostida yaratadi
     (papka ham yo'q bo'lsa — Indirect Expenses ostida "Xarajatlar" guruhini ham)
```

- `after_migrate` ro'yxatiga qo'shiladi (mavjud naqsh: hooks.py).
- target.local va prod'da account allaqachon bor → setup faqat tekshiradi,
  hech narsa yaratmaydi (idempotent).
- Hisob nomi kodda bitta konstantada (`TADBIR_ACCOUNT_NAME = "Tadbirlar"`),
  kassa.js'ga whitelisted funksiya orqali beriladi — hardcode docname yo'q
  (abbr kompaniyaga qarab o'zgaradi).

---

## 4. Holat hisoblash algoritmi

**MUHIM TOPILMA (amalga oshirishda):** kompaniya bazaviy valyutasi **USD**
(Global Defaults ham USD) — GL Entry'dagi debit/kredit dollarda. Tadbir
narxlari esa hayotda so'mda aytiladi. Shuning uchun dastlabki «GL'dan
hisoblash» rejasi almashtirildi:

**Haqiqat manbasi — submitted Kassa hujjatlari, so'mda** (`TADBIR_VALYUTA =
"UZS"` konstantasi, tadbir.py):

```
har bir Kassa (tadbir=X, docstatus=1, Приход/Расход) uchun:
    summa = kassa.amount                     # UZS kassada aynan so'm
    agar cash_account_currency != UZS:
        summa *= get_exchange_rate(valyuta, UZS, kassa.date)   # USD kassa
    jami += summa (Расход) / -= summa (Приход — qaytarma)
```

Cancel docstatus filtri bilan chiqib ketadi (bog'langan JE kassa bilan birga
cancel bo'ladi — GL'ga qaramaslik xavfsiz, chunki kassa JE'ning yagona
yozuvchisi). Tadbir/Tadbir Xarajati'dagi barcha Currency maydonlar yashirin
`valyuta` (UZS) maydoniga bog'langan — forma $ emas, UZS ko'rsatadi.

Holat qoidasi (`Tadbir.tolovlarni_qayta_hisobla()`):

```
paid = yuqoridagi SQL
tolangan_summa = paid
qoldiq_summa   = max(umumiy_summa - paid, 0)
holat = To'lanmagan        agar paid <= 0.5
        To'langan          agar paid >= umumiy_summa - 0.5   (0.5 so'm epsilon)
        Qisman to'langan   aks holda
db_set bilan yoziladi (modified o'zgarmaydi, versiya shovqini yo'q)
```

Chaqirilish nuqtalari:
1. `Kassa.on_submit` — JE yaratilgandan KEYIN (linked_entry mavjud bo'lsin);
2. `Kassa.on_cancel` — JE cancel bo'lgandan keyin;
3. `Tadbir.validate` — itemlar tahrirlanganda (umumiy_summa o'zgarsa holat
   ham yangilansin; masalan to'lovdan keyin yangi xarajat qo'shilsa
   To'langan → Qisman to'langan ga qaytadi).

---

## 5. Foydalanuvchi oqimi (UX)

### 5.1 Event manager (Tadbir formasi)

- Tadbir + itemlar kiritadi, saqlaydi → holat «To'lanmagan».
- Formada **«Kassadan to'lash»** tugmasi (faqat qoldiq > 0 va Kassa'ga
  create ruxsati borlarga): yangi Kassa ochadi, oldindan to'ldirilgan —
  `transaction_type=Расход`, `party_type=Xarajatlar - <abbr>`,
  `expense_account=Tadbirlar - <abbr>`, `tadbir=<shu hujjat>`,
  `amount=qoldiq`. Event manager'da kassa ruxsati bo'lmasa — tugma yo'q,
  kassir o'zi kassadan kiritadi (quyida).
- Connections panelida barcha to'lovlari ko'rinadi.

### 5.2 Kassir (Kassa formasi)

- Odatdagidek Расход → Xarajatlar papkasi → `Tadbirlar` hisobi → endi
  **Tadbir** maydoni majburiy chiqadi; qidiruvda tadbir nomi + sanasi.
- Tadbir tanlanganda: info-kartochka (umumiy / to'langan / qoldiq) va
  `amount` bo'sh bo'lsa qoldiq bilan avto-to'ladi (qo'lda o'zgartirish
  mumkin — qisman to'lov).
- To'langan tadbirlar link qidiruvida default yashirin (filtr
  `holat != To'langan`), lekin qo'shimcha to'lov kerak bo'lsa nomi yozilsa
  topiladi (ortiqcha to'lovda ogohlantirish — bloklamaydi, 6.3).

---

## 6. Chekka holatlar

| # | Holat | Qaror |
|---|---|---|
| 6.1 | **Qisman/bo'lib to'lash** | Nechta Kassa hujjati bo'lsa ham jamlanadi; holat Qisman ↔ To'langan avtomatik |
| 6.2 | **Kassa cancel/amend** | on_cancel'da qayta hisob; GL is_cancelled=0 sharti bilan amend zanjiri ham to'g'ri |
| 6.3 | **Ortiqcha to'lov** | Bloklanmaydi (hayotda tadbir arzonga tushishi mumkin), submit oldidan ogohlantirish; holat To'langan, qoldiq 0, ortiqcha farq tadbir formasida izoh satrida ko'rinadi |
| 6.4 | **Qaytarma (Приход + tadbir)** | Qo'llab-quvvatlanadi — GL krediti to'langanni kamaytiradi, holat orqaga qaytishi mumkin |
| 6.5 | **USD kassadan to'lov** | Kassa summasi hujjat sanasidagi kurs bilan so'mga keltiriladi (kurs topilmasa — aniq xato xabari); amount avto-to'ldirish faqat UZS kassada |
| 6.6 | **To'lovdan keyin itemlar tahriri** | Ruxsat (Tadbir submittable emas); validate holatni qayta hisoblaydi. Himoya: to'lov boshlangan tadbirda `umumiy_summa`ni `tolangan_summa`dan pastga tushirishga urinishda ogohlantirish |
| 6.7 | **Tadbirni o'chirish** | Submitted Kassa bog'langan bo'lsa Frappe link-tekshiruvi o'zi bloklaydi |
| 6.8 | **Eski 17 GL yozuv** | Tegilmaydi; hisobotlarda «Tadbirlar» hisobining umumiy summasi tadbirlar yig'indisidan katta bo'lishi tabiiy (tarixiy qism) |
| 6.9 | **Tadbirlar hisobiga tadbirsiz chiqim** | Endi mumkin emas (mandatory_depends_on) — hisob «faqat Tadbir hujjatlari orqali» degan intizomga o'tadi |

---

## 7. Amalga oshirish rejasi (taxmin: bitta sessiya)

1. **Tadbir**: `holat/tolangan_summa/qoldiq_summa` maydonlari,
   `tolovlarni_qayta_hisobla()`, links (Connections), list indikatorlari,
   «Kassadan to'lash» tugmasi.
2. **setup/tadbir_account.py**: `get_tadbir_account()` + after_migrate.
3. **Kassa**: `tadbir` + `tadbir_info_html` maydonlari (kassa.json),
   kassa.js (filtr, info-kartochka, qoldiq avto-amount, majburiylik),
   kassa.py (validate'da tadbir↔hisob mosligi, on_submit/on_cancel'da
   qayta hisob, JE remark).
4. **Test (lokal)**: to'liq to'lov → To'langan; qisman 2 bo'lib → Qisman →
   To'langan; cancel → orqaga; USD kassadan → UZS'da to'g'ri jamlanishi;
   Приход qaytarma; item qo'shilganda To'langan → Qisman.
5. **Deploy (foydalanuvchi push'idan keyin)**: migrate prod'da; prod CoA'da
   «Tadbirlar - TZ» borligini setup tasdiqlaydi; Event Manager roliga
   kerak bo'lsa Kassa read ruxsati alohida ko'rib chiqiladi.

Eslatma (mavjud tuzoqlar): kassa.json tahririda `modified` oshiriladi;
doctype klass nomlari mosligi saqlanadi; bench console testlari stdin-fayl
orqali.

---

# 8. Retro-biriktirish va xarajat turi (2026-12-16)

Holat: KOD YOZILDI, lokalda 24/24 test o'tdi (prod qolgan).

## 8.1 Muammo

2-7 bo'limlardagi oqim faqat **oldinga** ishlaydi: kassir chiqim yozayotganda
tadbirni tanlashi kerak. Eski tadbirlarda esa pul allaqachon chiqib ketgan,
hujjat submitted, GL yozilgan. Lokal bazada: `Tadbirlar - TZ` hisobida 22 ta
kassa hujjati (18 submitted), shundan tadbirga bog'langani — 1 ta. Qolgan
tadbir chiqimlari transport/oziq-ovqat/xodim tabriklash hisoblarida tarqoq.

## 8.2 Nega Sales Invoice mexanizmi yaramaydi (tekshirildi)

Savol: «SI'dagi payment references kabi belgilab qo'yish mumkinmi?»

1. **SI'da «belgilash» yo'q** — Paid holati `outstanding_amount` dan, u esa
   GL'dagi debitor qatorlardan (`against_voucher`) hisoblanadi. SI ledger
   hujjati, Tadbir esa emas — unda outstanding tushunchasi yo'q.
2. **Ruxsat etilgan reference doctype'lar yadroda qattiq yozilgan** —
   `payment_entry.py: get_valid_reference_doctypes()`. HRMS buni
   `override_doctype_class` bilan kengaytirgan (Expense Claim) — ya'ni
   texnik yo'l bor, lekin PE klassini HRMS allaqachon override qilgan
   (ikkinchi override to'qnashadi).
3. **Eng muhimi: kassa xarajati Payment Entry emas, Journal Entry** —
   `create_expense_journal_entry()`. JE'da `references` jadvali yo'q.

**Hal qiluvchi dalil (doctype tanlovidan qat'i nazar):** har qanday ledger
hujjati (Purchase Invoice / Expense Claim / JE) submitda GL'ga xarajat yozadi.
Eski tadbirda xarajat GL'da allaqachon bor → **ikki marta sanaladi**. Shuning
uchun Tadbir ledger hujjati BO'LMASLIGI kerak — bu uning kuchi, kamchiligi emas.

Qatlamlar: **Tadbir** = reja/registr (GL'ga tegmaydi) · **Kassa** = pul va
yagona GL yozuvchisi · **Tadbir Xarajat Turi** = reja kesimi.

## 8.3 Amalga oshirilgani

### Kassa
| Maydon | O'zgarish |
|---|---|
| `tadbir` | **`allow_on_submit: 1`** — submitted hujjatni cancel qilmasdan tadbirga biriktirish |
| `tadbir_ulushi` | YANGI Currency, allow_on_submit — Payment Entry'dagi `allocated_amount` analogi: chiqimning qancha qismi tadbirga tegishli (bo'sh = to'liq summa) |

`kassa.py`:
- `before_update_after_submit` → `validate_tadbir_retro()`: qoralamadagidan
  **yumshoqroq** — hisob mosligi bloklamaydi, faqat ogohlantiradi (tarixiy
  chiqimlar transport/oziq-ovqat hisoblarida qolaveradi, GL tabiati to'g'ri).
  Bloklanadigan holatlar: Перемещения/Конвертация, kontragentli to'lov
  (Payment Entry — xarajat emas, ikki marta sanash xavfi), ulush > summa.
- `on_update_after_submit` → eski va yangi tadbir **ikkalasi** qayta hisoblanadi
  (havola boshqa tadbirga ko'chirilsa ham to'g'ri) + `add_comment` audit izi
  (`track_changes` Version'ni o'zi yozadi).

> MUHIM: `validate()` update_after_submit'da **ishlamaydi** (frappe
> `run_before_save_methods`) — shuning uchun tekshiruv `before_update_after_submit` da.

### Tadbir
- `tolangan_summa()` endi `tadbir_ulushi`ni hisobga oladi (bo'lsa — o'sha, aks
  holda to'liq `amount`).
- `biriktirish_uchun_chiqimlar()` — PE'dagi «Get Outstanding Invoices» analogi.
  Default: **faqat `Tadbirlar` hisobi** va tadbir sanasidan ±45 kun. Nega:
  boshqa xarajat hisoblarida minglab chiqim bor, kerakli hujjat 200 qatorlik
  limitdan tushib qoladi (test 2e aynan shuni ushladi). Tartib —
  Tadbirlar hisobidagilar doim yuqorida; limitga tiqilsa `kesilgan: True`
  qaytadi va dialog buni aytadi.
- `chiqimlarni_biriktir(tadbir, kassalar, ulushlar, uziladiganlar)` — biriktirish
  va uzish bitta chaqiruvda. Ruxsat: **Tadbir'ga `write`**; Kassa
  `ignore_permissions` bilan saqlanadi (event manager'da kassa huquqi yo'q va
  bo'lmasligi kerak — metod faqat `tadbir`/`tadbir_ulushi` ni o'zgartiradi).
- `reja_fakt()` + formadagi `tolovlar_html`: chap ustun — reja xarajat **turi**
  bo'yicha, o'ng ustun — fakt xarajat **hisobi** bo'yicha, pastda biriktirilgan
  chiqimlar ro'yxati. Kesimlar ataylab har xil: rejani event manager turda
  yozadi, faktni buxgalteriya hisobi belgilaydi.

### Tadbir Xarajat Turi (yangi doctype)
`tur_nomi` (unique, autoname) · `xarajat_hisobi` (Link Account, leaf+Expense
tekshiruvi) · `faol`. `Tadbir Xarajati` ga `xarajat_turi` Link qo'shildi.
Seed (`setup/tadbir_xarajat_turi.py`, after_migrate, idempotent): Ofarmleniya,
Oziq-ovqat, Transport, Sovg'a / mukofot, Texnika / ijara, Reklama / banner,
Boshqa — hisob nomi muhitda topilmasa tur hisobsiz yaratiladi.

Kelajakdagi tadbirlarda tur **majburiy emas** va to'lovning default hisobini
o'zgartirmaydi (default baribir `Tadbirlar - TZ` — rahbariyatga «tadbirlarga
jami qancha ketdi» bitta hisobda turgani qulay). Tur — reja kesimi va
«reja vs fakt» tahlili uchun.

## 8.4 Lokal test natijasi (24/24)

Eski «1 avgust tadbiri» stsenariysi: tadbir retro yaratildi → avgust
chiqimlari topildi → KASSA-2026-00221 (12.5 mln) + KASSA-2026-01198 (20 mln)
biriktirildi → **To'langan**. Tekshirilgani: GL Entry soni va debit/kredit
yig'indisi **o'zgarmadi** (38917 / 27 991 343.67), kassa hujjatlari submitted
qoldi, comment + Version izi yozildi, qisman ulush (500 000) to'g'ri sanaldi,
Transport hisobidagi chiqim bloklanmasdan biriktirildi va hisobi o'zgarmadi,
uzishda holat orqaga qaytdi va ulush tozalandi, boshqa tadbirga band hujjat
o'tkazib yuborildi, kontragentli to'lov rad etildi, reja/fakt kesimlari to'g'ri.

## 8.5 Ma'lum cheklov

Bitta kassa hujjati — bitta tadbir (`tadbir_ulushi` faqat summani qisqartiradi,
bo'lib bermaydi). Agar bitta avans ikki tadbirga tegishli bo'lsa: asosiysiga
ulush bilan biriktiriladi, ikkinchisi ochiq qoladi. Ko'p-ko'p bog'lanish kerak
bo'lsa — Kassa'ga child table kerak (hozir talab yo'q).

## 8.6 Deploy

1. Foydalanuvchi push qiladi;
2. prod'da `bench migrate` — `tadbir_xarajat_turi` seed o'zi ishlaydi,
   `Transport`/`Oziq-ovqat` turlariga prod CoA'dagi hisoblar bog'lanadi;
3. Event manager eski tadbirlarni yaratib (sana o'tmishda), «Mavjud chiqimni
   biriktirish» orqali 18 ta tarixiy chiqimni taqsimlaydi — provodkaga tegmasdan.
