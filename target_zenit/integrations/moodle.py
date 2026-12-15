# Copyright (c) 2026, Target Zenit
# Frappe -> Moodle (5.x) foydalanuvchi sinxroni.
#
# YO'NALISH: faqat Frappe -> Moodle (push). Frappe — yagona haqiqat manbasi;
# Moodle'da qo'lda o'zgartirilgan ism/email keyingi sinxronda qaytariladi.
# Shuning uchun Moodle tomonida profil maydonlari "Locked" qilinishi kerak
# (Plugins -> Authentication -> Manual accounts).
#
# HOZIR YUBORILADIGAN MA'LUMOT (1-bosqich):
#   Student   (enabled=1)                      -> Moodle foydalanuvchi
#   Instructor(status=Active, vakant emas)     -> Moodle foydalanuvchi
# Kurs, guruh (cohort), kursga yozish, baho — KEYINGI bosqichlar.
#
# SINXRON KALITI: Frappe ID -> Moodle `idnumber`
#   o'quvchi    : Student docname        (EDU-STU-2026-00012)
#   o'qituvchi  : Employee ID            (HR-EMP-00153)
#   employee'si yo'q o'qituvchi: INSTR-<Instructor docname>
# Hech qachon ism yoki email bo'yicha moslashtirilmaydi.
#
# HECH QACHON O'CHIRILMAYDI: Frappe'da o'chirilgan/ketgan bo'lsa Moodle'da
# faqat `suspended=1` qilinadi — baho va dars tarixi saqlanib qoladi.
#
# Ishga tushirish:
#   Qo'lda  : Moodle Settings -> "Hozir sinxronlash" (sync_now)
#   Avtomat : scheduler cron "0 7 * * *" -> daily_sync()

from __future__ import annotations

import hashlib
import json
import re
import secrets
import string

import frappe
import requests
from frappe.utils import now_datetime

TIMEOUT = 60
# Moodle core_user_create_users/update_users bitta so'rovda nechta odam
BATCH = 25
# idnumber bo'yicha qidirishda bitta so'rovga nechta qiymat
LOOKUP_BATCH = 100

# O'zbek lotin harflarini Moodle username uchun ASCII'ga keltirish.
# Moodle standart sozlamada username'da faqat a-z 0-9 _ - . @ ni qabul qiladi.
# DIQQAT: avval matn kichik harfga o'tkaziladi, keyin shu jadval qo'llanadi —
# shuning uchun kalitlar faqat kichik harfda.
TRANSLIT = {
	"ʼ": "", "'": "", "`": "", "’": "", "‘": "", "ʻ": "",
	"ё": "e", "й": "y", "ц": "ts", "у": "u", "к": "k", "е": "e", "н": "n",
	"г": "g", "ш": "sh", "щ": "sh", "з": "z", "х": "x", "ъ": "", "ф": "f",
	"ы": "i", "в": "v", "а": "a", "п": "p", "р": "r", "о": "o", "л": "l",
	"д": "d", "ж": "j", "э": "e", "я": "ya", "ч": "ch", "с": "s", "м": "m",
	"и": "i", "т": "t", "ь": "", "б": "b", "ю": "yu",
	# o'zbek kirillidagi qo'shimcha harflar
	"ў": "o", "қ": "q", "ғ": "g", "ҳ": "h",
}


# ---------------------------------------------------------------- Sozlamalar

def _settings():
	return frappe.get_cached_doc("Moodle Settings")


def _conf():
	"""Sozlamani tekshirib (url, token) qaytaradi. Yetishmasa xato."""
	s = _settings()
	base = (s.base_url or "").strip().rstrip("/")
	token = s.get_password("token", raise_exception=False)
	if not base:
		frappe.throw("Moodle Settings: Moodle manzili (base URL) kiritilmagan.")
	if not token:
		frappe.throw("Moodle Settings: Web service token kiritilmagan.")
	return s, base, token


# ---------------------------------------------------------------- HTTP qatlami

def _flatten(obj, prefix=""):
	"""Moodle REST ichma-ich massivni `users[0][username]` ko'rinishida kutadi."""
	out = {}
	if isinstance(obj, dict):
		for k, v in obj.items():
			key = f"{prefix}[{k}]" if prefix else str(k)
			out.update(_flatten(v, key))
	elif isinstance(obj, (list, tuple)):
		for i, v in enumerate(obj):
			out.update(_flatten(v, f"{prefix}[{i}]"))
	else:
		if isinstance(obj, bool):
			obj = 1 if obj else 0
		out[prefix] = obj
	return out


class MoodleError(Exception):
	pass


def _call(wsfunction, payload=None):
	"""Moodle web service chaqiruvi. Moodle xatoni ham HTTP 200 bilan qaytaradi."""
	_s, base, token = _conf()
	url = f"{base}/webservice/rest/server.php"
	data = {
		"wstoken": token,
		"wsfunction": wsfunction,
		"moodlewsrestformat": "json",
	}
	data.update(_flatten(payload or {}))

	try:
		r = requests.post(url, data=data, timeout=TIMEOUT)
	except requests.RequestException as e:
		raise MoodleError(f"Moodle'ga ulanib bo'lmadi: {e}") from e

	if r.status_code == 403:
		# Moodle web service o'chirilgan bo'lsa shu holat qaytadi (tanasi bo'sh).
		raise MoodleError(
			"Moodle 403 qaytardi. Tekshiring: (1) Advanced features -> Enable web services, "
			"(2) Manage protocols -> REST protocol yoqilgan, (3) token to'g'ri va "
			"frappe.sync 'Authorised users' ro'yxatida."
			+ (f" Javob: {r.text[:200]}" if r.text.strip() else "")
		)
	if r.status_code != 200:
		raise MoodleError(f"HTTP {r.status_code}: {r.text[:300]}")

	try:
		res = r.json()
	except ValueError:
		raise MoodleError(f"JSON emas javob keldi: {r.text[:300]}") from None

	if isinstance(res, dict) and res.get("exception"):
		kod = res.get("errorcode") or ""
		xabar = f"{kod}: {res.get('message')}"
		# debuginfo ba'zan message ichida allaqachon bor — ikki marta yozmaymiz
		debug = (res.get("debuginfo") or "").strip()
		if debug and debug not in xabar:
			xabar += f" ({debug[:500]})"
		# Moodle'ning eng chalkash xatosi: funksiya `db/services.php` da bor,
		# lekin TOKEN SERVISIGA biriktirilmagan. Xabari «Access control
		# exception» — na funksiya nomi, na sabab ko'rinmaydi. Shuning uchun
		# nima qilish kerakligini o'zimiz yozib beramiz.
		if kod in ("accessexception", "invalidfunction", "accessnotallowed"):
			xabar += (
				f"\n\nSABABI: «{wsfunction}» funksiyasi Moodle'dagi Frappe "
				"web service ro'yxatiga biriktirilmagan.\n"
				"YECHIM (serverda, root bo'lib):\n"
				"  php /opt/moodle/public/local/targetzenit/cli/"
				"servis_funksiyalari.php\n"
				"Yoki admin UI: Site administration -> Server -> Web services "
				"-> External services -> (Frappe) -> Functions."
			)
		raise MoodleError(xabar)
	return res


# ---------------------------------------------------------------- Yordamchilar

def _translit(text):
	t = (text or "").lower()
	for src, dst in TRANSLIT.items():
		t = t.replace(src, dst)
	t = re.sub(r"[^a-z0-9.]+", ".", t)
	t = re.sub(r"\.+", ".", t).strip(".")
	return t


