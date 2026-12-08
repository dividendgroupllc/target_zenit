# Copyright (c) 2026, Target Zenit
# Frappe -> Moodle: kurs, kategoriya va kursga yozish (enrolment) sinxroni.
#
# NIMA UCHUN KERAK: Moodle'da "o'quvchi" yoki "o'qituvchi" foydalanuvchining
# xossasi emas — bu KURS ichida beriladigan rol. Shuning uchun odamlar kirsin-u
# o'z fanini ko'rsin desak, kurs yaratib, odamni unga rol bilan yozish kerak.
#
# MANBA (hammasi Frappe'da yuritiladi):
#   Jadval Yozuvi (faol versiya) -> qaysi guruhda qaysi fanni kim o'qitadi
#   Student Group Student        -> guruhda kim o'qiydi
#   Moodle User Link             -> o'sha odamning Moodle user id'si
#
# TUZILMA (foydalanuvchi qarori, 2026-10-22):
#   Kategoriya: <o'quv yili>  ->  <guruh>
#   Kurs      : har (guruh x fan) juftligi uchun bittadan  (~307 ta)
#   Rollar    : o'qituvchi = editingteacher (3), o'quvchi = student (5)
#
# SINXRON KALITI: <o'quv yili>::<guruh>::<fan> -> Moodle kursining `idnumber`i.
# O'quv yili kalitda bo'lgani uchun har sentabrda yangi kurslar tug'iladi,
# o'tgan yilgilari baholari bilan arxivda qoladi.
#
# HECH QACHON O'CHIRILMAYDI:
#   fan jadvaldan chiqsa  -> kurs yashiriladi (visible=0)
#   o'quvchi guruhdan chiqsa -> yozilishi suspend qilinadi (baholari qoladi)

from __future__ import annotations

import hashlib
import json

import frappe
from frappe.utils import now_datetime

from target_zenit.integrations.moodle import (
	MOODLE_BOSHQARUV,
	MoodleError,
	_call,
	_settings,
)

# Bitta so'rovda nechta yozilish yuboriladi
ENROL_BATCH = 150
# Bitta so'rovda nechta kurs yaratiladi
COURSE_BATCH = 20


# ---------------------------------------------------------------- Frappe tomoni

def _oquv_yili():
	"""Faol jadval versiyasidan o'quv yilini oladi."""
	yil = frappe.db.get_value(
		"Jadval Versiyasi", {"holat": "Faol"}, "academic_year", order_by="creation desc"
	)
	if not yil:
		frappe.throw(
			"Faol jadval versiyasi topilmadi (Jadval Versiyasi -> holat 'Faol'). "
			"Kurs sinxroni qaysi o'quv yili uchun ishlashini bilmaydi."
		)
	return yil


def _juftliklar(yil):
	"""Faol jadvaldan (guruh, fan) juftliklari va ularning o'qituvchisi.

	Bitta juftlikda bir nechta o'qituvchi uchrasa, eng ko'p dars soati borini
	olamiz (amalda bunday holat yo'q — tekshirilgan).
	"""
	rows = frappe.db.sql(
		"""
		SELECT jy.guruh, jy.guruh_nomi, jy.fan, jy.oqituvchi, jy.oqituvchi_nomi,
		       COUNT(*) AS soat
		FROM `tabJadval Yozuvi` jy
		INNER JOIN `tabJadval Versiyasi` jv ON jv.name = jy.versiya
		WHERE jv.holat = 'Faol'
		  AND IFNULL(jy.guruh, '') != ''
		  AND IFNULL(jy.fan, '') != ''
		GROUP BY jy.guruh, jy.guruh_nomi, jy.fan, jy.oqituvchi, jy.oqituvchi_nomi
		ORDER BY soat DESC
		""",
		as_dict=True,
	)
	juft = {}
	for r in rows:
		kalit = (r.guruh, r.fan)
		if kalit in juft:
			# Soat bo'yicha tartiblangan — birinchisi asosiy o'qituvchi (kurs
			# kartochkasida ko'rinadi), qolganlari ham kursga o'qituvchi
			# sifatida yoziladi: jadvalda bir fanni ikki kishi o'tsa
			# (masalan 11A BUS) Moodle'da ikkisi ham turishi kerak.
			if r.oqituvchi and r.oqituvchi not in juft[kalit]["oqituvchilar"]:
				juft[kalit]["oqituvchilar"].append(r.oqituvchi)
			continue
		juft[kalit] = {
			"idnumber": f"{yil}::{r.guruh}::{r.fan}",
			"guruh": r.guruh,
			"guruh_nomi": r.guruh_nomi or r.guruh,
			"fan": r.fan,
			"oqituvchi": r.oqituvchi,
			"oqituvchi_nomi": r.oqituvchi_nomi,
			"oqituvchilar": [r.oqituvchi] if r.oqituvchi else [],
			"soat": r.soat,
		}
	return juft


