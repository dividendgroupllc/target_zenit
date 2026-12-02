# Copyright (c) 2026, Target Zenit
# «Lavozim -> Moodle rol» xaritasining bitta qatori (Moodle Settings ichida).
#
# Mantiq integrations/moodle.py dagi _rollar_qatorlari() da: sinxron har
# tabel xodimi uchun lavozimini shu jadvaldan qidiradi va topilgan rolni
# Moodle'ga yuboradi (local_targetzenit_push_roles). Xaritada yo'q lavozim =
# boshqariladigan rollar olinadi, demak qator O'CHIRILSA rol ham keyingi
# sinxronda olinadi — bu ataylab shunday (Frappe yagona haqiqat manbasi).

from frappe.model.document import Document


class MoodleRolMapping(Document):
	pass
