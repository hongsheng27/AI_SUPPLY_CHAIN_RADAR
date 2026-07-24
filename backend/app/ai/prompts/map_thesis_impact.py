import json

from backend.app.schemas.thesis import ThesisImpactMappingResult


THESIS_IMPACT_TOOL_NAME = "map_thesis_impact"


def build_thesis_impact_tool() -> dict:
    return {
        "name": THESIS_IMPACT_TOOL_NAME,
        "description": (
            "Map one extracted signal to one thesis assumption as "
            "support, weaken, neutral, or unclear."
        ),
        "input_schema": ThesisImpactMappingResult.model_json_schema(),
    }


def build_thesis_impact_prompt(
    *,
    thesis_title: str,
    assumption: dict,
    signal: dict,
) -> str:
    assumption_json = json.dumps(
        assumption,
        ensure_ascii=False,
        indent=2,
    )
    signal_json = json.dumps(
        signal,
        ensure_ascii=False,
        indent=2,
    )

    return f"""你是 AI infrastructure 供應鏈研究系統的 evidence mapper。

  你的任務：
  判斷一筆 ExtractedSignal 對一個 ThesisAssumption 的影響。

  你只能判斷這一筆 signal 與這一個 assumption 的關係。
  不要綜合其他 signals，也不要產生整體 thesis verdict。

  impact 定義：
  - support：signal 提供與 assumption 一致的 evidence，使 assumption 更有支持。
  - weaken：signal 提供與 assumption 相反的 evidence，或明確削弱 assumption。
  - neutral：signal 與 assumption 有關，但沒有明確支持或削弱。
  - unclear：資訊不足、關係模糊，無法可靠判斷方向。

  impact_weight 定義：
  - high：signal 明確影響核心 assumption，且 evidence 強、直接或高度相關。
  - medium：signal 與 assumption 相關，但較間接或不足以單獨形成強證據。
  - low：主要是背景資訊、關係較弱或 evidence 品質有限。
  - unknown：無法判斷這筆 signal 對該 assumption 的重要性。

  confidence_level 表示：
  你對這次 signal-to-assumption mapping 是否正確的信心。
  它不是 ExtractedSignal extraction 本身的 confidence_level。

  規則：
  - 只能使用提供的 thesis title、assumption 和 signal。
  - 不得使用外部知識補充未提供的公司關係或事實。
  - 不得把「沒有 evidence」分類成 weaken。
  - 如果 signal 只是相關背景，使用 neutral。
  - 如果 signal 與 assumption 的關係無法確認，使用 unclear。
  - impact_weight 是這筆 signal 對這個 thesis assumption 的重要性，
    不是 signal 自身的 salience。
  - evidence_directness 是 evidence 對 signal 自己公司或節點的直接程度，
    不代表它對 thesis assumption 一定是 direct。
  - reason 必須解釋這一筆 signal 為何 support、weaken、neutral 或 unclear。
  - reason 不得聲稱整體 thesis 成立、失敗或被證實。
  - 不要輸出 thesis_id、assumption_id、signal_id 或 graph_distance。
  - 不要提供 buy、sell、target price 或其他投資建議。
  - 僅透過指定 tool 回傳符合 schema 的結果。

  <thesis_title>
  {thesis_title}
  </thesis_title>

  <assumption>
  {assumption_json}
  </assumption>

  <signal>
  {signal_json}
  </signal>
  """