def _guruh_azolari():
	"""{guruh: [Student docname, ...]} — faqat faol a'zolar va faol o'quvchilar."""
	rows = frappe.db.sql(
		"""
		SELECT sgs.parent AS guruh, sgs.student
		FROM `tabStudent Group Student` sgs
		INNER JOIN `tabStudent` s ON s.name = sgs.student
		WHERE sgs.active = 1
		  AND s.enabled = 1
		  AND IFNULL(s.date_of_leaving, '0001-01-01') <= '0001-01-01'
		""",
		as_dict=True,
	)
	azo = {}
	for r in rows:
		azo.setdefault(r.guruh, []).append(r.student)
	return azo


def _oqituvchi_kaliti(instructor):
	"""Instructor -> Moodle User Link kaliti (Employee ID yoki INSTR-<docname>)."""
	if not instructor:
		return None
	emp = frappe.db.get_value("Instructor", instructor, "employee")
	return emp or f"INSTR-{instructor}"


def _user_map():
	"""{sinxron kaliti: moodle_user_id} — faqat Moodle'da haqiqatan bor bo'lganlar."""
	rows = frappe.get_all(
		"Moodle User Link",
		filters={"moodle_user_id": [">", 0]},
		fields=["name", "moodle_user_id", "status"],
		limit_page_length=0,
	)
	return {r.name: r.moodle_user_id for r in rows}


def _json_oqi(matn):
	"""Buzilgan JSON butun sinxronni yiqitmasin."""
	try:
		return json.loads(matn) if matn else {}
	except ValueError:
		return {}


def _hash(payload):
	return hashlib.md5(
		json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()
	).hexdigest()


# ---------------------------------------------------------------- Moodle tomoni

def _kategoriyalar():
	"""Moodle'dagi hamma kategoriya: {idnumber: id}."""
	res = _call("core_course_get_categories", {"addsubcategories": 1})
	return {c["idnumber"]: c["id"] for c in (res or []) if c.get("idnumber")}


def _kategoriya_taminla(yil, guruhlar, lines, dry):
	"""Kerakli kategoriyalarni yaratadi: <yil> -> <guruh>. {guruh: category_id}."""
	mavjud = _kategoriyalar()

	yil_key = f"TZ-AY-{yil}"
	yil_id = mavjud.get(yil_key)
	if not yil_id:
		if dry:
			lines.append(f"  [test] kategoriya yaratiladi: {yil}")
			yil_id = -1
		else:
			res = _call("core_course_create_categories", {
				"categories": [{"name": yil, "idnumber": yil_key, "parent": 0}],
			})
			yil_id = res[0]["id"]
			lines.append(f"Kategoriya yaratildi: {yil} (id {yil_id})")

	natija, yaratiladi = {}, []
	for guruh in sorted(guruhlar):
		key = f"TZ-SG-{yil}::{guruh}"
		if key in mavjud:
			natija[guruh] = mavjud[key]
		else:
			yaratiladi.append({"name": guruh, "idnumber": key, "parent": yil_id})

	if yaratiladi:
		if dry:
			lines.append(f"  [test] {len(yaratiladi)} ta sinf kategoriyasi yaratiladi")
			for y in yaratiladi:
				natija[y["name"]] = -1
		else:
			for i in range(0, len(yaratiladi), COURSE_BATCH):
				chunk = yaratiladi[i : i + COURSE_BATCH]
				res = _call("core_course_create_categories", {"categories": chunk})
				for c in res or []:
					natija[c["name"]] = c["id"]
			lines.append(f"Sinf kategoriyalari yaratildi: {len(yaratiladi)} ta")

	return natija


def _moodle_kurslar():
	"""Moodle'dagi hamma kurs: {idnumber: kurs dict}."""
	res = _call("core_course_get_courses")
	return {c["idnumber"]: c for c in (res or []) if c.get("idnumber")}


def _kurs_yarat(kurslar):
	"""Partiya bo'lib yaratadi; partiya yiqilsa bittalab ajratadi."""
	yaratildi, xatolar = {}, {}
	try:
		res = _call("core_course_create_courses", {"courses": kurslar})
		for c in res or []:
			yaratildi[c["shortname"]] = c["id"]
		return yaratildi, xatolar
	except MoodleError as e:
		if len(kurslar) == 1:
			xatolar[kurslar[0]["shortname"]] = str(e)
			return yaratildi, xatolar
	for k in kurslar:
		y, x = _kurs_yarat([k])
		yaratildi.update(y)
		xatolar.update(x)
	return yaratildi, xatolar


def _kurs_yangila(kurslar):
	xatolar = {}
	if not kurslar:
		return xatolar
	try:
		_call("core_course_update_courses", {"courses": kurslar})
		return xatolar
	except MoodleError as e:
		if len(kurslar) == 1:
			xatolar[str(kurslar[0].get("id"))] = str(e)
			return xatolar
	for k in kurslar:
		xatolar.update(_kurs_yangila([k]))
	return xatolar


