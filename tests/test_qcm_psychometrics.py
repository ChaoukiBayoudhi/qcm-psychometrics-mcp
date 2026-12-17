"""Unit tests for qcm-psychometrics-mcp."""

from __future__ import annotations

import json
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from qcm_psychometrics_mcp.cli import main as cli_main  # noqa: E402
from qcm_psychometrics_mcp.engine import (  # noqa: E402
    audit_bank,
    diagnose_response,
    export_bank,
    load_qcm_bank,
)

SAMPLE_BANK = Path(__file__).resolve().parents[1] / "examples" / "sample_qcm_bank.json"


class TestQcmPsychometrics(unittest.TestCase):
    def setUp(self) -> None:
        self.items = load_qcm_bank(SAMPLE_BANK)

    def test_audit_passes_good_item_and_rejects_flawed_item(self) -> None:
        report = audit_bank(self.items)
        self.assertEqual(report.total_items, 2)
        q1, q2 = report.items[0], report.items[1]
        self.assertEqual(q1.verdict, "pass")
        self.assertFalse(q1.blind_solver_risk)
        self.assertEqual(q1.misconceptions_mapped, 3)

        self.assertEqual(q2.verdict, "reject")
        self.assertTrue(q2.blind_solver_risk)
        self.assertIn("blind_solver_rejected", q2.issues)
        self.assertTrue(any("correct_option_too_long" in iss for iss in q2.issues))
        self.assertTrue(any("meta_choice_giveaway" in iss for iss in q2.issues))
        self.assertTrue(any("unmapped_distractors" in iss for iss in q2.issues))

    def test_diagnose_response(self) -> None:
        wrong = diagnose_response(self.items, "Q01", "A")
        self.assertFalse(wrong["is_correct"])
        self.assertEqual(wrong["misconception_id"], "M-LR-MONOTONIC")

        right = diagnose_response(self.items, "Q01", "B")
        self.assertTrue(right["is_correct"])

    def test_exporters(self) -> None:
        amc = export_bank(self.items, "amc")
        self.assertIn("\\begin{question}{Q01}", amc)
        self.assertIn("\\correctchoice{Updates overshoot", amc)
        self.assertIn("misconception: M-LR-MONOTONIC", amc)

        moodle = export_bank(self.items, "moodle_xml")
        root_m = ET.fromstring(moodle)
        self.assertEqual(root_m.tag, "quiz")
        self.assertIn("M-LR-MONOTONIC", moodle)

        qti = export_bank(self.items, "qti")
        root_q = ET.fromstring(qti)
        self.assertEqual(root_q.tag, "assessmentTest")

        as_json = json.loads(export_bank(self.items, "json"))
        self.assertEqual(len(as_json["items"]), 2)

    def test_cli_exit_zero(self) -> None:
        rc = cli_main(["audit", str(SAMPLE_BANK)])
        self.assertEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
