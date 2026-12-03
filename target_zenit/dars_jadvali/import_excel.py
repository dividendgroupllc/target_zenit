# Copyright (c) 2026, Target Zenit
# Maktabning mavjud "Umumiy dars jadvali" Excel faylini tizimga ko'chirish.
#
# Fayl formati (barqaror):
#   A ustun = kun (birlashtirilgan katak), B = dars №, C = vaqt, D..W = 20 sinf
#   Yacheyka: "FAN\nO'qituvchi"  yoki  "FAN (N daraja)\nHigh: X\nMiddle: Y\nLow: Z"
#
# Bosqichlar (har biri idempotent):
#   1 fanlar (Course)  2 o'qituvchilar (Instructor)  3 guruh+blok  4 jadval yozuvlari
#
# Ishga tushirish:
#   bench --site <sayt> execute target_zenit.dars_jadvali.import_excel.import_all \
#       --kwargs "{'path':'/home/user/Downloads/Umumiy_dars_jadvali.xlsx','dry_run':1}"
from __future__ import annotations

import json
import re

import frappe

from target_zenit.ism_sync import instructor_topish

KUNLAR = ["Dushanba", "Seshanba", "Chorshanba", "Payshanba", "Juma", "Shanba"]

# Fan kodi -> to'liq nom (Excel "Izoh" varag'i va umumiy bilim asosida)
FAN_NOMLARI = {
	"MATH": "Matematika", "ENGLISH": "Ingliz tili", "RUS": "Rus tili",
	"UZBEK": "O'zbek tili", "CHINESE": "Xitoy tili", "SCIENCE": "Tabiiy fanlar",
	"PHYSICS": "Fizika", "GEO": "Geografiya", "HISTORY": "Tarix",
	"HIST.U": "O'zbekiston tarixi", "HIST.W": "Jahon tarixi", "IT": "Axborot texnologiyalari",
	"AI": "Sun'iy intellekt", "ROBOTICS": "Robototexnika", "CHESS": "Shaxmat",
	"ART": "Tasviriy san'at", "MUSIC": "Musiqa", "P.E / GYM": "Jismoniy tarbiya",
	"MENTAL.M": "Mental matematika", "MOR EDU": "Axloq tarbiyasi",
	"PER DEV": "Personal Development", "G PRES": "Group presentation",
	"FINANCE": "Moliya", "BUS": "Business", "ECO": "Economics",
	"HOMEWORK": "Uy vazifasi soati", "EXTRA": "Qo'shimcha dars", "CHOICE": "Tanlov darsi",
}

# Jadvaldagi qisqa ism -> Employee'dagi to'liq ism (transliteratsiya farqlari)
EMPLOYEE_MAP = {
	"Erdullaeva J.": "Yerdullayeva Janar",
	"Matyakubov L.": "Matyaqubov Lutfullo Habibullo o'g'li",
	"Karimxonov Abbos": "Karimkhonov Abbosxon Doniyorxon o'gli",
	"Abdug'aniyev F.": "Abduganiyev Firdavsbek Xabibullo o'gli",
	"Djiyenbayeva R.": "Djiyenbaeva Robiya Ilyasovna",
	"Mo'minjonov I.": "Mominjonov Ilyosbek Shuxrat o'gli",
	"Anvarovna X.": "Dadaboyeva Xosiyat Anvar qizi – 2 B",
	"Nigmatov M.": "Muhammadsodiq Nigmatov",
	"MR Dileep Mani": "Dileep Mani",
	"Rasulova M.": "Rasuleva Malika Olimovna",
	"Anorqulov Lazizbek": "Anorqul Lazizbek Alisher o'gli",
	"Botirova Surayyo Z.": "Botirova Surayyo",
	"Mamatov Diyor": "Mamatov Dior Orifovich",
	"Maulenova A.": "Maulenova Aydin Muxambetovna",
	"Muxammadjonova D.": "Durdona Muxammadjonova Rustamjon qizi",
	"Adilova N.": "Adilova Nigora Baxadirovna",
	"Adilova Nigora": "Adilova Nigora Baxadirovna",
	"Abdumajidova S.": "Abdumajidova Shoxsanam Ikromjon qizi",
	"Abdugulomova M.": "Abdugulomova Muxlisaxon No'monxon qizi",
	"Abdug'afforov A.": "Abdug'afforov Abdurashid Abduvali o'gli",
	"Fozilova N.": "Fozilova Nargiza Shuxrat qizi 1B",
	"Musulmonov M.": "Musulmonov Mamarajab Panji o'gli",
	"Usmonov I.": "Usmonov Ismoil",
	"Adxamov Nasrullo": "Adxamov Nasrullo Ikromjon o'g'li",
	"Boboyeva Sabrina": "Boboyeva Sabrina Lutfullayevna",
	"Saidazizova F.": "Saidazizova Farangiz Zinatilla qizi",
	"Kabulov J.": "Kabulov Jamshid Ilxomovich",
	"Lucille J. Ilao": "Lucille Johnalyn Ilao – 2 A",
	"Nida Umair": "Nida Umair – 4 A",
	"Glory Ilao": "Glory Ilao",
	"Poziljonova N.": "Polvonova Nigina",
}

# To'liq ismlar (skrinshotlardan) — Instructor nomi sifatida ishlatiladi
TOLIQ_ISM = {
	"Erdullaeva J.": "Erdullaeva Janar", "Matyakubov L.": "Matyakubov Lutfullo",
	"Abdumajidova S.": "Abdumajidova Shoxsanam", "Fozilova N.": "Fozilova Nargiza",
	"Abdugulomova M.": "Abdugulomova Muxlisaxon", "Musulmonov M.": "Musulmonov Mamarajab",
	"Anvarovna X.": "Anvarovna Xosiyat", "Adilova N.": "Adilova Nigora",
	"Abdug'aniyev F.": "Abdug'aniyev Firdavsbek", "Saidahmadov M.": "Saidahmadov Muhammadali",
	"Abdug'afforov A.": "Abdug'afforov Abdurashid", "Dushayev Fayoz": "Dushayev Fayoz Anvarovich",
	"Kabulov J.": "Kabulov Jamshid Ilhomovich", "Mamatov Diyor": "Mamatov Diyor Orifovich",
	"Usmonov I.": "Usmonov Ismoil", "Nigmatov M.": "Nigmatov Muhammadsodiq",
	"Poziljonova N.": "Poziljonova Nigina", "Saidazizova F.": "Saidazizova Farangiz",
	"Mo'minjonov I.": "Mo'minjonov Ilyosbek", "Djiyenbayeva R.": "Djiyenbayeva Robiya Ilyasovna",
	"Maulenova A.": "Maulenova Aydin Muhambetovna", "Saydaxmedova S.": "Saydaxmedova Sevara",
	"Muxammadjonova D.": "Muxammadjonova Durdona", "Lucille J. Ilao": "Lucille Johnalyn Ilao",
	"MR Dileep Mani": "Dileep Mani", "Rasulova M.": "Rasulova Malika",
	"Botirova Surayyo Z.": "Botirova Surayyo", "Muxtorov Husan": "Muxtorov Husan",
}

VAKANTLAR = {"AI VACANT", "Chess vakant", "Music vakant", "TUTOR", "Personal Development"}



def _fayl_yoli(path: str) -> str:
	"""Fayl yo'lini aniqlaydi. Uch xil ko'rinishni qabul qiladi:
	  - to'liq yo'l: /home/user/Downloads/Umumiy_dars_jadvali.xlsx
	  - Frappe File URL: /files/Umumiy_dars_jadvali.xlsx yoki /private/files/...
	  - faqat fayl nomi: Umumiy_dars_jadvali.xlsx  (File doctype'dan topiladi)
	Shu sababli serverga SSH bilan fayl ko'chirish shart emas — Desk'dan
	(/app/file) yuklab, nomini berish kifoya."""
	import os

	if path.startswith("/files/"):
		return frappe.get_site_path("public", "files", os.path.basename(path))
	if path.startswith("/private/files/"):
		return frappe.get_site_path("private", "files", os.path.basename(path))
	if os.path.isabs(path) and os.path.exists(path):
		return path

	# fayl nomi bo'yicha File doctype'dan qidirish (eng oxirgi yuklangani).
	# DIQQAT: Frappe bir xil nomli fayl bo'lsa nomiga hash qo'shadi
	# (Umumiy_dars_jadvali7735ee.xlsx) — shuning uchun LIKE bilan qidiramiz.
	nom = os.path.basename(path)
	asos, kengaytma = os.path.splitext(nom)
	f = frappe.db.get_value(
		"File", {"file_name": nom}, ["file_url", "is_private"], order_by="creation desc", as_dict=True
	)
	if not f:
		f = frappe.db.get_value(
			"File",
			{"file_name": ["like", f"{asos}%{kengaytma}"]},
			["file_url", "is_private"],
			order_by="creation desc",
			as_dict=True,
		)
	if not f:
		mavjud = frappe.get_all(
			"File",
			filters={"file_name": ["like", "%.xlsx"]},
			fields=["file_name", "file_url"],
			order_by="creation desc",
			limit_page_length=15,
		)
		royxat = "\n".join(f"  - {x.file_name}" for x in mavjud) or "  (hech qanday .xlsx yuklanmagan)"
		frappe.throw(
			f"Fayl topilmadi: {nom}\n\nServerda mavjud .xlsx fayllar:\n{royxat}\n\n"
			"Yechim: Desk'da /app/file sahifasiga faylni yuklang, "
			"yoki to'liq yo'lini bering (masalan /home/frappe/Umumiy_dars_jadvali.xlsx)."
		)
	papka = "private" if f.is_private else "public"
	return frappe.get_site_path(papka, "files", os.path.basename(f.file_url))