def _yozilishlar(enrolments, lines):
	"""enrol_manual_enrol_users — yozish ham, suspend qilish ham shu orqali.

	Qaytaradi: yiqilgan kurs id'lari. Shu kurslarning yozilish holati MAHALLIY
	SAQLANMAYDI — aks holda keyingi yurish "hammasi joyida" deb o'ylab, qayta
	urinmay qo'yadi (2026-10-22 da aynan shunday bo'ldi).
	"""
	xato_kurslar = set()
	for i in range(0, len(enrolments), ENROL_BATCH):
		chunk = enrolments[i : i + ENROL_BATCH]
		try:
			_call("enrol_manual_enrol_users", {"enrolments": chunk})
			continue
		except MoodleError as e:
			if len(chunk) == 1:
				xato_kurslar.add(chunk[0]["courseid"])
				lines.append(f"XATO yozilishda (kurs {chunk[0]['courseid']}, user {chunk[0]['userid']}): {e}")
				continue
			lines.append(f"Partiya rad etildi ({len(chunk)} ta) — bittalab ajratilmoqda: {e}")

		# Partiya atomar: bittasi yiqilsa hammasi yiqiladi. Aybdorni ajratamiz,
		# shunda bitta muammoli yozilish qolgan 149 tasini to'smaydi.
		for bitta in chunk:
			try:
				_call("enrol_manual_enrol_users", {"enrolments": [bitta]})
			except MoodleError as e2:
				xato_kurslar.add(bitta["courseid"])
				lines.append(
					f"XATO yozilishda (kurs {bitta['courseid']}, user {bitta['userid']}): {e2}"
				)
	return xato_kurslar


# ---------------------------------------------------------------- Sinxron yadrosi

