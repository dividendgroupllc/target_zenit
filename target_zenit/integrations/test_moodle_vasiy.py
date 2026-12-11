# Copyright (c) 2026, Target Zenit
"""Vasiy (ota-ona) akkauntlarini yig'ish — sof funksiyalar testi.

Ishga tushirish (bench papkasidan):
	cd apps/target_zenit && ../../env/bin/python -m unittest target_zenit.integrations.test_moodle_vasiy -v
"""

import unittest

from target_zenit.integrations.moodle_vasiy import telefon, vasiylar, yubor_juftliklar


class TestVasiy(unittest.TestCase):
	def test_telefon(self):
		self.assertEqual(telefon("+998 90 123-45-67"), "998901234567")
		self.assertEqual(telefon("901234567"), "998901234567")
		self.assertIsNone(telefon("12345"))
		self.assertIsNone(telefon(None))
		self.assertIsNone(telefon(""))

	def test_bir_raqam_bir_akkaunt(self):
		g = [
			{"name": "G1", "guardian_name": "Ona", "mobile_number": "901234567"},
			{"name": "G2", "guardian_name": "Ona", "mobile_number": "+998901234567"},
		]
		l = [
			{"student": "S1", "guardian": "G1", "relation": "Mother"},
			{"student": "S2", "guardian": "G2", "relation": "Mother"},
		]
		people, links, warn = vasiylar(g, l, {"S1", "S2"})
		self.assertEqual(len(people), 1)
		# idnumber = Guardian kodi (Moodle ota jadvali shuni kutadi); takror
		# raqamda — eng kichik kod (barqaror), ikkinchisi shunga qo'shiladi.
		self.assertEqual(people[0]["idnumber"], "G1")
		self.assertEqual(people[0]["username"], "998901234567")
		self.assertEqual(people[0]["person_type"], "Guardian")
		self.assertEqual(people[0]["reference_name"], "G1")
		self.assertTrue(people[0]["active"])
		self.assertEqual({x["farzand"] for x in links}, {"S1", "S2"})
		self.assertEqual({x["ota"] for x in links}, {"G1"})
		self.assertIn("Takror telefon 998901234567: G2 -> G1", warn)

	def test_takror_boglanish(self):
		g = [{"name": "G1", "guardian_name": "Ona", "mobile_number": "901234567"}]
		l = [
			{"student": "S1", "guardian": "G1", "relation": "Mother"},
			{"student": "S1", "guardian": "G1", "relation": "Mother"},
		]
		_, links, _ = vasiylar(g, l, {"S1"})
		self.assertEqual(len(links), 1)

	def test_telefonsiz(self):
		people, links, warn = vasiylar(
			[{"name": "G1", "guardian_name": "Ota", "mobile_number": ""}],
			[{"student": "S1", "guardian": "G1", "relation": "Father"}],
			{"S1"},
		)
		self.assertEqual(people, [])
		self.assertEqual(links, [])
		self.assertIn("Telefonsiz vasiy: G1", warn)

	def test_faol_emas(self):
		people, _links, _ = vasiylar(
			[{"name": "G1", "guardian_name": "Ota", "mobile_number": "901234567"}],
			[{"student": "S9", "guardian": "G1", "relation": "Father"}],
			set(),
		)
		self.assertFalse(people[0]["active"])

	def test_bolasiz_vasiy_yoq(self):
		people, _, _ = vasiylar(
			[{"name": "G1", "guardian_name": "Ota", "mobile_number": "901234567"}], [], set()
		)
		self.assertEqual(people, [])


class TestYubor(unittest.TestCase):
	def test_bosh_royxat_yuborilmaydi(self):
		# replace + bo'sh ro'yxat Moodle'dagi HAMMA juftlikni o'chirardi.
		calls = []
		res = yubor_juftliklar(lambda f, p: calls.append((f, p)), [])
		self.assertEqual(calls, [])
		self.assertEqual(res, {"yangi": 0, "topilmadi": 0})

	def test_bolaklar_replace_keyin_append(self):
		calls = []

		def call(fn, params):
			calls.append((fn, params))
			return {"yangi": len(params["rows"]), "topilmadi": 1}

		rows = [{"ota": f"G{i}", "farzand": f"S{i}"} for i in range(650)]
		res = yubor_juftliklar(call, rows)
		self.assertEqual([c[0] for c in calls], ["local_targetzenit_push_ota"] * 3)
		self.assertEqual([c[1]["mode"] for c in calls], ["replace", "append", "append"])
		self.assertEqual([len(c[1]["rows"]) for c in calls], [300, 300, 50])
		self.assertEqual(res, {"yangi": 650, "topilmadi": 3})


if __name__ == "__main__":
	unittest.main()
