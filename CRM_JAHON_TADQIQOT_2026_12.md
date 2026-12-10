# Jahon ta'lim CRM'lari tadqiqoti — TOP 5 tahlil (2026-12-10)

> Maqsad: Target Zenit (xususiy maktab, 1–11 sinf) uchun professional maktab CRM'ini
> yo'lga qo'yishdan oldin dunyodagi eng mashhur va foydali ta'lim CRM'larini o'rganish.
> Qamrov: maktablar (K-12), oliygohlar, kollejlar, kurslar/o'quv markazlari.
> Eslatma: 2026-08-04 dagi birinchi tadqiqot (`CRM_ARCHITECTURE.md`) shu hujjat bilan
> birga o'qilsin — u yerda OpenApply/Finalsite/LeadSquared chuqur solishtirilgan va
> qabul CRM yadrosi allaqachon qurilgan.

---

## 1. Bozor xaritasi — ta'lim CRM'lari 4 segmentga bo'linadi

| Segment | Yetakchilar | Xususiyati |
|---|---|---|
| **Oliygoh/universitet (Higher Ed)** | Slate, Salesforce Education Cloud, Ellucian CRM Recruit, Element451 | Katta hajm (minglab arizalar), marketing+qabul+bitiruvchi (advancement) birgalikda |
| **Xususiy K-12 maktablar** | OpenApply, Finalsite Enrollment, Veracross, Blackbaud K-12, FACTS | Oila-markazli, qabul + qayta ro'yxat (re-enrollment) + to'lov bir zanjirda |
| **Davlat K-12 (school choice)** | SchoolMint | Lotereya/taqsimot, okrug miqyosi — bizga mos emas |
| **Kurslar/edtech/o'quv markazlari** | Meritto (sobiq NoPaperForms), LeadSquared, HubSpot/Zoho (universal) | Yuqori hajmli lead, telecalling, WhatsApp, reklama ROI — rivojlanayotgan bozorlarga mos |

