app_name = "target_zenit"
app_title = "target_zenit"
app_publisher = "Munisa"
app_description = "target_zenit"
app_email = "munisabax2002@gmail.com"
app_license = "mit"

# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "target_zenit",
# 		"logo": "/assets/target_zenit/logo.png",
# 		"title": "target_zenit",
# 		"route": "/target_zenit",
# 		"has_permission": "target_zenit.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/target_zenit/css/target_zenit.css"
app_include_css = [
	# Sotuv nazorati ko'rinishi (sahifa + investor dashboard bo'limi)
	"/assets/target_zenit/css/sotuv_nazorati_view.css?v=20261104",
]
# ?v= — brauzer keshini yangilash uchun (fayl o'zgarganda raqamni oshiring)
app_include_js = [
	"/assets/target_zenit/js/instagram.js?v=20260825",
	"/assets/target_zenit/js/report_formatter.js?v=20260825",
	"/assets/target_zenit/js/pl_pdf_button.js?v=20260825",
	"/assets/target_zenit/js/balance_sheet_pdf.js?v=20260825",
	"/assets/target_zenit/js/payment_month.js?v=20260921",
	# O'quv reja: «Chorak mavzularini biriktirish» dialogi (tz_mavzu_dialog)
	"/assets/target_zenit/js/mavzu_import.js?v=20261012",
	# Sotuv nazorati: bitta ko'rinish — /app/sotuv-nazorati sahifasi ham,
	# investor dashboardning "Sotuv nazorati" bo'limi ham shuni ishlatadi
	"/assets/target_zenit/js/sotuv_nazorati_view.js?v=20261220",
]

# include js, css files in header of web template
# web_include_css = "/assets/target_zenit/css/target_zenit.css"
# web_include_js = "/assets/target_zenit/js/target_zenit.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "target_zenit/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# Student formasi: shartnoma summalarini jonli hisoblash (tarif/foiz -> yakuniy/oylik)
doctype_js = {
	"Student": "public/js/student_tarif.js",
	# Sales Invoice -> "Kassa (to'lov)" tugmasi (nachisleniyadan kassaga o'tish)
	"Sales Invoice": "public/js/sales_invoice_kassa.js",
	# Guruh kartochkasida "Login/parol (Excel)" tugmasi
	"Student Group": "public/js/student_group_parol.js",
}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "target_zenit/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "target_zenit.utils.jinja_methods",
# 	"filters": "target_zenit.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "target_zenit.install.before_install"
# after_install = "target_zenit.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "target_zenit.uninstall.before_uninstall"
# after_uninstall = "target_zenit.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "target_zenit.utils.before_app_install"
# after_app_install = "target_zenit.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "target_zenit.utils.before_app_uninstall"
# after_app_uninstall = "target_zenit.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "target_zenit.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# DocType Class
# ---------------
# Override standard doctype classes

# override_doctype_class = {
# 	"ToDo": "custom_app.overrides.CustomToDo"
# }

# Document Events
# ---------------
# Hook on document methods and events

