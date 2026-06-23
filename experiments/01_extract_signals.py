from anthropic import Anthropic
from dotenv import load_dotenv
from pathlib import Path
import json

load_dotenv()
client = Anthropic()

ROOT = Path(__file__).resolve().parent.parent
case_dir = ROOT / "learning_cases/6768"
input_dir = case_dir / "input"
case_path = case_dir / "case.json"

with open(case_path, "r", encoding="utf-8") as file:
    case_config = json.load(file)
document_configs = case_config["documents"]


def extract_text(path):
    with open(path, "r", encoding="utf-8") as file:
        return file.read()

SIGNAL_TYPES = [
    "revenue",
    "profitability",
    "margin",
    "inventory",
    "demand",
    "order",
    "category",
    "macro",
    "other",
]


tools = [
      {
          "name": "extract_supply_chain_signals",
          "description": "Extract supply-chain research signals for 6768 志強-KY.",
          "input_schema": {
              "type": "object",
              "properties": {
                  "signals": {
                      "type": "array",
                      "items": {
                          "type": "object",
                          "properties": {
                              "entity": {"type": "string"},
                              "signal_type": {
                                  "type": "string",
                                  "enum": SIGNAL_TYPES
                              },
                              "direction": {
                                  "type": "string",
                                  "enum": ["positive", "negative", "neutral", "uncertain"]
                              },
                              "evidence_level": {
                                  "type": "string",
                                  "enum": ["direct_evidence", "indirect_inference", "speculation"]
                              },
                              "confidence": {
                                  "type": "string",
                                  "enum": ["high", "medium", "low"]
                              },
                              "summary_zh": {"type": "string"},
                              "metric_name": {"type": "string"},
                              "period": {"type": "string"},
                              "value": {"type": ["number", "null"]},
                              "unit": {"type": "string"},
                              "yoy": {"type": ["number", "null"]},
                              "mom": {"type": ["number", "null"]},
                              "qoq": {"type": ["number", "null"]},
                              "relevance_to_6768": {"type": "string"},
                              "failure_risk": {"type": "string"},
                              "supporting_quotes": {
                                "type": "array",
                                "items": {"type": "string"}
                              }
                          },
                          "required": [
                              "entity",
                              "signal_type",
                              "direction",
                              "evidence_level",
                              "confidence",
                              "summary_zh",
                              "metric_name",
                              "period",
                              "value",
                              "unit",
                              "yoy",
                              "mom",
                              "qoq",
                              "relevance_to_6768",
                              "failure_risk",
                              "supporting_quotes"
                          ]
                      }
                  }
              },
              "required": ["signals"]
          }
      }
  ]