# ------------------------------------------------------------------ o'qish
def _oqish(path: str):
	import openpyxl

	wb = openpyxl.load_workbook(_fayl_yoli(path), data_only=True)
	ws = wb["Umumiy jadval"]
	sinflar = [ws.cell(4, c).value for c in range(4, ws.max_column + 1)]
	yacheykalar = []
	kun = None
	for r in range(5, 55):
		d = ws.cell(r, 1).value
		if d:
			kun = str(d).strip()
		no = ws.cell(r, 2).value
		for i, c in enumerate(range(4, ws.max_column + 1)):
			v = ws.cell(r, c).value
			if not v:
				continue
			sinf = sinflar[i]
			for yach in _katak_parse(str(v), kun, int(no), sinf):
				yacheykalar.append(yach)
	return sinflar, yacheykalar


def _katak_parse(matn, kun, dars, sinf):
	"""Bitta katakni yacheyka(lar)ga aylantiradi (eski importёр formatiga mos).

	Yangi Excel formati: daraja/track darslar `FAN Track\\nUstoz` JUFTLARI bilan
	yoziladi (masalan `MATH High\\nT1\\nMATH Middle\\nT2\\nMATH Low\\nT3`,
	`IT CyberSecurity\\nT1\\nIT Mobile\\nT2\\n...`). Bu funksiya ularni eski
	`FAN (N daraja)` + `Track: Ustoz` ko'rinishiga keltiradi — shunda qolgan
	importёр mantig'i (blok/daraja/qo'shma) o'zgarishsiz ishlaydi.
	"""
	satrlar = [p.strip() for p in matn.split("\n") if p.strip()]
	if not satrlar:
		return []
	# Ko'p (fan, ustoz) jufti bo'lsa (juft son, 4+): bo'linish/daraja katagi
	if len(satrlar) >= 4 and len(satrlar) % 2 == 0:
		juftlar = [(satrlar[k], satrlar[k + 1]) for k in range(0, len(satrlar), 2)]
		fanlar = [j[0] for j in juftlar]
		birinchi = {s.split(" ", 1)[0] for s in fanlar}
		if len(birinchi) == 1:
			# Bir xil bazaviy fan, bir nechta track/daraja -> "FAN (N daraja)"
			baza = fanlar[0].split(" ", 1)[0]
			oqit = []
			for fan, ustoz in juftlar:
				track = fan[len(baza):].strip() or "—"
				oqit.append(f"{track}: {ustoz}")
			return [{"kun": kun, "dars": dars, "sinf_qisqa": sinf,
			         "fan_matn": f"{baza} ({len(juftlar)} daraja)", "oqituvchilar": oqit}]
		# Turli bazaviy fan (ELEKTIV/tanlov, masalan ENGLISH CLUB + MATH CLUB):
		# har juft alohida fan, LEKIN bir slotda parallel (bitta blokda) — konflikt
		# bo'lmasligi uchun `elektiv` belgilaymiz.
		return [{"kun": kun, "dars": dars, "sinf_qisqa": sinf,
		         "fan_matn": fan, "oqituvchilar": [ustoz], "elektiv": True}
		        for fan, ustoz in juftlar]
	# Oddiy katak: 1-qator fan, qolgani o'qituvchi(lar)
	return [{"kun": kun, "dars": dars, "sinf_qisqa": sinf,
	         "fan_matn": satrlar[0], "oqituvchilar": satrlar[1:]}]


def _sinf_tolik(qisqa: str) -> str | None:
	"""Excel '1A' -> bazadagi '1 A(full)'."""
	m = re.match(r"^\s*(\d+)\s*([AB])\s*$", str(qisqa))
	if not m:
		return None
	raqam, harf = m.group(1), m.group(2)
	for sg in frappe.get_all("Student Group", pluck="name"):
		mm = re.match(r"^\s*(\d+)\s*([AB])\b", sg)
		if mm and mm.group(1) == raqam and mm.group(2) == harf:
			return sg
	return None


def _fan_kodi(matn: str) -> str:
	return matn.split(" (")[0].strip()


def _daraja_soni(matn: str) -> int:
	m = re.search(r"\((\d+)\s*daraja\)", matn)
	return int(m.group(1)) if m else 0


# ------------------------------------------------------- 1. fanlar (Course)
def fanlar_yarat(yacheykalar, dry_run=0):
	kodlar = sorted({_fan_kodi(y["fan_matn"]) for y in yacheykalar})
	yangi = []
	for kod in kodlar:
		if frappe.db.exists("Course", kod):
			continue
		yangi.append(kod)
		if dry_run:
			continue
		frappe.get_doc(
			{
				"doctype": "Course",
				"course_name": kod,
				"course_code": kod,
				"description": FAN_NOMLARI.get(kod, ""),
			}
		).insert(ignore_permissions=True)
	return {"jami": len(kodlar), "yangi": yangi}


# ------------------------------------------- 2. o'qituvchilar (Instructor)
def _oqituvchi_nomi(xom: str) -> str:
	"""'High: Matyakubov L.' -> 'Matyakubov L.'"""
	return xom.split(":", 1)[-1].strip() if ":" in xom else xom.strip()


def oqituvchilar_yarat(yacheykalar, dry_run=0):
	nomlar = sorted({_oqituvchi_nomi(t) for y in yacheykalar for t in y["oqituvchilar"]})
	natija = {"jami": len(nomlar), "yangi": [], "employee_bilan": [], "employee_siz": [], "vakant": []}
	for nom in nomlar:
		toliq = TOLIQ_ISM.get(nom, nom)
		vakant = nom in VAKANTLAR
		emp_nomi = EMPLOYEE_MAP.get(nom)
		employee = None
		if emp_nomi:
			employee = frappe.db.get_value("Employee", {"employee_name": emp_nomi}, "name")
		if not employee and not vakant:
			employee = frappe.db.get_value("Employee", {"employee_name": toliq}, "name")

		# Mavjud Instructor'ni ID/ism/so'z bo'yicha izlaymiz — xodim ismi pasport
		# bo'yicha o'zgartirilgan bo'lsa ham dublikat yaratilmasligi uchun
		mavjud = instructor_topish(toliq, employee)
		if vakant:
			natija["vakant"].append(toliq)
		elif employee:
			natija["employee_bilan"].append(f"{toliq} -> {employee}")
		else:
			natija["employee_siz"].append(toliq)

		if mavjud or dry_run:
			continue
		doc = frappe.get_doc(
			{
				"doctype": "Instructor",
				"instructor_name": toliq,
				"employee": employee,
				"custom_vakant": 1 if vakant else 0,
			}
		)
		doc.flags.ignore_mandatory = True
		doc.insert(ignore_permissions=True)
		natija["yangi"].append(doc.name)
	return natija


def _instructor(nom_xom: str) -> str | None:
	nom = _oqituvchi_nomi(nom_xom)
	toliq = TOLIQ_ISM.get(nom, nom)
	employee = frappe.db.get_value("Employee", {"employee_name": EMPLOYEE_MAP.get(nom) or toliq}, "name")
	return instructor_topish(toliq, employee)


# ------------------------------------------- 3. guruhlar va bloklar
def _slot_kaliti(y) -> tuple:
	"""Yacheykaning slot kaliti: kun + dars + fan matni + O'QITUVCHILAR TO'PLAMI.

	O'qituvchilar kalitga kiradi, chunki bitta slotda bitta fanning bir nechta
	mustaqil oqimi bo'lishi mumkin (masalan dushanba 1-dars ENGLISH: 3A ni
	Adilova/Glory, 5A+5B ni Boboyeva/Djiyenbayeva o'qitadi) — ular alohida
	bloklar. Faqat fan matni bo'yicha guruhlasak ular bitta blokka qo'shilib
	ketadi va o'qituvchilar Excel bilan mos kelmay qoladi."""
	return (y["kun"], y["dars"], y["fan_matn"], tuple(y["oqituvchilar"]))


def _slot_bloklari(yacheykalar):
	"""slot kaliti -> blok kaliti (fan_kodi, sinflar tuple).

	MUHIM: bitta sinf bir fan bo'yicha turli vaqtda turli blokda bo'lishi mumkin
	(masalan ENGLISH: 3A yolg'iz, yoki 3A+5A+5B birga) — shuning uchun blok
	har bir vaqt sloti uchun alohida aniqlanadi."""
	from collections import defaultdict

	vaqt_boyicha = defaultdict(set)
	for y in yacheykalar:
		if _daraja_soni(y["fan_matn"]):
			vaqt_boyicha[_slot_kaliti(y)].add(y["sinf_qisqa"])
	slot_kalit = {}
	for slot, sinflar in vaqt_boyicha.items():
		kod = _fan_kodi(slot[2])
		slot_kalit[slot] = (kod, tuple(sorted(sinflar, key=lambda s: (len(s), s))))
	return slot_kalit