# Chart of Accounts o'zgarsa — Kassa'dagi "Тип контрагента" ro'yxatidagi
# xarajat papkalari yangilanadi.
doc_events = {
	"Account": {
		"after_insert": "target_zenit.setup.kassa_party_types.on_account_change",
		"on_update": "target_zenit.setup.kassa_party_types.on_account_change",
		"on_trash": "target_zenit.setup.kassa_party_types.on_account_change",
	},
	# Yangi Customer (jumladan Student'dan avto-yaratilgani) —
	# default UZS valyuta + UZS debitor schyoti (Kassa USD tanlamasligi uchun)
	# customer_name tahrirlansa — Kassa'dagi party_name ham yangilanadi
	"Customer": {
		"before_insert": "target_zenit.customer.set_customer_defaults",
		"on_update": [
			"target_zenit.customer.update_kassa_party_name",
			# customer_name o'zgarsa — Sales Invoice/Payment Entry/… dagi
			# muzlab qolgan nusxalar ham yangilanadi (ism_sync.py ga qarang)
			"target_zenit.ism_sync.customer_on_update",
		],
	},
	"Supplier": {
		"on_update": "target_zenit.ism_sync.supplier_on_update",
	},
	# Telefoniya: yozuvi bor-u transkripti yo'q qo'ng'iroq saqlansa — avto navbatga.
	# Asosiy yo'l api._yozuvni_biriktir ichida (yozuv kelgan zahoti); bu zaxira —
	# qo'lda tahrir yoki kelgusida paydo bo'ladigan boshqa yuklash yo'li uchun.
	# Qarz Ishi'ga yozilgan komment — mas'ulni darhol o'sha xodimga biriktiradi
	"Comment": {
		"after_insert": "target_zenit.qarzdorlik.engine.komment_masul",
	},
	# Yangi murojaat darhol Moodle'ga uzatiladi: rahbar uni ilovada 15
	# daqiqa kutib o'tirmasligi kerak. Kunlik sinxron — zaxira.
	"Murojaat": {
		"after_insert": "target_zenit.integrations.moodle_murojaat.on_murojaat_insert",
	},
	# Turniket o'tishi (turniket app webhook'i yozadi) — egasiga DARHOL
	# Moodle bildirishnomasi: «Siz 08:52 da maktabga kirdingiz». Doctype
	# faqat turniket app o'rnatilgan saytda bor — boshqa saytda hook jim turadi.
	"Turniket Checkin": {
		"after_insert": "target_zenit.integrations.moodle_turniket.on_checkin_insert",
	},
	# Yo'qlamadagi sabab qaydi (Davomat Sabab) — direktorning Moodle'dagi
	# oylik turniket tahliliga DARHOL uzatiladi (kun bo'yicha to'liq
	# almashtirish, o'chirish ham qamraladi). Kunlik cron — zaxira.
	"Davomat Sabab": {
		"after_insert": "target_zenit.integrations.moodle_sabab.on_sabab_change",
		"on_update": "target_zenit.integrations.moodle_sabab.on_sabab_change",
		"on_trash": "target_zenit.integrations.moodle_sabab.on_sabab_change",
	},
	# Chorak oralig'i yoki bayram o'zgarsa — Moodle kalendari DARHOL
	# yangilanadi (u yerda slotlar va KTP mavzulari qayta taqsimlanadi).
	# Avval bu faqat kunlik 07:20 sinxroni bilan ketardi, ya'ni tuzatish
	# ertaga amal qilardi.
	#
	# «Oquv Reja» hooki O'CHIRILDI (2026-12-08): KTP endi Moodle'da,
	# o'qituvchining o'zi kiritadi (local_targetzenit/reja.php) — Frappe
	# reja YUBORMAYDI (KTP_OQITUVCHI_ARXITEKTURA.md, Moodle plaginida).
	"Academic Term": {
		"on_update": "target_zenit.integrations.moodle_jadval.on_kalendar_update",
	},
	"Holiday List": {
		"on_update": "target_zenit.integrations.moodle_jadval.on_kalendar_update",
	},
	# Yangi suhbat yozilsa — o'sha o'quvchining ochiq murojaatlaridagi
	# "kim qachon gaplashdi" tarixi Moodle'da ham yangilanadi
	"Aloqa Yozuvi": {
		"after_insert": "target_zenit.integrations.moodle_murojaat.on_aloqa_insert",
	},
	"Telefon Qongirogi": {
		"after_insert": "target_zenit.telefoniya.stt.qongiroq_on_update",
		"on_update": "target_zenit.telefoniya.stt.qongiroq_on_update",
	},
	# Sinf (guruh) tanlansa — Student Group a'zoligini avtomatik ko'chirish;
	# ketgan o'quvchining to'lov rejasida kelgusi oylar bekor qilinadi
	# Telefoniya: raqamlarni kanonik ko'rinishda saqlab turamiz —
	# qo'ng'iroqni oilaga/murojaatga bog'lash indeks bo'yicha tez ketsin.
	"Family": {
		"validate": "target_zenit.telefoniya.sync.family_validate",
	},
	"Admission Lead": {
		"validate": "target_zenit.telefoniya.sync.admission_lead_validate",
	},
	"Student": {
		# Shartnoma summalari: chegirma foizidan yakuniy va oylik to'lov
		"validate": [
			"target_zenit.student_tarif.hisobla",
			"target_zenit.telefoniya.sync.student_validate",
		],
		"on_update": [
			"target_zenit.student_group_sync.on_student_update",
			"target_zenit.qarzdorlik.engine.on_student_change",
			# Ism (pasport bo'yicha) tahrirlansa — Fees/Qarz Ishi/Tolov
			# Rejasi/… dagi nusxalar zanjir bo'ylab yangilanadi
			"target_zenit.ism_sync.student_on_update",
		],
	},
	# To'lov tushishi bilan qarzdorlik qayta hisoblanadi — ota-ona to'lagan
	# zahoti o'quvchi menejer ro'yxatidan tushadi (ertalabgacha kutilmaydi)
	"Payment Entry": {
		"on_submit": [
			"target_zenit.qarzdorlik.engine.on_payment",
			# To'lov hisobot o'zgardi — o'quvchi/ota-ona portaliga darhol push
			"target_zenit.integrations.moodle_tolov.on_payment",
		],
		"on_cancel": [
			"target_zenit.qarzdorlik.engine.on_payment",
			"target_zenit.integrations.moodle_tolov.on_payment",
		],
	},
	# Shartnoma oyligi (custom_oylik, Overview tabida) to'ldirilib saqlansa —
	# Salary Structure Assignment avto-yaratiladi (oylik tabel/payroll uchun;
	# Kassa oqimiga ta'sir qilmaydi)
	"Employee": {
		# Ish haqi kategoriyasi (tabel) bo'sh bo'lsa — lavozimdan avtomat to'ldiriladi
		"validate": "target_zenit.target_zenit.api.oylik_tabel.set_ish_haqi_kategoriya",
		"on_update": [
			"target_zenit.target_zenit.api.oylik_tabel.employee_oylik_ssa",
			# To'lov turi (Kunbay/Soatbay) o'zgarsa — faqat JORIY oydan amal
			# qiladi: oldingi ochilgan oylar avvalgi turida muzlatiladi
			"target_zenit.target_zenit.api.oylik_tabel.employee_tolov_turi",
			# employee_name tahrirlansa — Instructor, Tabel *, Attendance,
			# Salary Slip, Kassa.party_name … zanjir bo'ylab yangilanadi
			"target_zenit.ism_sync.employee_on_update",
			# Kartochkadagi «Moodle tizim roli» o'zgarsa — Moodle'ga darhol
			# (kadrlar xodimi 07:00 sinxronini kutmasin)
			"target_zenit.setup.moodle_rol.on_employee_update",
		],
	},
	# Jadvalda dars (yoki uning o'qituvchisi) o'zgarsa — Student Group'dagi
	# o'qituvchi ro'yxati ham shu zahoti jadvaldagi holatga keltiriladi
	"Jadval Yozuvi": {
		"on_update": "target_zenit.dars_jadvali.import_excel.jadval_yozuvi_ozgardi",
		"on_trash": "target_zenit.dars_jadvali.import_excel.jadval_yozuvi_ozgardi",
	},
	# Instructor nomi (yoki uning Employee'si) o'zgarsa — Jadval Yozuvi va
	# Jadval Ozgarishi dagi oqituvchi_nomi nusxalari
	"Instructor": {
		"on_update": "target_zenit.ism_sync.instructor_on_update",
	},
	# Custom Field / Property Setter o'zgarsa — ism nusxalari grafigi qayta yig'ilsin
	"Custom Field": {
		"on_update": "target_zenit.ism_sync.graf_cache_tozalash",
		"on_trash": "target_zenit.ism_sync.graf_cache_tozalash",
	},
	# Nachisleniya yozilganda — o'sha xodim/oy bo'yicha avval to'langan
	# avanslar avtomatik bog'lanadi (oylik avval to'lanib, nachisleniya keyin
	# yozilgan holat uchun).
	"Journal Entry": {
		# Oy — har doim posting date'dan (buxgalter sanani o'sha oyga suradi)
		"validate": "target_zenit.journal_entry.sync_month_from_posting_date",
		"on_submit": [
			"target_zenit.journal_entry.link_employee_advances",
			# Buxgalter o'quvchi to'lovini Journal Entry bilan yozsa ham
			# qarzdorlik darhol qayta hisoblanadi
			"target_zenit.qarzdorlik.engine.on_journal_entry",
			"target_zenit.integrations.moodle_tolov.on_journal_entry",
		],
		"on_cancel": [
			"target_zenit.qarzdorlik.engine.on_journal_entry",
			"target_zenit.integrations.moodle_tolov.on_journal_entry",
		],
	},
	"Sales Invoice": {
		"validate": "target_zenit.journal_entry.sync_month_from_posting_date",
		"on_submit": [
			# Kitob/forma/yotoqxona avansi yangi nachisleniyaga FIFO ulanadi —
			# qarzdorlik qayta hisobidan OLDIN (bog'lanish hisobga kirsin)
			"target_zenit.target_zenit.doctype.kassa.kassa.si_avans_ulash",
			# Nachisleniya (Kitob/Forma...) o'zgarsa qarzdorlik qayta hisoblanadi
			"target_zenit.qarzdorlik.engine.on_invoice",
			"target_zenit.integrations.moodle_tolov.on_invoice",
		],
		"on_cancel": [
			"target_zenit.qarzdorlik.engine.on_invoice",
			"target_zenit.integrations.moodle_tolov.on_invoice",
		],
	},
	# Kurs faqat USD→UZS yo'nalishida kiritiladi; teskari yozuv avto-yaratiladi.
	# Aks holda ikki yo'nalishdagi kurslar mos kelmay, sun'iy gain/loss chiqadi.
	"Currency Exchange": {
		"validate": "target_zenit.currency_exchange.validate",
		"after_insert": "target_zenit.currency_exchange.sync_mirror",
		"on_update": "target_zenit.currency_exchange.sync_mirror",
		"on_trash": "target_zenit.currency_exchange.delete_mirror",
	},
}

