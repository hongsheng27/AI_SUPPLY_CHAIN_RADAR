from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from typing import Any

from prompts import build_extraction_prompt
from schemas import CaseConfig, Document, Signal


def extract_signals(
    config: CaseConfig,
    documents: list[Document],
    provider: str = "heuristic",
) -> list[Signal]:
    if provider == "anthropic":
        return _extract_with_anthropic(config, documents)
    if provider != "heuristic":
        raise ValueError(f"Unsupported provider: {provider}")
    return _extract_with_heuristics(config, documents)


def _extract_with_heuristics(config: CaseConfig, documents: list[Document]) -> list[Signal]:
    signals: list[Signal] = []
    for doc in documents:
        entity = _guess_entity(config, doc)
        text_lower = doc.text.lower()

        if "inventory" in text_lower or "庫存" in doc.text:
            quote = _first_matching_sentence(doc.text, ["inventory", "庫存"])
            signals.append(
                _make_signal(
                    entity,
                    "inventory",
                    _direction_from_text(quote.lower(), positive=["normalize", "正常化", "reduce", "下降"], negative=["excess", "過高"]),
                    _evidence_level(config, doc, entity),
                    "medium",
                    f"{entity} 文件提到庫存相關變化，可能影響後續補庫存與供應鏈拉貨節奏。",
                    f"若 {entity} 與 {config.target_company} 有實質供應關係，庫存改善可能有利後續訂單恢復。",
                    "品牌庫存改善不必然代表訂單立即回到特定供應商，仍需月營收與管理層說法驗證。",
                    doc,
                    quote,
                )
            )

        if any(term in text_lower for term in ["running", "performance"]) or "跑鞋" in doc.text:
            quote = _first_matching_sentence(doc.text, ["running", "performance", "跑鞋"])
            signals.append(
                _make_signal(
                    entity,
                    "category",
                    "positive" if _has_any(quote.lower(), ["improving", "strong", "growth", "healthier", "momentum", "改善"]) else "uncertain",
                    _evidence_level(config, doc, entity),
                    "medium",
                    f"{entity} 出現 running / performance footwear 相關訊號，對運動鞋供應鏈具研究意義。",
                    f"若 {config.target_company} 產品組合受惠於 running shoes 需求，該類別改善可能形成偏多觀察。",
                    "仍需確認品牌、品類與志強實際供應份額，否則屬於間接推論。",
                    doc,
                    quote,
                )
            )

        if any(term in text_lower for term in ["order", "wholesale", "replenishment"]) or "訂單" in doc.text:
            quote = _first_matching_sentence(doc.text, ["order", "wholesale", "replenishment", "訂單"])
            signals.append(
                _make_signal(
                    entity,
                    "order",
                    _direction_from_text(quote.lower(), positive=["willing", "recovery", "恢復", "回升"], negative=["cautious", "selective", "without confirmed", "尚無", "延後"]),
                    _order_evidence_level(config, doc, quote),
                    "medium",
                    f"{entity} 文件提到訂單、批發或補庫存相關線索。",
                    f"若訂單恢復延伸到 {config.target_company} 相關產品，可能改善營收能見度。",
                    "品牌端訂單恢復可能有時間落差，也可能流向其他供應商。",
                    doc,
                    quote,
                )
            )

        if doc.source_type == "monthly_revenue_summary" and ("月營收" in doc.text or "營收" in doc.text):
            signals.append(
                _make_signal(
                    config.target_company,
                    "revenue",
                    "positive" if "回升" in doc.text or "改善" in doc.text else "uncertain",
                    "direct_evidence",
                    "medium",
                    f"{config.target_company} 月營收摘要顯示營收可能溫和回升，但仍需連續性驗證。",
                    "這是公司端資料，較品牌端訊號更接近直接證據。",
                    "單月變動可能受出貨時點影響，尚不足以確認趨勢反轉。",
                    doc,
                    _first_matching_sentence(doc.text, ["月營收", "營收"]),
                )
            )

    return _dedupe(signals)