def _split_name(full):
	"""O'zbekcha F.I.O. ("Abduvaliev Javohir Jamshidovich") -> (ism, familiya).

	Moodle `firstname` va `lastname` ni alohida talab qiladi va ikkisi ham
	bo'sh bo'lmasligi kerak. Bizda birinchi so'z — familiya.
	"""
	parts = (full or "").split()
	if not parts:
		return "-", "-"
	if len(parts) == 1:
		return parts[0], "-"
	return " ".join(parts[1:]), parts[0]


def _password():
	"""Moodle parol siyosatiga mos (uzunlik, raqam, katta/kichik harf, belgi)."""
	alpha = string.ascii_lowercase
	upper = string.ascii_uppercase
	digits = string.digits
	special = "!@#$%*"
	chars = (
		[secrets.choice(upper), secrets.choice(digits), secrets.choice(special)]
		+ [secrets.choice(alpha + digits) for _ in range(7)]
	)
	secrets.SystemRandom().shuffle(chars)
	return "".join(chars)


def _hash(payload):
	return hashlib.md5(
		json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()
	).hexdigest()


def _username_free(candidate):
	"""Moodle'da bu username bo'shmi? (yangi foydalanuvchi uchun bir marta)"""
	res = _call("core_user_get_users_by_field", {"field": "username", "values": [candidate]})
	return not res


def _make_username(full_name, idnumber, taken):
	"""Login yasash: familiya.ism -> bo'sh bo'lmasa raqam qo'shiladi.

	`taken` — shu sinxron ichida band qilinganlar (Moodle'ga hali yozilmagan).
	Bir marta yasalib Moodle User Link'da saqlanadi va boshqa o'zgarmaydi.
	"""
	parts = (full_name or "").split()
	base = _translit(".".join(parts[:2])) if len(parts) >= 2 else _translit(full_name)
	if not base:
		base = _translit(idnumber) or "user"
	base = base[:80]

	candidate = base
	i = 1
	while candidate in taken or not _username_free(candidate):
		i += 1
		candidate = f"{base}{i}"
		if i > 50:
			candidate = f"{base}.{secrets.token_hex(3)}"
			break
	taken.add(candidate)
	return candidate


# ---------------------------------------------------------------- Frappe tomoni

def _students():
	"""(idnumber, Student, F.I.Sh., faolmi) ro'yxati."""
	rows = frappe.get_all(
		"Student",
		fields=["name", "student_name", "first_name", "enabled", "date_of_leaving"],
		limit_page_length=0,
	)
	out = []
	for r in rows:
		full = (r.student_name or r.first_name or "").strip()
		active = bool(r.enabled) and not r.date_of_leaving
		out.append({
			"idnumber": r.name,
			"person_type": "Student",
			"reference_name": r.name,
			"full_name": full,
			"active": active,
		})
	return out


def _instructors():
	"""(idnumber, Instructor, F.I.Sh., faolmi) ro'yxati.

	Kalit — Employee ID (barqaror). Employee'si yo'q o'qituvchida Instructor
	docname'dan yasaladi; Instructor docname ismdan iborat, ism o'zgarsa kalit
	ham o'zgaradi va Moodle'da ikkinchi akkaunt paydo bo'ladi — shuning uchun
	bunday o'qituvchilar logda ogohlantirish sifatida ko'rinadi.
	"""
	rows = frappe.get_all(
		"Instructor",
		fields=["name", "instructor_name", "employee", "status", "custom_vakant"],
		limit_page_length=0,
	)
	out = []
	for r in rows:
		full = (r.instructor_name or r.name or "").strip()
		key = r.employee or f"INSTR-{r.name}"
		out.append({
			"idnumber": key,
			"person_type": "Instructor",
			"reference_name": r.name,
			"full_name": full,
			"active": (r.status == "Active") and not r.custom_vakant,
			"no_employee": not r.employee,
		})
	return out


# Employee kartochkasidagi «Moodle tizim roli» maydoni (setup/moodle_rol.py).
MOODLE_ROL_MAYDON = "custom_moodle_rol"


def _staff():
	"""Oylik tabelda yuritiladigan BARCHA xodim.

	NEGA KERAK: tabelda nafaqat o'qituvchi, balki oshpaz, tozalik xodimi,
	qo'riqchi, sotuv va moliya ham bor. Foydalanuvchi talabi — tabelda
	ko'ringan har bir xodim o'z oyligini Moodle'da ko'rsin, shuning uchun
	ularning hammasiga Moodle akkaunti kerak.

	Filtr `_tabel_hisobla()` dagi bilan BIR XIL bo'lishi shart: `custom_tabelda`
	belgisi. Boshqa filtr qo'yilsa, tabelda ko'rinadigan-u Moodle'da yo'q xodim
	paydo bo'ladi.

	Kalit — `Employee.name` (barqaror). `Instructor` lar ham aynan shu kalit
	bilan ketadi, shuning uchun chaqiruvchi joy TAKRORLARNI olib tashlaydi.
	"""
	# «Moodle tizim roli» — Employee kartochkasidagi tanlov (setup/moodle_rol.py).
	# has_column: maydon migrate'dan OLDIN hali yo'q bo'lishi mumkin, o'shanda
	# sinxron eski xatti-harakatda (faqat lavozim xaritasi) ishlayveradi.
	rol_maydoni = frappe.db.has_column("Employee", MOODLE_ROL_MAYDON)
	rows = frappe.get_all(
		"Employee",
		filters={"custom_tabelda": 1},
		fields=["name", "employee_name", "status", "relieving_date", "designation"]
		+ ([MOODLE_ROL_MAYDON] if rol_maydoni else []),
		limit_page_length=0,
	)
	out = []
	for r in rows:
		out.append({
			"idnumber": r.name,
			# DIQQAT: `Moodle User Link.reference_name` — Dynamic Link, uning
			# maqsad doctype'i `person_type` dan O'QILADI. Shuning uchun bu
			# yerda HAQIQIY DocType nomi turishi shart: "Xodim" deb yozilsa
			# Frappe "DocType Xodim not found" deb yiqiladi.
			"person_type": "Employee",
			"reference_name": r.name,
			"full_name": (r.employee_name or "").strip(),
			"active": r.status == "Active",
			"designation": r.designation or "",
			"moodle_rol": (r.get(MOODLE_ROL_MAYDON) or "") if rol_maydoni else "",
		})
	return out


def _rollar_qatorlari(s, xodimlar):
	"""push_roles qatorlari: xodim kartochkasi USTUN, lavozim xaritasi zaxira.

	IKKI MANBA, ANIQ USTUNLIK (2026-12-14):
	  1. Employee kartochkasidagi «Moodle tizim roli» (setup/moodle_rol.py) —
	     ATAYLAB qo'yilgan tanlov, shuning uchun u lavozimdan USTUN. Shu
	     jumladan «Rol berilmasin» — u lavozim xaritasini bekor qiladi;
	  2. bo'sh qoldirilgan bo'lsa — «Lavozim -> Moodle rol» xaritasi (eski
	     xatti-harakat, lavozim o'zgarsa rol o'zi ko'chadi).

	Qamrov — _staff() (tabeldagi Employee'lar); Instructor-only (INSTR-*)
	odamlarga tegilmaydi. Ikkala manbada ham hech narsa yo'q bo'lsa yoki
	xodim nofaol bo'lsa rol='' ketadi: Moodle tomoni boshqariladigan
	rollardan (tzdirektor/tzzam/tzceo/tzkoordinator/tzpsixolog) ortiqcha
	turganini oladi. Boshqa rollarga tegilmaydi.

	MOSLASH — lavozim nomi bo'yicha, katta-kichik harf farqisiz. Bu unikal
	ID qoidasiga zid emas: ODAM baribir Employee ID bilan topiladi, lavozim
	esa rolni tanlash mezoni xolos.
	"""
	from target_zenit.setup.moodle_rol import shortname, tanlangan

	xarita = {}
	for m in (s.get("rol_mapping") or []):
		if m.designation and m.moodle_rol:
			xarita[m.designation.strip().lower()] = m.moodle_rol.strip()

	rows = []
	for p in xodimlar:
		rol = ""
		if p["active"]:
			tanlov = p.get("moodle_rol") or ""
			if tanlangan(tanlov):
				rol = shortname(tanlov)
			else:
				rol = xarita.get((p.get("designation") or "").strip().lower(), "")
		rows.append({"idnumber": p["idnumber"], "rol": rol})
	return rows