# Telefoniya: menejer faqat o'z qo'ng'iroqlarini ko'radi, rahbar hammasini.
permission_query_conditions = {
	"Telefon Qongirogi": "target_zenit.target_zenit.doctype.telefon_qongirogi.telefon_qongirogi.permission_query_conditions",
}

has_permission = {
	"Telefon Qongirogi": "target_zenit.target_zenit.doctype.telefon_qongirogi.telefon_qongirogi.has_permission",
}

# Ovoz yozuvini ESHITISH ruxsati (faqat administrator) desk JS uchun boot'ga
# qo'yiladi — pleer shu bayroq bo'yicha chiziladi. Haqiqiy himoya server tomonda:
# telefoniya/audio_ruxsat.py + api.stream_recording.
extend_bootinfo = "target_zenit.telefoniya.audio_ruxsat.bootinfo"

# Moliya bo'limi boshlig'i roli (Nigora_Moliya) — Page/Workspace JSON'laridagi
# rol havolasi ishlashi uchun rol sinxronizatsiyadan OLDIN yaratiladi
before_migrate = [
	"target_zenit.moliya_rol.before_migrate",
	# CEO / Direktor rollari — doctype JSON'laridagi ruxsat qatorlari
	# migrate'dan OLDIN rol mavjud bo'lishini talab qiladi
	"target_zenit.murojaat.setup.before_migrate",
	# "Budjet ko'ruvchi" roli — Oylik Budjet/Tolov Sorovi JSON'lari va
	# budjet-paneli sahifasi uchun
	"target_zenit.setup.budjet_rol.before_migrate",
]

