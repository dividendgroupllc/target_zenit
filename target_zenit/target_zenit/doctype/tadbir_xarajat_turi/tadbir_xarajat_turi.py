# Copyright (c) 2026, Target Zenit
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class TadbirXarajatTuri(Document):
	def validate(self):
		if not self.xarajat_hisobi:
			return

		is_group, root_type = frappe.db.get_value(
			"Account", self.xarajat_hisobi, ["is_group", "root_type"]
		)
		if is_group:
			frappe.throw(_("Xarajat hisobi guruh bo'lmasligi kerak — ichidagi hisobni tanlang"))
		if root_type != "Expense":
			frappe.throw(_("Faqat xarajat (Expense) hisobini tanlash mumkin"))
