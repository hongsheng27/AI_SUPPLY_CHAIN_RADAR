# AI Supply Chain Intelligence Agent

本專案是一個 AI 投資研究 MVP。目標不是自動交易，也不是直接給買賣建議，而是協助研究跨市場、跨公司、供應鏈關係與基本面催化劑。

第一個 demo case 使用 `6768 志強-KY`，觀察 Adidas、Brooks、Asics、Nike 等品牌端訊號，並產生繁體中文研究報告。

## MVP 功能

- 讀取一個 case 資料夾內的 `.md` / `.txt` 文件
- 從文字資料萃取品牌端與公司端訊號
- 判斷訊號方向：正面、負面、中性、不確定
- 標示證據等級：直接證據、間接推論、speculation
- 輸出繁體中文 Markdown 研究報告
- 無 API key 也能用本地規則跑通流程
- 有 `ANTHROPIC_API_KEY` 時可使用 Claude 產生更完整的萃取與報告

## 快速開始

```bash
python3 src/main.py --case data/demo_6768 --output outputs/6768_report.md
```

輸出檔案：

- `outputs/6768_extracted_signals.json`
- `outputs/6768_report.md`

## 使用 Claude

設定 API key 後加上 `--provider anthropic`：

```bash
export ANTHROPIC_API_KEY="your_api_key"
python3 src/main.py --case data/demo_6768 --provider anthropic --output outputs/6768_report.md
```

預設模型可用環境變數覆蓋：

```bash
export ANTHROPIC_MODEL="claude-sonnet-4-6"
```

## 專案結構

```text
data/
  demo_6768/
    case.json
    input/
      company_summary.md
      monthly_revenue.md
      adidas_summary.md
      nike_summary.md
      asics_summary.md
      brooks_summary.md
outputs/
src/
  main.py
  loaders.py
  schemas.py
  prompts.py
  extract.py
  report.py
```

## 學習參考

- Anthropic Claude Cookbooks: https://github.com/anthropics/claude-cookbooks
- Claude Prompt Engineering: https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/overview
- Claude Tool Use: https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview

建議先學：

1. Summarization
2. Classification
3. JSON / structured output
4. Tool use
5. Retrieval augmented generation

## 研究限制

本 MVP 的報告只根據輸入文字產生，沒有自動驗證即時新聞、財報或股價資料。報告應視為研究輔助，不應被解讀為投資建議。
