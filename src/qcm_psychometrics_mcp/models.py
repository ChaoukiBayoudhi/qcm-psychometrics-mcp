"""Data models for qcm-psychometrics-mcp."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class ChoiceItem:
    """One answer choice in a QCM/MCQ item."""

    key: str  # A, B, C, D, ...
    text: str
    is_correct: bool
    misconception_id: str = ""
    diagnosis: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class QcmItem:
    """A single multiple-choice question with misconception-mapped distractors."""

    id: str
    topic: str
    bloom_level: str  # remember | understand | apply | analyze | evaluate | create
    stem: str
    choices: list[ChoiceItem]
    explanation: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "topic": self.topic,
            "bloom_level": self.bloom_level,
            "stem": self.stem,
            "choices": [c.to_dict() for c in self.choices],
            "explanation": self.explanation,
        }


@dataclass
class ItemAuditResult:
    """Psychometric audit result for one MCQ item."""

    item_id: str
    topic: str
    quality_score: int  # 0..100
    verdict: str  # pass | review | reject
    correct_key: str
    blind_solver_risk: bool
    blind_solver_suspected_key: str | None
    issues: list[str] = field(default_factory=list)
    misconceptions_mapped: int = 0
    distractors_total: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class BankAuditReport:
    """Aggregate psychometric audit across an entire QCM bank."""

    total_items: int
    passed_items: int
    review_items: int
    rejected_items: int
    avg_quality_score: float
    key_distribution: dict[str, int]
    key_balance_ok: bool
    misconception_coverage: float  # 0.0 .. 1.0
    items: list[ItemAuditResult]

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_items": self.total_items,
            "passed_items": self.passed_items,
            "review_items": self.review_items,
            "rejected_items": self.rejected_items,
            "avg_quality_score": round(self.avg_quality_score, 1),
            "key_distribution": self.key_distribution,
            "key_balance_ok": self.key_balance_ok,
            "misconception_coverage": round(self.misconception_coverage, 3),
            "items": [i.to_dict() for i in self.items],
        }
