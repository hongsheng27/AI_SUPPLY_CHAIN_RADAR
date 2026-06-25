# Week 1 學習筆記：Prepared Real Dataset + AI Extraction Prototype

## 本週目標

用一段真實產業文件，讓 LLM 輸出合法的 `ExtractedSignal` JSON。

這週先打通 AI 核心流程，不做完整資料庫、不做漂亮前端。

## 今天要做什麼

1. 建立最小 backend extraction 結構。
2. 建立 `ExtractedSignal` 的 Pydantic schema。
3. 準備一段 TSMC 2025 Annual Report 真實 source excerpt。
4. 手動建立 source metadata。
5. 用 env 選擇 `mock` 或 `claude` provider。
6. 呼叫 LLM，取得 structured output。
7. 用 Pydantic 驗證輸出是否符合 schema。
8. 檢查 `evidence_text` 是否真的存在於 source text。

## 我需要理解的概念

### 1. Schema 為什麼重要

LLM 不能只回「看起來合理的摘要」。  
它必須輸出固定欄位，後面才可以進資料庫、做 RAG、做 evaluation。

### 2. Pydantic 在做什麼

Pydantic 是 Python 的資料驗證工具。  
它會檢查 AI 回傳的 JSON 是否缺欄位、型別錯誤、enum 不合法。

### 3. Structured extraction 是什麼

不是問 AI「幫我摘要」。  
而是要求 AI 從文件中抽出結構化訊號，例如：

```text
signal_type
related_company
related_node
evidence_level
evidence_directness
confidence_level
summary
source_quote
```

### 4. Prompt 要限制 AI 不要亂編

Prompt 必須明確要求：

- 只根據 source metadata 和 source text 回答
- 不知道就填 `unknown`
- 不產生假的公司、來源、數字或引用
- `evidence_text` 必須是 source text 裡一段連續原文

### 5. Source metadata 和 ExtractedSignal 不一樣

`source_metadata` 是輸入資料的來源資訊，例如 title、url、source type、related company。  
`ExtractedSignal` 是 AI 從 source text 裡抽出的結構化訊號。

metadata 不是 AI 編出來的，應由人工、crawler 或 parser 準備。

### 6. Citation grounding 是什麼

AI 的結論要能回到原文證據。  
本週先用最簡單的 exact-match 檢查：

```text
evidence_text 必須真的出現在 source_text 裡
```

這可以抓到 AI 改寫 quote、拼接多段文字、或更動標點符號的問題。

### 7. Provider factory 是什麼

script 不直接決定用 mock 還是 Claude。  
它呼叫 `build_llm_provider()`，由 `.env` / env var 決定：

```text
LLM_PROVIDER=mock
LLM_PROVIDER=claude
```

這樣 `extraction_service.py` 不需要知道現在是真 LLM 還是 mock。

## AI 可以代做的部分

- 建立資料夾與檔案結構
- 寫 FastAPI skeleton
- 寫 Pydantic boilerplate
- 寫 Claude provider abstraction
- 寫 extraction script
- 寫 provider factory / mock provider boilerplate
- 更新文件

## 我不能跳過的部分

- 看懂 `ExtractedSignal` 每個欄位代表什麼
- 看懂 prompt 為什麼這樣寫
- 看懂 validation error 代表什麼
- 能解釋「為什麼不能直接存 AI 自由文字摘要」
- 能解釋 tool use 和 Pydantic validation 的差別
- 能解釋為什麼 citation quote 要 grounded in source text

## 補知識方向

只需要先補這些最小知識：

- FastAPI：endpoint 是什麼，和普通 Python function 差在哪
- Pydantic：BaseModel、Field、Enum、validation error
- LLM structured output：為什麼 JSON schema 可以降低不可控輸出
- Evidence model：direct / indirect、primary / secondary、confidence_level
- Provider abstraction：service 依賴介面，不直接綁死 Claude
- CLI args vs env config：`--source` 選輸入檔，`LLM_PROVIDER` 選執行環境/provider

## 完成標準

給定一段真實 source text 和 source metadata，程式能呼叫 Claude 輸出一份通過 Pydantic 驗證、且 `evidence_text` 通過 exact-match grounding 的 `ExtractedSignal` JSON。

## 本週已建立的檔案

- `backend/app/schemas/extracted_signal.py`：定義 AI extraction 的資料規格。
- `backend/app/ai/prompts/extract_signal.py`：定義 prompt 和 Claude tool schema。
- `backend/app/ai/providers/claude_provider.py`：封裝 Claude tool use 呼叫。
- `backend/app/ai/providers/mock_provider.py`：提供不呼叫 API 的 mock provider。
- `backend/app/ai/providers/factory.py`：根據 `LLM_PROVIDER` 建立 provider。
- `backend/app/core/config.py`：讀取 provider 設定。
- `backend/app/services/extraction_service.py`：把 LLM 輸出交給 Pydantic 驗證。
- `backend/scripts/extract_one_signal.py`：跑一筆 extraction 的練習 script。
- `backend/app/data/sources/tsmc_advanced_packaging_2025_excerpt.txt`：TSMC 2025 source excerpt。
- `backend/app/data/sources/tsmc_advanced_packaging_2025_metadata.json`：手動整理的 source metadata。

## 怎麼測試

先跑 mock，不需要 API key：

```bash
LLM_PROVIDER=mock .venv/bin/python -m backend.scripts.extract_one_signal
```

如果 `.env` 裡有 `LLM_PROVIDER=claude` 和 `ANTHROPIC_API_KEY`，再跑真實 Claude tool use：

```bash
.venv/bin/python -m backend.scripts.extract_one_signal
```

也可以臨時指定 provider：

```bash
LLM_PROVIDER=claude .venv/bin/python -m backend.scripts.extract_one_signal
```

指定其他 source / metadata：

```bash
.venv/bin/python -m backend.scripts.extract_one_signal \
  --source backend/app/data/sources/tsmc_advanced_packaging_2025_excerpt.txt \
  --metadata backend/app/data/sources/tsmc_advanced_packaging_2025_metadata.json
```

## Week 1 完成狀態

已用真實 Claude 跑通：

```text
TSMC 2025 source excerpt + metadata
→ Claude tool use
→ Pydantic validation
→ evidence_text exact-match grounding
→ valid ExtractedSignal JSON
```

最後一次 Claude extraction 通過，輸出欄位包含：

```text
company: TSMC
supply_chain_node: Advanced Packaging
signal_type: capex_increase
evidence_level: primary
evidence_directness: direct
salience: high
```