def _takrorsiz(people):
	"""Bir xil `idnumber` ikki marta kelsa — birinchisi qoladi.

	NEGA: `Instructor` ning kaliti bog'langan `Employee.name`, `_staff()` ham
	shu kalitni beradi. Ikkisi ham o'tsa Moodle'da bitta odam uchun ikkita
	`Moodle User Link` paydo bo'lardi va ular username uchun bir-biri bilan
	kurashardi. Instructor avval qo'shiladi — unda kursga yozilish bor.
	"""
	korilgan = set()
	out = []
	for p in people:
		if p["idnumber"] in korilgan:
			continue
		korilgan.add(p["idnumber"])
		out.append(p)
	return out


# ---------------------------------------------------------------- Moodle tomoni

def _moodle_by_idnumber(idnumbers):
	"""idnumber -> Moodle user dict. Bo'sh/yo'qlar javobga tushmaydi."""
	found = {}
	values = [i for i in idnumbers if i]
	for i in range(0, len(values), LOOKUP_BATCH):
		chunk = values[i : i + LOOKUP_BATCH]
		res = _call("core_user_get_users_by_field", {"field": "idnumber", "values": chunk})
		for u in res or []:
			if u.get("idnumber"):
				found[u["idnumber"]] = u
	return found


def _create_users(users):
	"""Moodle'da yaratadi. Partiya butunlay rad etilsa, bittalab qayta uriniladi.

	Qaytaradi: (yaratilganlar {username: moodle_id}, xatolar {username: matn})
	"""
	created, errors = {}, {}
	try:
		res = _call("core_user_create_users", {"users": users})
		for u in res or []:
			created[u["username"]] = u["id"]
		return created, errors
	except MoodleError as batch_err:
		if len(users) == 1:
			errors[users[0]["username"]] = str(batch_err)
			return created, errors

	# Partiya atomar — bittasi yiqilsa hammasi yiqiladi. Aybdorni ajratamiz.
	for u in users:
		c, e = _create_users([u])
		created.update(c)
		errors.update(e)
	return created, errors


def _update_users(users):
	"""Moodle'da yangilaydi (id majburiy). Xato bo'lsa bittalab ajratiladi."""
	errors = {}
	if not users:
		return errors
	try:
		_call("core_user_update_users", {"users": users})
		return errors
	except MoodleError as batch_err:
		if len(users) == 1:
			errors[str(users[0].get("id"))] = str(batch_err)
			return errors
	for u in users:
		errors.update(_update_users([u]))
	return errors


# ---------------------------------------------------------------- Sinxron yadrosi

