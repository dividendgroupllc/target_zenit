# O'quvchi moliya kategoriyalari — bitta manba (investor Debitorka tabi va
# kelajakda tolov_dashboard shu yerdan oladi). Item nomlari prod/lokal bazada
# tekshirilgan (2026-12-03): O'qitish xizmati / Kitob / Forma / Yotoqxona to'lovi.

KATEGORIYALAR = ("oquv", "forma", "kitob", "yotoq")

KATEGORIYA_NOMI = {
    "oquv": "O'quv to'lovi",
    "forma": "Forma",
    "kitob": "Kitob",
    "yotoq": "Yotoqxona",
}

# Sales Invoice item_code -> kategoriya (ro'yxatda yo'q item = o'quv)
ITEM_KATEGORIYA = {
    "Forma": "forma",
    "Kitob": "kitob",
    "Yotoqxona to'lovi": "yotoq",
}

# Kassa.payment_category -> kategoriya (bo'sh/boshqa = o'quv oqimi)
KASSA_KATEGORIYA = {
    "Forma": "forma",
    "Kitob": "kitob",
    "Yotoqxona": "yotoq",
    "O'quv to'lovi": "oquv",
}


def item_kat(item_code: str) -> str:
    return ITEM_KATEGORIYA.get(item_code or "", "oquv")


def kassa_kat(payment_category: str) -> str:
    return KASSA_KATEGORIYA.get(payment_category or "", "oquv")
