"""Core psychometric auditing, blind-solver heuristics, misconception diagnostics, and exporters."""

from __future__ import annotations

import json
import re
import statistics
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Any

from .models import BankAuditReport, ChoiceItem, ItemAuditResult, QcmItem

_GIVEAWAY_ABSOLUTE_RE = re.compile(
    r"\b(always|never|only|guaranteed|impossible|every single|toujours|jamais|uniquement|impossible)\b",
    re.IGNORECASE,
)
_META_CHOICE_RE = re.compile(
    r"\b(all of the above|none of the above|both a and b|toutes les r[eé]ponses|aucune des r[eé]ponses)\b",
    re.IGNORECASE,
)
_HEDGING_RE = re.compile(
    r"\b(typically|generally|often|usually|may|might|sometimes|g[eé]n[eé]ralement|souvent|peut)\b",
    re.IGNORECASE,
)


def load_qcm_bank(path: str | Path) -> list[QcmItem]:
    """Load QCM items from a JSON bank file."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    items_raw = raw.get("items", raw) if isinstance(raw, dict) else raw
    items: list[QcmItem] = []
    for entry in items_raw:
        choices = [
            ChoiceItem(
                key=str(c["key"]).upper(),
                text=str(c["text"]).strip(),
                is_correct=bool(c.get("is_correct", False)),
                misconception_id=str(c.get("misconception_id", "")).strip(),
                diagnosis=str(c.get("diagnosis", "")).strip(),
            )
            for c in entry.get("choices", [])
        ]
        items.append(
            QcmItem(
                id=str(entry["id"]),
                topic=str(entry.get("topic", "general")),
                bloom_level=str(entry.get("bloom_level", "understand")).lower(),
                stem=str(entry["stem"]).strip(),
                choices=choices,
                explanation=str(entry.get("explanation", "")).strip(),
            )
        )
    return items


def audit_item(item: QcmItem) -> ItemAuditResult:
    """Run psychometric quality, misconception mapping, and blind-solver audits on one item."""
    issues: list[str] = []
    score = 100

    correct_choices = [c for c in item.choices if c.is_correct]
    distractors = [c for c in item.choices if not c.is_correct]

    if len(correct_choices) != 1:
        issues.append(f"invalid_correct_count:{len(correct_choices)}")
        score -= 50
    if len(item.choices) < 3:
        issues.append(f"too_few_choices:{len(item.choices)}")
        score -= 25

    correct = correct_choices[0] if correct_choices else None
    correct_key = correct.key if correct else ""

    # 1) Misconception bank mapping on every distractor
    mapped = sum(1 for d in distractors if d.misconception_id)
    if distractors and mapped < len(distractors):
        unmapped = len(distractors) - mapped
        issues.append(f"unmapped_distractors:{unmapped}")
        score -= 15 * unmapped

    # 2) Length symmetry & longest-option bias
    word_lengths = [max(1, len(c.text.split())) for c in item.choices]
    distractor_lengths = [max(1, len(d.text.split())) for d in distractors]
    blind_solver_risk = False
    blind_suspected: str | None = None

    if correct and distractor_lengths:
        c_len = max(1, len(correct.text.split()))
        mean_d = statistics.mean(distractor_lengths)
        ratio = c_len / mean_d
        if ratio >= 1.6 and (c_len - mean_d) >= 4:
            issues.append(f"correct_option_too_long:{ratio:.2f}x")
            score -= 20
            blind_solver_risk = True
            blind_suspected = correct.key
        elif ratio <= 0.55 and (mean_d - c_len) >= 4:
            issues.append(f"correct_option_too_short:{ratio:.2f}x")
            score -= 15

    # 3) Test-wiseness giveaways (all/none of the above, absolutes vs hedging)
    for c in item.choices:
        if _META_CHOICE_RE.search(c.text):
            issues.append(f"meta_choice_giveaway:{c.key}")
            score -= 15

    abs_distractors = [d.key for d in distractors if _GIVEAWAY_ABSOLUTE_RE.search(d.text)]
    if abs_distractors:
        issues.append(f"absolute_word_in_distractors:{','.join(abs_distractors)}")
        score -= 10
        if correct and not _GIVEAWAY_ABSOLUTE_RE.search(correct.text) and len(abs_distractors) >= max(1, len(distractors) - 1):
            blind_solver_risk = True
            blind_suspected = correct.key

    if correct and _HEDGING_RE.search(correct.text):
        hedged_d = [d.key for d in distractors if _HEDGING_RE.search(d.text)]
        if not hedged_d:
            issues.append("hedging_only_in_correct_answer")
            score -= 15
            blind_solver_risk = True
            blind_suspected = correct.key

    # 4) Punctuation / capitalization parallelism
    ends_with_period = [c.text.endswith(".") for c in item.choices]
    if any(ends_with_period) and not all(ends_with_period):
        issues.append("inconsistent_ending_punctuation")
        score -= 5

    # 5) Duplicate choice text
    norm_texts = [re.sub(r"\s+", " ", c.text.lower()).strip() for c in item.choices]
    if len(norm_texts) != len(set(norm_texts)):
        issues.append("duplicate_choice_text")
        score -= 30

    # Extra penalty for blind-solver guessability
    if blind_solver_risk:
        issues.append("blind_solver_rejected")
        score -= 20

    score = max(0, min(100, score))
    if score >= 80 and not blind_solver_risk:
        verdict = "pass"
    elif score >= 55:
        verdict = "review"
    else:
        verdict = "reject"

    return ItemAuditResult(
        item_id=item.id,
        topic=item.topic,
        quality_score=score,
        verdict=verdict,
        correct_key=correct_key,
        blind_solver_risk=blind_solver_risk,
        blind_solver_suspected_key=blind_suspected,
        issues=issues,
        misconceptions_mapped=mapped,
        distractors_total=len(distractors),
    )


def audit_bank(items: list[QcmItem]) -> BankAuditReport:
    """Audit all items in a QCM bank and check answer-key balance + misconception coverage."""
    results = [audit_item(i) for i in items]
    passed = sum(1 for r in results if r.verdict == "pass")
    review = sum(1 for r in results if r.verdict == "review")
    rejected = sum(1 for r in results if r.verdict == "reject")
    avg_score = statistics.mean(r.quality_score for r in results) if results else 0.0

    key_counts = dict(sorted(Counter(r.correct_key for r in results if r.correct_key).items()))
    key_balance_ok = True
    if len(items) >= 4 and key_counts:
        max_k = max(key_counts.values())
        min_k = min(key_counts.values())
        if max_k - min_k > max(2, int(len(items) * 0.25)):
            key_balance_ok = False

    total_d = sum(r.distractors_total for r in results)
    mapped_d = sum(r.misconceptions_mapped for r in results)
    coverage = (mapped_d / total_d) if total_d > 0 else 0.0

    return BankAuditReport(
        total_items=len(items),
        passed_items=passed,
        review_items=review,
        rejected_items=rejected,
        avg_quality_score=avg_score,
        key_distribution=key_counts,
        key_balance_ok=key_balance_ok,
        misconception_coverage=coverage,
        items=results,
    )


def diagnose_response(items: list[QcmItem], item_id: str, selected_key: str) -> dict[str, Any]:
    """Diagnose a student's selected option using the misconception bank."""
    key_u = selected_key.upper().strip()
    for item in items:
        if item.id == item_id:
            for c in item.choices:
                if c.key == key_u:
                    return {
                        "item_id": item.id,
                        "selected_key": key_u,
                        "is_correct": c.is_correct,
                        "misconception_id": "" if c.is_correct else c.misconception_id,
                        "diagnosis": "Mastered target concept." if c.is_correct else (c.diagnosis or "Unmapped distractor selected."),
                        "explanation": item.explanation,
                    }
            raise KeyError(f"Option '{key_u}' not found on item '{item_id}'.")
    raise KeyError(f"Item '{item_id}' not found.")