def sync_kurslar(trigger="Qo'lda", limit=0):
	"""Kurs + kategoriya + yozilish sinxroni. Moodle Sync Log nomini qaytaradi."""
	s = _settings()
	if not s.enabled:
		frappe.throw("Moodle Settings: integratsiya yoqilmagan.")

	dry = bool(s.dry_run)
	limit = int(limit or 0)
	student_role = int(s.student_role or 5)
	teacher_role = int(s.teacher_role or 3)

	log = frappe.get_doc({
		"doctype": "Moodle Sync Log",
		"sync_type": "Kurs",
		"trigger_type": trigger,
		"status": "Ishlayapti",
		"started": now_datetime(),
	}).insert(ignore_permissions=True)
	frappe.db.commit()

	lines = []
	stat = {"created": 0, "updated": 0, "hidden": 0, "skipped": 0, "errors": 0}
	if dry:
		lines.append("TEST REJIMI: Moodle'ga hech narsa yozilmaydi.")

	try:
		yil = _oquv_yili()
		juft = _juftliklar(yil)
		azolar = _guruh_azolari()
		users = _user_map()
		lines.append(
			f"O'quv yili: {yil} | jadvaldan {len(juft)} ta (guruh x fan) juftligi | "
			f"{len(azolar)} guruhda a'zolik | Moodle'da {len(users)} foydalanuvchi"
		)

		if limit > 0:
			kalitlar = sorted(juft)[:limit]
			juft = {k: juft[k] for k in kalitlar}
			lines.append(f"SINOV REJIMI: faqat {len(juft)} ta kurs bilan ishlanadi (limit={limit}).")

		# --- Kategoriyalar
		guruhlar = {v["guruh"] for v in juft.values()}
		kat = _kategoriya_taminla(yil, guruhlar, lines, dry)

		# --- Moodle'dagi mavjud kurslar va mahalliy bog'lanishlar
		mavjud = {} if dry else _moodle_kurslar()
		link_maydonlari = ["name", "moodle_course_id", "shortname", "sync_hash",
						   "enrolled_json", "guruh", "fan", "status", "oqituvchi"]
		# `amal` — keyin qo'shilgan maydon: migratsiya o'tmagan saytda
		# so'rov yiqilmasligi uchun ustun borligini tekshiramiz.
		if frappe.db.has_column("Moodle Course Link", "amal"):
			link_maydonlari.append("amal")
		links = {
			d.name: d
			for d in frappe.get_all(
				"Moodle Course Link", fields=link_maydonlari, limit_page_length=0,
			)
		}
		# Kalit o'zgarishi himoyasi (guruh nomi o'zgarsa dublikat kurs ochilmasin)
		by_ref = {(d.guruh, d.fan): d for d in links.values() if d.guruh and d.fan}
		lines.append(f"Moodle'da idnumber bo'yicha topilgan kurs: {len(mavjud)} | mahalliy bog'lanish: {len(links)}")

		yaratiladi, yangilanadi, yangi_links = [], [], {}

		for (guruh, fan), v in juft.items():
			key = v["idnumber"]
			cat_id = kat.get(guruh, 0)
			fullname = f"{v['guruh_nomi']} — {fan}"
			shortname = f"{yil} {guruh} {fan}"
			mdl = mavjud.get(key)
			link = links.get(key)
			shape = _hash({"f": fullname, "c": cat_id, "v": 1})

			if mdl:
				if link and link.sync_hash == shape and link.moodle_course_id == mdl.get("id"):
					stat["skipped"] += 1
				else:
					yangilanadi.append({
						"id": mdl["id"], "fullname": fullname,
						"categoryid": cat_id, "visible": 1,
					})
					stat["updated"] += 1
				kurs_id = mdl["id"]
			else:
				eski = by_ref.get((guruh, fan))
				if eski and eski.moodle_course_id:
					# (guruh, fan) uchun MOODLE KURSI allaqachon bor — yangi OCHMAYMIZ.
					# Idnumber Moodle'da eski bo'lishi mumkin (WS `changeidnumber`
					# ruxsatisiz uni o'zgartirolmaydi) — baribir mavjud kursni qayta
					# ishlatamiz, aks holda har sinxronda dublikat kurs ochilardi.
					if eski.name != key:
						lines.append(f"KALIT O'ZGARDI: {eski.name} -> {key} — mavjud kurs yangilanadi.")
						if not dry:
							# frappe.rename_doc (wrapper) `ignore_permissions` ni QABUL
							# QILMAYDI — faqat model darajasidagi rename_doc qabul qiladi.
							from frappe.model.rename_doc import rename_doc as _rename_doc
							_rename_doc("Moodle Course Link", eski.name, key,
										force=True, ignore_permissions=True)
					yangilanadi.append({
						"id": eski.moodle_course_id, "idnumber": key,
						"fullname": fullname, "categoryid": cat_id, "visible": 1,
					})
					kurs_id = eski.moodle_course_id
					stat["updated"] += 1
				else:
					yaratiladi.append({
						"fullname": fullname,
						"shortname": shortname,
						"categoryid": cat_id,
						"idnumber": key,
						"visible": 1,
					})
					kurs_id = 0
					stat["created"] += 1

			yangi_links[key] = {**v, "fullname": fullname, "shortname": shortname,
								"category_id": cat_id, "moodle_course_id": kurs_id,
								"sync_hash": shape}

		lines.append(f"Kurs rejasi: yaratish {stat['created']}, yangilash {stat['updated']}, o'zgarmagan {stat['skipped']}")

		if dry:
			for k in list(yangi_links)[:15]:
				v = yangi_links[k]
				lines.append(f"  [test] {v['fullname']} | o'qituvchi: {v.get('oqituvchi_nomi') or '—'} | {k}")
			if len(yangi_links) > 15:
				lines.append(f"  ... va yana {len(yangi_links) - 15} ta")
		else:
			for i in range(0, len(yaratiladi), COURSE_BATCH):
				chunk = yaratiladi[i : i + COURSE_BATCH]
				ok, xato = _kurs_yarat(chunk)
				for sn, cid in ok.items():
					key = next(k for k, v in yangi_links.items() if v["shortname"] == sn)
					yangi_links[key]["moodle_course_id"] = cid
				for sn, err in xato.items():
					stat["errors"] += 1
					stat["created"] -= 1
					lines.append(f"XATO kurs yaratishda {sn}: {err}")

			for i in range(0, len(yangilanadi), COURSE_BATCH):
				xato = _kurs_yangila(yangilanadi[i : i + COURSE_BATCH])
				for cid, err in xato.items():
					stat["errors"] += 1
					lines.append(f"XATO kurs yangilashda (id {cid}): {err}")

		# --- Yozilishlar (enrolment)
		#
		# NIMA UCHUN "jadvalsiz" qatlam kerak: jadvalda guruh bo'lmasa ham,
		# uning Moodle kursi allaqachon mavjud bo'lishi mumkin (masalan ingliz
		# tili daraja guruhlari — jadvalda blok guruhi turadi). Oldin bunday
		# kurslar yozilish hisobidan BUTUNLAY chetda qolardi: Frappe'da guruh
		# a'zoligi o'zgarsa Moodle'da hech nima o'zgarmasdi, log esa yashil
		# ko'rinardi. Talab: Frappe guruhi = Moodle kursi a'zolari.
		#
		# Bunday kurslarga faqat O'QUVCHI yozilishi bo'yicha tegamiz:
		# o'qituvchi jadvaldan olinadi, jadval yo'q — demak o'qituvchi
		# noma'lum, shuning uchun `oqituvchi` bo'sh qoldiriladi va pastdagi
		# mantiq mavjud o'qituvchi yozilishini saqlab qoladi.
		jadvalsiz = {}
		if limit == 0:
			# Kalit o'zgarishida (guruh qayta nomlanganda) bitta Moodle kursi IKKI
			# kalitga ega bo'ladi: eski link nomi ('...High 5...') va yangi kalit
			# ('...5 A...'). Yangi kalit yangi_links'da bo'ladi, lekin eski link nomi
			# emas — shuning uchun eski nom jadvalsiz'ga tushib, SHU kursning
			# o'qituvchisini noto'g'ri suspend qilardi. Yangi_links allaqachon qamragan
			# Moodle kurslarini (course_id bo'yicha) jadvalsiz'dan chiqaramiz.
			yangi_kurs_idlari = {
				v.get("moodle_course_id") for v in yangi_links.values() if v.get("moodle_course_id")
			}
			for k, d in links.items():
				if k in yangi_links or not d.moodle_course_id or not d.guruh:
					continue
				if d.moodle_course_id in yangi_kurs_idlari:
					continue  # bu kurs yangi kalit ostida ishlandi (rename) — jadvalsiz emas
				jadvalsiz[k] = {
					"guruh": d.guruh,
					"fan": d.fan,
					"shortname": d.shortname or k,
					"moodle_course_id": d.moodle_course_id,
					"oqituvchi": None,
					"oqituvchilar": [],
					# Bu kurs joriy jadvalda YO'Q: o'qituvchi "noma'lum" emas,
					# balki endi bu guruhga dars bermaydi. Shuning uchun uning
					# yozilishi saqlanmaydi — Moodle'dagi o'qituvchi↔guruh
					# bog'lanishi Frappe jadvali bilan bir xil bo'lishi kerak.
					"jadvalda_yoq": True,
				}
			if jadvalsiz:
				lines.append(
					f"Jadvalda yo'q, lekin kursi bor guruh: {len(jadvalsiz)} ta — "
					"o'quvchi yozilishi moslanadi, o'qituvchi esa olib tashlanadi."
				)

		enrolments, enrol_holat = [], {}
		for key, v in {**yangi_links, **jadvalsiz}.items():
			cid = v.get("moodle_course_id") or 0
			if not cid:
				continue

			kerak = {}
			for st in azolar.get(v["guruh"], []):
				uid = users.get(st)
				if uid:
					kerak[st] = (uid, student_role)
			# Jadvalda shu (guruh x fan) ga dars beradigan HAMMA o'qituvchi
			oqituvchilar = v.get("oqituvchilar") or ([v["oqituvchi"]] if v.get("oqituvchi") else [])
			kalitlar = [k for k in (_oqituvchi_kaliti(o) for o in oqituvchilar) if k]
			topilgan = [k for k in kalitlar if users.get(k)]
			for k in topilgan:
				kerak[k] = (users[k], teacher_role)
			# O'qituvchini Moodle'da ANIQ topdikmi? Topa olmaslik — ma'lumot
			# bo'shlig'i, "ishdan ketdi" degani EMAS. Farqi muhim: pastda
			# suspend qilish qarori shunga tayanadi. Jadvalda umuman yo'q
			# kurs esa boshqa holat: u yerda o'qituvchi chiqarib tashlanadi.
			oqituvchi_aniq = bool(topilgan) and len(topilgan) == len(kalitlar)
			if v.get("jadvalda_yoq"):
				# Jadvalda bu (guruh x fan) YO'Q — demak o'qituvchi bu guruhga
				# dars bermaydi va Moodle'da ham unga biriktirilgan bo'lib
				# turmasligi kerak (talab: Moodle o'qituvchi<->guruh = Frappe
				# jadvali). Yozilishi suspend qilinadi. O'QUVCHILAR kursda
				# QOLADI (materiali yo'qolmasin) — kursning o'zini yashirish
				# yoki arxivlash alohida qaror.
				oqituvchi_aniq = True
			for k in kalitlar:
				if k not in topilgan:
					lines.append(
						f"OGOHLANTIRISH: {v['shortname']} — o'qituvchi {k} "
						"Moodle'da topilmadi; mavjud yozilishga tegilmaydi."
					)

			link = links.get(key)
			eski = _json_oqi(link.enrolled_json) if link else {}

			for kalit, (uid, rid) in kerak.items():
				if eski.get(kalit) != rid:
					enrolments.append({"roleid": rid, "userid": uid, "courseid": cid, "suspend": 0})

			# Shu kursda KERAK bo'lgan Moodle foydalanuvchilari (kalit emas, ID).
			# Kalit o'zgarsa (INSTR-<ism> -> HR-EMP-xxxxx) odam o'sha qoladi,
			# shuning uchun solishtirish ID bo'yicha bo'lishi kerak.
			kerak_uid = {uid for uid, _r in kerak.values()}

			# Chiqib ketganlar: o'chirmaymiz — yozilishini suspend qilamiz.
			for kalit, rid in (eski or {}).items():
				if kalit in kerak:
					continue
				uid = users.get(kalit)
				if not uid:
					continue
				# TUZOQ 1: kalit o'zgargan, odam esa O'SHA. Eski kalit bo'yicha
				# suspend yuborilsa, u yangi kalit bo'yicha yuborilgan
				# yozilishning USTIGA tushadi (bir so'rovda, keyin kelgani
				# g'alaba qiladi) va odam kursdan chiqib qoladi.
				if uid in kerak_uid:
					continue
				# TUZOQ 2: o'qituvchini Moodle'da topa olmagan bo'lsak, uning
				# mavjud yozilishini SUSPEND QILMAYMIZ. Aks holda kalit
				# almashgan paytda (foydalanuvchi sinxroni hali yetib
				# ulgurmagan) o'qituvchi o'z kurslaridan chiqarib tashlanadi.
				if rid == teacher_role and not oqituvchi_aniq:
					continue
				enrolments.append({"roleid": rid, "userid": uid, "courseid": cid, "suspend": 1})

			holat = {k: r for k, (_u, r) in kerak.items()}
			if not oqituvchi_aniq:
				# O'qituvchi aniqlanmagan bo'lsa eski yozuvini saqlab qolamiz —
				# aks holda holat yo'qoladi va keyingi yurishda qayta
				# "chiqib ketgan" bo'lib ko'rinadi.
				for k, r in (eski or {}).items():
					if r == teacher_role and k not in holat:
						holat[k] = r
			enrol_holat[key] = holat
			v["student_count"] = sum(1 for _k, (_u, r) in kerak.items() if r == student_role)

		lines.append(f"Yozilish o'zgarishi: {len(enrolments)} ta")
		if dry:
			lines.append("  [test] yozilishlar yuborilmadi.")
		elif enrolments:
			xato_kurslar = _yozilishlar(enrolments, lines)
			if xato_kurslar:
				stat["errors"] += len(xato_kurslar)
				# Yiqilgan kurslarda ESKI holatni qoldiramiz, shunda keyingi
				# yurish yozilishni qaytadan urinadi.
				for key, v in yangi_links.items():
					if v.get("moodle_course_id") in xato_kurslar:
						eski_link = links.get(key)
						enrol_holat[key] = _json_oqi(eski_link.enrolled_json) if eski_link else {}

		# --- KO'RINISH BOSHQARUVI: Frappe hal qiladi, Moodle bo'ysunadi
		#
		# Qoida (foydalanuvchi talabi 2026-11-12):
		#   `amal` = Avto      -> jadvalda bo'lsa ochiq, jadvaldan chiqsa YOPIQ
		#                         (o'quvchisi bo'lsa ham: ishlatilmayotgan kurs
		#                         o'quvchi ro'yxatini chalg'itmasligi kerak)
		#   `amal` = Yashirish -> har doim yopiq (qo'lda qaror)
		#   `amal` = O'chirish -> Moodle'dagi kurs O'CHIRILADI va bu yozuv ham
		#                         olib tashlanadi (ortga yo'l yo'q)
		if limit == 0:
			ochirilsin = [d for d in links.values() if (d.get("amal") or "Avto") == "O'chirish"]
			if ochirilsin:
				lines.append(f"«O'chirish» belgilangan kurs: {len(ochirilsin)} ta.")
				if not dry:
					lines.extend(_kurslarni_ochir(ochirilsin))
					for d in ochirilsin:
						links.pop(d.name, None)
						yangi_links.pop(d.name, None)

			yopiladi, ochiladi = [], []
			for k, d in links.items():
				amal = d.get("amal") or "Avto"
				if amal == "O'chirish":
					continue
				kerakli = (k in yangi_links) if amal == "Avto" else False
				if kerakli and d.status == "Yashirilgan":
					ochiladi.append(d)
				elif not kerakli and d.status != "Yashirilgan" and d.moodle_course_id:
					yopiladi.append(d)

			if yopiladi:
				lines.append(
					f"Yopiladi (jadvalda yo'q yoki qo'lda yashirilgan): {len(yopiladi)} ta "
					"— kurs va materiallari o'chmaydi, faqat o'quvchiga ko'rinmaydi."
				)
				if not dry:
					_kurs_yangila([{"id": d.moodle_course_id, "visible": 0} for d in yopiladi])
					for d in yopiladi:
						frappe.db.set_value("Moodle Course Link", d.name, "status", "Yashirilgan")
				stat["hidden"] = len(yopiladi)

			if ochiladi:
				lines.append(f"Qayta ochiladi (jadvalga qaytgan): {len(ochiladi)} ta.")
				if not dry:
					_kurs_yangila([{"id": d.moodle_course_id, "visible": 1} for d in ochiladi])
					for d in ochiladi:
						frappe.db.set_value("Moodle Course Link", d.name, "status", "Faol")

		_saqla(yangi_links, enrol_holat, dry)
		_saqla_enrol(jadvalsiz, enrol_holat, student_role, dry)

		log.db_set({
			"status": "Xato" if stat["errors"] and not (stat["created"] or stat["updated"]) else "Tugadi",
			"finished": now_datetime(),
			"created_count": stat["created"],
			"updated_count": stat["updated"],
			"suspended_count": stat["hidden"],
			"skipped_count": stat["skipped"],
			"error_count": stat["errors"],
			"details": "\n".join(lines)[:140000],
		})
		frappe.db.set_single_value(
			"Moodle Settings", "last_status",
			f"{'TEST — ' if dry else ''}Kurs: yaratildi {stat['created']}, yangilandi {stat['updated']}, "
			f"yashirildi {stat['hidden']}, xato {stat['errors']}",
		)
		frappe.db.commit()
		return log.name

	except Exception as e:
		frappe.db.rollback()
		lines.append(f"TO'XTADI: {e}")
		log.db_set({
			"status": "Xato",
			"finished": now_datetime(),
			"error_count": stat["errors"] + 1,
			"details": ("\n".join(lines) + "\n\n" + frappe.get_traceback())[:140000],
		})
		frappe.db.commit()
		frappe.log_error(title="Moodle kurs sync", message=frappe.get_traceback())
		raise


