"""GHIMS unparsed prescription parsing for import finalize/export."""
import unittest

from app.services.ghims_prescription import (
    export_unparsed_prescription,
    hydrate_prescription,
    parse_unparsed_prescription,
    prescription_ready_for_finalize,
    unparsed_is_ready,
)


class GhimsPrescriptionParseTests(unittest.TestCase):
    def test_stat_without_comma_or_days(self):
        parsed = parse_unparsed_prescription("1L STAT")
        self.assertFalse(parsed["tricky"])
        self.assertEqual(parsed["dose"].upper().replace(" ", ""), "1L")
        self.assertNotIn(" ", parsed["dose"])
        self.assertRegex(parsed["frequency"], r"(?i)stat")
        self.assertEqual(parsed["duration"], "1 days")
        self.assertIn(",", parsed["unparsed"])
        self.assertRegex(parsed["unparsed"], r"(?i)1 days")

        parsed_mg = parse_unparsed_prescription("750MG STAT")
        self.assertEqual(parsed_mg["duration"], "1 days")
        self.assertRegex(parsed_mg["frequency"], r"(?i)stat")

    def test_stat_with_comma_and_days(self):
        parsed = parse_unparsed_prescription("500ml , stat x 1 day")
        self.assertFalse(parsed["tricky"])
        self.assertRegex(parsed["frequency"], r"(?i)stat")
        self.assertEqual(parsed["duration"], "1 days")

        parsed_iu = parse_unparsed_prescription("30iu, Stat X 1 days")
        self.assertEqual(parsed_iu["duration"], "1 days")

    def test_standard_comma_prescriptions(self):
        parsed = parse_unparsed_prescription("500mg, 8 Hourly (TID) X 7 days")
        self.assertFalse(parsed["tricky"])
        self.assertEqual(parsed["dose"].lower().replace(" ", ""), "500mg")
        self.assertIn("8 Hourly", parsed["frequency"])
        self.assertEqual(parsed["duration"], "7 days")

        parsed_oral = parse_unparsed_prescription("5mls, 12 Hourly Oral X 3 days")
        self.assertIn("12 Hourly", parsed_oral["frequency"])
        self.assertEqual(parsed_oral["duration"], "3 days")

        parsed_once = parse_unparsed_prescription("1ml, Once X 1 days")
        self.assertRegex(parsed_once["frequency"], r"(?i)once")
        self.assertEqual(parsed_once["duration"], "1 days")

    def test_oral_without_comma(self):
        parsed = parse_unparsed_prescription("1 ORAL X 30 DAYS")
        self.assertFalse(parsed["tricky"])
        self.assertEqual(parsed["dose"], "1")
        self.assertRegex(parsed["frequency"], r"(?i)oral")
        self.assertEqual(parsed["duration"], "30 days")
        self.assertIn(",", parsed["unparsed"])

    def test_tricky_clock_schedule_stays_unparsed(self):
        raw = "48mg , 0 , 12 , 24hr x 1 day"
        parsed = parse_unparsed_prescription(raw)
        self.assertTrue(parsed["tricky"])
        self.assertEqual(parsed["dose"], "")
        self.assertEqual(parsed["frequency"], "")
        self.assertEqual(parsed["duration"], "")
        self.assertTrue(parsed["ready"])
        self.assertIn("24hr", parsed["unparsed"])
        self.assertEqual(parsed["unparsed"], raw)

        hydrated = hydrate_prescription({"unparsed": raw, "dose": "", "frequency": "", "duration": ""})
        self.assertTrue(hydrated["tricky"])
        self.assertEqual(hydrated["dose"], "")
        self.assertEqual(hydrated["frequency"], "")
        self.assertEqual(hydrated["duration"], "")
        self.assertTrue(prescription_ready_for_finalize(hydrated))

    def test_hydrate_fills_check_fields_for_clear_stat(self):
        hydrated = hydrate_prescription({"unparsed": "1L STAT"})
        self.assertFalse(hydrated["tricky"])
        self.assertTrue(hydrated["dose"])
        self.assertRegex(hydrated["frequency"], r"(?i)stat")
        self.assertEqual(hydrated["duration"], "1 days")

    def test_finalize_accepts_unparsed_without_structured_fields(self):
        self.assertTrue(
            prescription_ready_for_finalize(
                {"dose": "", "frequency": "", "duration": "", "unparsed": "750MG STAT"}
            )
        )
        self.assertTrue(unparsed_is_ready("2.5mls, 8 Hourly (TID) Oral X 5 days"))
        self.assertFalse(unparsed_is_ready(""))
        self.assertTrue(unparsed_is_ready("not a prescription"))
        self.assertTrue(unparsed_is_ready("ii tid prn"))
        self.assertTrue(unparsed_is_ready("apply"))
        self.assertTrue(unparsed_is_ready("1l st"))
        self.assertTrue(unparsed_is_ready("86mg 0,bd,4days"))
        self.assertTrue(
            prescription_ready_for_finalize(
                {"dose": "", "frequency": "", "duration": "", "unparsed": "ii tid prn"}
            )
        )
        hydrated = hydrate_prescription({"unparsed": "apply twice daily"})
        self.assertTrue(hydrated["tricky"])
        self.assertEqual(hydrated["unparsed"], "apply twice daily")
        self.assertEqual(hydrated["dose"], "")

    def test_export_keeps_tricky_unparsed_and_normalizes_stat(self):
        tricky = export_unparsed_prescription(
            {"unparsed": "48mg , 0 , 12 , 24hr x 1 day", "dose": "", "frequency": "", "duration": ""}
        )
        self.assertEqual(tricky, "48mg , 0 , 12 , 24hr x 1 day")
        official = export_unparsed_prescription({"unparsed": "86mg 0,bd,4days"})
        self.assertEqual(official, "86mg 0,bd,4days")
        roman = export_unparsed_prescription({"unparsed": "ii tid prn"})
        self.assertEqual(roman, "ii tid prn")

        stat = export_unparsed_prescription({"unparsed": "1L STAT"})
        self.assertIn(",", stat)
        self.assertRegex(stat, r"(?i)STAT")
        self.assertRegex(stat, r"(?i)1 days")


if __name__ == "__main__":
    unittest.main()
