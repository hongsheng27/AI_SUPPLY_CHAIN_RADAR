from backend.app.ai.prompts.rendering import find_placeholders, render_prompt
from backend.app.schemas.extracted_signal import MultiSignalExtractionResult

EXTRACT_SIGNAL_TOOL_NAME = "extract_signals"
# Kept for callers that need the vocabulary as data. The prompt no longer
# reads it: see the comment on EXTRACT_SIGNAL_PROMPT_TEMPLATE.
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


# Asked for even though the parser tolerates their absence. A field with a default
# drops out of the generated schema's "required" list, which would tell the model it
# may omit them -- and an omitted annotation is a lost judgement, not a free pass.
# Requiring them in the request while accepting a reply without them asks for
# everything and survives a partial answer.
REQUESTED_SIGNAL_FIELDS = (
    "signal_type",
    "sentiment",
    "summary",
    "confidence_level",
    "evidence_level",
    "evidence_directness",
    "salience",
    "time_horizon",
)


def build_extract_signal_tool() -> dict:
    schema = MultiSignalExtractionResult.model_json_schema()
    signal_schema = schema.get("$defs", {}).get("ExtractedSignalCreate")

    if signal_schema is not None:
        required = set(signal_schema.get("required", []))
        signal_schema["required"] = sorted(required | set(REQUESTED_SIGNAL_FIELDS))

    return {
        "name": EXTRACT_SIGNAL_TOOL_NAME,
        "description": "Extract distinct supply-chain signals from a real industry source text.",
        "input_schema": schema,
    }


# The allowed node list is written into the template literally rather than
# substituted at render time. A controlled vocabulary change alters what the
# model may output -- during the Week 9.5 spike, adding the eighteenth node
# regressed a case because the model chose the newer, more specific option. As a
# placeholder filled from the database it would change the prompt with no new
# PromptVersion; baked in, it forces one.
EXTRACT_SIGNAL_PROMPT_TEMPLATE = """你是 AI infrastructure 供應鏈研究系統的結構化抽取器。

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
- section_subject 是這段文字所屬小節的主體公司，由文件結構判定，可能為 unknown。
- 若 source text 本身沒有指名公司，但描述的是 section_subject 的營運狀況，company 請填 section_subject。
- 若 source text 明確指名了其他公司，以 source text 為準，不要改用 section_subject。
- section_subject 只用於補上被省略的主詞，不可用它覆蓋原文寫明的公司。
- company 必須是該段文字直接描述其自身狀況發生變化的一方。造成該變化的上游或下游另一方，以及被當作舉例、規格參照或平台範例提到的公司，都不是這個 signal 的 company。
- 若正在變化的是某個環節而不是某家公司，company 請使用 null，並以 supply_chain_node 表示該環節。文字中出現公司名稱不足以使它成為 company。
- summary 請使用繁體中文，可以保留 NVIDIA、Micron、CoWoS、ABF、GPU、ASIC 等英文專有名詞。
- enum 欄位必須使用 schema 允許的英文值，例如 signal_type、sentiment、evidence_level。
- evidence_level 判斷的是「這個說法從何而來」，不是句子寫得多明確。
- primary 只用於文件本身就是當事人產出的原始紀錄，例如公司自己發布的年報、財報、法說會逐字稿、監管文件、官方簡報。
- 由第三方轉述、摘要或整理當事人說法的文件為 secondary。摘要不等於原始紀錄：標題寫「財報電話會議摘要」的文件是他人整理的版本，屬於 secondary 而非 primary，即使段落引述經營層發言、財報數字或產品規格。
- 該段內容是撰稿者自己的推論、預測、因果判斷或評價時為 tertiary。判準是這個說法由撰稿者提出，而非由他轉述；研究機構的判斷用語是常見徵兆，但不是必要條件。
- evidence_directness 與 evidence_level 必須各自獨立判斷，不可互相牽動。
- evidence_directness 只看「證據文字與這個 signal 的 company 或 node 之間的關係」：文字直接描述該公司或該節點發生的事件為 direct；文字描述其客戶、供應商、上下游或同業而間接影響它為 indirect；只有背景關聯為 contextual。
- 來源文件的性質不影響 evidence_directness。一份 secondary 的產業研究可以包含 direct evidence。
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
- CSP Capex
- AI Chip Demand
- Advanced Node
- CoWoS / Advanced Packaging
- HBM
- ABF Substrate
- PCB / CCL
- AI Server ODM
- Power / Cooling
- PCB Wet Process Equipment
- Memory (DRAM / NAND / NOR)
- Passive Components / MLCC
- Semiconductor Packaging & Testing (OSAT)
- Semiconductor & Advanced Packaging Equipment
- Data Center Optical Interconnect
- Power Semiconductors / Power IC
- Mature / Specialty Foundry
</allowed_supply_chain_nodes>

<source_metadata>
title: {{ title }}
section_subject: {{ section_subject }}
source_name: {{ source_name }}
source_type: {{ source_type }}
url: {{ url }}
published_at: {{ published_at }}
retrieved_at: {{ retrieved_at }}
language: {{ language }}
region: {{ region }}
</source_metadata>

<source_text>
{{ source_text }}
</source_text>
"""

