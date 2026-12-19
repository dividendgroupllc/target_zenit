# Copyright (c) 2026, Target Zenit
"""Xarajati 0 bo'lgan tadbirlar holatini «To'langan» ga keltirish.

To'lanadigan narsa yo'q tadbir «To'lanmagan» bo'lib turishi panelda va
ro'yxatda qarz bordek ko'rinardi (2026-12-19 qarori).
"""

import frappe

from target_zenit.target_zenit.doctype.tadbir.tadbir import EPSILON, HOLAT_TOLANGAN


def execute():
	frappe.db.sql(
		"""
		UPDATE `tabTadbir`
		SET holat = %s, qoldiq_summa = 0, maktab_qarzi = 0
		WHERE IFNULL(umumiy_summa, 0) <= %s AND holat != %s
		""",
		(HOLAT_TOLANGAN, EPSILON, HOLAT_TOLANGAN),
	)