MDH bozori (AlfaCRM, МойКласс/Hollihop) `QARZDORLIK_CRM_TADQIQOT.md` da alohida o'rganilgan —
UX jihatdan bizga eng yaqin (telefon-markazli, qo'ng'iroq jurnali, oylik to'lov nazorati).

---

## 2. TOP 5 — batafsil tahlil

### 2.1 Slate (Technolutions) — AQSH oliygohlarida №1

- **Kim ishlatadi:** AQSH universitetlarining mutlaq ko'pchiligi; qabul bo'limi kuchli
  bo'lgan xususiy kollejlar. Narx: $30k/yildan (odatda ~$50k).
- **Kuchli tomonlari:**
  - **Konfiguratsiya chuqurligi tengsiz** — voronka, forma, xabar, hisobot hammasi
    kod yozmay quriladi (bizdagi Frappe doctype falsafasiga o'xshash).
  - Yagona yozuv: abituriyent butun hayot sikli davomida bitta profil (so'rov →
    ariza → talaba → bitiruvchi).
  - Ichki o'qish (reader) moduli: arizalarni komissiya a'zolari navbat bilan baholaydi.
  - Event boshqaruvi: ochiq eshiklar kuni, tur, intervyu — ro'yxat + avto-eslatma.
- **Zaif tomoni:** o'rganish egri chizig'i og'ir; kichik tashkilotga ortiqcha.
- **Bizga saboq:** baholash/intervyu bosqichini strukturali qilish (kim baholadi,
  qanday mezon, ball) — bizning Imtihon/Suhbat bosqichimizga "baholovchi varaqasi"
  qo'shish g'oyasi shu yerdan.

### 2.2 Salesforce Education Cloud — korporativ standart

- **Kim ishlatadi:** yirik universitetlar, xalqaro maktab tarmoqlari. Narx:
  $87–363/foydalanuvchi/oy — eng qimmat variant.
- **Kuchli tomonlari:**
  - **To'liq hayot sikli bitta platformada**: marketing (reklama kampaniyalari) →
    qabul → o'qish davri (success/advising) → bitiruvchi/homiy (advancement).
  - EDA/Education Data Architecture: **shaxs-markazli model** — bitta Contact,
    unga rollar (abituriyent, ota-ona, talaba) bog'lanadi. Veracross'dagi
    "single record" g'oyasi bilan bir xil.
  - Kuchli avtomatika (Flow), AI (Einstein/Agentforce): lead skoring, keyingi
    harakat tavsiyasi, chatbot.
  - Omnichannel: email/SMS/WhatsApp/telefoniya bitta timeline'da.
- **Zaif tomoni:** narx va joriy etish og'irligi (integrator kerak, oylar ketadi).
- **Bizga saboq:** shaxs/rol modeli — bizda Family + Student allaqachon shunga
  yaqin; muloqotning HAMMA kanali bitta timeline'ga yozilishi (bizda Communication
  + Instagram Message shu yo'lda).

### 2.3 OpenApply (Faria Education) — xalqaro xususiy maktablar standarti

- **Kim ishlatadi:** xalqaro/xususiy K-12 maktablar, ko'p-kampusli guruhlar.
  Narx: $3,000/yildan — segmentida eng arzonlaridan.
- **Kuchli tomonlari:**
  - **Ota-ona portali — bozordagi eng yaxshisi**: bitta akkauntda barcha farzandlar
    (aka-uka avto-bog'lanadi), ariza holati, checklist, hujjat yuklash, to'lov.
  - Checklist-boshqaruvli voronka: har bosqichda ota-ona keyingi qadamni ko'radi.
  - Qabuldan keyin ham ishlaydi: re-enrollment (yillik qayta ro'yxat) shu tizimda.
  - ManageBac/Atlas bilan ekotizim (Faria) — qabul → SIS uzatish silliq.
- **Zaif tomoni:** marketing-avtomatika (drip, reklama ROI) zaifroq — ko'pincha
  Finalsite bilan juftlikda ishlatiladi.
- **Bizga saboq (eng muhimi):** ota-ona portali va checklist. Bizning yadroda
  checklist hali yo'q (arxitekturada bor, kod yozilmagan) — keyingi bosqichda
  aynan shu qurilsin.

### 2.4 Veracross (yoki Finalsite Enrollment) — K-12 "hammasi bitta bazada"

- **Kim ishlatadi:** o'rta/yirik mustaqil K-12 maktablar. Narx: $20k–100k/yil.
- **Kuchli tomonlari:**
  - **"Single record" arxitektura**: bitta odam — bitta yozuv, u talaba ham,
    ota-ona ham, bitiruvchi ham bo'lishi mumkin; qabul, o'qish, billing,
    homiylik bitta bazada, integratsiyasiz.
  - Qabul CRM + SIS + billing + advancement to'liq ulangan: depozit to'landi →
    talaba yozuvi → to'lov jadvali avtomatik.
  - Finalsite Enrollment (alohida mahsulot, sobiq SchoolAdmin): **Stage + Status
    ikki darajali model** — bizning Admission Stage/Status aynan shundan olingan;
    xulq-asosli workflow (qaysi kontentga qiziqqaniga qarab keyingi xabar).
- **Zaif tomoni:** yopiq ekotizim, qimmat, kichik maktabga og'ir.
- **Bizga saboq:** qabul → Student → Tolov Rejasi zanjirini avtomatlashtirish.
  Bizda Student va Tolov Rejasi bor, lekin Admission Lead "Qabul qilindi"ga
  o'tganda Student avto-yaratilishi hali yo'q — bu Veracross'dagi asosiy qulaylik.

### 2.5 Meritto (sobiq NoPaperForms) / LeadSquared — rivojlanayotgan bozor modeli

- **Kim ishlatadi:** Hindiston/Osiyo kurslari, kollejlar, edtech; yuqori hajmli
  lead oqimi. LeadSquared ~$14,400/yil (10 user).
- **Kuchli tomonlari (bizning sharoitga eng yaqini):**
  - **Telecalling-markazli ish**: menejer paneli = navbatdagi qo'ng'iroqlar
    ro'yxati, har qo'ng'iroq disposition (ulandi/ulanmadi × natija), majburiy
    keyingi harakat + sana. Bizning Qarzdorlik CRM aynan shu modelda qurilgan.
  - **WhatsApp/SMS/qo'ng'iroq avtomatikasi**: ariza tugallanmasa signal, muddat
    eslatmalari, drip-kampaniyalar.
  - **Manba ROI**: qaysi reklama (Instagram/Google/referral) nechta qabul va
    qancha tushum berdi — so'mgacha.
  - Lead skoring + menejer unumdorligi (calls/day, konversiya, speed-to-lead).
- **Zaif tomoni:** maktab tushunchalari (oila, sinf, re-enrollment) yo'q — bu
  savdo mashinasi, SIS emas.
- **Bizga saboq:** speed-to-lead SLA (bizda bor — 24h ToDo), menejer leaderboard
  (bizda sotuv nazoratida bor), drip-ketma-ketliklar (hali yo'q).

### Byudjet/universal muqobillar (TOP 5 ga kirmadi, bilish foydali)
- **HubSpot** (bepul tier + $20/seat) va **Zoho CRM** ($14–52/user) — ta'limga
  maxsus emas, lekin kichik markazlar ko'p ishlatadi; kuchi marketing-avtomatikada.
- **Element451** — 2026 trendi: AI-agentlar (avto-javob, skoring, suhbat boti)
  kichik jamoaga katta jamoa ishini qildiradi.
- **AlfaCRM / МойКласс** (MDH) — telefon-markazli UX, oylik to'lov/davomat nazorati.

---

## 3. Barcha yetakchilar kelishgan umumiy yadro (jahon standarti)

1. **Kanonik voronka** (6–9 bosqich): Murojaat → Tashrif → Ariza (boshlandi/to'liq)
   → Imtihon/Suhbat → Taklif → **Depozit** → Qabul. Depozit alohida bosqich.
2. **Ikki darajali holat**: Stage + ichki Status (Active/Inactive/Waitlist).
3. **Oila-markazli / shaxs-markazli model**: yozuv oilada, farzandlar bog'lanadi;
   barcha muloqot bitta timeline'da.
4. **Checklist + ota-ona portali**: ota-ona keyingi qadamni doim biladi.
5. **Speed-to-lead**: birinchi aloqa 24 soat ichida (javob tez maktablar tanlanadi).
6. **Omnichannel inbox**: IG/Telegram/WhatsApp/SMS/qo'ng'iroq bitta oynada.
7. **Qabul = oxiri emas**: re-enrollment (yillik qayta ro'yxat) va retention ham CRM ishi.
8. **Analitika**: bosqichlararo konversiya (murojaat→ariza 20–35% benchmark),
   manba ROI, menejer unumdorligi, yillik taqqoslash.
9. **2026 trendi — AI qatlami**: lead skoring, avto-javob/chatbot, keyingi harakat
   tavsiyasi (Element451, Agentforce, Meritto AI).

---

## 4. Target Zenit uchun xulosa

**Tayyor tizim sotib olish mantiqsiz**: eng arzon mosi (OpenApply) $3k/yil, lekin
O'zbekiston kanallari (Instagram DM, Telegram, Payme/Click, UZS billing) yo'q;
bizda esa Frappe'da yadro allaqachon qurilgan (2026-08-04: Admission Stage/Status,
Family, Admission Lead + SLA, Inquiry, /ariza forma, voronka dashboard, Instagram
webhook kodi) va qarzdorlik CRM prodda ishlayapti.

**Strategiya: o'z CRM'imizni jahon naqshlari bo'yicha to'ldirish.** Kamchilik
(jahon standartiga nisbatan) ustuvorlik tartibida:

| # | Nima yetishmaydi | Qaysi tizimdan naqsh | Og'irligi |
|---|---|---|---|
| 1 | **Instagram integratsiyani jonlantirish** (SSL + Meta App Review; kod tayyor, enabled=0) | — (o'zimizniki) | Infra ishi |
| 2 | **Checklist + bosqich shablonlari** (hujjat, forma, tur, suhbat) | OpenApply | O'rta |
| 3 | **Telegram kanal** (O'zbekistonda asosiy; cold-outreach IGda taqiqlangan — driplar shu yerdan) | LeadSquared modeli | O'rta |
| 4 | **Qabul → Student avto-konversiya** (Lead "Qabul qilindi" → Student + Tolov Rejasi) | Veracross | Kichik-o'rta |
| 5 | **Ota-ona portali** (ariza holati, checklist, hujjat yuklash) | OpenApply | Katta |
| 6 | **Drip-avtomatika** (bosqich/segment bo'yicha rejali xabarlar, ariza tashlab ketilsa signal) | Meritto/LeadSquared | O'rta |
| 7 | **Re-enrollment moduli** (mavjud o'quvchilarni kelgusi yilga qayta ro'yxatdan o'tkazish kampaniyasi) | Finalsite/Veracross | O'rta |
| 8 | **Imtihon/suhbat baholash varaqasi** (mezon, ball, komissiya) | Slate | Kichik |
| 9 | **AI qatlami** (avto-javob tavsiyasi, lead skoring — Gemini bor) | Element451 trendi | Keyinroq |

---

## 5. Manbalar

- https://www.fullfabric.com/articles/best-crm-platforms-higher-education
- https://www.skolbot.ai/en-US/blog/crm-higher-education-comparison
- https://saascrmreview.com/crm-for-higher-education/
- https://apphero.tech/alternatives/salesforce-education-cloud
- https://www.guideflow.com/blog/admissions-and-enrollment-management-software
- https://www.edutrion.com/blog/best-admissions-software-for-private-schools
- https://sycamoreleaf.com/best-school-software-independent-k12-schools/
- https://www.lilachbullock.com/best-school-admissions-software/
- https://telecrm.in/blog/crm-for-educational-institutions/
- https://theadcompare.com/software/crm-for-education-training-institutes/
- https://resources.rework.com/tools/lead-management/best-leadsquared-alternatives
- Ichki: `CRM_ARCHITECTURE.md` (2026-08-04), `QARZDORLIK_CRM_TADQIQOT.md` (2026-10-05)