def generate_prompt(text):
    signal_types_text = " / ".join(SIGNAL_TYPES)
    split_signal_types_text = "、".join(SIGNAL_TYPES)
    return f"""<task>你是投資研究助理。請閱讀以下文件，萃取與 6768 志強-KY 供應鏈研究有關的訊號。
    請使用 extract_supply_chain_signals 工具傳供應鏈研究訊號，不要輸出一般文字。
    </task>

    <tool_requirements>
    - signals 必須是 array/list，不要把 signals 寫成 JSON 字串。
    - 如果文件中有任何需求、庫存、訂單、品類、宏觀或公司營運訊號，signals 至少要有 1 筆。
    - supporting_quotes 必須是 array；若有多段證據，請放多個字串，不要拼成一個字串。
    </tool_requirements>

    <fields>
    每個 item 欄位：
    - entity
    - signal_type
    - direction
    - evidence_level
    - confidence
    - summary_zh
    - metric_name
    - period
    - value
    - unit
    - yoy
    - mom
    - qoq
    - relevance_to_6768
    - failure_risk
    - supporting_quotes
    </fields>

    <field_rules>
    欄位規則：
    - entity 只能填公司、品牌、通路或市場名稱，例如 Adidas、Nike、批發商、歐洲、中國、宏觀環境；不要填事件名稱。
    - signal_type: {signal_types_text}
    - direction: positive / negative / neutral / uncertain
    - evidence_level: direct_evidence / indirect_inference / speculation
    - confidence: high / medium / low
    - metric_name: 指標名稱，例如 月營收、累計營收、EPS、毛利率；若無明確數值，填空字串。
    - period: 指標期間，例如 2026 年 5 月、2026 年前 5 月、2026 Q1；若無明確期間，填空字串。
    - value: 主要數值，只填數字，不要加單位；若無明確數值，填 null。
    - unit: 單位，例如 億元、元、%；若無明確單位，填空字串。
    - yoy: 年增率或年減率，只填百分比數字；年減請用負數，例如 -5.76；若無資料，填 null。
    - mom: 月增率或月減率，只填百分比數字；月減請用負數，例如 -14.3；若無月增率資料，填 null。
    - qoq: 季增率或季減率，只填百分比數字；季減請用負數，例如 -17；若無季增率資料，填 null。
    </field_rules>

    <split_rules>
    拆分規則：
    - 每個 item 只能描述一個 signal_type。
    - 不要把 {split_signal_types_text} 合併在同一個 item。
    - 若同一句或同一段同時包含多種 signal_type，請拆成不同 item。
    - supporting_quotes 只能引用與該 item 的 signal_type 直接相關的原文。
    - supporting_quotes 是原文片段 array；若有多段證據，請放多個字串，不要拼成一個字串。
    </split_rules>

    <evidence_rules>
    evidence_level 的判斷基準是「對 6768 志強-KY 的證據強度」，不是對 Adidas 本身。
    - direct_evidence: 文件直接提到 6768、志強-KY、志強接單、志強營收、志強客戶、志強管理層說法。
    - indirect_inference: 文件只提到 Adidas 的庫存、需求、running shoes、批發訂單，然後推論可能影響志強。
    - speculation: 文件沒有確認 Adidas 與志強的客戶關係、供應份額或訂單流向，只能做高度假設。
    </evidence_rules>
    <confidence_rules>
    confidence 的判斷基準是「該訊號對 6768 志強-KY 推論的可信度」，不是原文對 Adidas 事實的可信度。
    - 若文件沒有確認客戶關係、供應份額或訂單流向，即使 Adidas 本身訊號明確，confidence 通常不得高於 medium。
    - 若同時缺少客戶關係與產品類別對應，confidence 通常為 low。
    </confidence_rules>

    <example>
    範例：
    若文件寫「Adidas inventory normalized」，且沒有提到志強-KY：
    - entity 應為 Adidas
    - evidence_level 應為 indirect_inference
    - confidence 通常為 medium
    - 不可標成 direct_evidence
    原因：這是 Adidas 的直接資訊，但只是對志強-KY 的間接推論。
    </example>

    <research_rules>
    研究規則：
    - Adidas 庫存正常化、running / performance 類別改善、批發商下單意願提升，對志強通常只能算 indirect_inference。
    - 若 supporting_quotes 沒有直接提到志強-KY，不可以標成 direct_evidence。
    - relevance_to_6768 必須使用「可能」「若」「仍需驗證」等保守語氣。
    - failure_risk 必須說明推論可能失效的原因。
    - 不要給買賣建議。
    - 不要編造文件沒有提到的資訊。
    - 為節省 token，summary_zh、relevance_to_6768、failure_risk 每欄不超過 25 個中文字。
    </research_rules>

    <document>
    {text}
    </document>
    """

def get_tool_payload(response):
    for block in response.content:
        if block.type == "tool_use":
            return block.input
    raise RuntimeError("No tool_use block found")
    

all_documents = []

for document_config in document_configs:
    path = input_dir / document_config["file"]
    extract_signals = document_config.get("extract_signals", True)

    if not extract_signals:
        all_documents.append({
            "source_file": document_config["file"],
            "document_type": document_config["document_type"],
            "source_entity": document_config["source_entity"],
            "extract_signals": False,
            "signals": []
        })
        continue

    text = extract_text(path)
    prompt = generate_prompt(text)

    response = client.messages.create(
        model="claude-haiku-4-5",
        max_tokens=1200,
        temperature=0,
        tools=tools,
        tool_choice={
            "type": "tool",
            "name": "extract_supply_chain_signals",
        },

        messages = [
            {
                "role": "user",
                "content": prompt
            }
        ],
    )

    payload = get_tool_payload(response)
 
    signals = payload["signals"]

    if isinstance(signals, str):
        raise TypeError(
            f"{path.name}: signals must be a list, but got a string. "
            f"Starts with: {signals[:120]!r}"
        )

    if not isinstance(signals, list):
        raise TypeError(f"{path.name}: signals must be a list")

    print(f"{path.name}: extracted {len(signals)} signals")

    all_documents.append({
        "source_file": document_config["file"],
        "document_type": document_config["document_type"],
        "extract_signals": True,
        "source_entity": document_config["source_entity"],
        "signals": signals
    })

final_payload = {
    "case_id": "6768",
    "documents": all_documents
}
output_dir = ROOT /  "outputs"
output_dir.mkdir(exist_ok=True)
output_path = output_dir / "6768_signals.json"

with open(output_path, "w", encoding="utf-8") as file:
    json.dump(final_payload, file, ensure_ascii=False, indent=2)

print(f"saved to: {output_path}")