def sync(trigger="Qo'lda", limit=0):
	"""Asosiy sinxron. Moodle Sync Log yozuvini qaytaradi.

	`limit` > 0 bo'lsa — SINOV rejimi: faqat shuncha faol odam bilan ishlanadi.
	Bu qiymat hech qayerda saqlanmaydi (faqat qo'lda chaqirilganda beriladi),
	ya'ni 07:00 dagi avto sinxron hech qachon cheklanib qolmaydi.
	"""
	s, _base, _token = _conf()
	if not s.enabled:
		frappe.throw("Moodle Settings: integratsiya yoqilmagan (Yoqilgan belgisini qo'ying).")

	log = frappe.get_doc({
		"doctype": "Moodle Sync Log",
		"trigger_type": trigger,
		"status": "Ishlayapti",
		"started": now_datetime(),
	}).insert(ignore_permissions=True)
	frappe.db.commit()

	lines = []
	stat = {"created": 0, "updated": 0, "suspended": 0, "skipped": 0, "errors": 0}
	dry = bool(s.dry_run)
	if dry:
		lines.append("TEST REJIMI: Moodle'ga hech narsa yozilmaydi.")

	try:
		people = []
		xodimlar = []  # _staff() natijasi — rollar bosqichiga ham kerak
		if s.sync_students:
			people += _students()
		if s.sync_teachers:
			people += _instructors()
		if s.sync_staff:
			# Instructor'dan KEYIN: takror bo'lsa Instructor yozuvi qoladi.
			oldin = len(people)
			xodimlar = _staff()
			people = _takrorsiz(people + xodimlar)
			lines.append(
				f"Tabel xodimlari qo'shildi: jami {len(people) - oldin} yangi kalit "
				f"(takrorlar Instructor yozuvi hisobiga tashlandi)."
			)
		vasiy_boglanish = []
		if s.get("sync_guardians"):
			# O'quvchilardan KEYIN: faol o'quvchilar ro'yxati kerak.
			from target_zenit.integrations import moodle_vasiy

			faol = {p["reference_name"] for p in _students() if p["active"]}
			v_people, vasiy_boglanish, v_ogoh = moodle_vasiy.yigish(faol)
			people += v_people
			lines.append(
				f"Vasiylar (ota-onalar): {len(v_people)} akkaunt, "
				f"{len(vasiy_boglanish)} farzand bog'lanishi"
			)
			lines += [f"OGOHLANTIRISH {w}" for w in v_ogoh[:50]]
			if len(v_ogoh) > 50:
				lines.append(f"  ... va yana {len(v_ogoh) - 50} ta ogohlantirish")
		if not people:
			lines.append("Sinxron qamrovi bo'sh — hech qaysi guruh belgilanmagan.")

		limit = int(limit or 0)
		if limit > 0:
			people = [p for p in people if p["active"]][:limit]
			lines.append(
				f"SINOV REJIMI: faqat {len(people)} faol odam bilan ishlanadi (limit={limit}). "
				"Qolganlar bu yurishda butunlay chetlab o'tiladi."
			)
			# Rollar ham faqat shu kesilgan to'plam bilan yuradi — sinov
			# rejimi qolgan xodimlarning rollarini olib qo'ymasin.
			qoldi = {p["idnumber"] for p in people}
			xodimlar = [x for x in xodimlar if x["idnumber"] in qoldi]

		links = {
			d.name: d
			for d in frappe.get_all(
				"Moodle User Link",
				fields=["name", "moodle_user_id", "moodle_username", "moodle_email",
						"sync_hash", "status", "full_name", "person_type", "reference_name"],
				limit_page_length=0,
			)
		}
		# Kalit o'zgarganini aniqlash uchun ikkinchi indeks: kim -> bog'lanish.
		# Masalan Instructor'ga keyin Employee bog'lansa, kalit INSTR-<ism> dan
		# HR-EMP-xxxxx ga o'zgaradi — bunda YANGI akkaunt ochmaymiz.
		by_ref = {
			(d.person_type, d.reference_name): d
			for d in links.values()
			if d.reference_name
		}
		existing = _moodle_by_idnumber([p["idnumber"] for p in people])
		lines.append(
			f"Frappe: {len(people)} odam | Moodle'da idnumber bo'yicha topildi: {len(existing)}"
			f" | mahalliy bog'lanish: {len(links)}"
		)

		domain = (s.email_domain or "target.local").strip().lstrip("@")
		auth = s.auth_method or "manual"
		taken = {l.moodle_username for l in links.values() if l.moodle_username}

		to_create, to_update, new_links, to_rename = [], [], {}, []
		saqlangan = set()  # allaqachon saqlanib commit qilingan kalitlar

		for p in people:
			key = p["idnumber"]
			link = links.get(key)
			mdl = existing.get(key)
			firstname, lastname = _split_name(p["full_name"])
			suspended = 0 if p["active"] else 1

			if not p["active"] and not link and not mdl:
				# Ketgan/o'chirilgan odamga yangi akkaunt ochmaymiz
				stat["skipped"] += 1
				continue

			if p.get("no_employee"):
				lines.append(f"OGOHLANTIRISH {key}: Instructor'da Employee bog'lanmagan — kalit ism asosida.")

			if not s.suspend_on_leave and suspended:
				suspended = 0

			shape = _hash({
				"f": firstname, "l": lastname, "s": suspended,
				"id": mdl.get("id") if mdl else None,
			})

			if mdl:
				# Moodle'da bor — mahalliy bog'lanishni to'g'rilab, kerak bo'lsa yangilaymiz
				if link and link.sync_hash == shape and link.moodle_user_id == mdl.get("id"):
					stat["skipped"] += 1
					continue
				to_update.append({
					"id": mdl["id"],
					"firstname": firstname,
					"lastname": lastname,
					"suspended": suspended,
				})
				new_links[key] = {
					**p,
					"moodle_user_id": mdl["id"],
					"moodle_username": mdl.get("username"),
					"moodle_email": mdl.get("email"),
					"sync_hash": shape,
					"suspended": suspended,
					"op": "update",
				}
			else:
				eski = by_ref.get((p["person_type"], p["reference_name"]))
				if eski and eski.name != key and eski.moodle_user_id:
					# Shu odam uchun akkaunt BOR, lekin boshqa kalit bilan ochilgan
					# (masalan Instructor'ga keyinroq Employee bog'landi).
					# Ikkinchi akkaunt ochmaymiz — borining idnumber'ini yangilaymiz.
					lines.append(
						f"KALIT O'ZGARDI: {eski.name} -> {key} ({p['full_name']}) — "
						"mavjud Moodle akkaunti yangilanadi, yangisi ochilmaydi."
					)
					to_update.append({
						"id": eski.moodle_user_id,
						"idnumber": key,
						"firstname": firstname,
						"lastname": lastname,
						"suspended": suspended,
					})
					to_rename.append((eski.name, key))
					new_links[key] = {
						**p,
						"moodle_user_id": eski.moodle_user_id,
						"moodle_username": eski.moodle_username,
						"moodle_email": eski.moodle_email,
						"sync_hash": shape,
						"suspended": suspended,
						"op": "rekey",
					}
					continue

				if suspended:
					# Moodle'da yo'q va faol emas — yaratmaymiz
					stat["skipped"] += 1
					continue
				if link and link.moodle_username:
					username = link.moodle_username
				elif p.get("username") and p["username"] not in taken and _username_free(p["username"]):
					# Vasiy: login = telefon raqami (ota-ona ilovaga shu bilan kiradi)
					username = p["username"]
					taken.add(username)
				else:
					username = _make_username(p["full_name"], key, taken)
				email = (link.moodle_email if link and link.moodle_email
						 else f"{username}@{domain}")
				password = _password()
				to_create.append({
					"username": username,
					"password": password,
					"firstname": firstname,
					"lastname": lastname,
					"email": email,
					"idnumber": key,
					"auth": auth,
				})
				new_links[key] = {
					**p,
					"moodle_username": username,
					"moodle_email": email,
					"initial_password": password,
					"sync_hash": shape,
					"suspended": 0,
					"op": "create",
				}

		lines.append(f"Reja: yaratish {len(to_create)}, yangilash {len(to_update)}, o'zgarmagan {stat['skipped']}")

		if dry:
			for u in to_create[:20]:
				lines.append(f"  [test] yaratiladi: {u['username']} | {u['lastname']} {u['firstname']} | {u['idnumber']}")
			if len(to_create) > 20:
				lines.append(f"  ... va yana {len(to_create) - 20} ta")
			stat["created"] = len(to_create)
			stat["updated"] = len(to_update)
		else:
			# --- Yaratish
			# HAR PARTIYADAN KEYIN DARHOL SAQLAYMIZ va commit qilamiz: ish yarmida
			# uzilib qolsa, Moodle'da akkaunt bor-u Frappe'da parol yo'q holat
			# yuzaga kelmasin (parol faqat yaratilganda bir marta ma'lum bo'ladi).
			for i in range(0, len(to_create), BATCH):
				chunk = to_create[i : i + BATCH]
				created, errors = _create_users(chunk)
				for username, mid in created.items():
					key = next(k for k, v in new_links.items() if v.get("moodle_username") == username)
					new_links[key]["moodle_user_id"] = mid
					stat["created"] += 1
				for username, err in errors.items():
					key = next((k for k, v in new_links.items() if v.get("moodle_username") == username), None)
					if key:
						new_links[key]["error"] = err
					stat["errors"] += 1
					lines.append(f"XATO yaratishda {username}: {err}")

				chunk_keys = {u["idnumber"] for u in chunk}
				_save_links({k: v for k, v in new_links.items() if k in chunk_keys}, dry)
				saqlangan |= chunk_keys
				log.db_set({
					"created_count": stat["created"],
					"error_count": stat["errors"],
					"details": "\n".join(lines)[:140000],
				}, update_modified=False)
				frappe.db.commit()

			# --- Yangilash
			for i in range(0, len(to_update), BATCH):
				chunk = to_update[i : i + BATCH]
				errors = _update_users(chunk)
				ok = len(chunk) - len(errors)
				stat["updated"] += ok
				for mid, err in errors.items():
					stat["errors"] += 1
					lines.append(f"XATO yangilashda (moodle id {mid}): {err}")

		# --- Rollar: lavozim -> Moodle tizim roli (foydalanuvchilar yaratilib
		# bo'lgach, idnumber bo'yicha hamma Moodle'da topilsin deb SHU yerda).
		if s.sync_staff and s.get("sync_roles") and xodimlar:
			rows = _rollar_qatorlari(s, xodimlar)
			rolli = [r for r in rows if r["rol"]]
			# IKKALA manba ham bo'sh bo'lsa HECH NARSA qilmaymiz: aks holda
			# sinxron qo'lda berilgan barcha boshqariladigan rollarni (CLI
			# bilan berilganlarini ham) olib tashlardi.
			if not rolli and not (s.get("rol_mapping") or []):
				lines.append(
					"ROLLAR: na xodim kartochkalarida «Moodle tizim roli» "
					"tanlangan, na «Lavozim -> Moodle rol» jadvali to'ldirilgan "
					"— hech narsa qilinmadi."
				)
			else:
				if dry:
					lines.append(
						f"[test] ROLLAR: {len(rolli)} xodimga lavozimidan rol tegadi, "
						f"qolgan {len(rows) - len(rolli)} tasidan boshqariladigan "
						"rollar (bor bo'lsa) olinadi:"
					)
					for r in rolli:
						lines.append(f"  [test] {r['idnumber']} -> {r['rol']}")
				else:
					try:
						res = _call("local_targetzenit_push_roles", {"rows": rows})
						lines.append(
							f"ROLLAR: berildi {res.get('berildi', 0)}, "
							f"olindi {res.get('olindi', 0)}, "
							f"o'zgarmagan {res.get('ozgarmagan', 0)}, "
							f"Moodle'da topilmadi {res.get('topilmadi', 0)}, "
							f"xato {res.get('xato', 0)}"
						)
						if res.get("log"):
							lines.append(res["log"])
						stat["errors"] += int(res.get("xato") or 0)
					except MoodleError as e:
						# Rol — qulaylik qadami: yiqilsa ham foydalanuvchi
						# sinxronining natijasi bekor bo'lmasin.
						stat["errors"] += 1
						lines.append(f"XATO rollarni sinxronlashda: {e}")

		# --- Ota-ona <-> farzand juftliklari (akkauntlar yaratilgach: Moodle
		# push paytida idnumber'ni user.id ga yechadi)
		if s.get("sync_guardians") and vasiy_boglanish and not limit:
			if dry:
				lines.append(f"[test] OTA-ONALAR: {len(vasiy_boglanish)} juftlik yuboriladi")
			else:
				from target_zenit.integrations import moodle_vasiy

				try:
					res = moodle_vasiy.yubor_juftliklar(_call, vasiy_boglanish)
					lines.append(
						f"OTA-ONALAR: {res['yangi']} juftlik yozildi, akkaunti hali "
						f"yo'q tomoni bor: {res['topilmadi']}"
					)
				except MoodleError as e:
					stat["errors"] += 1
					lines.append(f"XATO ota-ona juftliklarini yuborishda: {e}")

		stat["suspended"] = sum(1 for v in new_links.values() if v.get("suspended"))

		# Kalit o'zgarganlar: mahalliy yozuvni yangi nomga ko'chiramiz (tarix saqlanadi)
		#
		# DIQQAT — ICHKI funksiya ishlatiladi. `frappe.rename_doc` (yuqori
		# qatlamdagi o'ram, `frappe/__init__.py`) `ignore_permissions`
		# argumentini QABUL QILMAYDI:
		#
		#   rename_doc(doctype, old, new, force=False, merge=False, *,
		#              ignore_if_exists=False, show_alert=True, rebuild_search=True)
		#
		# 2026-10-29 da aynan shu sababli 27 ta ko'chirish
		# «rename_doc() got an unexpected keyword argument 'ignore_permissions'»
		# bilan yiqilgan, keyin `_save_links` yangi yozuvni baribir yaratgan.
		# Natija: bitta Moodle akkaunti uchun IKKI bog'lanish, parol esa faqat
		# eskisida — 27 o'qituvchi tizimga kira olmagan ("parol saqlanmagan").
		#
		# Parol haqida: muvaffaqiyatli `rename_doc` ichida `rename_password()`
		# chaqiriladi, ya'ni `initial_password` yangi nom bilan ko'chadi.
		from frappe.model.rename_doc import rename_doc as _rename_doc

		if not dry:
			for eski_nom, yangi_nom in to_rename:
				try:
					_rename_doc("Moodle User Link", eski_nom, yangi_nom,
								force=True, ignore_permissions=True)
				except Exception as e:
					stat["errors"] += 1
					lines.append(f"XATO nom o'zgartirishda {eski_nom} -> {yangi_nom}: {e}")

		_save_links({k: v for k, v in new_links.items() if k not in saqlangan}, dry)

		# Ko'chirish yiqilgan bo'lsa (yoki avval yiqilgan bo'lsa) qolgan
		# dublikatlarni olib tashlaymiz — buni sinxronning o'zi tuzatmaydi.
		#
		# `people` (new_links emas) bo'yicha ishlaydi: o'zgarmagan odam
		# `new_links` ga tushmaydi ("skipped"), lekin uning dublikati
		# baribir tozalanishi kerak.
		tozalandi = _dublikat_tozala(people, links, lines, dry)
		if tozalandi:
			lines.append(f"Jami {tozalandi} dublikat bog'lanish olib tashlandi.")

		frappe.db.set_single_value("Moodle Settings", "last_sync", now_datetime())
		frappe.db.set_single_value(
			"Moodle Settings",
			"last_status",
			f"{'TEST — ' if dry else ''}yaratildi {stat['created']}, yangilandi {stat['updated']}, "
			f"to'xtatildi {stat['suspended']}, o'zgarmagan {stat['skipped']}, xato {stat['errors']}",
		)

		log.db_set({
			"status": "Xato" if stat["errors"] and not stat["created"] and not stat["updated"] else "Tugadi",
			"finished": now_datetime(),
			"created_count": stat["created"],
			"updated_count": stat["updated"],
			"suspended_count": stat["suspended"],
			"skipped_count": stat["skipped"],
			"error_count": stat["errors"],
			"details": "\n".join(lines)[:140000],
		})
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
		frappe.db.set_single_value("Moodle Settings", "last_status", f"XATO: {e}")
		frappe.db.commit()
		frappe.log_error(title="Moodle sync", message=frappe.get_traceback())
		raise