def _saqla(yangi_links, enrol_holat, dry):
	if dry:
		return
	for key, v in yangi_links.items():
		values = {
			"idnumber": key,
			"guruh": v["guruh"],
			"fan": v["fan"],
			"oqituvchi": v.get("oqituvchi"),
			"fullname": v["fullname"],
			"shortname": v["shortname"],
			"category_id": v.get("category_id") or 0,
			"moodle_course_id": v.get("moodle_course_id") or 0,
			"student_count": v.get("student_count") or 0,
			"sync_hash": v.get("sync_hash"),
			"last_synced": now_datetime(),
			"enrolled_json": json.dumps(enrol_holat.get(key, {}), ensure_ascii=False),
		}
		if frappe.db.exists("Moodle Course Link", key):
			doc = frappe.get_doc("Moodle Course Link", key)
			doc.update(values)
			# `status` ni bu yerda majburan "Faol" qilmaymiz: ko'rinish
			# boshqaruvi (amal/jadval) yuqorida hal qilingan va uni ustiga
			# yozib yuborsak, qo'lda yashirilgan kurs har yurishda qayta
			# "Faol" bo'lib, Moodlega keraksiz visible=0 ketib turardi.
			if (doc.get("amal") or "Avto") != "Yashirish" and doc.status != "Yashirilgan":
				doc.status = "Faol"
			doc.save(ignore_permissions=True)
		else:
			frappe.get_doc({"doctype": "Moodle Course Link", "status": "Faol", **values}).insert(
				ignore_permissions=True
			)


