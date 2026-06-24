from pathlib import Path
import json

ROOT = Path(__file__).resolve().parent.parent
input_path = ROOT / "outputs/6768_signals.json"

with open (input_path, "r", encoding="utf-8")as file:
    payload = json.load(file)
    documents = payload["documents"]

def format_metric(signal):
    metric_name = signal.get("metric_name", "")
    period = signal.get("period", "")
    value = signal.get("value")
    unit = signal.get("unit", "")
    yoy = signal.get("yoy")
    mom = signal.get("mom")
    qoq = signal.get("qoq")

    parts = []
    if metric_name:
        parts.append(metric_name)
    if period:
        parts.append(period)
    if value is not None:
        parts.append(f"{value}{unit}")
    if yoy is not None:
        parts.append(f"YoY {yoy}%")
    if mom is not None:
        parts.append(f"MoM {mom}%")
    if qoq is not None:
        parts.append(f"QoQ {qoq}%")
    return " / ".join(parts)

EVIDENCE_WEIGHTS = {
    "direct_evidence": 3,
    "indirect_inference": 2,
    "speculation": 1,
}

DOCUMENT_TYPE_WEIGHTS = {
    "monthly_revenue": 3,
    "brand_news": 2,
    "research_framing": 0,
}

def calculate_signal_weight(document_type, evidence_level):
    return DOCUMENT_TYPE_WEIGHTS[document_type] + EVIDENCE_WEIGHTS[evidence_level]

stat_documents = []
for document in documents:
    if document.get("extract_signals"):
        stat_documents.append(document)
all_signals = []
for document in stat_documents:
    all_signals.extend(document["signals"])

positive_count = sum(1 for signal in all_signals if signal["direction"] == "positive")
negative_count = sum(1 for signal in all_signals if signal["direction"] == "negative")
uncertain_count = sum(1 for signal in all_signals if signal["direction"] == "uncertain")
neutral_count = sum(1 for signal in all_signals if signal["direction"] == "neutral")

direct_count = sum(1 for signal in all_signals if signal["evidence_level"] == "direct_evidence")
indirect_count = sum(1 for signal in all_signals if signal["evidence_level"] == "indirect_inference")
speculation_count = sum(1 for signal in all_signals if signal["evidence_level"] == "speculation")

lines = []
lines.append("# 6768 志強-KY 供應鏈訊號摘要")
lines.append("")
lines.append("## 研究框架")
lines.append("")
lines.append(
    "本報告以 6768 志強-KY 為研究對象，觀察品牌端需求、庫存、訂單與公司端月營收訊號。"
)
lines.append(
    "品牌端資料多屬間接推論，仍需透過月營收、毛利率、客戶關係與訂單能見度驗證。"
)
lines.append("")
lines.append("## 訊號統計")

lines.append("")
lines.append(f"- 總訊號數：{len(all_signals)}")
lines.append(f"- Positive：{positive_count}")
lines.append(f"- Negative：{negative_count}")
lines.append(f"- Uncertain：{uncertain_count}")
lines.append(f"- Neutral：{neutral_count}")
lines.append(f"- Direct evidence：{direct_count}")
lines.append(f"- Indirect inference：{indirect_count}")
lines.append(f"- Speculation：{speculation_count}")
lines.append("")
lines.append("## 初步觀察")
lines.append("")
lines.append(
    f"本次共萃取 {len(all_signals)} 筆訊號，其中 positive {positive_count} 筆、"
    f"negative {negative_count} 筆、uncertain {uncertain_count} 筆、neutral {neutral_count} 筆。"
)
lines.append(
    f"證據層級方面，direct evidence {direct_count} 筆、"
    f"indirect inference {indirect_count} 筆、speculation {speculation_count} 筆。"
)
lines.append(
    "品牌端訊號多屬間接推論，仍需透過志強-KY 月營收、毛利率、客戶關係與訂單能見度驗證。"
)
lines.append("")
lines.append("## 文件訊號")
lines.append("")

for doc in stat_documents:
    source_file = doc["source_file"]
    document_type = doc["document_type"]
    signals = doc["signals"]
    lines.append(f"## {source_file}")
    lines.append("")
    
    for signal in signals:
        signal_weight = calculate_signal_weight(
            document_type,
            signal["evidence_level"]
        )
        lines.append(
            f"- {signal['entity']} / {signal['signal_type']} / "
            f"{signal['direction']} / {signal['evidence_level']} / "
            f"confidence: {signal['confidence']} / weight: {signal_weight}"
        )
        lines.append(f"  - 摘要：{signal['summary_zh']}")
        metric_text = format_metric(signal)
        if metric_text:
            lines.append(f"  - 指標：{metric_text}")
        lines.append(f"  - 對志強：{signal['relevance_to_6768']}")
        lines.append(f"  - 風險：{signal['failure_risk']}")
        quotes = signal.get("supporting_quotes", [])
        if quotes:
            lines.append("  - 引用：")
            for quote in quotes:
                lines.append(f"    - {quote}")
        lines.append("")


outputPath = ROOT / "outputs/6768_supply_chain_summary.md"

with open(outputPath, "w", encoding="utf-8") as file:
    file.write("\n".join(lines))

print(f"saved markdown to: {outputPath}")
