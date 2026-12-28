# Copyright (c) 2026, Target Zenit
"""Tabel Tolov Turi — xodimning to'lov turi (Kunbay/Soatbay) SHU OY uchun.

Qoida (Tabel Pitaniyasiz bilan bir xil): oyning o'z yozuvi bo'lsa — o'sha;
bo'lmasa ENG YAQIN OLDINGI oy yozuvi default bo'lib o'tadi (keyingi oylar
avtomatik davom etadi); hech biri yo'q bo'lsa Employee.custom_tolov_turi.

Shu tufayli xodim o'rtada soatbayga o'tkazilsa — o'tish OYIDAN boshlab
soatbay bo'ladi, OLDINGI oylar esa o'z (kunbay/to'liq stavka) holida
ko'rinib turadi. Oy yopilganda tur oyga qotiriladi."""

from frappe.model.document import Document


class TabelTolovTuri(Document):
    pass
