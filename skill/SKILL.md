---
name: qcm-psychometrics-guard
description: Enforce misconception-mapped distractors, length symmetry, blind-solver resistance, and key balance when creating or auditing QCM/MCQ banks, then export to LaTeX AMC, Moodle XML, or QTI.
---

# QCM Psychometrics Guard

Use this skill whenever you **author, review, or export** multiple-choice exams or quizzes.

## Workflow

1. Store every question in JSON with `misconception_id` and `diagnosis` on every distractor.
2. Call `tool_audit_qcm_bank(bank_json_path)` and rewrite every `reject` item (especially any flagged `blind_solver_rejected`) until `rejected_items == 0` and `key_balance_ok == true`.
3. Export with `tool_export_qcm_bank(bank_json_path, fmt="amc" | "moodle_xml" | "qti")`.