def _extract_with_anthropic(config: CaseConfig, documents: list[Document]) -> list[Signal]:
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY is required when provider=anthropic")

    model = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6")
    signals: list[Signal] = []
    for doc in documents:
        prompt = build_extraction_prompt(config, doc)
        content = _call_anthropic(api_key, model, prompt)
        parsed = _parse_json_array(content)
        for item in parsed:
            if isinstance(item, dict):
                item.setdefault("source_name", doc.source_name)
                signals.append(Signal.from_dict(item))
    return signals


def _call_anthropic(api_key: str, model: str, prompt: str) -> str:
    payload = {
        "model": model,
        "max_tokens": 3000,
        "messages": [{"role": "user", "content": prompt}],
    }
    request = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "content-type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Anthropic API error: {exc.code} {detail}") from exc

    parts = data.get("content", [])
    return "\n".join(part.get("text", "") for part in parts if part.get("type") == "text")


def _parse_json_array(text: str) -> list[Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?", "", cleaned).strip()
        cleaned = re.sub(r"```$", "", cleaned).strip()
    return json.loads(cleaned)


def _make_signal(
    entity: str,
    signal_type: str,
    direction: str,
    evidence_level: str,
    confidence: str,
    summary_zh: str,
    relevance_to_target: str,
    risk: str,
    doc: Document,
    quote: str,
) -> Signal:
    return Signal(
        entity=entity,
        signal_type=signal_type,
        direction=direction,
        evidence_level=evidence_level,
        confidence=confidence,
        summary_zh=summary_zh,
        relevance_to_target=relevance_to_target,
        risk=risk,
        source_name=doc.source_name,
        quote=quote,
    )


def _guess_entity(config: CaseConfig, doc: Document) -> str:
    text = f"{doc.source_name} {doc.text}".lower()
    for brand in config.watch_brands:
        if brand.lower() in text:
            return brand
    if "志強" in doc.text or "6768" in doc.text:
        return config.target_company
    return doc.source_name


def _evidence_level(config: CaseConfig, doc: Document, entity: str) -> str:
    if doc.source_type in {"company_summary", "monthly_revenue_summary"}:
        return "direct_evidence"
    if "without confirmed" in doc.text.lower() or "尚未確認" in doc.text or "depends on whether" in doc.text.lower():
        return "speculation"
    if entity in config.watch_brands:
        return "indirect_inference"
    return "speculation"


def _order_evidence_level(config: CaseConfig, doc: Document, quote: str) -> str:
    quote_lower = quote.lower()
    if "without confirmed" in quote_lower or "depends on whether" in quote_lower:
        return "speculation"
    return _evidence_level(config, doc, _guess_entity(config, doc))


def _direction_from_text(text: str, positive: list[str], negative: list[str]) -> str:
    if _has_any(text, ["without confirmed", "尚無", "尚未", "depends on whether"]):
        return "uncertain"
    if _has_any(text, positive):
        return "positive"
    if _has_any(text, negative):
        return "negative"
    return "uncertain"


def _has_any(text: str, terms: list[str]) -> bool:
    return any(term.lower() in text for term in terms)


def _first_matching_sentence(text: str, terms: list[str]) -> str:
    sentences = re.split(r"(?<=[。.!?])\s+", text.replace("\n", " "))
    for sentence in sentences:
        lowered = sentence.lower()
        if any(term.lower() in lowered for term in terms):
            return sentence.strip()[:240]
    return ""


def _dedupe(signals: list[Signal]) -> list[Signal]:
    seen: set[tuple[str, str, str]] = set()
    result: list[Signal] = []
    for signal in signals:
        key = (signal.entity, signal.signal_type, signal.source_name)
        if key in seen:
            continue
        seen.add(key)
        result.append(signal)
    return result
