# Experiments Notes

這裡記錄目前做中學的最小流程。詳細邏輯直接看 Python 檔案。

## 目前流程

```text
learning_cases/6768/input/adidas_summary.md
→ experiments/01_extract_signals.py
→ outputs/adidas_signals.json
→ experiments/02_generate_markdown.py
→ outputs/adidas_signal_summary.md
```

## 01 Extract Signals

檔案：

```text
experiments/01_extract_signals.py
```

做的事：

- 讀取 Adidas 摘要。
- 組 prompt。
- 呼叫 Claude。
- 要求輸出純 JSON object：

```json
{
  "signals": []
}
```

- 用 `json.loads(raw_text)` 解析 Claude 回傳。
- 存到 `outputs/adidas_signals.json`。

目前重要 prompt 規則：

- `evidence_level` 是對 `6768 志強-KY` 的證據強度，不是對 Adidas 本身。
- Adidas 品牌端訊號推到志強通常是 `indirect_inference`。
- 每個 item 只能描述一種 `signal_type`，不要把 inventory / demand / order 混在一起。
- `entity` 只能放公司、品牌、通路或市場名稱，不放事件名稱。
- 不使用 assistant prefill，也不依賴 stop sequence。

執行：

```bash
source .venv/bin/activate
python experiments/01_extract_signals.py
```

## 02 Generate Markdown

檔案：

```text
experiments/02_generate_markdown.py
```

做的事：

- 讀取 `outputs/adidas_signals.json`。
- 從 `payload["signals"]` 取得訊號列表。
- 用 Python 模板產生簡短 Markdown。
- 輸出到 `outputs/adidas_signal_summary.md`。

這一步不呼叫 Claude，避免報告混入新的模型推論。

執行：

```bash
source .venv/bin/activate
python experiments/02_generate_markdown.py
```

## 今天學到的重點

- Claude 回傳的是文字，要用 `json.loads()` 轉成 Python 資料。
- JSON 若被 `max_tokens` 截斷，`json.loads()` 會失敗，這不是 parser 的問題。
- 在 Python f-string 裡放 JSON sample 時，JSON 大括號要寫成 `{{` 和 `}}`。
- JSON object 格式比裸 array 更適合未來跨 provider，例如 DeepSeek JSON mode。
- 目前先用 prompt 約束 JSON；正式 MVP 可再評估 Claude tool schema / structured outputs。