def _dublikat_tozala(people, links, lines, dry):
	"""Bitta Moodle akkauntiga ikkita `Moodle User Link` qolsa — eskisini olib tashlaydi.

	NEGA KERAK: `Instructor` ga `Employee` bog'langach kalit `INSTR-<ism>` dan
	`HR-EMP-xxxxx` ga o'zgaradi. Kalit o'zgarishi tarmog'i eski yozuvni yangi
	nomga ko'chirishi kerak, lekin 2026-10-29 da ko'chirish 27 marta yiqilgan
	(`frappe.rename_doc` `ignore_permissions` ni qabul qilmaydi) va yangi yozuv
	baribir yaratilgan. Parol faqat ESKI yozuvda qolgan, ya'ni karta "parol
	saqlanmagan" deb ko'rsatgan va 27 o'qituvchi tizimga kira olmagan.

	SINXRON BUNI O'ZI TUZATMAYDI: Moodle tomonda idnumber allaqachon yangi
	kalit, shuning uchun oddiy "update" tarmog'i ishlaydi (ko'pincha esa
	"o'zgarmagan" deb umuman o'tkazib yuboriladi) va eski yozuvga hech kim
	qaramaydi. Shu sababli tozalash ALOHIDA, `people` bo'yicha yuradigan qadam.

	PAROL ALMASHTIRILMAYDI — eskisidan ko'chiriladi. O'qituvchiga allaqachon
	aytilgan bo'lishi mumkin, yangisini qo'yish uni bekorga chiqaradi.

	Faqat AYNI BIR ODAMNING yozuvlari birlashtiriladi (`moodle_user_id` +
	`person_type` + `reference_name` mos bo'lishi shart). Qaysi biri qolishi
	TAXMIN QILINMAYDI: joriy kalit (`people` dagi `idnumber`) qaysi yozuvga
	to'g'ri kelsa — o'sha qoladi. Mos keladigani yo'q yoki bir nechta bo'lsa
	hech narsa o'chirilmaydi, faqat ogohlantirish yoziladi."""
	from collections import defaultdict

	kerakli = {p["idnumber"] for p in people}
	guruh = defaultdict(list)
	for l in links.values():
		if (l.moodle_user_id or 0) and l.reference_name:
			guruh[(l.moodle_user_id, l.person_type, l.reference_name)].append(l)

	tozalandi = 0
	for kalit, royxat in guruh.items():
		if len(royxat) < 2:
			continue
		mid = kalit[0]
		qoladi = [l for l in royxat if l.name in kerakli]
		if len(qoladi) != 1:
			lines.append(
				f"OGOHLANTIRISH: moodle id {mid} uchun {len(royxat)} bog'lanish bor, "
				f"joriy kalitga mos keladigani {len(qoladi)} ta — hech narsa "
				"o'chirilmadi, qo'lda ko'rib chiqing: "
				+ ", ".join(l.name for l in royxat)
			)
			continue
		if dry:
			lines.append(
				f"[test] dublikat olib tashlanadi (moodle id {mid}): "
				+ ", ".join(l.name for l in royxat if l.name != qoladi[0].name)
				+ f" -> {qoladi[0].name}"
			)
			continue

		nom = qoladi[0].name
		if not frappe.db.exists("Moodle User Link", nom):
			continue
		yangi = frappe.get_doc("Moodle User Link", nom)
		for eski in royxat:
			if eski.name == nom or not frappe.db.exists("Moodle User Link", eski.name):
				continue
			if not yangi.get_password("initial_password", raise_exception=False):
				parol = frappe.get_doc("Moodle User Link", eski.name).get_password(
					"initial_password", raise_exception=False
				)
				if parol:
					yangi.initial_password = parol
					yangi.save(ignore_permissions=True)
					yangi.reload()
					lines.append(f"PAROL ko'chirildi: {eski.name} -> {nom}")
			frappe.delete_doc(
				"Moodle User Link", eski.name,
				force=True, ignore_permissions=True, delete_permanently=True,
			)
			lines.append(f"DUBLIKAT olib tashlandi: {eski.name} (moodle id {mid}) -> {nom}")
			tozalandi += 1
	return tozalandi