after_migrate = [
	"target_zenit.telefoniya.setup.after_migrate",
	# Student/Employee ismi o'zgarganda muzlab qolgan nusxalarni moslash
	# (hooklar o'rnatilmagan vaqtda qilingan tahrirlar uchun — self-healing)
	"target_zenit.ism_sync.after_migrate",
	"target_zenit.setup.kassa_party_types.after_migrate",
	# Sotuv menejer workspace'iga qarzdorlik yorliqlari (idempotent)
	"target_zenit.qarzdorlik.setup_workspace.after_migrate",
	# Dars jadvali: Zavuch roli, Student Group/Instructor custom fieldlari,
	# qo'ng'iroq jadvallari (idempotent — har deploy'da o'zi o'rnatiladi)
	"target_zenit.dars_jadvali.setup.after_migrate",
	# Student: chegirma foizi maydoni + yakuniy/oylik read-only
	"target_zenit.student_tarif.after_migrate",
	# Nigora_Moliya roli va doctype ruxsatlari (idempotent)
	"target_zenit.moliya_rol.after_migrate",
	# Murojaat moduli: CEO/Direktor rollari, kategoriya marshruti, ruxsatlar
	"target_zenit.murojaat.setup.after_migrate",
	# Tadbir xarajatlari uchun "Tadbirlar" expense hisobi (idempotent)
	"target_zenit.setup.tadbir_account.after_migrate",
	# Tadbir xarajat turlari: boshlang'ich ro'yxat (idempotent)
	"target_zenit.setup.tadbir_xarajat_turi.after_migrate",
	# "Tadbirlar" workspace — Event Manager ish stoli (idempotent)
	"target_zenit.setup.tadbir_workspace.after_migrate",
	# "Budjet ko'ruvchi" roli (idempotent)
	"target_zenit.setup.budjet_rol.after_migrate",
	# Budjet yorliqlari: Rahbariyat (CEO/investor) va Operator (kassir) workspace'lari
	"target_zenit.setup.budjet_workspace.after_migrate",
	# "O'quvchilar ro'yxati" yorlig'i — Sotuv Menejr workspace'iga (DB'da yaratilgan)
	"target_zenit.setup.oquvchilar_workspace.after_migrate",
	# Xodim kartochkasidagi «Moodle tizim roli» tanlovi (CEO/direktor/psixolog)
	"target_zenit.setup.moodle_rol.after_migrate",
]