METADATA_FIELDS = (
    "title",
    # Which company the segment belongs to, taken from document structure rather
    # than from this text. A segment describing a company's business is often a
    # separate unit from the heading that names it: feeding one such body alone
    # attributed 0 of 6 signals correctly, and the next company's body 1 of 7,
    # twice to the wrong company. With the heading present both went to 100%.
    "section_subject",
    "source_name",
    "source_type",
    "url",
    "published_at",
    "retrieved_at",
    "language",
    "region",
)


# Everything before this marker is identical on every call: the rules and the
# controlled vocabulary. Everything after it is the segment's metadata and text.
CACHE_BOUNDARY = "\n<source_metadata>"


def cacheable_prefix(template: str | None = None) -> str:
    """The leading part of the rendered prompt that never varies.

    Per-segment extraction made this the dominant cost. A whole-document run sent
    the fixed rules and tool schema 20 times against 100,868 characters of corpus --
    half the input. Per segment it sends them 370 times, so 95% of the input is the
    same characters over and over.

    Split rather than restructured: the two text blocks concatenate to exactly the
    string that was rendered, so the model sees what it saw before and the v1.2
    measurements stay comparable. Moving the rules into a system prompt would cache
    just as well and would also change what the model is shown.
    """

    resolved = template or EXTRACT_SIGNAL_PROMPT_TEMPLATE
    index = resolved.find(CACHE_BOUNDARY)

    if index == -1:
        # A recorded version may predate the marker. Caching is an optimisation, so
        # its absence is not an error.
        return ""

    if resolved.count(CACHE_BOUNDARY) != 1:
        raise ValueError(
            f"{CACHE_BOUNDARY!r} occurs {resolved.count(CACHE_BOUNDARY)} times in the "
            "template, so the cache boundary is ambiguous. A marker that also appears "
            "inside a rule silently truncated this prompt once before."
        )

    return resolved[:index]


def build_extract_signal_prompt_template() -> str:
    """The template as authored in code, for registering a new PromptVersion."""

    return EXTRACT_SIGNAL_PROMPT_TEMPLATE


def build_extract_signal_prompt(
    source_text: str,
    source_metadata: dict | None,
    template: str | None = None,
) -> str:
    """Render a prompt.

    ``template`` defaults to the version authored in code, which is what the
    product uses. The evaluation harness passes a stored
    ``PromptVersion.prompt_text`` instead, so any recorded version can be rerun
    without checking out old code.
    """

    metadata = source_metadata or {}
    available = {"source_text": source_text}

    for field in METADATA_FIELDS:
        value = metadata.get(field)
        # Absent metadata is stated as "unknown" rather than left blank: the
        # rules tell the model to use "unknown" when a field cannot be
        # determined, and a blank value reads as a missing instruction.
        available[field] = "unknown" if value in (None, "") else str(value)

    resolved_template = template or EXTRACT_SIGNAL_PROMPT_TEMPLATE

    # Narrowed to what this template declares. An older recorded version may
    # carry fewer metadata fields than the current code offers, and that is not
    # an error. render_prompt still refuses a template asking for something this
    # function cannot supply.
    declared = find_placeholders(resolved_template)
    values = {name: available[name] for name in declared if name in available}

    return render_prompt(resolved_template, values)
