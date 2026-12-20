"""GHIMS month list classifies approved, pending, and on-admission visits."""
import unittest

from app.services.ghims_month_workbench import (
    apply_ghims_claim_form_fields,
    attendance_from_ghims,
    service_outcome_from_ghims,
    status_for_new_ghims_row,
    summarize_visit_modes,
    visit_mode_kind,
)


class GhimsVisitModeTests(unittest.TestCase):
    def test_modes_match_the_government_list(self):
        self.assertEqual(visit_mode_kind("V002"), "approved")
        self.assertEqual(visit_mode_kind("v001"), "pending")
        self.assertEqual(visit_mode_kind("V006"), "on_admission")
        self.assertEqual(visit_mode_kind(""), "approved")
        self.assertEqual(visit_mode_kind("V009"), "other")

    def test_new_pending_rows_stay_out_of_the_vetting_queue(self):
        self.assertEqual(status_for_new_ghims_row("V002"), "claims_vetted")
        self.assertEqual(status_for_new_ghims_row("V001"), "ghims_pending")
        self.assertEqual(status_for_new_ghims_row("V006"), "ghims_on_admission")
        self.assertEqual(status_for_new_ghims_row(None), "claims_vetted")

    def test_summary_adds_up_to_the_full_month(self):
        summary = summarize_visit_modes(["V002", "V002", "V001", "V006", "V009"])
        self.assertEqual(summary["ghims_count"], 5)
        self.assertEqual(summary["approved_count"], 2)
        self.assertEqual(summary["pending_count"], 1)
        self.assertEqual(summary["on_admission_count"], 1)
        self.assertEqual(summary["other_count"], 1)
        self.assertEqual(
            summary["approved_count"]
            + summary["pending_count"]
            + summary["on_admission_count"]
            + summary["other_count"],
            summary["ghims_count"],
        )

    def test_eme_becomes_the_claim_form_emergency_code(self):
        self.assertEqual(attendance_from_ghims({"typeOfAttendance": "EME"}), "EAE")
        self.assertEqual(attendance_from_ghims({"typeOfAttendance": "EMC"}), "EAE")
        self.assertEqual(attendance_from_ghims({"nhiaAttendanceType": "ANC", "typeOfAttendance": "EME"}), "ANC")
        self.assertEqual(attendance_from_ghims({"typeOfAttendance": "CFU"}), "CFU")
        self.assertEqual(attendance_from_ghims({"typeOfAttendance": "SOMETHING"}), "")

    def test_service_outcome_follows_the_ghims_claim_form(self):
        self.assertEqual(service_outcome_from_ghims("M005"), "DISC")
        self.assertEqual(service_outcome_from_ghims("M001"), "DISC")
        self.assertEqual(service_outcome_from_ghims("M006"), "DISC")
        self.assertEqual(service_outcome_from_ghims("M002"), "DIED")
        self.assertEqual(service_outcome_from_ghims("M002B"), "DIED")
        self.assertEqual(service_outcome_from_ghims("M003"), "TFOT")
        self.assertEqual(service_outcome_from_ghims("M004"), "ABSC")
        self.assertEqual(service_outcome_from_ghims("M012"), "DAMA")
        self.assertEqual(service_outcome_from_ghims("DISC"), "DISC")
        self.assertEqual(service_outcome_from_ghims(""), "")

    def test_claim_form_fields_are_written_onto_the_payload(self):
        payload = {"typeOfAttendance": "EME", "serviceOutcome": ""}
        apply_ghims_claim_form_fields(
            payload,
            {"nhiaAttendanceType": "EAE", "medicalOutcomeID": "M005", "typeOfAttendance": "EME"},
        )
        self.assertEqual(payload["typeOfAttendance"], "EAE")
        self.assertEqual(payload["serviceOutcome"], "DISC")


if __name__ == "__main__":
    unittest.main()