def _qoshma_slotlar(yacheykalar):
	"""Qo'shma darslar: bir o'qituvchi + bir fan + bir vaqtda bir nechta sinf
	(masalan jismoniy tarbiya 1A+1B birga). Bu konflikt emas — bitta dars.

	Qaytaradi: (kun, dars, fan_matn, o'qituvchi) -> sinflar tuple."""
	from collections import defaultdict

	gr = defaultdict(list)
	for y in yacheykalar:
		if _daraja_soni(y["fan_matn"]) or y.get("elektiv"):
			continue
		for t in y["oqituvchilar"]:
			gr[(y["kun"], y["dars"], y["fan_matn"], t)].append(y["sinf_qisqa"])
	return {
		k: tuple(sorted(v, key=lambda s: (len(s), s)))
		for k, v in gr.items()
		if len(v) > 1
	}


def _qoshma_bloklar(yacheykalar):
	"""Qo'shma dars bloklari: (fan_kodi, sinflar, o'qituvchi) -> necha marta."""
	from collections import Counter

	c = Counter()
	for (_, _, fan_matn, oqit), sinflar in _qoshma_slotlar(yacheykalar).items():
		c[(_fan_kodi(fan_matn), sinflar, _oqituvchi_nomi(oqit))] += 1
	return c


def _blok_kaliti(yacheykalar):
	"""Barqaror bloklar ro'yxati: kalit -> haftada necha marta uchraydi."""
	from collections import Counter

	return Counter(_slot_bloklari(yacheykalar).values())


def _oraliq(sinflar) -> str:
	"""['5A','5B','6A','6B'] -> '5-6' (yoki bitta bo'lsa '5')."""
	raqamlar = sorted(
		{re.match(r"\d+", s).group(0) for s in sinflar if re.match(r"\d+", s)}, key=int
	)
	if not raqamlar:
		return ""
	return raqamlar[0] if len(raqamlar) == 1 else f"{raqamlar[0]}-{raqamlar[-1]}"


def _elektiv_slotlari(yacheykalar):
	"""ELEKTIV (klub-tanlov) slotlari: bir katakda turli fan parallel
	(masalan ENGLISH CLUB + MATH CLUB — o'quvchi birini tanlaydi).

	Qaytaradi: (kun, dars, fanlar_frozenset) -> {sinflar:set, boshlar:{fan:Counter}}
	(boshlar — har fan uchun o'qituvchilar hisobi; aksariyat holda bitta)."""
	from collections import Counter, defaultdict

	# Avval har (kun,dars,sinf) uchun elektiv fan->o'qituvchi to'playmiz
	katak = defaultdict(dict)
	for y in yacheykalar:
		if not y.get("elektiv") or not y["oqituvchilar"]:
			continue
		katak[(y["kun"], y["dars"], y["sinf_qisqa"])][y["fan_matn"]] = y["oqituvchilar"][0]

	gr = defaultdict(lambda: {"sinflar": set(), "boshlar": defaultdict(Counter)})
	for (kun, dars, sinf), fanlar in katak.items():
		kalit = (kun, dars, frozenset(fanlar))
		gr[kalit]["sinflar"].add(sinf)
		for fan, oqit in fanlar.items():
			gr[kalit]["boshlar"][fan][oqit] += 1
	return gr


def _elektiv_bloklari(yacheykalar):
	"""Elektiv bloklar (slotlardan yig'iladi, tarkib bo'yicha birlashtiriladi).

	Qaytaradi: (sinflar_tuple, fanlar_tuple) -> {sinflar, fanlar:{fan:oqituvchi_xom}, haftada}.
	Bir klub-blok (masalan 5-6 sinflar) haftada bir nechta slotda uchrashi mumkin —
	ular bitta blokka birlashadi (IT bloki kabi)."""
	from collections import Counter

	yigindi = {}
	marta = Counter()
	for (_kun, _dars, fanlar_fs), info in _elektiv_slotlari(yacheykalar).items():
		sinflar = tuple(sorted(info["sinflar"], key=lambda s: (len(s), s)))
		fanlar = tuple(sorted(fanlar_fs))
		bkey = (sinflar, fanlar)
		marta[bkey] += 1
		if bkey not in yigindi:
			yigindi[bkey] = {fan: Counter() for fan in fanlar}
		for fan, hisob in info["boshlar"].items():
			yigindi[bkey][fan].update(hisob)
	natija = {}
	for bkey, fanhisob in yigindi.items():
		sinflar, fanlar = bkey
		natija[bkey] = {
			"sinflar": list(sinflar),
			"fanlar": {
				fan: (c.most_common(1)[0][0] if c else None) for fan, c in fanhisob.items()
			},
			"haftada": marta[bkey],
		}
	return natija


def _mavjud_elektiv_guruh_db(fan, azo_set):
	"""Klub guruhi (Tanlov, kursi=fan) — tarkib (azo sinflar) bo'yicha mos keladigani.
	yozuvlar_yarat uchun modul darajasidagi nusxa."""
	for eg in frappe.get_all(
		"Student Group",
		filters={"custom_guruh_turi": "Tanlov", "course": fan},
		fields=["name", "custom_azo_sinflar"]):
		es = {s.strip() for s in (eg.custom_azo_sinflar or "").split(",") if s.strip()}
		if es == azo_set:
			return eg.name
	return None


def _guruh_nomi(kod, daraja, sinflar) -> str:
	"""Daraja/tanlov guruhining nomi: 'ENGLISH High 8-9'."""
	return f"{kod} {daraja} {_blok_nomi(kod, sinflar).split(' ', 1)[-1]}"


def _blok_nomi(kod, sinflar):
	raqamlar = sorted({re.match(r"\d+", s).group(0) for s in sinflar if re.match(r"\d+", s)}, key=int)
	oraliq = raqamlar[0] if len(raqamlar) == 1 else f"{raqamlar[0]}-{raqamlar[-1]}"
	return f"{kod} {oraliq}"


