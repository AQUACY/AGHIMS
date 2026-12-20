"""ClaimIT error upload should reopen ERROR claims and leave WARNING claims finalized."""
import unittest

from app.api.claims import _claimit_outcome_is_error


class ClaimItErrorReopenTests(unittest.TestCase):
    def test_error_outcome_is_reopened(self):
        self.assertTrue(_claimit_outcome_is_error("ERROR"))
        self.assertTrue(_claimit_outcome_is_error("error"))
        self.assertTrue(_claimit_outcome_is_error(" Error "))

    def test_warning_outcome_stays_finalized(self):
        self.assertFalse(_claimit_outcome_is_error("WARNING"))
        self.assertFalse(_claimit_outcome_is_error("warning"))
        self.assertFalse(_claimit_outcome_is_error(""))
        self.assertFalse(_claimit_outcome_is_error(None))


if __name__ == "__main__":
    unittest.main()