# Scheduled Tasks
# ---------------

scheduler_events = {
	"hourly": [
		# Turniket (Terminal Checkin) -> Student Attendance: bugungi o'tishlardan
		# "Present" yozadi. Idempotent — bor kunga dublikat yozmaydi.
		"target_zenit.attendance.sync_today",
	],
	"daily": [
		# Qarzdorlik: rejalarni qayta hisoblash, ish ochish/yopish, PTP/SLA tekshiruvi
		"target_zenit.qarzdorlik.engine.nightly",
		# Telefoniya: saqlash muddati o'tgan ovoz yozuvlarini o'chirish
		"target_zenit.telefoniya.api.eski_yozuvlarni_ochir",
		# Budjet: yangi oy boshlanganda oylik reja QORALAMASI yillik limitlardan
		# avto yaratiladi (buxgalter ko'rib, tabel bo'yicha aniqlashtirib tasdiqlaydi)
		"target_zenit.target_zenit.api.budjet.oylikni_avto_yarat",
		# Turniket: 30 kundan eski kirdi-chiqdi rasmlarini o'chirish
		# (yozuvning o'zi qoladi; Turniket Yuz tegilmaydi)
		"target_zenit.integrations.hikvision_tozalash.eski_rasmlarni_ochir",
		# Murojaat: mas'ulsiz qolgan ochiq murojaatlarni rahbarga biriktirish
		# (rol keyin tayinlangan hollar uchun o'z-o'zini tuzatish)
		"target_zenit.murojaat.api.biriktirilmaganlarni_biriktir",
		# Davomat sabablari -> Moodle: oxirgi 40 kunni tekislash (zaxira;
		# asosiy yo'l — o'zgarish zahoti doc_events orqali)
		"target_zenit.integrations.moodle_sabab.daily_sync",
	],
	"cron": {
		# Telefoniya: transkript qilinmay qolgan qo'ng'iroq yozuvlarini yig'ib olish.
		# Asosiy yo'l — yozuv kelgan zahoti (api._yozuvni_biriktir -> stt.navbatga).
		# Bu zaxira: worker o'chgan, Gemini band bo'lgan yoki sozlama keyin
		# yoqilgan hollarda o'tkazib yuborilganlarni oladi.
		# Turniket -> Moodle bildirishnomasi ZAXIRASI: asosiy yo'l hodisa
		# kelgan zahoti (doc_events); bu — Moodle o'chiq/navbat uzilgan
		# paytda yuborilmay qolganlarni (moodle_xabar=0, 48 soat) oladi.
		"*/10 * * * *": [
			"target_zenit.integrations.moodle_turniket.qolganlarni_yubor",
		],
		"*/15 * * * *": [
			"target_zenit.telefoniya.stt.qolganlarni_qil",
			# Transkripti bor-u qisqa tahlili yo'qlar (2-bosqich zaxirasi)
			"target_zenit.telefoniya.analiz.qolganlarni_qil",
			# Murojaat sinxroni: ochiq murojaatlarni yangilab yuborish +
			# Moodle'dagi rahbar qarorlarini olib kelish (Moodle Frappeni
			# hech qachon chaqirmaydi — token faqat Frappe tomonda)
			"target_zenit.integrations.moodle_murojaat.sync_cron",
		],
		# Har kuni 08:30 — tahlili bor-u murojaati ochilmagan qo'ng'iroqlar
		# (asosiy yo'l analiz.tahlil_qil ichida; bu zaxira: modul yoqilishidan
		# oldin tahlil qilinganlar va worker uzilgan hollar uchun)
		"30 8 * * *": [
			"target_zenit.murojaat.ai.qolganlarni_qil",
		],
		# Har kuni 06:30 — o'quvchi to'lov hisobotlari Moodle portaliga
		# (asosiy yo'l to'lov/nachisleniya submit zahoti doc_events orqali;
		# bu to'liq sinxron: o'zgarmaganlar hash bo'yicha o'tkazib yuboriladi,
		# kunlik holat o'zgarishlari — «N kun kechikdi» — yangilanadi).
		"30 6 * * *": [
			"target_zenit.integrations.moodle_tolov.push_all",
		],
		# Har kuni 07:00 — Moodle'ga o'quvchi/o'qituvchi sinxroni (Frappe -> Moodle)
		"0 7 * * *": [
			"target_zenit.integrations.moodle.daily_sync"
		],
		# 07:10 — kurs va kursga yozish. Foydalanuvchi sinxronidan KEYIN ishlashi
		# shart: yozilish uchun odamning Moodle user id'si allaqachon kerak.
		"10 7 * * *": [
			"target_zenit.integrations.moodle_kurs.daily_sync"
		],
		# 07:15 — markaziy Psixologiya kursi (kurs + sinf guruhlari + yozilish).
		# Foydalanuvchi (07:00) va kurs (07:10) sinxronidan KEYIN: Moodle user
		# id va <yil> kategoriyasi allaqachon kerak.
		"15 7 * * *": [
			"target_zenit.integrations.moodle_psixologiya.daily_sync"
		],
		# 07:20 — dars jadvali va o'quv kalendarini Moodle plaginiga uzatish
		"20 7 * * *": [
			"target_zenit.integrations.moodle_jadval.daily_sync"
		],
		# 07:25 mavzu sinxroni O'CHIRILDI (2026-12-08): KTP endi Moodle'ning
		# o'zida kiritiladi va jadval o'zgarganda Moodle o'zi qayta
		# biriktiradi (slot_build / slot_rebuild_now ichida mavzu::biriktir).
		# 07:30 — oylik tabel (xodim o'z oyligini Moodle'da ko'radi).
		# Foydalanuvchi sinxronidan KEYIN: bog'lanish `user.idnumber` orqali,
		# ya'ni xodim avval Moodle'da yaratilgan bo'lishi kerak.
		"30 7 * * *": [
			"target_zenit.integrations.moodle_oylik.daily_sync"
		],
		# Har yili 1-sentabr 06:00 — hamma faol o'quvchi bir sinf yuqoriga (G4A -> G5A)
		"0 6 1 9 *": [
			"target_zenit.student_group_sync.yearly_promotion"
		],
	},
}