def export_bank(items: list[QcmItem], fmt: str = "amc") -> str:
    """Export QCM bank to 'json', 'amc' (LaTeX Auto Multiple Choice), 'moodle_xml', or 'qti'."""
    f = fmt.lower().strip()
    if f == "json":
        return json.dumps({"items": [i.to_dict() for i in items]}, indent=2)

    if f == "amc":
        blocks: list[str] = []
        for item in items:
            lines = [
                f"% Topic: {item.topic} | Bloom: {item.bloom_level}",
                f"\\begin{{question}}{{{item.id}}}",
                f"  {item.stem}",
                "  \\begin{choices}",
            ]
            for c in item.choices:
                macro = "\\correctchoice" if c.is_correct else "\\wrongchoice"
                comment = f" % misconception: {c.misconception_id}" if (not c.is_correct and c.misconception_id) else ""
                lines.append(f"    {macro}{{{c.text}}}{comment}")
            lines.append("  \\end{choices}")
            lines.append("\\end{question}")
            blocks.append("\n".join(lines))
        return "\n\n".join(blocks) + "\n"

    if f == "moodle_xml":
        quiz = ET.Element("quiz")
        for item in items:
            q = ET.SubElement(quiz, "question", type="multichoice")
            name = ET.SubElement(q, "name")
            ET.SubElement(name, "text").text = item.id
            qt = ET.SubElement(q, "questiontext", format="html")
            ET.SubElement(qt, "text").text = item.stem
            ET.SubElement(q, "single").text = "true"
            ET.SubElement(q, "shuffleanswers").text = "true"
            for c in item.choices:
                ans = ET.SubElement(q, "answer", fraction="100" if c.is_correct else "0", format="html")
                ET.SubElement(ans, "text").text = c.text
                fb = ET.SubElement(ans, "feedback", format="html")
                if c.is_correct:
                    ET.SubElement(fb, "text").text = item.explanation or "Correct."
                else:
                    tag = f"[{c.misconception_id}] " if c.misconception_id else ""
                    ET.SubElement(fb, "text").text = tag + (c.diagnosis or "Review this concept.")
        return ET.tostring(quiz, encoding="unicode")

    if f == "qti":
        root = ET.Element("assessmentTest", identifier="qcm-psychometrics-export", title="QCM Export")
        for item in items:
            ai = ET.SubElement(root, "assessmentItem", identifier=item.id, title=item.topic)
            resp = ET.SubElement(ai, "responseDeclaration", identifier="RESPONSE", cardinality="single")
            cr = ET.SubElement(resp, "correctResponse")
            for c in item.choices:
                if c.is_correct:
                    ET.SubElement(cr, "value").text = c.key
            body = ET.SubElement(ai, "itemBody")
            ET.SubElement(body, "p").text = item.stem
            inter = ET.SubElement(body, "choiceInteraction", responseIdentifier="RESPONSE", maxChoices="1")
            for c in item.choices:
                sc = ET.SubElement(inter, "simpleChoice", identifier=c.key)
                sc.text = c.text
        return ET.tostring(root, encoding="unicode")

    raise ValueError(f"Unsupported format '{fmt}'. Choose: json, amc, moodle_xml, qti")