def guruhlar_yarat(yacheykalar, academic_year, dry_run=0):
	"""Daraja/tanlov guruhlari (Student Group) va bloklar (Dars Bloki)."""
	from collections import defaultdict

	bloklar = _blok_kaliti(yacheykalar)
	slot_kalit = _slot_bloklari(yacheykalar)
	# blok -> {daraja: o'qituvchi} — slot kaliti orqali aniq bog'lanadi
	darajalar = defaultdict(dict)
	for y in yacheykalar:
		if not _daraja_soni(y["fan_matn"]):
			continue
		kalit = slot_kalit.get(_slot_kaliti(y))
		if not kalit:
			continue
		for t in y["oqituvchilar"]:
			daraja = t.split(":", 1)[0].strip() if ":" in t else "—"
			darajalar[kalit][daraja] = _oqituvchi_nomi(t)

	natija = {"bloklar": [], "guruhlar": [], "sinf_topilmadi": set()}
	for kalit, marta in sorted(bloklar.items(), key=lambda x: -x[1]):
		kod, sinflar = kalit
		nomi = _blok_nomi(kod, sinflar)
		# bir xil nomli ikki blok bo'lsa (masalan IT 5-6 va IT 5-6) — farqlash
		if nomi in [b["nomi"] for b in natija["bloklar"]]:
			nomi = f"{nomi} ({'+'.join(sinflar)})"
		toliq_sinflar = []
		for s in sinflar:
			t = _sinf_tolik(s)
			if t:
				toliq_sinflar.append(t)
			else:
				natija["sinf_topilmadi"].add(s)

		guruh_qatorlari = []
		for daraja, oqituvchi in sorted(darajalar[kalit].items()):
			guruh_nomi = _guruh_nomi(kod, daraja, sinflar)
			guruh_qatorlari.append(
				{"daraja": daraja, "guruh_nomi": guruh_nomi, "oqituvchi": oqituvchi}
			)
			natija["guruhlar"].append(guruh_nomi)
		natija["bloklar"].append(
			{"nomi": nomi, "fan": kod, "sinflar": toliq_sinflar, "guruhlar": guruh_qatorlari, "haftada": marta}
		)

	# --- qo'shma darslar (A+B birga): bitta guruhli blok ---
	for (kod, sinflar, oqituvchi), marta in _qoshma_bloklar(yacheykalar).items():
		toliq = [_sinf_tolik(s) for s in sinflar]
		if not all(toliq):
			natija["sinf_topilmadi"].update(s for s in sinflar if not _sinf_tolik(s))
			continue
		tag = "+".join(sinflar)
		nomi = f"{kod.replace('/', '-').strip()} {tag} (qo'shma)"
		natija["bloklar"].append(
			{
				"nomi": nomi,
				"fan": kod,
				"sinflar": toliq,
				"qoshma": 1,
				"guruhlar": [{"daraja": "Qo'shma", "guruh_nomi": nomi, "oqituvchi": oqituvchi}],
				"haftada": marta,
			}
		)
		natija["guruhlar"].append(nomi)

	# --- elektiv (klub-tanlov): bir slotda turli fan parallel, bitta blokda ---
	# Masalan "CLUB 5-6" bloki ichida "ENGLISH CLUB 5-6" va "MATH CLUB 5-6" guruhlari.
	# O'quvchi birini tanlaydi — shuning uchun ular konflikt emas (umumiy blok).
	for (sinflar_t, fanlar_t), info in _elektiv_bloklari(yacheykalar).items():
		toliq = [_sinf_tolik(s) for s in sinflar_t]
		if not all(toliq):
			natija["sinf_topilmadi"].update(s for s in sinflar_t if not _sinf_tolik(s))
			continue
		oraliq = _oraliq(sinflar_t)
		guruh_qatorlari = []
		for fan in fanlar_t:
			gnomi = f"{fan} {oraliq}".strip()
			guruh_qatorlari.append(
				{"daraja": fan, "fan": fan, "guruh_nomi": gnomi, "oqituvchi": info["fanlar"].get(fan)}
			)
			natija["guruhlar"].append(gnomi)
		natija["bloklar"].append(
			{
				"nomi": f"CLUB {oraliq}".strip(),
				"fan": None,
				"sinflar": toliq,
				"elektiv": 1,
				"guruhlar": guruh_qatorlari,
				"haftada": info["haftada"],
			}
		)

	if dry_run:
		natija["sinf_topilmadi"] = sorted(natija["sinf_topilmadi"])
		return natija

	# --- yozish (TARKIB-ONGLI) ---
	# Nom «ENGLISH 10-11» sinf DIAPAZONidan yasaladi, lekin tarkib har xil bo'lishi
	# mumkin (fayl: 10A+10B+11B; prodda mavjud: 10A+10B+11A+11B). Nom bo'yicha
	# tekshirsak, mavjud blokni «bor» deb o'tkazamiz va to'g'ri tarkibli blok
	# yaratilmaydi → «blok topilmadi». Shuning uchun TARKIB (azo sinflar) bo'yicha
	# moslashtiramiz: tarkib mos mavjud blok/guruh qayta ishlatiladi, nom band-u
	# tarkib boshqa bo'lsa — noyob nom bilan yangi yaratiladi.
	def _qtag(toliq):
		q = []
		for s in toliq:
			m = re.match(r"\s*(\d+)\s*([AB])", s)
			q.append(f"{m.group(1)}{m.group(2)}" if m else s)
		return "+".join(q)

	def _noyob(doctype, nomi, tag):
		if not frappe.db.exists(doctype, nomi):
			return nomi
		kand = f"{nomi} ({tag})"
		i = 2
		while frappe.db.exists(doctype, kand):
			kand = f"{nomi} ({tag}) {i}"
			i += 1
		return kand

	def _mavjud_blok(fan, azo_set):
		for eb in frappe.get_all("Dars Bloki", filters={"fan": fan}, pluck="name"):
			es = set(frappe.get_all("Dars Bloki Sinfi", filters={"parent": eb}, pluck="sinf"))
			if es == azo_set:
				return eb
		return None

	def _mavjud_guruh(daraja, fan, azo_set, qoshma):
		turi = "Qo'shma" if qoshma else ("Tanlov" if fan in ("CHOICE", "EXTRA") else "Daraja")
		for eg in frappe.get_all(
			"Student Group",
			filters={"custom_daraja": daraja, "custom_guruh_turi": turi},
			fields=["name", "custom_azo_sinflar"]):
			es = {s.strip() for s in (eg.custom_azo_sinflar or "").split(",") if s.strip()}
			if es == azo_set:
				return eg.name
		return None

	for b in natija["bloklar"]:
		azo_set = set(b["sinflar"])
		tag = _qtag(b["sinflar"])
		elektiv = b.get("elektiv")
		# 1) Daraja/qo'shma/elektiv guruhlar — tarkib bo'yicha mos yoki yangi (noyob nom)
		for g in b["guruhlar"]:
			gfan = g.get("fan", b["fan"])  # elektivda har guruh o'z fani
			if elektiv:
				bor = _mavjud_elektiv_guruh_db(gfan, azo_set)
				turi = "Tanlov"
			else:
				bor = _mavjud_guruh(g["daraja"], b["fan"], azo_set, b.get("qoshma"))
				turi = (
					"Qo'shma" if b.get("qoshma")
					else "Tanlov" if b["fan"] in ("CHOICE", "EXTRA") else "Daraja"
				)
			if bor:
				g["guruh_nomi"] = bor
				continue
			kursli = bool(gfan) and gfan not in ("CHOICE", "EXTRA") and frappe.db.exists("Course", gfan)
			gnomi = _noyob("Student Group", g["guruh_nomi"], tag)
			sg = frappe.get_doc(
				{
					"doctype": "Student Group",
					"student_group_name": gnomi,
					"group_based_on": "Course" if kursli else "Activity",
					"course": gfan if kursli else None,
					"academic_year": academic_year,
					"custom_guruh_turi": turi,
					"custom_daraja": g["daraja"],
					"custom_azo_sinflar": ", ".join(b["sinflar"]),
				}
			)
			sg.flags.ignore_mandatory = True
			sg.insert(ignore_permissions=True)
			g["guruh_nomi"] = gnomi
		# 2) Blok — tarkib bo'yicha mos yoki yangi (noyob nom)
		if elektiv:
			bor_blok = (
				b["nomi"] if frappe.db.exists("Dars Bloki", b["nomi"])
				and set(frappe.get_all("Dars Bloki Sinfi", filters={"parent": b["nomi"]}, pluck="sinf")) == azo_set
				else None
			)
		else:
			bor_blok = _mavjud_blok(b["fan"], azo_set)
		if bor_blok:
			b["nomi"] = bor_blok
		else:
			b["nomi"] = _noyob("Dars Bloki", b["nomi"], tag)
			frappe.get_doc(
				{
					"doctype": "Dars Bloki",
					"nomi": b["nomi"],
					"fan": b["fan"] if frappe.db.exists("Course", b["fan"]) else None,
					"academic_year": academic_year,
					"sinflar": [{"sinf": s} for s in b["sinflar"]],
					"guruhlar": [
						{
							"daraja": g["daraja"],
							"guruh": g["guruh_nomi"],
							"oqituvchi": _instructor(g["oqituvchi"]),
						}
						for g in b["guruhlar"]
					],
				}
			).insert(ignore_permissions=True)
		# 3) custom_blok
		for g in b["guruhlar"]:
			frappe.db.set_value("Student Group", g["guruh_nomi"], "custom_blok", b["nomi"], update_modified=False)

	natija["sinf_topilmadi"] = sorted(natija["sinf_topilmadi"])
	return natija