# scheduler_events = {
# 	"all": [
# 		"target_zenit.tasks.all"
# 	],
# 	"daily": [
# 		"target_zenit.tasks.daily"
# 	],
# 	"hourly": [
# 		"target_zenit.tasks.hourly"
# 	],
# 	"weekly": [
# 		"target_zenit.tasks.weekly"
# 	],
# 	"monthly": [
# 		"target_zenit.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "target_zenit.install.before_tests"

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "target_zenit.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "target_zenit.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["target_zenit.utils.before_request"]
# after_request = ["target_zenit.utils.after_request"]

# Job Events
# ----------
# before_job = ["target_zenit.utils.before_job"]
# after_job = ["target_zenit.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"target_zenit.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

fixtures = [
    {
        "dt": "Custom Field",
        "filters": [
            ["name", "in", [
                "Contact-is_billing_contact",
                "Student-custom_hikvision_id",
                "Student-custom_eduvisit_id",
                "Guardian-custom_eduvisit_id",
                # Ota-ona (Guardian) hujjat ma'lumotlari — shartnoma/karta uchun
                "Guardian-custom_hujjat_section",
                "Guardian-custom_fuqaroligi",
                "Guardian-custom_pasport",
                "Guardian-custom_pasport_berilgan_sana",
                "Guardian-custom_pasport_kim_bergan",
                "Guardian-custom_jshshir",
                "Guardian-custom_manzil",
                "Guardian-custom_imzo_sanasi",
                "Guardian-custom_imzo",
                "Student-custom_shartnoma_qilindi",
                "Student-custom_shartnoma_turi",
                "Student-custom_sinf_guruh",
                # Shartnoma ma'lumotlari — Details bo'limida (Google Sheets registr asosida)
                "Student-custom_contract_no",
                "Student-custom_contract_date",
                "Student-custom_shartnoma_file",
                "Student-custom_payer_name",
                "Student-custom_payer_phone",
                "Student-custom_tariff",
                "Student-custom_tariff_amount",
                "Student-custom_monthly_payment",
                "Student-custom_discount_amount",
                "Student-custom_final_amount",
                "Student-custom_edu_language",
                "Student-custom_student_holat",
                "Student-custom_izoh",
                # "Qaysi oy uchun" — nachisleniya/to'lov oyi (sana emas) bo'yicha hisobot
                "Journal Entry-custom_payment_month",
                "Payment Entry-custom_payment_month",
                "Sales Invoice-custom_payment_month",
                # Xodimlar oyligi yuritiladigan qarz hisobi (Kassa uchun barqaror tanlov)
                "Company-custom_employee_payable_account",
            ]]
        ]
    },
    {
        "dt": "Property Setter",
        "filters": [
            ["name", "in", [
                "Student-student_email_id-reqd",
                # Guardian: kartada keraksiz standart fieldlar yashirildi
                "Guardian-email_address-hidden",
                # Ikkinchi telefon raqami: standart "Alternate Number" maydoni
                # ko'rinadigan qilindi (hidden=0) va o'zbekcha nomlandi
                "Guardian-alternate_number-hidden",
                "Guardian-alternate_number-label",
                "Guardian-date_of_birth-hidden",
                "Guardian-user-hidden",
                "Guardian-column_break_3-hidden",
                "Guardian-education-hidden",
                "Guardian-occupation-hidden",
                "Guardian-designation-hidden",
                "Guardian-work_address-hidden",
                "Guardian-section_break_8-hidden",
                "Guardian-interests-hidden",
            ]]
        ]
    }
]
