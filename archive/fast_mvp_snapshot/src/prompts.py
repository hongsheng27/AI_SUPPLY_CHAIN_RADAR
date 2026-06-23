from __future__ import annotations

from schemas import CaseConfig, Document, Signal


def build_extraction_prompt(config: CaseConfig, document: Document) -> str:
    return f"""
你是投資研究助理。請從文件中萃取與 {config.target_company} 供應鏈研究有關的訊號。

請只輸出 JSON array。每個 item 欄位如下：
- entity: 公司或品牌
- signal_type: demand / inventory / order / revenue / margin / category / macro / customer_relationship / other
- direction: positive / negative / neutral / uncertain
- evidence_level: direct_evidence / indirect_inference / speculation
- confidence: high / medium / low
- summary_zh: 繁體中文重點摘要
- relevance_to_target: 對 {config.target_company} 的可能關聯
- risk: 這個推論可能失效的原因
- source_name: {document.source_name}
- quote: 最相關的短原文片段

判斷規則：
- 直接提到 {config.target_company}、訂單、營收、管理層說法，才算 direct_evidence。
- 只從品牌端需求、庫存、類別成長推到供應鏈，通常是 indirect_inference。
- 沒有確認客戶關係或供應份額時，應標示 speculation。
- 不要給投資建議，不要產生不存在的資料。

文件：
{document.text}
""".strip()


def build_report_prompt(config: CaseConfig, signals: list[Signal]) -> str:
    signal_text = "\n".join(
        f"- {signal.entity} | {signal.direction} | {signal.evidence_level} | "
        f"{signal.confidence}: {signal.summary_zh} 關聯: {signal.relevance_to_target} "
        f"風險: {signal.risk}"
        for signal in signals
    )
    return f"""
你是股票基本面研究助理。請根據下列結構化訊號，產生繁體中文 Markdown 研究報告。

目標公司：{config.target_company}
關注品牌：{", ".join(config.watch_brands)}
產業焦點：{", ".join(config.industry_focus)}

報告章節必須包含：
1. 公司基本背景
2. 主要供應鏈 / 客戶關係
3. 近期品牌端訊號
4. 可能的正面催化劑
5. 可能的負面風險
6. 直接證據 vs 間接推論 vs Speculation
7. 對志強可能的影響
8. 接下來應該觀察的數據
9. AI 整體判斷
10. 合理價區間

語氣要求：
- 使用研究語氣。
- 明確區分已知事實、間接推論與 speculative。
- 不要給買賣建議。
- 若資料不足以估合理價區間，請明確說明資料不足。

結構化訊號：
{signal_text}
""".strip()