# ------------------------------------------- 4. jadval yozuvlari
def yozuvlar_yarat(yacheykalar, versiya, dry_run=0, xotira_bloklar=None):
	"""Yacheykalardan Jadval Yozuvi. Daraja darslari blok guruhlariga yoziladi
	(sinf ustunlari bo'yicha takrorlanmaydi), oddiy darslar — sinf guruhiga."""
	from collections import defaultdict

	natija = {"yaratildi": 0, "bor_edi": 0, "xato": [], "otkazildi": []}
	korilgan_bloklar = set()
	slot_kalit = _slot_bloklari(yacheykalar)
	qoshma = _qoshma_slotlar(yacheykalar)

	# blok kaliti (fan, sinflar) -> bazadagi Dars Bloki nomi
	blok_nomi_cache = {}

	def blok_top(kalit):
		if kalit in blok_nomi_cache:
			return blok_nomi_cache[kalit]
		kod, sinflar = kalit
		if xotira_bloklar is not None:
			# dry_run: bloklar hali bazada yo'q — xotiradagi ro'yxatdan topamiz
			toliq_set = {_sinf_tolik(x) for x in sinflar}
			for b in xotira_bloklar:
				if b["fan"] == kod and set(b["sinflar"]) == toliq_set:
					blok_nomi_cache[kalit] = b["nomi"]
					return b["nomi"]
			blok_nomi_cache[kalit] = None
			return None
		toliq = {_sinf_tolik(s) for s in sinflar}
		topildi = None
		for b in frappe.get_all("Dars Bloki", filters={"fan": kod}, pluck="name"):
			b_sinflar = set(
				frappe.get_all("Dars Bloki Sinfi", filters={"parent": b}, pluck="sinf")
			)
			if b_sinflar == toliq:
				topildi = b
				break
		blok_nomi_cache[kalit] = topildi
		return topildi

	# --- ELEKTIV indeks: (sinf_qisqa, fan) -> (guruh, blok). Klub darslari umumiy
	#     "CLUB <oraliq>" blokiga yoziladi (ikkala klub parallel — konflikt emas). ---
	elektiv_index = {}
	for (sinflar_t, _fanlar_t), info in _elektiv_bloklari(yacheykalar).items():
		azo_set = {z for z in (_sinf_tolik(s) for s in sinflar_t) if z}
		oraliq = _oraliq(sinflar_t)
		for fan in info["fanlar"]:
			if xotira_bloklar is not None:
				guruh, blok = f"{fan} {oraliq}".strip(), f"CLUB {oraliq}".strip()
				for b in xotira_bloklar:
					if b.get("elektiv") and {z for z in b["sinflar"] if z} == azo_set:
						blok = b["nomi"]
						for g in b["guruhlar"]:
							if g.get("fan") == fan:
								guruh = g["guruh_nomi"]
						break
			else:
				guruh = _mavjud_elektiv_guruh_db(fan, azo_set) or f"{fan} {oraliq}".strip()
				blok = frappe.db.get_value("Student Group", guruh, "custom_blok") or f"CLUB {oraliq}".strip()
			for s in sinflar_t:
				elektiv_index[(s, fan)] = (guruh, blok)

	for y in sorted(yacheykalar, key=lambda x: (KUNLAR.index(x["kun"]), x["dars"])):
		fan_kod = _fan_kodi(y["fan_matn"])
		sinf = _sinf_tolik(y["sinf_qisqa"])
		if not sinf:
			natija["otkazildi"].append(f"{y['sinf_qisqa']} sinfi topilmadi")
			continue

		# Elektiv (klub-tanlov): umumiy blokga bir marta (guruh bo'yicha)
		if y.get("elektiv"):
			guruh, blok = elektiv_index.get((y["sinf_qisqa"], fan_kod), (None, None))
			if not guruh:
				natija["xato"].append(
					f"{y['kun']} {y['dars']} {y['sinf_qisqa']}: klub bloki topilmadi ({fan_kod})"
				)
				continue
			slot = (y["kun"], y["dars"], guruh)
			if slot in korilgan_bloklar:
				continue
			korilgan_bloklar.add(slot)
			oqit = _instructor(y["oqituvchilar"][0]) if y["oqituvchilar"] else None
			_yoz(versiya, y, guruh, fan_kod, oqit, blok, natija, dry_run)
			continue

		if _daraja_soni(y["fan_matn"]):
			# Daraja darsi: blok bo'yicha bir marta (slot kaliti orqali aniq blok)
			kalit = slot_kalit.get(_slot_kaliti(y))
			blok = blok_top(kalit) if kalit else None
			if not blok:
				natija["xato"].append(f"{y['kun']} {y['dars']} {y['sinf_qisqa']}: blok topilmadi ({fan_kod})")
				continue
			slot = (y["kun"], y["dars"], blok)
			if slot in korilgan_bloklar:
				continue
			korilgan_bloklar.add(slot)
			# Blok guruhlarini daraja bo'yicha olamiz: nom tarkibga qarab
			# moslashtirilgan bo'lishi mumkin, shuning uchun qayta hisoblamay blokdan o'qiymiz.
			if xotira_bloklar is not None:
				bg = next((bb["guruhlar"] for bb in xotira_bloklar if bb["nomi"] == blok), [])
				daraja_guruh = {g["daraja"]: g["guruh_nomi"] for g in bg}
			else:
				daraja_guruh = {
					g.daraja: g.guruh for g in frappe.get_all(
						"Dars Bloki Guruhi", filters={"parent": blok},
						fields=["daraja", "guruh"])
				}
			# O'qituvchi SHU SLOTNING yacheykasidan olinadi (blok qatorlaridan emas):
			# bir xil blokda darajalar o'qituvchisi slotdan slotga almashishi mumkin.
			for t in y["oqituvchilar"]:
				daraja = t.split(":", 1)[0].strip() if ":" in t else "—"
				guruh = daraja_guruh.get(daraja) or _guruh_nomi(fan_kod, daraja, kalit[1])
				_yoz(versiya, y, guruh, fan_kod, _instructor(t), blok, natija, dry_run)
		else:
			oqituvchi_xom = y["oqituvchilar"][0] if y["oqituvchilar"] else None
			oqituvchi = _instructor(oqituvchi_xom) if oqituvchi_xom else None

			# Qo'shma dars (A+B birga) — bitta guruhga bitta yozuv
			q_sinflar = qoshma.get((y["kun"], y["dars"], y["fan_matn"], oqituvchi_xom)) if oqituvchi_xom else None
			if q_sinflar:
				q_nomi = f"{fan_kod.replace('/', '-').strip()} {'+'.join(q_sinflar)} (qo'shma)"
				slot = (y["kun"], y["dars"], q_nomi)
				if slot in korilgan_bloklar:
					continue
				korilgan_bloklar.add(slot)
				q_blok = q_nomi if (dry_run or frappe.db.exists("Dars Bloki", q_nomi)) else None
				_yoz(versiya, y, q_nomi, fan_kod, oqituvchi, q_blok, natija, dry_run)
				continue

			_yoz(versiya, y, sinf, fan_kod, oqituvchi, None, natija, dry_run)

	return natija


def _yoz(versiya, y, guruh, fan_kod, oqituvchi, blok, natija, dry_run):
	mavjud = frappe.db.exists(
		"Jadval Yozuvi",
		{"versiya": versiya, "kun": y["kun"], "dars_raqami": y["dars"], "guruh": guruh},
	)
	if mavjud:
		natija["bor_edi"] += 1
		return
	# Lagandada (joylanmagan) shu darsning nusxasi bormi? Bo'lsa — YANGI yaratmay,
	# o'shani qayta joylaymiz. Shunda takroriy import laganda'da dublikat yig'maydi.
	if frappe.db.has_column("Jadval Yozuvi", "joylanmagan"):
		f = {"versiya": versiya, "guruh": guruh, "fan": fan_kod, "joylanmagan": 1}
		f["blok"] = blok if blok else ["in", ["", None]]
		lag = frappe.db.get_value("Jadval Yozuvi", f, "name")
		if lag:
			if not dry_run:
				d = frappe.get_doc("Jadval Yozuvi", lag)
				d.joylanmagan = 0
				d.kun = y["kun"]
				d.dars_raqami = y["dars"]
				d.save(ignore_permissions=True)
			natija["yaratildi"] += 1
			return
	if dry_run:
		natija["yaratildi"] += 1
		return
	try:
		frappe.get_doc(
			{
				"doctype": "Jadval Yozuvi",
				"versiya": versiya,
				"kun": y["kun"],
				"dars_raqami": y["dars"],
				"guruh": guruh,
				"fan": fan_kod if frappe.db.exists("Course", fan_kod) else None,
				"oqituvchi": oqituvchi,
				"blok": blok,
			}
		).insert(ignore_permissions=True)
		natija["yaratildi"] += 1
	except Exception as e:
		natija["xato"].append(f"{y['kun']} {y['dars']} {guruh}: {str(e)[:150]}")


# ------------------------------------------------------------- boshqaruv
def import_all(
	path="/home/user/Downloads/Umumiy_dars_jadvali.xlsx",
	versiya_nomi="2026-2027 asosiy",
	academic_year=None,
	dry_run=1,
):
	"""To'liq import. dry_run=1 — hech narsa yozilmaydi, faqat hisobot."""
	# Custom fieldlar/qo'ng'iroq jadvali hali o'rnatilmagan bo'lsa — o'zi o'rnatadi
	# (migrate'dagi after_migrate ishlamay qolgan holat uchun himoya)
	if not frappe.db.has_column("Student Group", "custom_guruh_turi"):
		from target_zenit.dars_jadvali.setup import hammasi as _setup

		_setup()

	academic_year = academic_year or frappe.db.get_value("Academic Year", {}, "name")
	sinflar, yacheykalar = _oqish(path)
	hisobot = {
		"fayl": path,
		"yacheykalar": len(yacheykalar),
		"sinflar": len(sinflar),
		"dry_run": bool(dry_run),
	}

	hisobot["1_fanlar"] = fanlar_yarat(yacheykalar, dry_run)
	hisobot["2_oqituvchilar"] = oqituvchilar_yarat(yacheykalar, dry_run)
	hisobot["3_guruhlar"] = guruhlar_yarat(yacheykalar, academic_year, dry_run)

	# versiya
	if not dry_run and not frappe.db.exists("Jadval Versiyasi", versiya_nomi):
		frappe.get_doc(
			{
				"doctype": "Jadval Versiyasi",
				"nomi": versiya_nomi,
				"academic_year": academic_year,
				"holat": "Qoralama",
				"amal_boshlanishi": f"{str(academic_year).split('-')[0]}-09-01",
				"izoh": f"Excel'dan import: {path}",
			}
		).insert(ignore_permissions=True)

	hisobot["4_yozuvlar"] = yozuvlar_yarat(
		yacheykalar, versiya_nomi, dry_run,
		xotira_bloklar=hisobot["3_guruhlar"]["bloklar"] if dry_run else None,
	)

	if not dry_run:
		frappe.db.commit()

	qisqa = {
		"yacheykalar": hisobot["yacheykalar"],
		"fanlar_yangi": len(hisobot["1_fanlar"]["yangi"]),
		"oqituvchilar": {
			"jami": hisobot["2_oqituvchilar"]["jami"],
			"employee_bilan": len(hisobot["2_oqituvchilar"]["employee_bilan"]),
			"employee_siz": hisobot["2_oqituvchilar"]["employee_siz"],
			"vakant": hisobot["2_oqituvchilar"]["vakant"],
		},
		"bloklar": len(hisobot["3_guruhlar"]["bloklar"]),
		"daraja_guruhlari": len(set(hisobot["3_guruhlar"]["guruhlar"])),
		"sinf_topilmadi": hisobot["3_guruhlar"]["sinf_topilmadi"],
		"yozuvlar": {
			"yaratildi": hisobot["4_yozuvlar"]["yaratildi"],
			"bor_edi": hisobot["4_yozuvlar"]["bor_edi"],
			"xato_soni": len(hisobot["4_yozuvlar"]["xato"]),
			"xato_namuna": hisobot["4_yozuvlar"]["xato"][:10],
		},
	}
	print(json.dumps(qisqa, ensure_ascii=False, indent=1))
	return qisqa


