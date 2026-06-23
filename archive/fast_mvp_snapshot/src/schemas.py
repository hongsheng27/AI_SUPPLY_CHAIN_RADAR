from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


VALID_DIRECTIONS = {"positive", "negative", "neutral", "uncertain"}
VALID_EVIDENCE_LEVELS = {"direct_evidence", "indirect_inference", "speculation"}
VALID_CONFIDENCE = {"high", "medium", "low"}


@dataclass
class Document:
    source_name: str
    source_type: str
    path: str
    text: str


@dataclass
class CaseConfig:
    target_company: str
    report_title: str
    description: str = ""
    watch_brands: list[str] = field(default_factory=list)
    industry_focus: list[str] = field(default_factory=list)


@dataclass
class Signal:
    entity: str
    signal_type: str
    direction: str
    evidence_level: str
    confidence: str
    summary_zh: str
    relevance_to_target: str
    risk: str
    source_name: str
    quote: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Signal":
        return cls(
            entity=str(data.get("entity", "未知")),
            signal_type=str(data.get("signal_type", "general")),
            direction=_coerce(data.get("direction"), VALID_DIRECTIONS, "uncertain"),
            evidence_level=_coerce(
                data.get("evidence_level"), VALID_EVIDENCE_LEVELS, "indirect_inference"
            ),
            confidence=_coerce(data.get("confidence"), VALID_CONFIDENCE, "medium"),
            summary_zh=str(data.get("summary_zh", "")).strip(),
            relevance_to_target=str(data.get("relevance_to_target", "")).strip(),
            risk=str(data.get("risk", "")).strip(),
            source_name=str(data.get("source_name", "未知來源")),
            quote=str(data.get("quote", "")).strip(),
        )

    def to_dict(self) -> dict[str, str]:
        return {
            "entity": self.entity,
            "signal_type": self.signal_type,
            "direction": self.direction,
            "evidence_level": self.evidence_level,
            "confidence": self.confidence,
            "summary_zh": self.summary_zh,
            "relevance_to_target": self.relevance_to_target,
            "risk": self.risk,
            "source_name": self.source_name,
            "quote": self.quote,
        }


def _coerce(value: Any, allowed: set[str], default: str) -> str:
    text = str(value or "").strip()
    return text if text in allowed else default