def _save_links(new_links, dry):
	"""Moodle User Link yozuvlarini yangilaydi/yaratadi."""
	if dry:
		return
	for key, v in new_links.items():
		values = {
			# autoname "field:idnumber" — nom o'zgarganda maydon ham yangilanib tursin
			"idnumber": key,
			"person_type": v["person_type"],
			"reference_name": v["reference_name"],
			"full_name": v["full_name"],
			"moodle_user_id": v.get("moodle_user_id") or 0,
			"moodle_username": v.get("moodle_username"),
			"moodle_email": v.get("moodle_email"),
			"sync_hash": v.get("sync_hash"),
			"status": "Xato" if v.get("error") else ("To'xtatilgan" if v.get("suspended") else "Faol"),
			"last_synced": now_datetime(),
			"error": (v.get("error") or "")[:500],
		}
		if v.get("initial_password") and not v.get("error"):
			values["initial_password"] = v["initial_password"]

		if frappe.db.exists("Moodle User Link", key):
			doc = frappe.get_doc("Moodle User Link", key)
			doc.update(values)
			doc.save(ignore_permissions=True)
		else:
			doc = frappe.get_doc({
				"doctype": "Moodle User Link",
				"idnumber": key,
				**values,
			})
			doc.insert(ignore_permissions=True)


# ---------------------------------------------------------------- Kirish nuqtalari

# Moodle kirish ma'lumotlarini (login + boshlang'ich parol) kim ko'ra oladi.
# Operator ularni odamlarga tarqatadi, shuning uchun ro'yxatda turadi.
PAROL_KORUVCHI = ("System Manager", "Xojakbar_Operator")

# Moodle Settings sahifasidagi TUGMALARNI bosa oladigan rollar.
#
# Nega alohida konstanta: tugmalar `only_for("System Manager")` bilan
# yopilgan edi, ya'ni operatorga butun saytning administrator roli
# berilmasa ular ishlamasdi. Operator Moodle sinxronini yuritadi, lekin
# unga Frappe ma'murligi KERAK EMAS — shuning uchun ruxsat shu ro'yxat
# bilan beriladi va bitta joydan boshqariladi.
MOODLE_BOSHQARUV = ("System Manager", "Xojakbar_Operator")


@frappe.whitelist()
def parolni_korsat(link_name):
	"""Moodle User Link'dagi boshlang'ich parolni ochib beradi.

	Frappe `Password` maydonining qiymatini brauzerga yubormaydi (formada ****),
	shuning uchun uni ko'rsatishning yagona yo'li — shu usul.

	KIM KO'RADI: System Manager va `Xojakbar_Operator`. Operator kirish
	ma'lumotlarini o'qituvchi va o'quvchilarga tarqatadi — bu uning ish
	vazifasi. Boshqa rollarga ochilmaydi: parol bitta yozuvda emas, BUTUN
	maktab bo'yicha ochiq bo'lib qoladi.
	"""
	frappe.only_for(PAROL_KORUVCHI)
	doc = frappe.get_doc("Moodle User Link", link_name)
	parol = doc.get_password("initial_password", raise_exception=False)
	return {
		"login": doc.moodle_username,
		"parol": parol or "",
		"email": doc.moodle_email,
		"full_name": doc.full_name,
		"holat": doc.status,
	}


@frappe.whitelist()
def oqituvchi_parollari_fayl(person_type="Instructor"):
	"""O'qituvchilarning Moodle login/parolini BITTA Excel fayliga chiqaradi —
	zam direktorga yuborib, o'qituvchilarga tarqatish uchun.

	PAROL: `initial_password` (Password maydon) doc.get_password bilan ochiladi.
	DIQQAT: parollar PROD shifrlash kaliti bilan yozilgan — lokal nusxada
	(boshqa encryption_key) ochilmaydi va bo'sh chiqadi. Fayl PRODDA yaratilsin.
	"""
	frappe.only_for(PAROL_KORUVCHI)
	from frappe.utils import today
	from frappe.utils.xlsxutils import make_xlsx

	rows = frappe.get_all(
		"Moodle User Link",
		filters={"person_type": person_type},
		fields=["name", "full_name", "moodle_username", "moodle_email", "status"],
		order_by="full_name", limit_page_length=0)

	data = [["№", "F.I.Sh.", "Login", "Parol", "Email", "Holat"]]
	parolsiz = 0
	for i, r in enumerate(rows, 1):
		doc = frappe.get_doc("Moodle User Link", r.name)
		parol = doc.get_password("initial_password", raise_exception=False) or ""
		if not parol:
			parolsiz += 1
		data.append([i, r.full_name or "", r.moodle_username or "", parol,
		             r.moodle_email or "", r.status or ""])

	xlsx = make_xlsx(data, "Moodle login-parol")
	fname = f"Moodle_oqituvchi_login_parol_{today()}.xlsx"
	f = frappe.get_doc({
		"doctype": "File",
		"file_name": fname,
		"is_private": 1,
		"content": xlsx.getvalue(),
	}).insert(ignore_permissions=True)
	return {"file_url": f.file_url, "soni": len(rows), "parolsiz": parolsiz, "fayl": fname}


@frappe.whitelist()
def guruhlar_royxati(txt=None):
	"""Guruh tanlagich uchun ro'yxat: [{value, description}] — a'zo soni bilan.

	Nega alohida usul: tugma MultiSelectList bilan ishlaydi, unga oddiy
	Link so'rovi emas, tayyor ro'yxat kerak. A'zosi yo'q guruhlar ham
	ko'rinadi — operator nega bo'sh chiqqanini darhol tushunsin.
	"""
	frappe.only_for(PAROL_KORUVCHI)
	rows = frappe.get_all("Student Group", fields=["name"], order_by="name",
	                      limit_page_length=0)
	azo = _guruh_azo_sonlari()
	out = []
	for r in rows:
		if txt and txt.lower() not in r.name.lower():
			continue
		out.append({"value": r.name, "description": f"{azo.get(r.name, 0)} o'quvchi"})
	return out


def _guruh_azo_sonlari():
	rows = frappe.db.sql(
		"""
		SELECT sgs.parent AS guruh, COUNT(*) AS soni
		FROM `tabStudent Group Student` sgs
		INNER JOIN `tabStudent` s ON s.name = sgs.student
		WHERE sgs.active = 1 AND s.enabled = 1
		  AND IFNULL(s.date_of_leaving, '0001-01-01') <= '0001-01-01'
		GROUP BY sgs.parent
		""",
		as_dict=True,
	)
	return {r.guruh: r.soni for r in rows}


