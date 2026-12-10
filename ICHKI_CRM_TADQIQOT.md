# Ichki (o'quv) CRM tadqiqoti — direktor↔zavuch↔o'qituvchi↔tutor↔o'quvchi (2026-12-10)

> Maqsad: Target Zenit ichida **ichki CRM** yo'lga qo'yish — qabul/sotuv emas, balki
> maktab ichidagi munosabatlar: direktor, zamdirektor (zavuch), o'qituvchilar,
> tutorlar va o'quvchilar o'rtasidagi muammo/g'amxo'rlik/aralashuv jarayonlari.
> Jahonda bu segment **Student Success / Early Alert / Pastoral Care / MTSS**
> tizimlari deb ataladi — "ta'limdagi ichki CRM" aynan shu.
> Oldingi tadqiqotlar: `CRM_ARCHITECTURE.md` (qabul CRM, 2026-08), bu hujjat esa
> butunlay boshqa segment haqida.

---

## 1. "Ichki ta'lim CRM" nima? (jahon atamalari)

Tashqi CRM mijozni qabulgacha olib keladi; **ichki CRM o'quvchini muvaffaqiyatgacha
olib boradi**. Jahon bozorida bu 4 ta oqimga bo'lingan:

| Oqim | Nima qiladi | Yetakchilar |
|---|---|---|
| **Student Success CRM** (oliygoh) | Early alert → case → aralashuv → natija; har talabaga "g'amxo'rlik jamoasi" | EAB Navigate360, Starfish (Ellucian), Salesforce Student Success Hub |
| **Pastoral care / wellbeing** (K-12) | Tarbiyaviy kuzatuv, xavotir qaydlari, farovonlik, 360° o'quvchi ko'rinishi | SEQTA, iSAMS, Toddle, Schoolbox |
| **Safeguarding / case management** (K-12, UK standarti) | Maxfiy xavotir → mas'ul → xronologiya → yopilish; maxfiylik darajalari | CPOMS, MyConcern (Tes) |
| **Xulq + ota-ona aloqasi / MTSS** (K-12) | Xulq ballari (ijobiy/salbiy), ota-onaga real-time, darajali aralashuv (Tier 1/2/3) | ClassDojo, PowerSchool Behavior, Panorama Education, Branching Minds |

---

## 2. TOP 5 — batafsil tahlil

### 2.1 EAB Navigate360 — student success CRM etaloni (oliygoh)

AQSH oliygohlarida eng keng tarqalgan ichki CRM. AWS'da SaaS, "Coordinated Care
Network" g'oyasi: kampusdagi barcha bo'limlar bitta tarmoqda.

- **Early alert**: har qanday o'qituvchi talaba bo'yicha "bayroq" (flag) ko'taradi
  (davomat tushdi, baho yomon, xavotir) → tizim avtomatik to'g'ri mas'ulga yo'naltiradi.
- **Case management**: bayroqdan ish (case) ochiladi — egasi, muddati, harakatlar
  jurnali, yopilish sababi; bo'limlararo bitta elektron ish-papka.
- **Uchrashuvlar**: advisor/tutor bilan uchrashuv bron qilish, qayd (notes) yozish,
  kelmaganlik kuzatuvi.
- **Kampaniyalar**: xavf guruhiga (masalan, 2 hafta kelmaganlar) ommaviy targeted
  outreach + mobil ilova, SMS.
- **Analitika**: caseload dashboardlari (har mas'ulda nechta ochiq ish), xavf
  skoringi, AI yordamchilar (2026).
- **Bizga saboq:** **bayroq → avto-marshrut → ish** zanjiri — ichki CRM'ning yuragi.

### 2.2 Starfish (Hobsons→Ellucian) — flag/kudos modeli

Navigate360'ning asosiy raqibi (ko'p funksiyasi endi Navigate360'ga qo'shilgan).