def bloklar_royxati(path="/home/user/Downloads/Umumiy_dars_jadvali.xlsx"):
	"""Faqat ko'rish: qanday bloklar aniqlanadi."""
	_, yacheykalar = _oqish(path)
	r = guruhlar_yarat(yacheykalar, None, dry_run=1)
	for b in r["bloklar"]:
		print(f"{b['haftada']:3}x  {b['nomi']:22} <- {', '.join(b['sinflar'])}")
		for g in b["guruhlar"]:
			print(f"          {g['daraja']:14} {g['guruh_nomi']:26} {g['oqituvchi']}")
	return r


def tozalash(versiya="2026-2027 asosiy"):
	"""Shu versiyaning barcha jadval yozuvlarini o'chiradi (qayta import uchun)."""
	n = 0
	for y in frappe.get_all("Jadval Yozuvi", filters={"versiya": versiya}, pluck="name"):
		frappe.delete_doc("Jadval Yozuvi", y, force=1, ignore_permissions=True)
		n += 1
	frappe.db.commit()
	print(f"O'chirildi: {n} ta yozuv ({versiya})")


def versiyalarni_ocher(saqlab_qol="dars jadvali 6"):
	"""Berilganlardan boshqa BARCHA Jadval Versiyasini (yozuvlari bilan) o'chiradi.

	saqlab_qol — vergul bilan ajratilgan qoldiriladigan versiya nomlari.
	Faol versiyani o'chirmaydi (Moodle sinxroni bo'sh qolmasligi uchun)."""
	qoldir = {s.strip() for s in saqlab_qol.split(",") if s.strip()}
	ochirildi, otkazildi = [], []
	for v in frappe.get_all("Jadval Versiyasi", fields=["name", "holat"]):
		if v.name in qoldir:
			continue
		if v.holat == "Faol":
			otkazildi.append(f"{v.name} (Faol — saqlab qolindi)")
			continue
		tozalash(v.name)
		frappe.delete_doc("Jadval Versiyasi", v.name, force=1, ignore_permissions=True)
		ochirildi.append(v.name)
	frappe.db.commit()
	print(json.dumps({"ochirildi": ochirildi, "otkazildi": otkazildi}, ensure_ascii=False, indent=1))
	return {"ochirildi": ochirildi, "otkazildi": otkazildi}


def fayllar():
	"""Serverda qanday .xlsx fayllar yuklanganini ko'rsatadi (import oldidan tekshirish)."""
	rows = frappe.get_all(
		"File",
		filters={"file_name": ["like", "%.xlsx"]},
		fields=["file_name", "file_url", "is_private", "creation", "attached_to_doctype"],
		order_by="creation desc",
		limit_page_length=30,
	)
	if not rows:
		print("Hech qanday .xlsx fayl yuklanmagan. /app/file sahifasidan yuklang.")
		return rows
	print(f"{'FAYL NOMI':46} {'MAXFIY':7} YUKLANGAN")
	for r in rows:
		print(f"{r.file_name[:45]:46} {'ha' if r.is_private else 'yo`q':7} {str(r.creation)[:16]}")
	return rows


# ------------------------------------------------------------- UI import
IMPORT_ROLLAR = {"system manager", "zavuch", "academics user", "education manager"}


def _import_guard():
	if not (IMPORT_ROLLAR & {r.lower() for r in frappe.get_roles()}):
		frappe.throw("Jadval import qilish uchun ruxsat yo'q.", frappe.PermissionError)


@frappe.whitelist()
def ui_import(file_url: str, versiya_nomi: str = "2026-2027 asosiy", dry_run=1, tozalash_avval=0):
	"""Desk'dan import: faylni fon vazifasida o'qiydi (1-2 daqiqa).
	Natija realtime orqali qaytadi + keshda saqlanadi."""
	_import_guard()
	if not file_url:
		frappe.throw("Avval Excel faylni yuklang.")
	frappe.enqueue(
		"target_zenit.dars_jadvali.import_excel._ui_import_job",
		queue="long",
		timeout=1800,
		user=frappe.session.user,
		file_url=file_url,
		versiya_nomi=versiya_nomi,
		dry_run=int(dry_run or 0),
		tozalash_avval=int(tozalash_avval or 0),
	)
	return {"ok": 1}


def _ui_import_job(user, file_url, versiya_nomi, dry_run, tozalash_avval):
	natija = {}
	try:
		if tozalash_avval and not dry_run:
			tozalash(versiya_nomi)
		natija = import_all(path=file_url, versiya_nomi=versiya_nomi, dry_run=dry_run)
		natija["holat"] = "tugadi"
	except Exception as e:
		frappe.log_error(frappe.get_traceback(), "jadval import (UI)")
		natija = {"holat": "xato", "xabar": str(e)[:500]}

	natija["dry_run"] = int(dry_run)
	frappe.cache().set_value(f"jadval_import_natija:{user}", natija, expires_in_sec=3600)
	frappe.publish_realtime("jadval_import_tugadi", natija, user=user)


@frappe.whitelist()
def oxirgi_natija():
	"""Oxirgi import natijasi (sahifa yangilansa ham ko'rinsin)."""
	_import_guard()
	return frappe.cache().get_value(f"jadval_import_natija:{frappe.session.user}")


# ------------------------------------- 5. sinxron: Excel = yagona haqiqat
#
# import_all faqat YETISHMAYOTGANINI qo'shadi ("bor_edi" deb o'tkazadi), ya'ni
# jadval o'zgargan bo'lsa (fan/o'qituvchi almashgan, dars olib tashlangan)
# bazadagi eski holat qolib ketadi. sinxron() esa bazani Excel'ga 1:1
# keltiradi: ortiqchasini o'chiradi, farqlisini yangilaydi, yo'g'ini qo'shadi.
def _blok_xaritasi():
	"""(fan, sinflar frozenset) -> Dars Bloki nomi."""
	xarita = {}
	for b in frappe.get_all("Dars Bloki", fields=["name", "fan"]):
		sinflar = frozenset(
			frappe.get_all("Dars Bloki Sinfi", filters={"parent": b.name}, pluck="sinf")
		)
		xarita[(b.fan, sinflar)] = b.name
	return xarita


def _istalgan_yozuvlar(yacheykalar):
	"""Excel'dan kutilayotgan yozuvlar: (kun, dars, guruh) -> {fan, oqituvchi, blok}."""
	slot_kalit = _slot_bloklari(yacheykalar)
	qoshma = _qoshma_slotlar(yacheykalar)
	blok_xarita = _blok_xaritasi()
	istak, muammo = {}, []

	for y in yacheykalar:
		kod = _fan_kodi(y["fan_matn"])
		sinf = _sinf_tolik(y["sinf_qisqa"])
		if not sinf:
			muammo.append(f"{y['sinf_qisqa']}: sinf bazada topilmadi")
			continue

		if _daraja_soni(y["fan_matn"]):
			kalit = slot_kalit.get(_slot_kaliti(y))
			toliq = frozenset(filter(None, (_sinf_tolik(s) for s in kalit[1]))) if kalit else frozenset()
			blok = blok_xarita.get((kod, toliq))
			if not blok:
				muammo.append(f"{y['kun']} {y['dars']} {kod}: blok topilmadi ({', '.join(kalit[1]) if kalit else '?'})")
				continue
			for t in y["oqituvchilar"]:
				daraja = t.split(":", 1)[0].strip() if ":" in t else "—"
				guruh = _guruh_nomi(kod, daraja, kalit[1])
				istak[(y["kun"], y["dars"], guruh)] = {
					"fan": kod, "oqituvchi": _instructor(t), "oqituvchi_xom": _oqituvchi_nomi(t), "blok": blok,
				}
			continue

		oqituvchi_xom = y["oqituvchilar"][0] if y["oqituvchilar"] else None
		q = qoshma.get((y["kun"], y["dars"], y["fan_matn"], oqituvchi_xom)) if oqituvchi_xom else None
		if q:
			nomi = f"{kod.replace('/', '-').strip()} {'+'.join(q)} (qo'shma)"
			guruh = nomi
			blok = nomi if frappe.db.exists("Dars Bloki", nomi) else None
		else:
			guruh, blok = sinf, None
		istak[(y["kun"], y["dars"], guruh)] = {
			"fan": kod,
			"oqituvchi": _instructor(oqituvchi_xom) if oqituvchi_xom else None,
			"oqituvchi_xom": _oqituvchi_nomi(oqituvchi_xom) if oqituvchi_xom else None,
			"blok": blok,
		}
	return istak, muammo


