from __future__ import annotations

import json
from pathlib import Path

from schemas import CaseConfig, Document


def load_case(case_dir: Path) -> tuple[CaseConfig, list[Document]]:
    if not case_dir.exists():
        raise FileNotFoundError(f"Case folder not found: {case_dir}")

    config = _load_config(case_dir / "case.json")
    input_dir = case_dir / "input"
    if not input_dir.exists():
        raise FileNotFoundError(f"Input folder not found: {input_dir}")

    documents: list[Document] = []
    for path in sorted(input_dir.iterdir()):
        if path.suffix.lower() not in {".md", ".txt"}:
            continue
        documents.append(
            Document(
                source_name=path.stem,
                source_type=_guess_source_type(path.stem),
                path=str(path),
                text=path.read_text(encoding="utf-8").strip(),
            )
        )

    if not documents:
        raise ValueError(f"No .md or .txt files found in {input_dir}")

    return config, documents


def _load_config(path: Path) -> CaseConfig:
    if not path.exists():
        return CaseConfig(
            target_company="未知公司",
            report_title="供應鏈研究報告",
        )

    data = json.loads(path.read_text(encoding="utf-8"))
    return CaseConfig(
        target_company=data.get("target_company", "未知公司"),
        report_title=data.get("report_title", "供應鏈研究報告"),
        description=data.get("description", ""),
        watch_brands=list(data.get("watch_brands", [])),
        industry_focus=list(data.get("industry_focus", [])),
    )


def _guess_source_type(name: str) -> str:
    lowered = name.lower()
    if "monthly" in lowered or "revenue" in lowered:
        return "monthly_revenue_summary"
    if "earnings" in lowered or "call" in lowered:
        return "earnings_call_summary"
    if "company" in lowered:
        return "company_summary"
    return "news_or_research_summary"