- **Flag (xavotir) + Kudos (maqtov)** — ikkala yo'nalish ham qayd etiladi: salbiy
  signal bilan birga ijobiy e'tirof ham o'quvchi profiliga tushadi.
- **Success Network**: har talabaning profilida "uning jamoasi" — tutor, fan
  o'qituvchilari, psixolog — kim mas'ul ekani har doim ko'rinadi.
- **Case avto-ochilishi**: muayyan flag turi → avtomatik case + mas'ul (masalan,
  "3 marta dars qoldirdi" flagi → tutor'ga case).
- **Bizga saboq:** Success Network (o'quvchining "g'amxo'rlik jamoasi" profili) va
  ijobiy/salbiy signallar muvozanati.

### 2.3 SEQTA (Education Horizons, Avstraliya) — K-12 pastoral yadro

Avstraliya xususiy maktablarining standarti: o'qituvchi/o'quvchi/ota-ona uchta
portal, markazda **360° o'quvchi profili**.

- Bitta sahifada: baholar, davomat, xulq qaydlari, pastoral qaydlar, sog'liq
  yozuvlari, uchrashuvlar — o'qituvchi darsga kirishdan oldin o'quvchining to'liq
  rasmini ko'radi.
- **Xulq kuzatuvi + naqsh tahlili**: qaydlar yig'ilib trend chiqaradi (qaysi
  darslarda, qaysi kunlarda muammo) — erta aralashuvga asos.
- Pastoral qaydlarning **maxfiylik darajalari**: oddiy qayd hamma o'qituvchiga,
  nozik qayd faqat pastoral jamoaga.
- **Bizga saboq:** 360° profil — bizda signal ko'p (davomat, turniket, baho, AI
  tahlil, sharh) lekin BITTA KARTOCHKADA jamlanmagan. Eng katta bo'shliq shu.

### 2.4 CPOMS / MyConcern (Tes) — xavotir-ish boshqaruvi (UK standarti)

Britaniyaning deyarli barcha maktablarida majburiy amaliyot (KCSIE talabi).

- **Har qanday xodim xavotir yozadi** (2 daqiqalik forma: kim, nima, qachon,
  kategoriya) → belgilangan mas'ulga (DSL — bizda zavuch/psixolog) boradi.