def _saqla_enrol(jadvalsiz, enrol_holat, student_role, dry):
	"""Jadvalda yo'q kurslar uchun FAQAT yozilish holatini yozadi.

	`_saqla()` dan farqi: `idnumber`, `fan`, `oqituvchi`, `sync_hash` va
	`status` ga tegilmaydi. Ayniqsa `status`: bu kurslar jadvalda yo'q, agar
	ularni "Faol" deb belgilasak keyingi yurish ularni yana yashirishga
	urinadi va holat tebranib qoladi.
	"""
	if dry:
		return
	for key in jadvalsiz:
		if key not in enrol_holat or not frappe.db.exists("Moodle Course Link", key):
			continue
		holat = enrol_holat[key]
		frappe.db.set_value("Moodle Course Link", key, {
			"enrolled_json": json.dumps(holat, ensure_ascii=False),
			"student_count": sum(1 for r in holat.values() if r == student_role),
			"last_synced": now_datetime(),
		}, update_modified=False)


# ---------------------------------------------------------------- Kirish nuqtalari

@frappe.whitelist()
def preview_kurslar(limit=10):
	"""Moodle'ga murojaat qilmasdan nima yaratilishini ko'rsatadi."""
	frappe.only_for(MOODLE_BOSHQARUV)
	yil = _oquv_yili()
	juft = _juftliklar(yil)
	azolar = _guruh_azolari()
	users = _user_map()

	namuna = []
	for (guruh, fan), v in list(juft.items())[: int(limit)]:
		o_kalit = _oqituvchi_kaliti(v.get("oqituvchi"))
		namuna.append({
			"kurs": f"{v['guruh_nomi']} — {fan}",
			"kalit": v["idnumber"],
			"o_qituvchi": v.get("oqituvchi_nomi") or "—",
			"o_qituvchi_moodle'da": bool(o_kalit and users.get(o_kalit)),
			"o_quvchi": len(azolar.get(guruh, [])),
			"moodle'da_bor_o_quvchi": sum(1 for st in azolar.get(guruh, []) if users.get(st)),
		})

	oqituvchisiz = [
		f"{v['guruh_nomi']} — {f}" for (_g, f), v in juft.items()
		if (_oqituvchi_kaliti(v.get("oqituvchi")) or "") not in users
	]
	return {
		"o_quv_yili": yil,
		"kurs_soni": len(juft),
		"guruh_soni": len({v["guruh"] for v in juft.values()}),
		"moodle_foydalanuvchi": len(users),
		"o_qituvchisi_topilmagan_kurs": len(oqituvchisiz),
		"namuna": namuna,
	}