def bloklar_sinxron(yacheykalar, dry_run=0):
	"""Dars Bloki qatorlarini (sinflar, daraja->guruh->o'qituvchi) Excel'ga moslaydi.

	Blokdagi o'qituvchi — shu daraja uchun haftada eng ko'p uchraydigani
	(slotdan slotga almashsa, yozuvlar baribir slot bo'yicha aniq yoziladi)."""
	from collections import Counter, defaultdict

	slot_kalit = _slot_bloklari(yacheykalar)
	blok_xarita = _blok_xaritasi()
	hisob = defaultdict(Counter)  # (blok, daraja) -> o'qituvchi hisobi
	blok_sinflari = {}
	for y in yacheykalar:
		if not _daraja_soni(y["fan_matn"]):
			continue
		kalit = slot_kalit.get(_slot_kaliti(y))
		if not kalit:
			continue
		kod, sinflar = kalit
		toliq = frozenset(filter(None, (_sinf_tolik(s) for s in sinflar)))
		blok = blok_xarita.get((kod, toliq))
		if not blok:
			continue
		blok_sinflari[blok] = (kod, sinflar)
		for t in y["oqituvchilar"]:
			daraja = t.split(":", 1)[0].strip() if ":" in t else "—"
			hisob[(blok, daraja)][_oqituvchi_nomi(t)] += 1

	ozgardi = []
	for blok, (kod, sinflar) in sorted(blok_sinflari.items()):
		istak = {}
		for (b, daraja), c in hisob.items():
			if b != blok:
				continue
			istak[daraja] = (_guruh_nomi(kod, daraja, sinflar), _instructor(c.most_common(1)[0][0]))
		bor = frappe.get_all(
			"Dars Bloki Guruhi", filters={"parent": blok},
			fields=["daraja", "guruh", "oqituvchi"], order_by="idx",
		)
		hozir = {r.daraja: (r.guruh, r.oqituvchi) for r in bor}
		if hozir == istak:
			continue
		ozgardi.append({"blok": blok, "eski": hozir, "yangi": istak})
		if dry_run:
			continue
		doc = frappe.get_doc("Dars Bloki", blok)
		doc.guruhlar = []
		for daraja, (guruh, oqituvchi) in sorted(istak.items()):
			doc.append("guruhlar", {"daraja": daraja, "guruh": guruh, "oqituvchi": oqituvchi})
		doc.save(ignore_permissions=True)
	return ozgardi


def _yozuv_sinxron(versiya, istak, dry_run=0):
	"""Jadval Yozuvi'ni istakka keltiradi: o'chirish -> yangilash -> qo'shish."""
	bor = {
		(r.kun, r.dars_raqami, r.guruh): r
		for r in frappe.get_all(
			"Jadval Yozuvi", filters={"versiya": versiya},
			fields=["name", "kun", "dars_raqami", "guruh", "fan", "oqituvchi", "blok"],
		)
	}
	ochir = [r for k, r in bor.items() if k not in istak]
	yangila = [
		(k, bor[k], v)
		for k, v in istak.items()
		if k in bor and (bor[k].fan != v["fan"] or bor[k].oqituvchi != v["oqituvchi"] or (bor[k].blok or None) != (v["blok"] or None))
	]
	qosh = {k: v for k, v in istak.items() if k not in bor}
	natija = {
		"bazada": len(bor), "istak": len(istak),
		"ochirildi": len(ochir), "yangilandi": len(yangila), "yaratildi": len(qosh),
		"tegilmadi": len(istak) - len(yangila) - len(qosh),
		"xato": [],
		"ochirish_namuna": [f"{r.kun} {r.dars_raqami} {r.guruh} ({r.fan})" for r in ochir[:20]],
	}
	if dry_run:
		natija["yangilash_namuna"] = [
			f"{k[0]} {k[1]} {k[2]}: {o.fan}/{o.oqituvchi} -> {v['fan']}/{v['oqituvchi']}"
			for k, o, v in yangila[:20]
		]
		natija["qoshish_namuna"] = [f"{k[0]} {k[1]} {k[2]} ({v['fan']})" for k, v in list(qosh.items())[:20]]
		return natija

	for r in ochir:
		frappe.delete_doc("Jadval Yozuvi", r.name, force=1, ignore_permissions=True)

	# O'qituvchi almashinuvi (masalan High<->Middle) vaqtincha konflikt bermasin:
	# avval o'zgaradigan qatorlardan o'qituvchini olib tashlaymiz, keyin yozamiz.
	for _k, o, _v in yangila:
		frappe.db.set_value("Jadval Yozuvi", o.name, "oqituvchi", None, update_modified=False)

	for k, o, v in yangila:
		try:
			doc = frappe.get_doc("Jadval Yozuvi", o.name)
			doc.fan = v["fan"] if frappe.db.exists("Course", v["fan"]) else None
			doc.oqituvchi = v["oqituvchi"]
			doc.blok = v["blok"]
			doc.save(ignore_permissions=True)
		except Exception as e:
			natija["xato"].append(f"yangilash {k[0]} {k[1]} {k[2]}: {str(e)[:150]}")

	for k, v in qosh.items():
		try:
			frappe.get_doc(
				{
					"doctype": "Jadval Yozuvi", "versiya": versiya,
					"kun": k[0], "dars_raqami": k[1], "guruh": k[2],
					"fan": v["fan"] if frappe.db.exists("Course", v["fan"]) else None,
					"oqituvchi": v["oqituvchi"], "blok": v["blok"],
				}
			).insert(ignore_permissions=True)
		except Exception as e:
			natija["xato"].append(f"qo'shish {k[0]} {k[1]} {k[2]}: {str(e)[:150]}")
	return natija


def sinxron(path, versiya_nomi=None, academic_year=None, dry_run=1):
	"""Bazadagi jadvalni Excel bilan 1:1 qiladi (Excel — yagona haqiqat).

	bench --site <sayt> execute target_zenit.dars_jadvali.import_excel.sinxron \\
	    --kwargs "{'path':'Umumiy_dars_jadvali.xlsx','dry_run':1}"
	"""
	if not frappe.db.has_column("Student Group", "custom_guruh_turi"):
		from target_zenit.dars_jadvali.setup import hammasi as _setup

		_setup()

	academic_year = academic_year or frappe.db.get_value("Academic Year", {}, "name")
	versiya = versiya_nomi or frappe.db.get_value("Jadval Versiyasi", {"holat": "Faol"}, "name")
	if not versiya:
		frappe.throw("Faol Jadval Versiyasi topilmadi — versiya_nomi bering.")
	sinflar, yacheykalar = _oqish(path)

	hisobot = {
		"fayl": path, "versiya": versiya, "dry_run": bool(dry_run),
		"yacheykalar": len(yacheykalar), "sinflar": len(sinflar),
	}
	hisobot["1_fanlar"] = fanlar_yarat(yacheykalar, dry_run)
	oq = oqituvchilar_yarat(yacheykalar, dry_run)
	hisobot["2_oqituvchilar"] = {
		"jami": oq["jami"], "yangi": oq["yangi"],
		"employee_siz": oq["employee_siz"], "vakant": oq["vakant"],
	}
	g = guruhlar_yarat(yacheykalar, academic_year, dry_run)
	hisobot["3_guruhlar"] = {
		"bloklar": len(g["bloklar"]), "guruhlar": len(set(g["guruhlar"])),
		"sinf_topilmadi": g["sinf_topilmadi"],
	}
	hisobot["4_blok_qatorlari"] = bloklar_sinxron(yacheykalar, dry_run)

	istak, muammo = _istalgan_yozuvlar(yacheykalar)
	hisobot["5_yozuvlar"] = _yozuv_sinxron(versiya, istak, dry_run)
	oq_b = oqituvchilarni_biriktir(versiya, dry_run)
	hisobot["6_guruh_oqituvchilari"] = {
		"ozgardi": oq_b["ozgardi_soni"], "tegilmadi": oq_b["tegilmadi"],
		"jadvalda_yoq": oq_b["jadvalda_yoq"], "namuna": oq_b["ozgardi"][:10],
	}
	hisobot["muammolar"] = muammo[:20]

	# Excel'da ishlatilmayotgan blok/guruhlar (o'chirmaymiz — faqat xabar beramiz)
	ishlatilgan_guruh = {k[2] for k in istak}
	ishlatilgan_blok = {v["blok"] for v in istak.values() if v["blok"]}
	bosh_blok = [b for b in frappe.get_all("Dars Bloki", pluck="name") if b not in ishlatilgan_blok]
	bosh_guruh = []
	for sg in frappe.get_all(
		"Student Group",
		filters={"custom_guruh_turi": ["in", ["Daraja", "Tanlov", "Qo'shma"]]},
		fields=["name"],
	):
		if sg.name in ishlatilgan_guruh:
			continue
		oquvchi = frappe.db.count("Student Group Student", {"parent": sg.name})
		bosh_guruh.append(f"{sg.name} (o'quvchi: {oquvchi})")
	hisobot["ishlatilmayotgan"] = {"bloklar": bosh_blok, "guruhlar": sorted(bosh_guruh)}

	if not dry_run:
		frappe.db.commit()
	print(json.dumps(hisobot, ensure_ascii=False, indent=1, default=str))
	return hisobot


