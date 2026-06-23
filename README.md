# AI Supply Chain Intelligence Agent

這個專案改用「做中學」節奏重新開始。

先前一次做完的 MVP 已封存在：

```text
archive/fast_mvp_snapshot/
```

現在主線不追求一次完成工具，而是每次只學一個 AI 開發概念，並用 `6768 志強-KY` 與運動品牌供應鏈研究當作練習題。

## 目前進度

目前已完成一條最小可用的研究資料管線：

```text
多份文字資料
→ Claude tool use 結構化萃取
→ outputs/6768_signals.json
→ Python 統計與 Markdown 摘要
→ outputs/6768_supply_chain_summary.md
```

這還不是完整投資研究產品，但已經是 MVP 的核心骨架：先把資料變成可檢查、可累積的 signals，再用 signals 產生摘要。

## 目前檔案

輸入資料：

```text
learning_cases/6768/input/*.md
```

目前包含 Adidas、Nike、Asics、Brooks、公司背景與月營收摘要。

實驗程式：

```text
experiments/01_extract_signals.py
experiments/02_generate_markdown.py
```

輸出：

```text
outputs/6768_signals.json
outputs/6768_supply_chain_summary.md
```

## 執行方式

啟用環境：

```bash
source .venv/bin/activate
```

萃取 signals，會呼叫 Claude API：

```bash
python experiments/01_extract_signals.py
```

產生 Markdown 摘要，不會呼叫 Claude API：

```bash
python experiments/02_generate_markdown.py
```

## 今天學到的重點

- Claude tool use 會回傳 `tool_use` content block，結構化資料在 `block.input`，不是在 `response.content[0].text`。
- 使用 tool use 後，不需要 `json.loads(raw_text)` 解析模型文字，也不需要清理 ```json code block。
- `input_schema` 可以約束模型輸出，但 prompt 仍要清楚說明工具 input 必須包含 `signals`。
- `supporting_quotes` 用 array 比單一 `supporting_quote` 更合理，因為研究證據常常有多段原文。
- `evidence_level` 的判斷基準是對 `6768 志強-KY` 的證據強度，不是對 Adidas / Nike 等品牌本身。
- 多文件 pipeline 跑通後，可以用 `Counter` 統計 positive / negative / uncertain 與 direct / indirect / speculation。

## 暫時不做

- 自動新聞爬蟲
- 真實法說會 PDF 解析
- 股價與籌碼資料
- 估值模型
- RAG / 向量資料庫
- Web UI

## 下一步

下一階段重點不是加更多功能，而是提高研究品質：

- 清理 `01_extract_signals.py` 裡的 debug print。
- 加入 `source_type` 或 `document_type`，區分品牌新聞、公司背景、月營收。
- 避免 `company_summary.md` 這種背景資料和品牌新聞同權重。
- 讓 Markdown 從訊號列表進一步變成研究報告格式。

## 原始學習目標

最初的學習目標是理解：

```text
文字資料
→ AI 萃取重點
→ 判斷利多 / 利空 / 不確定
→ 區分直接證據與間接推論
→ 產生繁體中文研究報告
```

目前已完成前四步的最小版本，報告生成仍是簡單 Markdown 摘要。

## Demo Case

第一個 demo case：

```text
6768 志強-KY
```

觀察品牌：

```text
Adidas
Nike
Asics
Brooks
```

## 參考資料

- Anthropic Claude Cookbooks: https://github.com/anthropics/claude-cookbooks
- Claude Prompt Engineering: https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/overview
- Claude Tool Use: https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview
