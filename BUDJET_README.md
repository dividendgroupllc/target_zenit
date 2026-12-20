# Oylik budjet va to'lov kalendari — qo'llanma

Tizim bitta savolga javob beradi: **kassada ertaga, keyingi haftada va oy
oxirida qancha pul bo'ladi, qaysi to'lovga yetadi.**

Panel: **/app/budjet-paneli** — oltita ko'rinish, ISH OQIMI TARTIBIDA:
*Byudjet* (oy rejasi) → *Joylash* (xarajatlarni kunlarga taqsimlash) →
*Kalendar* (kunlik to'lovlar + CEO tasdig'i) → *Kassir* (ijro,
/app/kassir-navbati bilan bitta) → *Reja–Fakt* (Budget vs Actuals — nazorat) →
*13 hafta* (kassa prognozi). Sarlavhada «Bog'lanmagan fakt» qizil chipi —
moddaga tushmagan Kassa yozuvlari 0 bo'lguncha bosib bog'lab chiqiladi.

## Kim nima qiladi

| Rol | Nima qiladi |
| --- | --- |
| Moliyachi (Nigora_Moliya / Accounts User) | Yillik va oylik rejani TUZADI, to'lov so'rovi kiritadi — tasdiqlay olmaydi |
| **CEO** | Yillik/oylik budjetni submit qiladi; HAR BIR chiqim so'rovini paneldagi «CEO tasdig'i kutilmoqda» bo'limida tasdiqlaydi yoki rad etadi (chegara Budjet Sozlamalarida, hozir 0) |
| Kassir (Xojakbar_Operator) | FAQAT ijro: tasdiqlangan navbatni «Tasdiqlash → Kassa» qiladi; reja/so'rov tahriri yopiq |
| Budjet ko'ruvchi | Faqat ko'radi (investor, audit) |

Maker-checker zanjiri: moliyachi kiritadi → CEO tasdiqlaydi → kassir to'laydi.
Tasdiqlanmagan so'rov navbatga TUSHMAYDI; tasdiqlangan so'rov o'zgartirilsa —
avtomatik qayta tasdiqqa qaytadi.

## Birinchi oy rejasini tuzish

1. **Oylik Budjet** hujjatini oching (`/app/oylik-budjet/new`) yoki paneldagi
   «Yangi Oylik Budjet» tugmasi.
2. Sarlavha: `oy` (masalan `2026-12`), `USD kursi`, `minimal zaxira`
   (standart 15 mln). «Boshlang'ich qoldiqni ERP'dan olish» tugmasi barcha
   kassa/bank schyotlari qoldig'ini `boshlang'ich sana` boshiga yig'ib beradi
   (USD schyotlar kurs bilan so'mga o'giriladi); qo'lda to'g'rilash mumkin.
3. **Moddalar** jadvalini to'ldiring. Har moddaga **Kategoriya** (DDS
   klassifikatsiyasi) qo'yiladi: **Operatsion** (asosiy faoliyat),
   **Moliyaviy** (kredit, foiz, investor/ta'sischi), **Investitsion**
   (jihoz, qurilish, kapital xarid). Bo'sh qoldirilsa nomidan avtomatik
   taxmin qilinadi; submit'dan keyin ham o'zgartirsa bo'ladi. Panel reja va
   fakt ko'rinishlarida shu kategoriyalar bo'yicha guruhlab ko'rsatadi. ENG MUHIM QOIDA: har bir `Reja (so'm)`
   summasi **qo'lda** yoziladi — ERP faqat taklif beradi («O'tgan oy faktini
   yangilash» tugmasi `O'tgan oy fakti` ustunini to'ldiradi, reja ustuniga
   hech qachon yozmaydi).
   - Dollarli modda: `Summa ($)` to'ldirilsa `reja = $ × kurs` avtomatik;
     «Formulasiz (qo'lda)» belgilansa formula o'chadi.
   - `Kunlarga taqsimlash`: **Aniq sana** (`Sanalar` maydoniga `14,16`),
     **O'tgan oy profili** (o'quv to'lovi kabi oqimlar), **Ish kunlariga teng**
     (oshxona kabi), **Bir martalik** (faqat to'lov so'rovi orqali).
4. **Fakt bilan bog'lash qoidasi** — fakt shu qoidalar bilan Kassa'dan yig'iladi
   (tartib: schyot → kirim turi → kontragent turi → kalit so'z):
   - Chiqim moddasi: `Xarajat schyotlari` — har qatorda bitta schyot to'liq nomi
     (masalan `5231 - Oziq-ovqat mahsulotlari - TZ`).
   - Oylik kabi schyotsiz chiqim: `Kontragent turi bo'yicha` = Employee
     (vozvrat = Customer, investor to'lovi = Shareholder).
   - Tushum moddasi: `Kirim turi` (O'quv to'lovi va Yotoqxona / Kitob / Forma /
     Investor / Boshqa). `Elektr zaryad` uchun `Kalit so'z` = `zaryad`
     (Kassa izohidan topiladi).
   - Hech bir moddaga tushmagan yozuvlar **Taqsimlanmagan** qatorida ko'rinadi,
     yo'qolmaydi — oy oxirida bu qator 0 bo'lishi kerak.
5. **Submit** = tasdiqlash: hujjat qulflanadi. O'zgartirish — cancel + amend
   («Qayta ko'rilgan»), eski versiya saqlanadi.
6. Keyingi oyda «**Yangi oy rejasi**» tugmasi: moddalar nusxalanadi, har
   moddaning yoniga o'tgan oy FAKTI taklif sifatida chiqadi.

## Uch ekranning vazifa chegarasi

| Ekran | Gorizont | Pul manbasi | Javob beradigan savoli | Egasi |
| --- | --- | --- | --- | --- |
| **Kalendar** (panel) | joriy oy, kun donaligi | reja zanjiri (prognoz) | «Bu oy qachon qiyin bo'ladi, navbat qanday yotadi?» | moliyachi + CEO |
| **13 hafta** (panel) | 91 kun, hafta donaligi | reja zanjiri, oylar ulangan | «Chorakda kassa uziladimi — qachon, qancha?» | CEO + moliyachi (investor ko'radi) |
| **Kassir navbati** (/app/kassir-navbati) | faqat bugun + kechikkanlar | REAL kassa qoldig'i | «Hozir qo'ldagi pul bilan nimani to'layman?» | kassir |

Qoida: **Kalendar — rejalashtirish va CEO tasdig'i; 13 hafta — strategik likvidlik
(qizil haftani 1–2 oy oldin ko'rsatadi, rejasiz oylarni fosh qiladi); Kassir
navbati — ijro** (kutilayotgan kirim ko'rsatiladi, lekin hisobga olinmaydi,
kelgusi kunlar ko'rinmaydi). IJRO FAQAT kassir ekranida: «To'lash»/«Qisman»
QORALAMA Kassa ochadi — schyot va kassani kassir hujjatda tekshirib O'ZI
submit qiladi, so'rov shunda To'landi bo'ladi (avto-submit yo'q).

## Kunlik ish (buxgalter)

1. Panel → **Kalendar** → «+ To'lov so'rovi». Maydonlar: tip kontragenta, kassa,
   summa va **Xarajat moddasi (nima uchun)** — SCHYOT YOZILMAYDI: so'rov
   yozuvchi (CEO, ta'minotchi) schyotni bilmaydi; to'lov paytida kassir uchun
   schyot modda katalogidagi birinchi schyotdan AVTO qo'yiladi (Kassa'da).
   Qo'shimcha ikkitasi Kassa'ga o'tmaydi:
   - `Muhimlik`: **Majburiy** (zaxiradan ham o'tadi) → **Muddatli** (zaxira
     saqlanadi; muddati kelganda avtomatik Majburiy) → **Suriladigan** (pul ortsa).
   - `Qisman to'lash mumkin`: pul yetmasa yetgani to'lanadi, qolgani ertaga.
2. Navbat tartibi: muhimlik → asl sana (eskisi oldin) → summa (kattasi oldin).
   Surilgan to'lov asl sanasini saqlaydi — ertangi navbat boshida turadi.
3. **To'lash — kassir ekranida** (Kassir tabi yoki /app/kassir-navbati):
   CEO tasdiqlagan so'rovlar u yerda muddati o'tganlar tepada turadi.
   «To'lash» (pul yetmasa «Qisman») **QORALAMA Kassa** yaratadi — so'rovdan
   to'ldirilgan, schyot katalogdan faqat TAKLIF qilib qo'yilgan. Kassir
   Kassa hujjatida schyot/kassani tekshirib-tanlab **o'zi submit qiladi**
   (PE/JE shunda avtomatik chiqadi) — so'rov shunda To'landi bo'ladi.
   Kassa cancel qilinsa so'rov navbatga qaytadi. Ochiq qoralama turganda
   navbatda «Kassada ochish» tugmasi ko'rinadi (ikkinchi qoralama ochilmaydi).

## Hisob qoidalari (qisqa)

- Fakt faqat **Kassa (docstatus=1)**: Приход/Расход; `Перемещения/Конвертация`
  va **overdraft** kontragentlari (`Overdraft Kredit 400 ml`, `Bank overdraft`)
  jamiga kirmaydi — overdraft alohida qatorda.
- Panel so'mda; USD kassa yozuvlari `exchange_rate` (bo'lmasa budjet kursi)
  bilan o'giriladi.
- Oylik → kunlik **bir tomonlama**: qolgan reja = `max(0, reja − fakt − ochiq
  so'rovlar)` qolgan kunlarga yoyiladi; kunlik hech narsa oylik rejani o'zgartirmaydi.
- Kelgusi kun kirimi = taqsimlangan tushum rejasi + kiritilgan Приход so'rovlar.
  Payme/Click/terminal tushumi «yo'ldagi pul» sifatida KPI'da ko'rsatiladi.
- Pul havzasi **v1 da yagona** (kassalarga bo'linmagan) — texnik topshiriq
  ruxsat bergan soddalashtirish. Shu sabab misoldagi «46,5 dan 3,6» o'rniga
  yagona havzada 21,7 to'lanadi.
- Ish kunlari: Dush–Shan; yakshanba yopiq; bayramlar kompaniyaning
  `Default Holiday List`idan (yo'q bo'lsa faqat yakshanba).

## Texnik qismlar

- Doctype'lar: `Oylik Budjet` (submittable, BUD-YYYY-MM) + child `Budjet Moddasi`,
  `Tolov Sorovi` (submittable EMAS — holati har kuni o'zgaradi, to'langani qulflanadi).
- API: `target_zenit/target_zenit/api/budjet.py` — `get_panel(oy)`, `tasdiqlash(oy)`,
  `boshlangich_qoldiq_erpdan`, `yangi_oy_rejasi`, `otgan_oy_faktini_toldir`.
- Sahifa: `target_zenit/target_zenit/page/budjet_paneli/`.
- `Tolov Sorovi.party_type` ro'yxati Kassa bilan bitta mexanizmda sinxronlanadi
  (`setup/kassa_party_types.py`, Property Setter, har migrate'da).
- Rol `Budjet ko'ruvchi` `setup/budjet_rol.py` da (before_migrate) yaratiladi.
- Testlar: `doctype/oylik_budjet/test_oylik_budjet.py` —
  `bench --site <sayt> run-tests --module target_zenit.target_zenit.doctype.oylik_budjet.test_oylik_budjet`

## Ochiq savollar (buxgalter javobi kerak)

- Minimal zaxira qancha bo'lsin (hozir 15 mln)?
- Oylikni qisman (avans) to'lash tizimda ruxsat etilsinmi?
- Eski qarz rejasi foiz bilanmi yoki qo'lda summa bilanmi (hozir qo'lda)?