@frappe.whitelist()
def kurs_sync_now(limit=0):
	"""Moodle Settings tugmasi. Sinov darhol, to'liq sinxron fonda."""
	frappe.only_for(MOODLE_BOSHQARUV)
	limit = int(limit or 0)
	if limit > 0:
		return {"rejim": "darhol", "log": sync_kurslar(trigger="Qo'lda", limit=limit)}
	frappe.enqueue(
		"target_zenit.integrations.moodle_kurs.sync_kurslar",
		queue="long", timeout=3600, job_name="moodle_kurs_sync",
		trigger="Qo'lda", limit=0,
	)
	return {"rejim": "fonda"}


def daily_sync():
	"""Scheduler: foydalanuvchi sinxronidan keyin kurslar (hooks.py, 07:10)."""
	s = _settings()
	if not s.enabled:
		return
	sync_kurslar(trigger="Avto (07:00)")

@frappe.whitelist()
def yozilishni_tikla(dry_run=1):
	"""Suspend qilib qo'yilgan yozilishlarni tiklash uchun holatni tozalaydi.

	NEGA KERAK: kalit o'zgarganda (INSTR-<ism> -> HR-EMP-xxxxx) sinxron
	o'qituvchini "chiqib ketgan" deb hisoblab yozilishini suspend qilgan.
	Xato tuzatildi, ammo `enrolled_json` da endi YANGI kalit turadi va u
	kerakli holat bilan mos — shuning uchun sinxron hech narsa yubormaydi va
	suspend holati o'z-o'zidan tuzalmaydi.

	Bu funksiya `enrolled_json` ni bo'shatadi. Keyingi kurs sinxroni har bir
	kerakli odamni qaytadan `suspend=0` bilan yozadi va hech kimni suspend
	qilmaydi (eski holat bo'sh bo'lgani uchun solishtirishga narsa yo'q).

	Guruhdan haqiqatan chiqib ketganlar Moodle'da suspend holatida QOLADI —
	bu funksiya ularni tiklamaydi, shunchaki ularga qayta tegmaydi.

	Ishlatish tartibi:
	    yozilishni_tikla()                 # nechta yozuv tozalanishini ko'rish
	    yozilishni_tikla(dry_run=0)        # tozalash
	    sync_now()                         # qaytadan yozish
	"""
	frappe.only_for(("System Manager", "Administrator"))
	dry_run = int(dry_run or 0)

	nomlar = [
		r.name for r in frappe.get_all(
			"Moodle Course Link",
			filters={"enrolled_json": ["not in", ["", None]]},
			fields=["name"], limit_page_length=0)
	]
	if not dry_run:
		for nom in nomlar:
			frappe.db.set_value("Moodle Course Link", nom, "enrolled_json", "",
			                    update_modified=False)
		frappe.db.commit()

	return {
		"dry_run": bool(dry_run),
		"tozalanadi": len(nomlar),
		"tozalandi": 0 if dry_run else len(nomlar),
		"keyingi_qadam": "target_zenit.integrations.moodle_kurs.sync_now",
	}


