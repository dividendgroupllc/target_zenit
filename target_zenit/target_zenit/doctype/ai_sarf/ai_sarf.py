# Copyright (c) 2026, Target Zenit
"""AI token sarfi jurnali — har muvaffaqiyatli Gemini so'rovi bitta yozuv.

Moodle'dagi `local_targetzenit_aiusage` jadvalining Frappe'dagi egizagi
(2026-12-04): sotuv telefoniyasi (STT + tahlil) qancha token yeyayotgani
endi taxmin emas, o'lchanadi. Yozuvni `telefoniya/stt.py::_sarf_yoz()`
kiritadi; hisobot: «AI Token Sarfi» (Script Report).

DIQQAT: klass nomi DocType nomiga mos bo'lishi SHART ("AI Sarf" -> AISarf),
aks holda migrate doctype'ni o'chirib yuboradi.
"""

from frappe.model.document import Document


class AISarf(Document):
	pass