@frappe.whitelist()
def guruh_parollari_fayl(guruhlar, faqat_faol=1):
	"""Tanlangan GURUH(lar) o'quvchilarining login/parolini Excelga chiqaradi.

	Masalan «ENGLISH 6-7 High» yoki «MATH 6-7 Middle» guruhini tanlab,
	o'sha guruh a'zolarining kirish ma'lumotlarini bitta faylga oladi.
	Bir nechta guruh tanlansa — har biri ALOHIDA varaq emas, bitta
	ro'yxat, «Guruh» ustuni bilan (sinf rahbarlariga filtrlab berish oson).

	PAROL: [[oqituvchi_parollari_fayl]] bilan bir xil — `initial_password`
	prod shifrlash kaliti bilan yozilgan, shuning uchun faylni PRODDA
	yarating, lokal nusxada parol ustuni bo'sh chiqadi.
	"""
	frappe.only_for(PAROL_KORUVCHI)
	from frappe.utils import today
	from frappe.utils.xlsxutils import make_xlsx

	if isinstance(guruhlar, str):
		guruhlar = frappe.parse_json(guruhlar) if guruhlar.strip().startswith("[") else [guruhlar]
	guruhlar = [g for g in (guruhlar or []) if g]
	if not guruhlar:
		frappe.throw(frappe._("Kamida bitta guruh tanlang."))

	shart = "AND sgs.active = 1 AND s.enabled = 1 AND IFNULL(s.date_of_leaving, '0001-01-01') <= '0001-01-01'"
	if not int(faqat_faol or 0):
		shart = ""

	azolar = frappe.db.sql(
		f"""
		SELECT sgs.parent AS guruh, s.name AS student, s.student_name AS ism
		FROM `tabStudent Group Student` sgs
		INNER JOIN `tabStudent` s ON s.name = sgs.student
		WHERE sgs.parent IN %(guruhlar)s {shart}
		ORDER BY sgs.parent, s.student_name
		""",
		{"guruhlar": guruhlar},
		as_dict=True,
	)

	# Login/parol — Moodle User Link'dan (o'quvchining `reference_name`si
	# bo'yicha). Bitta so'rov bilan xarita yasaymiz: har o'quvchi uchun
	# alohida get_all qilish 100+ a'zoli guruhda sekin bo'lardi.
	studentlar = list({a.student for a in azolar})
	xarita = {}
	if studentlar:
		for l in frappe.get_all(
			"Moodle User Link",
			filters={"person_type": "Student", "reference_name": ["in", studentlar]},
			fields=["name", "reference_name", "moodle_username", "moodle_email", "status"],
			limit_page_length=0,
		):
			xarita[l.reference_name] = l

	data = [["№", "Guruh", "F.I.Sh.", "O'quvchi ID", "Login", "Parol", "Email", "Holat"]]
	parolsiz = 0
	akkauntsiz = 0
	for i, a in enumerate(azolar, 1):
		l = xarita.get(a.student)
		parol = ""
		if l:
			doc = frappe.get_doc("Moodle User Link", l.name)
			parol = doc.get_password("initial_password", raise_exception=False) or ""
		else:
			akkauntsiz += 1
		if l and not parol:
			parolsiz += 1
		data.append([
			i, a.guruh, a.ism or "", a.student,
			(l or {}).get("moodle_username") or "",
			parol,
			(l or {}).get("moodle_email") or "",
			(l or {}).get("status") or ("akkaunt yo'q" if not l else ""),
		])

	xlsx = make_xlsx(data, "Login-parol")
	nom = guruhlar[0] if len(guruhlar) == 1 else f"{len(guruhlar)}_guruh"
	fname = f"Login_parol_{_fayl_nomi(nom)}_{today()}.xlsx"
	f = frappe.get_doc({
		"doctype": "File",
		"file_name": fname,
		"is_private": 1,
		"content": xlsx.getvalue(),
	}).insert(ignore_permissions=True)
	return {
		"file_url": f.file_url, "fayl": fname, "soni": len(azolar),
		"parolsiz": parolsiz, "akkauntsiz": akkauntsiz, "guruhlar": guruhlar,
	}


def _fayl_nomi(matn):
	"""Guruh nomini fayl nomiga yaroqli ko'rinishga keltiradi."""
	return re.sub(r"[^0-9A-Za-z_-]+", "_", (matn or "").strip()).strip("_") or "guruh"


@frappe.whitelist()
def preview(limit=10):
	"""Moodle'ga MUROJAAT QILMASDAN nima yuborilishini ko'rsatadi.

	Token hali yo'q paytda ham ishlaydi — ism bo'linishi, login va kalit
	to'g'ri yasalayotganini tekshirish uchun.
	"""
	frappe.only_for(MOODLE_BOSHQARUV)
	s = _settings()
	domain = (s.email_domain or "target.local").strip().lstrip("@")

	people = []
	if s.sync_students:
		people += _students()
	if s.sync_teachers:
		people += _instructors()
	if s.sync_staff:
		people = _takrorsiz(people + _staff())

	faol = [p for p in people if p["active"]]
	namuna = []
	for p in faol[: int(limit)]:
		firstname, lastname = _split_name(p["full_name"])
		base = ".".join(p["full_name"].split()[:2])
		username = _translit(base)
		namuna.append({
			"kim": p["person_type"],
			"kalit (idnumber)": p["idnumber"],
			"familiya (lastname)": lastname,
			"ism (firstname)": firstname,
			"login": username,
			"email": f"{username}@{domain}",
		})

	return {
		"jami": len(people),
		"faol": len(faol),
		"nofaol": len(people) - len(faol),
		"o_quvchi": sum(1 for p in people if p["person_type"] == "Student"),
		"o_qituvchi": sum(1 for p in people if p["person_type"] == "Instructor"),
		"xodim": sum(1 for p in people if p["person_type"] == "Employee"),
		"ota_ona": sum(1 for p in people if p["person_type"] == "Guardian"),
		"employee_yo_q_o_qituvchi": sum(1 for p in people if p.get("no_employee")),
		"namuna": namuna,
	}


@frappe.whitelist()
def test_connection():
	"""Moodle Settings'dagi tugma: token va ruxsatlarni tekshiradi."""
	frappe.only_for(MOODLE_BOSHQARUV)
	info = _call("core_webservice_get_site_info")
	funcs = {f["name"] for f in info.get("functions", [])}
	kerak = {
		"core_user_get_users_by_field",
		"core_user_create_users",
		"core_user_update_users",
	}
	return {
		"sitename": info.get("sitename"),
		"release": info.get("release"),
		"username": info.get("username"),
		"userid": info.get("userid"),
		"yetishmayotgan_funksiyalar": sorted(kerak - funcs),
	}


@frappe.whitelist()
def sync_now(limit=0):
	"""Moodle Settings'dagi "Hozir sinxronlash" / "Sinov sinxroni" tugmasi.

	Sinov (limit > 0) — darhol bajariladi, natija shu yerda ko'rinadi.
	To'liq sinxron — FONDA bajariladi: 300+ odam uchun har bir yangi loginda
	Moodle'dan bandlik so'raladi, bu bir necha daqiqa oladi va gunicorn'ning
	120 soniyalik chegarasidan oshib ketadi. Uzilsa Moodle'da akkaunt qolib,
	Frappe'da parol yo'qolardi — shuning uchun fonda.
	"""
	frappe.only_for(MOODLE_BOSHQARUV)
	limit = int(limit or 0)

	if limit > 0:
		return {"rejim": "darhol", "log": sync(trigger="Qo'lda", limit=limit)}

	frappe.enqueue(
		"target_zenit.integrations.moodle.sync",
		queue="long",
		timeout=3600,
		job_name="moodle_full_sync",
		trigger="Qo'lda",
		limit=0,
	)
	return {"rejim": "fonda"}


def daily_sync():
	"""Scheduler: har kuni 07:00 (hooks.py -> cron "0 7 * * *")."""
	s = _settings()
	if not s.enabled:
		return
	sync(trigger="Avto (07:00)")

