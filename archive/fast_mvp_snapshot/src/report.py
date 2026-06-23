from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

from prompts import build_report_prompt
from schemas import CaseConfig, Signal


def save_signals(signals: list[Signal], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = [signal.to_dict() for signal in signals]
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def generate_report(
    config: CaseConfig,
    signals: list[Signal],
    provider: str = "heuristic",
) -> str:
    if provider == "anthropic":
        return _generate_report_with_anthropic(config, signals)
    return _generate_report_locally(config, signals)


def _generate_report_locally(config: CaseConfig, signals: list[Signal]) -> str:
    grouped = defaultdict(list)
    for signal in signals:
        grouped[signal.direction].append(signal)

    judgment = _overall_judgment(signals)
    evidence_counts = Counter(signal.evidence_level for signal in signals)

    lines: list[str] = []
    lines.append(f"# {config.report_title}")
    lines.append("")
    lines.append("> 本報告由 MVP 工具根據輸入文字產生，僅供研究輔助，不構成投資建議。")
    lines.append("")
    lines.append("## 1. 公司基本背景")
    lines.append("")
    lines.append(
        f"{config.target_company} 的研究重點在於品牌端需求、庫存正常化、訂單恢復與 running shoes 類別變化，是否可能反映到公司營收、稼動率與毛利率。"
    )
    if config.description:
        lines.append("")
        lines.append(config.description)

    lines.append("")
    lines.append("## 2. 主要供應鏈 / 客戶關係")
    lines.append("")
    if config.watch_brands:
        lines.append(
            "目前 MVP 關注品牌包括：" + "、".join(config.watch_brands) + "。"
        )
    lines.append(
        "需注意：除非文件直接確認客戶關係、訂單或供應份額，否則品牌端訊號多屬間接推論或 speculative。"
    )

    lines.append("")
    lines.append("## 3. 近期品牌端訊號")
    lines.append("")
    lines.extend(_signal_bullets(signals))

    lines.append("")
    lines.append("## 4. 可能的正面催化劑")
    lines.append("")
    positives = grouped.get("positive", [])
    if positives:
        lines.extend(_signal_bullets(positives))
    else:
        lines.append("- 目前輸入資料尚未出現明確正面催化劑。")

    lines.append("")
    lines.append("## 5. 可能的負面風險")
    lines.append("")
    risks = grouped.get("negative", []) + grouped.get("uncertain", [])
    if risks:
        for signal in risks:
            lines.append(f"- {signal.entity}：{signal.risk}")
    else:
        lines.append("- 目前資料未顯示明確負面風險，但仍需補充更多真實資料驗證。")

    lines.append("")
    lines.append("## 6. 直接證據 vs 間接推論 vs Speculation")
    lines.append("")
    lines.append(f"- 直接證據：{evidence_counts.get('direct_evidence', 0)} 筆")
    lines.append(f"- 間接推論：{evidence_counts.get('indirect_inference', 0)} 筆")
    lines.append(f"- Speculation：{evidence_counts.get('speculation', 0)} 筆")
    lines.append("")
    lines.append("研究解讀上，直接證據權重最高；品牌端需求、庫存與類別成長若未連到志強訂單，應視為間接推論。")

    lines.append("")
    lines.append("## 7. 對志強可能的影響")
    lines.append("")
    lines.append(_impact_summary(config, signals))

    lines.append("")
    lines.append("## 8. 接下來應該觀察的數據")
    lines.append("")
    lines.append("- 志強月營收是否連續數月年增率改善。")
    lines.append("- 毛利率是否穩定或回升，避免只有低毛利出貨增加。")
    lines.append("- 管理層是否提供訂單能見度、稼動率或主要客戶拉貨說法。")
    lines.append("- Adidas、Nike、Asics、Brooks 的庫存天數、批發訂單與 running shoes 銷售。")
    lines.append("- 品牌端改善是否集中在志強可能供應的品類與區域。")

    lines.append("")
    lines.append("## 9. AI 整體判斷")
    lines.append("")
    lines.append(f"**{judgment}**")
    lines.append("")
    lines.append(
        "目前供應鏈訊號偏向可觀察，但仍需等待下一期或連續數期營收驗證。若品牌端庫存正常化與 running shoes 需求改善能同步反映到志強營收與毛利率，推論信心度才會提高。"
    )

    lines.append("")
    lines.append("## 10. 合理價區間")
    lines.append("")
    lines.append(
        "目前資料不足以形成可靠合理價區間。後續應加入 EPS 預估、毛利率假設、歷史本益比區間、同業估值與情境分析後，再建立估值模組。"
    )
    lines.append("")
    return "\n".join(lines)


def _generate_report_with_anthropic(config: CaseConfig, signals: list[Signal]) -> str:
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY is required when provider=anthropic")

    model = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6")
    prompt = build_report_prompt(config, signals)
    payload = {
        "model": model,
        "max_tokens": 4000,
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


def _signal_bullets(signals: list[Signal]) -> list[str]:
    if not signals:
        return ["- 目前沒有可用訊號。"]
    return [
        f"- {signal.entity}（{_direction_zh(signal.direction)}，{_evidence_zh(signal.evidence_level)}，信心度{_confidence_zh(signal.confidence)}）：{signal.summary_zh}"
        for signal in signals
    ]


def _overall_judgment(signals: list[Signal]) -> str:
    if not signals:
        return "資訊不足"
    counts = Counter(signal.direction for signal in signals)
    speculative_negative = sum(
        1
        for signal in signals
        if signal.direction == "negative" and signal.evidence_level == "speculation"
    )
    effective_negative = counts["negative"] - speculative_negative
    direct_positive = any(
        signal.direction == "positive" and signal.evidence_level == "direct_evidence"
        for signal in signals
    )
    if direct_positive and counts["positive"] >= counts["negative"] + counts["uncertain"]:
        return "偏多但仍需驗證"
    if effective_negative > counts["positive"]:
        return "偏空"
    if counts["positive"] > 0 and effective_negative > 0:
        return "訊號矛盾"
    if counts["positive"] > 0 and counts["uncertain"] > 0:
        return "偏多但仍需驗證"
    if counts["positive"] > counts["negative"]:
        return "中性觀察"
    return "資訊不足"


def _impact_summary(config: CaseConfig, signals: list[Signal]) -> str:
    positive_count = sum(1 for signal in signals if signal.direction == "positive")
    indirect_count = sum(1 for signal in signals if signal.evidence_level == "indirect_inference")
    direct_count = sum(1 for signal in signals if signal.evidence_level == "direct_evidence")
    return (
        f"目前資料中有 {positive_count} 筆正面訊號、{direct_count} 筆直接證據與 {indirect_count} 筆間接推論。"
        f"對 {config.target_company} 而言，品牌端庫存正常化與 running shoes 需求改善屬於偏正向觀察，"
        "但是否能轉化為營收與獲利改善，仍需公司端月營收、毛利率與訂單能見度驗證。"
    )


def _direction_zh(value: str) -> str:
    return {
        "positive": "正面",
        "negative": "負面",
        "neutral": "中性",
        "uncertain": "不確定",
    }.get(value, value)


def _evidence_zh(value: str) -> str:
    return {
        "direct_evidence": "直接證據",
        "indirect_inference": "間接推論",
        "speculation": "speculation",
    }.get(value, value)


def _confidence_zh(value: str) -> str:
    return {
        "high": "高",
        "medium": "中",
        "low": "低",
    }.get(value, value)
