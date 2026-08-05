from backend.app.schemas.extracted_signal import MultiSignalExtractionResult

EXTRACT_SIGNAL_TOOL_NAME = "extract_signals"
# temporary match with seed node
ALLOWED_SUPPLY_CHAIN_NODES = [
    "CSP Capex",
    "AI Chip Demand",
    "Advanced Node",
    "CoWoS / Advanced Packaging",
    "HBM",
    "ABF Substrate",
    "PCB / CCL",
    "AI Server ODM",
    "Power / Cooling",
    "PCB Wet Process Equipment",
    "Memory (DRAM / NAND / NOR)",
    "Passive Components / MLCC",
    "Semiconductor Packaging & Testing (OSAT)",
    "Semiconductor & Advanced Packaging Equipment",
    "Data Center Optical Interconnect",
    "Power Semiconductors / Power IC",
    "Mature / Specialty Foundry",
]


def build_extract_signal_tool() -> dict:
    schema = MultiSignalExtractionResult.model_json_schema()
    return {
        "name": EXTRACT_SIGNAL_TOOL_NAME,
        "description": "Extract distinct supply-chain signals from a real industry source text.",
        "input_schema": schema,
    }


def build_extract_signal_prompt(
    source_text: str,
    source_metadata: dict | None,
) -> str:
    metadata_text = source_metadata or {}
    allowed_nodes_text = "\n".join(f"- {node}" for node in ALLOWED_SUPPLY_CHAIN_NODES)
    return f"""你是 AI infrastructure 供應鏈研究系統的結構化抽取器。

規則：
- 只能使用下方 source metadata 和 source text，不得編造公司、來源、數字或引文。
- 如果欄位無法判斷，請使用 "unknown" 或 null。
- 請使用 source metadata 理解文件脈絡，例如 source_name、title、source_type、published_at、retrieved_at、language、region。
- 如果來源文件包含多個 business developments，請抽取多個 distinct signals。
- 請回傳一個 JSON object，最外層必須包含 "signals" array。
- "signals" 中每個 item 必須代表一個 distinct supply-chain signal。
- 不要重複抽取相同 company、supply_chain_node、signal_type 的 signal。
- 如果來源文件沒有明確 supply-chain signal，請回傳空的 signals array。
- company 欄位請保留來源文字中最明確的公司名稱、英文名或 ticker；不要自行翻譯公司名稱。
- summary 請使用繁體中文，可以保留 NVIDIA、Micron、CoWoS、ABF、GPU、ASIC 等英文專有名詞。
- enum 欄位必須使用 schema 允許的英文值，例如 signal_type、sentiment、evidence_level。
- supply_chain_node 優先使用 <allowed_supply_chain_nodes> 中的 exact name；如果沒有適合節點，請使用 null。
- 不要自行創造新的 supply-chain node label。
- evidence_text 必須是從 source text 逐字複製的一段連續 substring。
- evidence_text 不可合併多段來源文字。
- evidence_text 不可改寫、縮短、翻譯、正規化標點、改變空白或替換符號。
- evidence_text 必須保留 source text 的原始字元，包括中文全形標點（例如 ，。：）、半形標點、空白、~、......、%、英文大小寫與數字格式。
- 不可把中文全形標點改成半形標點，例如不可把 "，" 改成 ","。
- 如果沒有可逐字複製的 evidence_text，請設為 null。
- 不要提供投資建議、目標價、買賣建議或整體 thesis verdict。

<allowed_supply_chain_nodes>
{allowed_nodes_text}
</allowed_supply_chain_nodes>

<source_metadata>
{metadata_text}
</source_metadata>

<source_text>
{source_text}
</source_text>
"""


def build_extract_signal_prompt_template() -> str:
    return build_extract_signal_prompt(
        source_text="{{ source_text }}",
        source_metadata={
            "title": "{{ title }}",
            "source_name": "{{ source_name }}",
            "source_type": "{{ source_type }}",
            "url": "{{ url }}",
            "published_at": "{{ published_at }}",
            "retrieved_at": "{{ retrieved_at }}",
            "language": "{{ language }}",
            "region": "{{ region }}",
        },
    )