@frappe.whitelist()
def yetim_akkauntlar(ochir=0):
	"""Moodle'da BOR, lekin Frappe'da bog'lanishi YO'Q akkauntlarni topadi.

	NEGA PAYDO BO'LADI: sinxron avval Moodle'da akkaunt yaratadi, keyin
	bog'lanishni (parol bilan birga) Frappe'ga saqlaydi. Shu oraliqda xato
	chiqsa — akkaunt bor-u parol hech qayerda yo'q. Parolni Moodle qaytarib
	bermaydi, ya'ni bunday akkauntga kirib bo'lmaydi.

	YECHIM — parolni almashtirish EMAS, akkauntni o'chirish: bu yangi
	yaratilgan, hali hech kim kirmagan akkaunt. O'chirilgandan keyin keyingi
	sinxron uni qaytadan yaratadi va parolini saqlaydi.

	XAVFSIZLIK CHEGARALARI (uchalasi ham majburiy):
	  1. Faqat `Employee` kaliti bo'yicha topilganlar — qo'lda ochilgan
	     admin akkauntlariga tegilmaydi;
	  2. Frappe'da bog'lanishi bo'lmaganlar — ishlayotgan hisoblar chetda;
	  3. Moodle'da hech qachon KIRMAGANLAR (`firstaccess` = 0) — kimdir
	     allaqachon foydalanayotgan bo'lsa o'chirilmaydi.
	"""
	frappe.only_for(("System Manager", "Administrator"))
	ochir = int(ochir or 0)

	xodimlar = {p["idnumber"]: p for p in _staff()}
	if not xodimlar:
		return {"nomzod": 0, "yetim": [], "ochirildi": 0}

	bogli = {
		r.idnumber for r in frappe.get_all(
			"Moodle User Link", filters={"idnumber": ["in", list(xodimlar)]},
			fields=["idnumber"], limit_page_length=0)
	}
	bogsiz = [k for k in xodimlar if k not in bogli]
	if not bogsiz:
		return {"nomzod": 0, "yetim": [], "ochirildi": 0}

	# Moodle'da shu kalit bilan akkaunt bormi?
	mavjud = _moodle_by_idnumber(bogsiz)

	yetimlar = []
	kirganlar = []
	nomalum = []
	for key, u in mavjud.items():
		nom = {
			"idnumber": key,
			"username": u.get("username"),
			"moodle_id": u.get("id"),
			"ism": xodimlar[key]["full_name"],
		}
		# `firstaccess` — Moodle'da VALUE_OPTIONAL, ya'ni javobda BO'LMASLIGI
		# mumkin. Yo'qligini "kirmagan" deb hisoblash xavfli tomonga
		# adashishdir, shuning uchun qoida teskari: o'chirish uchun maydon
		# BOR va 0 ga TENG bo'lishi shart. Aks holda akkaunt "noma'lum"
		# ro'yxatiga tushadi va unga tegilmaydi.
		if "firstaccess" not in u and "lastaccess" not in u:
			nomalum.append(nom)
		elif int(u.get("firstaccess") or 0) > 0 or int(u.get("lastaccess") or 0) > 0:
			kirganlar.append(nom)
		else:
			yetimlar.append(nom)

	ochirildi = 0
	if ochir and yetimlar:
		for i in range(0, len(yetimlar), BATCH):
			bolak = yetimlar[i : i + BATCH]
			_call("core_user_delete_users",
			      {"userids": [int(y["moodle_id"]) for y in bolak]})
			ochirildi += len(bolak)

	return {
		"bogsiz_xodim": len(bogsiz),
		"yetim": yetimlar,
		"kirgan_shuning_uchun_tegilmadi": kirganlar,
		"nomalum_tegilmadi": nomalum,
		"ochirildi": ochirildi,
		"keyingi_qadam": "target_zenit.integrations.moodle.sync_now",
	}

@frappe.whitelist()
def parol_tikla(idnumbers=None, dry_run=1):
	"""Paroli saqlanmagan XODIM akkauntlariga yangi parol qo'yadi.

	NEGA KERAK: sinxron avval Moodle'da akkaunt yaratadi, keyin bog'lanishni
	parol bilan saqlaydi. Shu oraliqda xato chiqsa — akkaunt bor-u parol
	hech qayerda yo'q, ya'ni unga kirib bo'lmaydi. Moodle parolni qaytarib
	bermaydi, shuning uchun YANGISI qo'yiladi.

	XAVFSIZLIK — bu funksiya "hamma parolsizni tuzat" EMAS:
	  1. `idnumbers` berilsa FAQAT o'shalar bilan ishlanadi (tavsiya etiladi:
	     ro'yxat `yetim_akkauntlar()` chiqishidan olinadi);
	  2. berilmasa — faqat `person_type = 'Employee'` bog'lanishlari, ya'ni
	     o'quvchi va o'qituvchi hisoblariga umuman tegilmaydi;
	  3. har holatda Moodle'da HECH QACHON KIRMAGAN akkauntlargina olinadi —
	     kimdir allaqachon foydalanayotgan bo'lsa paroli saqlanadi.

	Ishlatish:
	    parol_tikla()                      # kimga tegishini ko'rish
	    parol_tikla(dry_run=0)             # tiklash
	    parol_tikla(idnumbers=["HR-EMP-00018", ...], dry_run=0)
	"""
	frappe.only_for(("System Manager", "Administrator"))
	dry_run = int(dry_run or 0)
	if isinstance(idnumbers, str):
		idnumbers = json.loads(idnumbers) if idnumbers.strip().startswith("[") \
			else [i.strip() for i in idnumbers.split(",") if i.strip()]

	filtr = {"moodle_user_id": [">", 0]}
	if idnumbers:
		filtr["idnumber"] = ["in", list(idnumbers)]
	else:
		filtr["person_type"] = "Employee"

	nomzodlar = []
	for r in frappe.get_all(
		"Moodle User Link", filters=filtr,
		fields=["name", "idnumber", "moodle_user_id", "moodle_username", "full_name"],
		limit_page_length=0,
	):
		doc = frappe.get_doc("Moodle User Link", r.name)
		if doc.get_password("initial_password", raise_exception=False):
			continue                     # paroli bor — tegilmaydi
		nomzodlar.append(r)

	if not nomzodlar:
		return {"parolsiz": 0, "tiklandi": 0}

	# Kirganlarni chetlab o'tamiz: parolini almashtirish ularni tizimdan
	# chiqarib qo'yadi.
	mavjud = _moodle_by_idnumber([r.idnumber for r in nomzodlar])
	tegiladi, kirganlar = [], []
	for r in nomzodlar:
		u = mavjud.get(r.idnumber) or {}
		if int(u.get("firstaccess") or 0) > 0 or int(u.get("lastaccess") or 0) > 0:
			kirganlar.append(r.moodle_username)
		else:
			tegiladi.append(r)

	if dry_run:
		return {
			"parolsiz": len(nomzodlar),
			"tegiladi": len(tegiladi),
			"kirgani_uchun_tegilmaydi": kirganlar,
			"namuna": [r.moodle_username for r in tegiladi[:10]],
			"tiklandi": 0,
		}

	tiklandi, xato = 0, []
	for r in tegiladi:
		yangi = _password()
		try:
			_call("core_user_update_users", {
				"users": [{"id": int(r.moodle_user_id), "password": yangi}],
			})
		except Exception as e:
			xato.append(f"{r.moodle_username}: {e}")
			continue
		# Moodle qabul qilgandan KEYIN saqlaymiz — aks holda Frappe'da bir
		# parol, Moodle'da boshqasi bo'lib qoladi.
		doc = frappe.get_doc("Moodle User Link", r.name)
		doc.initial_password = yangi
		doc.save(ignore_permissions=True)
		tiklandi += 1
		frappe.db.commit()

	return {
		"parolsiz": len(nomzodlar),
		"tiklandi": tiklandi,
		"kirgani_uchun_tegilmaydi": kirganlar,
		"xato": xato[:10],
	}
