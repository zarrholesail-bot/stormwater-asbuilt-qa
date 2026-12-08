import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from stormwater_qa import DEMO, review, spreadsheet_text


class StormwaterTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(DEMO.read_text())

    def test_demo_has_one_pass_and_three_holds(self):
        rows = review(self.data)
        self.assertEqual([r["status"] for r in rows], ["PASS", "HOLD", "HOLD", "HOLD"])
        self.assertEqual([r["slope_pct"] for r in rows], ["1.000", "1.200", "-1.062", "0.600"])
        self.assertEqual([r["flags"] for r in rows], [
            "", "INVERT_MISMATCH", "REVERSE_SLOPE", "MISSING_FIELD_EVIDENCE"])

    def test_same_elevation_on_another_pipe_is_not_a_conflict(self):
        shot = dict(self.data["field_shots"][0], pipe_id="OTHER", shot_id="S999")
        self.data["field_shots"].append(shot)
        self.assertEqual(review(self.data)[0]["status"], "PASS")

    def test_tolerance_boundary(self):
        self.data["pipes"][0]["upstream_invert_ft"] = "738.12"
        self.assertEqual(review(self.data)[0]["status"], "PASS")
        self.data["pipes"][0]["upstream_invert_ft"] = "738.121"
        self.assertIn("INVERT_MISMATCH", review(self.data)[0]["flags"])

    def test_duplicate_pipe_id_holds_both_rows(self):
        self.data["pipes"].append(dict(self.data["pipes"][0], pipe_id=" p-1 "))
        self.assertIn("DUPLICATE_PIPE_ID", review(self.data)[0]["flags"])
        self.assertIn("DUPLICATE_PIPE_ID", review(self.data)[-1]["flags"])

    def test_duplicate_shot_and_unmeasured_shot(self):
        self.data["field_shots"].append(dict(self.data["field_shots"][0]))
        self.data["field_shots"][1]["quality"] = "estimated"
        flags = review(self.data)[0]["flags"]
        self.assertIn("DUPLICATE_FIELD_EVIDENCE", flags)
        self.assertIn("UNVERIFIED_FIELD_SHOT", flags)

    def test_invalid_numbers_do_not_produce_a_slope(self):
        self.data["pipes"][0]["length_ft"] = "NaN"
        self.data["pipes"][0]["upstream_invert_ft"] = "Infinity"
        row = review(self.data)[0]
        self.assertEqual(row["slope_pct"], "")
        self.assertIn("INVALID_LENGTH", row["flags"])
        self.assertIn("INVALID_INVERT", row["flags"])

    def test_cli_writes_review_csv_and_exits_one_for_holds(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "review.csv"
            proc = subprocess.run([sys.executable, "stormwater_qa.py", "-o", str(out)],
                                  capture_output=True, text=True)
            self.assertEqual(proc.returncode, 1, proc.stderr)
            self.assertIn("HOLD P-2", proc.stdout)
            self.assertIn("1.200", out.read_text())

    def test_missing_crew_note_is_held(self):
        self.data["field_shots"][0]["crew_note"] = " "
        self.assertIn("INCOMPLETE_FIELD_EVIDENCE", review(self.data)[0]["flags"])

    def test_spreadsheet_text_is_not_a_formula(self):
        self.assertEqual(spreadsheet_text(" =1+1"), "' =1+1")
        self.assertEqual(spreadsheet_text("MH-101"), "MH-101")

    def test_empty_input_is_rejected(self):
        self.data["pipes"] = []
        with self.assertRaises(ValueError):
            review(self.data)


if __name__ == "__main__":
    unittest.main()