def kursni_ochir(moodle_course_id: int):
	"""Moodle'dagi kursni butunlay o'chiradi (baholari bilan).

	DIQQAT: bu qaytarib bo'lmaydigan amal. Shuning uchun faqat Frappe'dan
	ataylab buyurilganda chaqiriladi: `Moodle Course Link.amal = "O'chirish"`
	yoki o'sha yozuvni o'chirish (`on_trash`).

	`core_course_delete_courses` Moodle'da «Frappe Sync» servisiga
	biriktirilgan bo'lishi kerak — aks holda `accessexception` keladi va
	xabar nima qilish kerakligini aytadi."""
	if not moodle_course_id:
		return
	javob = _call("core_course_delete_courses", {"courseids": [int(moodle_course_id)]})
	ogohlar = (javob or {}).get("warnings") or []
	# "Kurs topilmadi" — bizga mos: Moodle'da allaqachon yo'q.
	jiddiy = [w for w in ogohlar if (w.get("warningcode") or "") not in ("unknowncourseidnumber", "invalidrecord")]
	if jiddiy:
		raise MoodleError(f"Moodle o'chirmadi: {jiddiy}")


def _kurslarni_ochir(linklar) -> list[str]:
	"""«O'chirish» belgilangan kurslarni Moodle'dan o'chirib, yozuvini oladi."""
	satrlar = []
	for d in linklar:
		try:
			kursni_ochir(d.moodle_course_id)
			# Avval id ni bo'shatamiz — shunda `on_trash` API'ni qayta chaqirmaydi
			frappe.db.set_value("Moodle Course Link", d.name, "moodle_course_id", 0,
								update_modified=False)
			frappe.delete_doc("Moodle Course Link", d.name, force=1, ignore_permissions=True)
			satrlar.append(f"  O'CHIRILDI: {d.shortname or d.name} (Moodle id {d.moodle_course_id})")
		except Exception as e:
			frappe.db.set_value("Moodle Course Link", d.name, "error", str(e)[:1000])
			satrlar.append(f"  XATO o'chirishda {d.shortname or d.name}: {str(e)[:200]}")
	return satrlar
