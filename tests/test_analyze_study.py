import csv
import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout

from evaluation.analyze_study import analyze


class AnalyzeStudyTests(unittest.TestCase):
    _HEADER = [
        "Participant_ID", "Condition", "Task", "Trial", "Duration_s",
        "Path_Length_px", "Path_Efficiency_Ratio", "Mean_Speed_px_s",
        "Jitter_Index", "Error_Count",
    ]

    def _write_summary(self, path, rows):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(self._HEADER)
            w.writerows(rows)

    def test_analyze_reads_v2_blank_ratio_sus_and_nasa_tlx(self):
        with tempfile.TemporaryDirectory() as tmp:
            v2_csv = os.path.join(tmp, "evaluation", "tester_logs_v2", "study_summary.csv")
            self._write_summary(v2_csv, [
                ["P01", "gesture", "Task 1: Pointing", "1", "4.0", "500", "1.25", "125", "12.0", "1"],
                ["P01", "gesture", "Task 4: Window / Tab Switching", "1", "6.0", "0", "", "0", "0.0", "0"],
                ["P01", "mouse",   "Task 1: Pointing", "1", "2.0", "400", "1.05", "200", "3.0", "0"],
            ])

            results_dir = os.path.join(tmp, "evaluation", "results")
            os.makedirs(results_dir, exist_ok=True)
            with open(os.path.join(results_dir, "sus_results.csv"), "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                w.writerow(["Participant ID", "Timestamp", "Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8", "Q9", "Q10", "SUS Score", "Interpretation"])
                w.writerow(["P01", "2026-12-10T10:00:00", 5, 1, 5, 1, 5, 1, 5, 1, 5, 1, "82.5", "Acceptable"])

            with open(os.path.join(results_dir, "nasa_tlx_results.csv"), "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                w.writerow(["Participant ID", "Timestamp", "Mental", "Physical", "Temporal", "Performance", "Effort", "Frustration", "NASA-TLX Score"])
                w.writerow(["P01", "2026-12-10T10:00:00", 30, 40, 20, 20, 35, 15, "26.7"])

            buf = io.StringIO()
            with redirect_stdout(buf):
                res = analyze(project_root=tmp)

            out = buf.getvalue()
            self.assertEqual(res["total_trials"], 3)
            self.assertEqual(res["gesture_trials"], 2)
            self.assertEqual(res["mouse_trials"], 1)
            self.assertAlmostEqual(res["metrics"]["Task Completion Time (s)"]["g_m"], 5.0, places=2)
            self.assertAlmostEqual(res["metrics"]["Path Efficiency Ratio"]["g_m"], 1.25, places=2)
            self.assertIsNotNone(res["sus"])
            self.assertAlmostEqual(res["sus"]["mean"], 82.5, places=2)
            self.assertIsNotNone(res["nasa_tlx"])
            self.assertAlmostEqual(res["nasa_tlx"]["mean"], 26.7, places=2)
            self.assertIn("RAW NASA-TLX WORKLOAD EVALUATION", out)
            self.assertIn("26.70 / 100", out)
            if res["chart_path"]:
                self.assertTrue(os.path.isfile(res["chart_path"]))

    def test_analyze_falls_back_to_legacy_tester_logs(self):
        with tempfile.TemporaryDirectory() as tmp:
            legacy_csv = os.path.join(tmp, "evaluation", "tester_logs", "study_summary.csv")
            self._write_summary(legacy_csv, [
                ["P02", "mouse", "Task 1: Pointing", "1", "3.0", "300", "1.10", "100", "2.0", "0"],
            ])

            buf = io.StringIO()
            with redirect_stdout(buf):
                res = analyze(project_root=tmp)

            self.assertEqual(res["total_trials"], 1)
            self.assertEqual(res["mouse_trials"], 1)
            self.assertIn("tester_logs", res["summary_path"])


if __name__ == "__main__":
    unittest.main()