- **Case xronologiyasi**: har harakat vaqt tamg'asi bilan, o'zgartirib bo'lmaydigan
  jurnal; ishlar ulanadi (aka-uka, bir hodisa bir nechta o'quvchi).
- **Qat'iy maxfiylik**: kategoriya bo'yicha kim ko'rishi aniq; anonim xabar berish
  kanali ham bor (MyConcern).
- Tes endi MyConcern'ni Class Charts (xulq) bilan ulayapti — xavotir yonida xulq,
  davomat, SEND ma'lumotlari ko'rinadi.
- **Bizga saboq:** xavotir qaydining STRUKTURASI (kategoriya, daraja, mas'ul,
  xronologiya) va maxfiylik qatlamlari. Bizning psixolog moduli shunga yaqin,
  lekin faqat psixolog ishlari uchun — umumiy xavotir oqimi yo'q.

### 2.5 ClassDojo / PowerSchool Behavior (+ Panorama MTSS) — xulq va aralashuv qatlami

- **ClassDojo** (bepul, boshlang'ich sinflar giganti): o'qituvchi dars davomida
  ijobiy/salbiy ball beradi, ota-ona real-time ko'radi; sinf qadriyatlariga
  bog'langan feedback. Kuchi — soddaligi va ota-ona jalb etilishi.
- **PowerSchool Behavior Support**: rasmiy xulq tizimi (sanksiya/mukofot
  bosqichlari, hisobotlar) — jiddiyroq maktab darajasidagi ramka.
- **Panorama / Branching Minds (MTSS)**: aralashuv darajalari — **Tier 1**
  (hammaga), **Tier 2** (kichik guruhga qo'shimcha yordam), **Tier 3** (individual
  reja); har aralashuvning maqsadi, muddati va NATIJASI o'lchanadi (ishladimi?).
  Panorama — tahlil kuchli, Branching Minds — jarayon/workflow kuchli.
- **Bizga saboq:** xulq ballari (ijobiy ham!) + aralashuvning natija bilan
  o'lchanishi ("suhbat o'tkazildi" emas, "davomat 60%→85% chiqdi").

---

## 3. Barcha tizimlar kelishgan umumiy yadro (ichki CRM jahon standarti)

1. **360° o'quvchi kartochkasi** — baho, davomat, xulq, xavotirlar, aralashuvlar,
   uchrashuvlar, ota-ona aloqasi BITTA sahifada.
2. **Early alert (bayroq)**: istalgan o'qituvchi 1–2 daqiqada signal beradi;
   tizim kategoriya bo'yicha avtomatik to'g'ri mas'ulga yo'naltiradi.
3. **Case management**: signal → ish (egasi, muddat, xronologiya, eskalatsiya,
   yopilish sababi). Og'zaki "aytib qo'ydim" yo'qoladi.
4. **G'amxo'rlik jamoasi (Success Network)**: har o'quvchida kim mas'ul —
   tutor, zavuch, psixolog — profilda aniq.
5. **Maxfiylik darajalari**: oddiy qayd hammaga, nozik qayd tor doiraga;
   o'zgartirilmas jurnal.
6. **Ijobiy signal ham qayd etiladi** (kudos/maqtov) — tizim faqat "jazo daftari"
   bo'lib qolmasligi uchun.
7. **Darajali aralashuv (MTSS)**: Tier 1/2/3 + har aralashuvning o'lchanadigan
   maqsadi va natijasi.
8. **Strukturali uchrashuvlar**: tutor↔o'quvchi 1:1, ota-ona suhbati — qayd,
   sana, kelishuvlar.
9. **Rolga mos dashboardlar**: direktor — butun maktab xavf xaritasi; zavuch —
   o'z bosqichi; tutor — o'z sinfi; o'qituvchi — o'z o'quvchilari.
10. **Ota-ona aloqa jurnali**: kim, qachon, nima haqda gaplashdi — hammasi
    o'quvchi kartochkasida.

---

## 4. Target Zenit'da hozir nima bor / nima yetishmaydi

**Bor (kuchli poydevor — signal manbalari deyarli to'liq):**
- Davomat + turniket (dalil↔tasdiq), Davomat Sabab, kun ko'rinishi;
- Baholash (FB/BSB/CHSB, 100 ballik chorak), AI tahlil (43 modul), o'quvchi sharhi,
  hisobot varaqi (PDF);
- Psixolog moduli — maxfiy suhbat+case (CPOMS naqshining boshlanishi!);
- Murojaat moduli — CEO↔Direktor eskalatsiya (case management'ning yuqori qavati);
- O'qituvchi kokpiti, direktor paneli, mobil qobiq + push (yetkazish kanali tayyor).

**Yo'q (jahon standartiga nisbatan bo'shliqlar, ustuvorlik bilan):**

| # | Bo'shliq | Naqsh manbai |
|---|---|---|
| 1 | **360° o'quvchi kartochkasi** — barcha signal bitta sahifada (hozir 5-6 panelga sochilgan) | SEQTA |
| 2 | **Xavotir (flag) oqimi** — istalgan o'qituvchi yozadi, kategoriya bo'yicha tutor/zavuch/psixologga avto-marshrut | Navigate360, CPOMS |
| 3 | **Umumiy case management** — psixologdan tashqari ishlar ham: egasi, muddat, xronologiya, eskalatsiya (muddat o'tsa zavuch→direktor) | CPOMS, Starfish |
| 4 | **Tutor roli + g'amxo'rlik jamoasi** — har o'quvchida kim mas'ul; tutor 1:1 uchrashuvlari qaydi | Starfish |
| 5 | **Xulq ballari (ijobiy+salbiy)** — hozir xulq umuman qayd etilmaydi | ClassDojo / PowerSchool |
| 6 | **Avto-bayroqlar** — qoidalar: "N kun ketma-ket kelmadi", "chorak bahosi X dan tushdi" → avto-case (ma'lumot bor, qoida dvigateli yo'q) | Navigate360 |
| 7 | **Aralashuv + natija o'lchovi** — Tier 2/3 rejalar, "ishladimi?" metrikasi | Panorama/Branching Minds |
| 8 | **Ota-ona aloqa jurnali** — suhbatlar strukturali qayd etilmaydi | SEQTA |
| 9 | **Direktor xavf xaritasi** — ochiq ishlar, muddati o'tganlar, xavf guruhidagi o'quvchilar dashboardi | Navigate360 caseload |

---

## 5. Arxitektura yo'nalishi (dastlabki taklif, tasdiqlanmagan)

- **Qayerda qurish:** o'qituvchi/tutor/o'quvchi kundalik hayoti Moodle'da
  (kokpit, panellar, mobil qobiq) → ichki CRM ham **Moodle plagin
  (local_targetzenit) ichida** qurilgani mantiqiy; Frappe tomonda faqat
  xodim-HR bog'lari qoladi. Bu Frappe=reja / Moodle=bajarilish chegarasiga mos.
- **Mavjud modullardan foydalanish:** psixolog case modeli umumiy case'ga
  kengaytiriladi (maxfiylik darajalari bilan); murojaat moduli eskalatsiya
  zinapoyasining yuqori pog'onasi bo'ladi; push obuna xabarnoma kanali.
- **Bosqichlar taklifi:** (1) Xavotir qaydi + avto-marshrut + oddiy case →
  (2) 360° kartochka (mavjud ma'lumotlarni jamlash) → (3) tutor roli + 1:1 →
  (4) avto-bayroq qoidalari → (5) xulq ballari → (6) aralashuv/natija + direktor
  xavf xaritasi.

**Ochiq savollar (foydalanuvchi bilan hal qilinadi):**
1. Tutor roli hozir rasman bormi (Designation'da) va bitta tutor nechta sinfga?
2. Xavotir kategoriyalari ro'yxati (o'zlashtirish/davomat/xulq/sog'liq/oilaviy...)
   va har birining default mas'uli kim?
3. Ota-onalar bu tizimni KO'RADIMI (ClassDojo modeli) yoki faqat ichki (CPOMS modeli)?
   Taklif: 1-bosqichda faqat ichki.
4. Xulq ballari kerakmi va qaysi sinflarda (boshlang'ichda kuchli ishlaydi)?
5. O'quvchining o'zi tizimda qatnashadimi (so'rov/check-in) yoki faqat obyektmi?

---

## 6. Manbalar

- https://www.umes.edu/caas/navigate360-student-success-early-alert-platform/
- https://sites.psu.edu/starfishinfo/navigate360/
- https://ibl.ai/resources/comparisons/eab-navigate-vs-starfish
- https://www.edutrion.com/blog/best-student-success-software-for-universities
- https://www.educationhorizons.com/solutions/seqta/pastoral-care
- https://www.tes.com/en-au/for-schools/seqta/student-wellbeing-management
- https://kinescope.com/edtech-map/myconcern
- https://esremedia.co.uk/blog/school-safeguarding-software-kcsie
- https://www.panoramaed.com/products/student-success
- https://content.mote.com/learn/landing/mtss-tools-for-schools
- https://www.teachfloor.com/blog/best-classdojo-alternatives
- https://www.toddleapp.com/learn/blog-post/how-we-made-pastoral-care-visible-fair-and-connected-with-toddle/
- Ichki: `CRM_ARCHITECTURE.md`, `QARZDORLIK_CRM_TADQIQOT.md`, psixolog/murojaat modullari