def tekshir(path, versiya=None, chiqar=20):
	"""1:1 tekshiruv: Excel yacheykalari vs bazadagi jadval (fan + o'qituvchilar).

	Har (kun, dars, sinf) uchun Excel'dagi fan/o'qituvchi to'plamini bazadan
	qayta yig'ilgani bilan solishtiradi. 0 farq = jadval aynan mos."""
	from collections import defaultdict

	versiya = versiya or frappe.db.get_value("Jadval Versiyasi", {"holat": "Faol"}, "name")
	_sinflar_ex, yacheykalar = _oqish(path)

	ex = defaultdict(lambda: {"fan": set(), "oqituvchi": set()})
	for y in yacheykalar:
		sinf = _sinf_tolik(y["sinf_qisqa"]) or y["sinf_qisqa"]
		k = (y["kun"], y["dars"], sinf)
		ex[k]["fan"].add(_fan_kodi(y["fan_matn"]))
		for t in y["oqituvchilar"]:
			nom = _oqituvchi_nomi(t)
			inst = _instructor(nom)
			ex[k]["oqituvchi"].add(inst or f"?{nom}")

	blok_sinf = defaultdict(set)
	for r in frappe.get_all("Dars Bloki Sinfi", fields=["parent", "sinf"]):
		blok_sinf[r.parent].add(r.sinf)
	sg = {
		d.name: d
		for d in frappe.get_all(
			"Student Group", fields=["name", "custom_guruh_turi", "custom_azo_sinflar"]
		)
	}
	db = defaultdict(lambda: {"fan": set(), "oqituvchi": set()})
	rows = frappe.get_all(
		"Jadval Yozuvi", filters={"versiya": versiya},
		fields=["kun", "dars_raqami", "guruh", "fan", "oqituvchi", "blok"],
	)
	for r in rows:
		if r.blok and blok_sinf.get(r.blok):
			sinf_royxat = blok_sinf[r.blok]
		else:
			s = sg.get(r.guruh)
			if s and s.custom_guruh_turi in ("Daraja", "Tanlov", "Qo'shma") and s.custom_azo_sinflar:
				sinf_royxat = {x.strip() for x in s.custom_azo_sinflar.split(",") if x.strip()}
			else:
				sinf_royxat = {r.guruh}
		for s_nomi in sinf_royxat:
			k = (r.kun, r.dars_raqami, s_nomi)
			db[k]["fan"].add(r.fan)
			if r.oqituvchi:
				db[k]["oqituvchi"].add(r.oqituvchi)

	farqlar = []
	for k in sorted(set(ex) | set(db), key=lambda x: (KUNLAR.index(x[0]) if x[0] in KUNLAR else 9, x[1], str(x[2]))):
		e, d = ex.get(k, {"fan": set(), "oqituvchi": set()}), db.get(k, {"fan": set(), "oqituvchi": set()})
		if e["fan"] != d["fan"] or e["oqituvchi"] != d["oqituvchi"]:
			farqlar.append(
				{
					"slot": f"{k[0]} {k[1]}-dars {k[2]}",
					"excel_fan": sorted(e["fan"]), "baza_fan": sorted(x for x in d["fan"] if x),
					"excel_oqituvchi": sorted(e["oqituvchi"]), "baza_oqituvchi": sorted(d["oqituvchi"]),
				}
			)
	xulosa = {
		"versiya": versiya, "excel_slot": len(ex), "baza_slot": len(db),
		"baza_yozuv": len(rows), "farqli_slot": len(farqlar),
		"farqlar": farqlar[: int(chiqar)],
	}
	print(json.dumps(xulosa, ensure_ascii=False, indent=1))
	return xulosa


# -------------------------- 6. guruhlarga o'qituvchi biriktirish
def oqituvchilarni_biriktir(versiya=None, dry_run=0, faqat_daraja=0):
	"""Student Group.instructors ni jadvaldan to'ldiradi.

	Qoida: guruhga jadvalda kim dars bersa, Student Group'da ham aynan o'sha
	turadi (masalan «ENGLISH Low 6-7» guruhida jadvalda Fateme Majouri bo'lsa,
	guruh kartochkasida ham u ko'rinadi). Sinf guruhiga (1 A(full)) shu sinfga
	dars beradigan BARCHA o'qituvchilar yoziladi — darslar soni bo'yicha
	kamayish tartibida; faqat_daraja=1 bo'lsa sinf guruhlari tegilmaydi."""
	from collections import Counter, defaultdict

	versiya = versiya or frappe.db.get_value("Jadval Versiyasi", {"holat": "Faol"}, "name")
	hisob = defaultdict(Counter)
	for r in frappe.get_all(
		"Jadval Yozuvi", filters={"versiya": versiya},
		fields=["guruh", "oqituvchi"],
	):
		if r.guruh and r.oqituvchi:
			hisob[r.guruh][r.oqituvchi] += 1

	natija = {"versiya": versiya, "ozgardi": [], "tegilmadi": 0, "jadvalda_yoq": []}
	for sg in frappe.get_all("Student Group", fields=["name", "custom_guruh_turi"]):
		tur = sg.custom_guruh_turi or "Sinf"
		if faqat_daraja and tur == "Sinf":
			continue
		istak = [o for o, _n in hisob.get(sg.name, Counter()).most_common()]
		bor = frappe.get_all(
			"Student Group Instructor", filters={"parent": sg.name}, pluck="instructor", order_by="idx"
		)
		if bor == istak:
			natija["tegilmadi"] += 1
			continue
		if not istak:
			# jadvalda darsi yo'q guruh — mavjud biriktirishni o'chirmaymiz
			natija["jadvalda_yoq"].append(sg.name)
			continue
		natija["ozgardi"].append({"guruh": sg.name, "eski": bor, "yangi": istak})
		if dry_run:
			continue
		doc = frappe.get_doc("Student Group", sg.name)
		doc.instructors = []
		for o in istak:
			doc.append("instructors", {"instructor": o})
		doc.flags.ignore_mandatory = True
		# TUZOQ: Student Group.validate nofaol o'quvchi bo'lsa xato beradi
		# ("… is inactive student") — guruh a'zolari bu yerda tegilmaydi,
		# shuning uchun validatsiyani o'tkazib yuboramiz.
		doc.flags.ignore_validate = True
		doc.save(ignore_permissions=True)

	if not dry_run:
		frappe.db.commit()
	natija["ozgardi_soni"] = len(natija["ozgardi"])
	return natija


def guruh_oqituvchilarini_yangila(guruh: str, versiya: str | None = None):
	"""Bitta guruhning Student Group.instructors ro'yxatini jadvaldan yangilaydi."""
	from collections import Counter

	if not guruh or not frappe.db.exists("Student Group", guruh):
		return
	versiya = versiya or frappe.db.get_value("Jadval Versiyasi", {"holat": "Faol"}, "name")
	c = Counter()
	for r in frappe.get_all(
		"Jadval Yozuvi", filters={"versiya": versiya, "guruh": guruh}, fields=["oqituvchi"]
	):
		if r.oqituvchi:
			c[r.oqituvchi] += 1
	istak = [o for o, _n in c.most_common()]
	bor = frappe.get_all(
		"Student Group Instructor", filters={"parent": guruh}, pluck="instructor", order_by="idx"
	)
	if bor == istak or not istak:
		return
	doc = frappe.get_doc("Student Group", guruh)
	doc.instructors = []
	for o in istak:
		doc.append("instructors", {"instructor": o})
	doc.flags.ignore_mandatory = True
	doc.flags.ignore_validate = True
	doc.save(ignore_permissions=True)


def jadval_yozuvi_ozgardi(doc, method=None):
	"""Jadval Yozuvi saqlansa/o'chirilsa — tegishli guruh o'qituvchisi yangilanadi.

	hooks.doc_events orqali chaqiriladi: zavuch sahifada darsni almashtirsa,
	Student Group kartochkasidagi o'qituvchi ham darhol o'sha bo'lib qoladi."""
	try:
		if doc.get("versiya") and frappe.db.get_value("Jadval Versiyasi", doc.versiya, "holat") != "Faol":
			return
		guruh_oqituvchilarini_yangila(doc.get("guruh"), doc.get("versiya"))
	except Exception:
		frappe.log_error(frappe.get_traceback(), "guruh o'qituvchisini yangilash")
