# Budjet aylanmasi — to'liq arxitektura (jahon standarti)

> Holat: ARXITEKTURA BOSQICHI. Kod yozilmagan. Tasdiqlangandan keyin bosqichma-bosqich
> amalga oshiriladi. Asos: APQC benchmarklari, IMF virement qoidalari, Oracle/PeopleSoft
> Commitment Control modeli, klassik master-budget tuzilmasi, maker-checker nazorati.
> Tadqiqot hujjatlari: claude.ai/code/artifact/5b19639e (to'liq sikl),
> 16a68fad (tasdiqlash modellari).

## 0. Dizayn printsiplari

1. **Sikl to'liq**: strategiya → reja → tasdiqlash → ijro → nazorat → reviziya → keyingi sikl.
2. **Vazifalar ajratilgan** (maker-checker): kirituvchi ≠ tasdiqlovchi ≠ to'lovchi ≠ auditor.
3. **Nazorat to'lovda emas, majburiyatda**: `Sarflash mumkin = Limit − Band − Fakt`.
4. **Budjet qulflanadi, prognoz yashaydi**: tasdiqlangan raqam javobgarlik o'lchovi,
   operatsion signal — rolling prognoz.
5. **Har o'zgarish izli**: virement/amendment faqat hujjat bilan, versiyalar saqlanadi.
6. **Fakt bitta manbadan**: Kassa (docstatus=1) — hech qayerda qo'lda fakt kiritilmaydi.
7. **DDS kesimi hamma joyda**: har modda Operatsion / Investitsion / Moliyaviy.

## 1. Katta rasm — doimiy ma'lumotlar va yillik g'ildirak

```
DOIMIY (master data)                         YILLIK SIKL
┌──────────────────────┐      ┌─────────────────────────────────────────┐
│ Budjet Sozlamalari   │      │ 1 Farazlar → 2 Yillik Budjet (phasing)  │
│  (Single, DOA bilan) │      │ → 3 Ko'rik/himoya → 4 CEO tasdig'i      │
│ Modda Katalogi       │─────▶│ → Oy limitlari generatsiyasi            │
│  (egasi, qoidalari)  │      └─────────────────┬───────────────────────┘
└──────────────────────┘                        │
                                                ▼
OYLIK/KUNLIK IJRO                    ┌────────────────────┐
To'lov So'rovi ──funds check────────▶│  Budjet Oy Limiti  │◀──── Virement
      │  (DOA: avto / CEO)           │  (modda × oy)      │      (nol-sum)
      ▼                              └─────────┬──────────┘
  Navbat (kunlik) ── Tasdiqlash ──▶ Kassa ─▶ GL│= FAKT
                                               ▼
NAZORAT: Oy Yopilishi (variance izohlar, qulf) → Prognoz (rolling 1+11)
                → xulosalar keyingi yil farazlariga
```

## 2. Ma'lumotlar modeli (doctype'lar)

### 2.1 `Budjet Sozlamalari` (Single)
| maydon | tur | izoh |
|---|---|---|
| kompaniya | Link Company | |
| moliya_yili_boshi | Select (Sentabr/Yanvar) | QAROR: **Sentabr** (o'quv yili) |
| kunlik_zaxira | Float | kunlik navbat uchun minimal kassa qoldig'i (hozirgi 15 mln) |
| contingency_foizi | Percent | zaxira moddasi — DINAMIK, istalgan payt o'zgaradi |
| ceo_tasdiq_chegarasi | Float | QAROR: standart **0** — har bir so'rov CEO'ga boradi; keyin ko'tarsa bo'ladi |
| virement_chegarasi | Float | standart **0** — har virement ham CEO'ga; dinamik |
| variance_foiz / variance_summa | Percent / Float | izoh majburiy bo'ladigan og'ish chegarasi (10% / 5 mln, dinamik) |
| funds_check_rejimi | Select (Qattiq/Ogohlantirish) | limit yetmasa bloklash yoki faqat ogohlantirish |

QAROR bo'yicha DOA soddalashdi: avto-tasdiq yo'q (chegaralar 0), hamma narsa CEO'ga.
Chegaralar sozlamada dinamik qoladi — CEO keyin o'zi oshirishi mumkin, kod o'zgarmaydi.

### 2.2 `Budjet Modda Katalogi` (master, naming: `kod`)
Moddalar oylik hujjat ichida emas — DOIMIY katalogda yashaydi (jahon standartidagi
"chart of budget lines"). Oylik/yillik hujjatlar katalogga havola qiladi.

| maydon | tur | izoh |
|---|---|---|
| kod | Data (OP-01, INV-01, FIN-01…) | prefiks DDS kategoriyadan |
| nomi | Data | |
| turi | Select Tushum/Chiqim | |
| dds_kategoriya | Select Operatsion/Investitsion/Moliyaviy | |
| egasi | Link User | budget owner — og'ishga izohni shu odam yozadi |
| schyotlar / kirim_turi / party_turi / kalit / kassalar | hozirgi bog'lash qoidalari | fakt matching |
| taqsimot_default, sanalar | | oyni kunlarga yoyish |
| contingency | Check | zaxira moddasi belgisi |
| faol | Check | arxivlash o'rniga o'chirish YO'Q |

### 2.3 `Yillik Budjet` (submittable, naming `YB-.YYYY.`)
| maydon | tur |
|---|---|
| yil, holat (Qoralama/Ko'rikda/Tasdiqlangan/Qayta ko'rilgan) | |
| farazlar | Table → `Budjet Farazi` (nomi, qiymat, izoh): USD kursi, inflyatsiya, o'quvchi soni, o'rtacha to'lov… |
| qatorlar | Table → `Yillik Budjet Qatori` |
| tushum_jami, chiqim_jami, kategoriya jamlari | read-only |

`Yillik Budjet Qatori`: modda (Link katalog), yillik_summa, valyuta_summa ($),
phasing (Select: Teng 12 / O'quv mavsumi profili / Qo'lda), oy_01…oy_12 (Float).
Driver-asosli qatorlar: formula maydoni (masalan `oquvchi_soni * ortacha_tolov`)
farazlardan hisoblanadi — 2-bosqichda.

**on_submit** → har qator uchun 12 ta `Budjet Oy Limiti` yozuvi generatsiya qilinadi.

### 2.4 `Budjet Oy Limiti` (tizim yurituvchi, qo'lda tahrir YO'Q)
Commitment control o'qiydigan operatsion jadval.

| maydon | tur |
|---|---|
| yil, oy, modda (Link katalog) | unique birga |
| limit | Float — yillikdan kelgan + virementlar |
| manba | Link (Yillik Budjet / Virement / Amendment) |

O'zgarish FAQAT uchta yo'l bilan: yillik submit, Virement submit, Amendment.
Hisoblangan ustunlar (jonli query): band (tasdiqlangan ochiq so'rovlar),
fakt (Kassa), mavjud = limit − band − fakt.

### 2.5 `Tolov Sorovi` (mavjud doctype KENGAYADI)
Qo'shiladi: modda (Link katalog, avto-topiladi), tasdiq_holati
(Kutilmoqda/Tasdiqlandi/Rad), tasdiqlagan + tasdiq_vaqti, rad_sababi,
budjetdan_tashqari (Check, avto).

**validate — funds check**: mavjud(oy, modda) ≥ qolgan_summa, aks holda rejimga
qarab blok yoki ogohlantirish + budjetdan_tashqari=1 (bu belgi DOA bo'yicha har
doim CEO'ga boradi).

**Tasdiq oqimi**: summa ≤ DOA chegarasi va budjet ichida → avto Tasdiqlandi;
aks holda Kutilmoqda → CEO paneli orqali Tasdiqlandi/Rad. Navbat algoritmi FAQAT
Tasdiqlandi so'rovlarni to'laydi. Tasdiqlangan so'rov = BAND (encumbrance).

### 2.6 `Virement` (submittable, naming `VIR-.YYYY.-`)
| maydon | izoh |
|---|---|
| yil, oy | qaysi davr limiti |
| manba_modda, maqsad_modda, summa | nol-sum: jami o'zgarmaydi |
| sabab | majburiy matn |
| holat | Qoralama → Tasdiqlangan |

validate: manba moddada yetarli mavjud qoldiq; taqiqlar (masalan contingency'ga
QO'SHISH mumkin emas, faqat olish; oylik fondidan olish taqiqlangan — sozlamada).
on_submit: ikkala `Budjet Oy Limiti`ga qarama-qarshi yozuv. DOA: chegaragacha
moliyachi, undan katta CEO.

### 2.7 `Oy Yopilishi` (submittable, naming `OY-.YYYY.-.MM.`)
Oylik nazorat marosimining hujjati (world-class kadans: 5-kun kitob, 10-kun paket).

| bo'lim | mazmun |
|---|---|
| tekshiruvlar | checklist: taqsimlanmagan = 0; barcha so'rovlar yakuniy holatda; kassa qoldig'i GL bilan solishtirilgan |
| variance | Table → `Variance Izohi`: modda, reja, fakt, farq, foiz, sabab (majburiy agar \|farq\| > chegara), chora, egasi |
| submit | = oy QULFI: shu oyga yangi so'rov/virement kiritilmaydi; panel «yopilgan» belgisi |

### 2.8 `Prognoz` (rolling forecast, naming `PR-.YYYY.-.MM.`)
Budjetga parallel «hozirgi eng yaxshi baho» (1+11, 2+10…): fakt oylar + qolgan
oylar bo'yicha moddama-modda prognoz (boshlang'ich qiymat = qolgan limit, qo'lda
to'g'rilanadi). Budjetni O'ZGARTIRMAYDI — faqat boshqaruv signali. Panelda
«Reja / Prognoz / Fakt» uch ustun.

## 3. Rollar va vakolatlar

| rol | sikldagi o'rni | huquqlar |
|---|---|---|
| **Moliyachi** (Nigora_Moliya) | tuzadi, yuritadi | Yillik/Oylik qoralama, so'rov kiritish, virement (chegaragacha), prognoz, oy yopilishi tayyorlash |
| **Budjet egasi** (modda bo'yicha) | javob beradi | o'z moddasi bo'yicha taklif va variance izohi |
| **CEO** | tasdiqlaydi | Yillik Budjet submit, katta so'rovlar, katta virement, amendment, kapital xarajatlar |
| **Kassir** (Xojakbar_Operator) | ijro etadi | FAQAT tasdiqlangan navbat → Kassa; reja/so'rov tahriri YO'Q |
| **Budjet ko'ruvchi** | kuzatadi | hamma narsa read-only (investor/audit) |

Hozirgi ruxsatlardan farqi: Xojakbar'dan reja/so'rov tahriri olinadi (hozir to'liq
ochiq — maker-checker buziladi); Oylik submit Accounts Manager'dan CEO'ga o'tadi.

## 4. Interfeyslar

| sahifa | kim uchun | mazmun |
|---|---|---|
| `/app/budjet-paneli` (mavjud, kengayadi) | hamma | oylik reja/fakt/kunlik + «mavjud = limit − band − fakt» ustuni |
| `/app/yillik-budjet` | moliyachi, CEO | 12 oylik matritsa, farazlar, phasing, himoya rejimi |
| `/app/ceo-tasdiq` | CEO | kutilayotgan so'rovlar/virementlar inbox'i: summa, modda, qoldiqqa ta'siri, bir bosishda tasdiq/rad |
| `/app/kassa-prognoz` | moliyachi, g'aznachi | 13 haftalik dumalab prognoz (oy chegarasidan oshadi, dushanba yangilanadi) |

## 5. Amalga oshirish bosqichlari

| # | bosqich | nima beradi | hajm |
|---|---|---|---|
| 1 | **Poydevor**: Sozlamalar + Modda Katalogi (+ hozirgi oylik moddalarni katalogga ko'chirish skripti) | doimiy tuzilma, egalar | 1 kun |
| 2 | **Yillik Budjet** + phasing + Oy Limiti generatsiyasi; Oylik panel limitni yillikdan o'qiydi | to'liq reja qatlami | 2 kun |
| 3 | **Tasdiq oqimi**: so'rovda tasdiq_holati + DOA + CEO paneli; navbat faqat tasdiqlanganni to'laydi; kassir huquqlari qisqaradi | maker-checker yopiladi | 1–2 kun |
| 4 | **Commitment control**: funds check + band/mavjud formulasi panelda | ikki marta sarflash yopiladi | 1 kun |
| 5 | **Oy Yopilishi** + variance izohlar + oy qulfi | nazorat marosimi | 1 kun |
| 6 | **Virement + contingency + amendment** | qonuniy moslashuvchanlik | 1 kun |
| 7 | **Prognoz (rolling)** + 13 haftalik kassa ko'rinishi | boshqaruv signali | 1–2 kun |

Har bosqich mustaqil deploy bo'ladi; mavjud modul (kunlik navbat, Kassa oqimi,
fakt matching) saqlanib, ustiga quriladi.

## 6. Migratsiya (hozirgi holatdan)

1. BUD-2026-12 moddalari → Modda Katalogi (kod beriladi, egasi so'raladi).
2. Hozirgi `Oylik Budjet` 2-bosqichgacha ishlayveradi; keyin yillikning oylik
   kesimi + so'rov/ijro hujjati roliga o'tadi (reja manbasi — Oy Limiti).
3. `Tolov Sorovi` ma'lumotlari saqlanadi, yangi maydonlar default bilan to'ladi
   (eski so'rovlar tasdiq_holati=Tasdiqlandi deb belgilanadi).

## 7. Qabul qilingan qarorlar (2026-12-06, CEO/foydalanuvchi)

1. **Moliya yili = o'quv yili, SENTABR boshi.** Yillik Budjet davri sentabr–avgust
   (masalan YB-2026 = 2026-sentabr … 2027-avgust).
2. **Avto-tasdiq YO'Q: har bir xarajatni CEO ko'radi.** `ceo_tasdiq_chegarasi`
   sozlamada DINAMIK saqlanadi, standart qiymati 0 (hamma so'rov CEO'ga boradi).
   Keyinchalik CEO xohlasa chegara ko'tariladi (jahon amaliyatidagi DOA tayyor turadi).
3. **Tasdiqlovchi hozircha CEO yakka.** Budjet qo'mitasi — kelgusida: bir necha
   rahbar birga ko'rib chiqadigan organ (CEO rais, moliyachi kotib); arxitektura
   bunga tayyor (tasdiqlovchi rol sozlamada), lekin hozir qurilmaydi.
4. **Contingency (zaxira moddasi)** — kutilmagan xarajatlar uchun yillik rejada
   ajratib qo'yiladigan pul (favqulodda ta'mir, kutilmagan to'lov). DINAMIK:
   sozlamada foiz/summa istalgan payt o'zgartiriladi; olish faqat virement bilan.
5. **Variance izohi chegarasi** — mayda og'ishlarga byurokratiya bo'lmasligi uchun:
   faqat chegaradan katta og'ishga egasidan izoh talab qilinadi. DINAMIK:
   `variance_foiz` (standart 10%) va `variance_summa` (standart 5 mln) sozlamada.
6. **Oy qulfi QAYTA OCHILADI**: Oy Yopilishi hujjatini CEO/moliyachi bekor qilsa
   (sabab yozib) oy tahrirga ochiladi, keyin qayta yopiladi. Har ochish-yopish
   versiyada iz qoldiradi.
