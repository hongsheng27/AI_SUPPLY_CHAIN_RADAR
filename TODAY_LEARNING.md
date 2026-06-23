# 今日學習筆記：用 case metadata 管理文件角色

## 今天要解決的問題

目前 `company_summary.md` 被當成一般輸入文件丟進 signal extraction。

結果 Claude 看到這種通用研究假設：

```text
Running shoe demand improvement may be positive for footwear suppliers.
```

又看到文件前面列出 Adidas、Nike、Asics、Brooks，就把同一句假設拆成多筆品牌訊號。

這會造成問題：

- Nike / Asics / Brooks 出現幾乎一樣的 signal。
- 背景假設被誤算成研究證據。
- positive / negative 統計被污染。
- 報告看起來有很多訊號，但其實部分只是重複假設。

今天的重點不是做複雜功能，而是學會：

```text
不是所有輸入文字都應該被當成 evidence。
有些文件是研究背景，有些文件才是證據來源。
```

## 為什麼不要用檔名寫死

一開始可以用檔名判斷：

```python
if name == "company_summary.md":
    return "company_background"
```

但這只是練習版，不適合長期使用。

未來如果換成真實資料，檔名可能會變成：

```text
2026Q1_transcript.md
nike_inventory_news_2026_06_01.md
monthly_revenue_2026_05.md
```

如果程式靠檔名猜文件角色，很快會變得脆弱。

比較好的方向是讓 case 自己描述每份文件的角色，也就是建立 metadata。

## 今天要做的設計

新增一個 case metadata 檔：

```text
learning_cases/6768/case.json
```

它負責描述：

- case_id
- target_company
- 每份 input 文件的 document_type
- 每份文件是否要納入 signal 統計

範例：

```json
{
  "case_id": "6768",
  "target_company": "志強-KY",
  "documents": [
    {
      "file": "company_summary.md",
      "document_type": "research_framing",
      "extract_signals": false,
      "include_in_signal_stats": false
    },
    {
      "file": "monthly_revenue_summary.md",
      "document_type": "monthly_revenue",
      "extract_signals": true,
      "include_in_signal_stats": true
    },
    {
      "file": "adidas_summary.md",
      "document_type": "brand_news",
      "source_entity": "Adidas",
      "extract_signals": true,
      "include_in_signal_stats": true
    }
  ]
}
```

## 文件類型先這樣分

第一版先用這幾種：

```text
research_framing
monthly_revenue
brand_news
```

意思如下：

- `research_framing`：研究背景、問題定義、假設，不應直接進入訊號統計。
- `monthly_revenue`：公司端資料，較接近直接證據。
- `brand_news`：品牌端資料，多半是對志強-KY 的間接推論。

## Step 1：新增 case.json

建立：

```text
learning_cases/6768/case.json
```

內容先列出目前 6 份文件。

`company_summary.md` 要設定：

```json
"extract_signals": false,
"include_in_signal_stats": false
```

其他品牌摘要與月營收摘要先設定：

```json
"extract_signals": true,
"include_in_signal_stats": true
```

## Step 2：修改 01_extract_signals.py 讀 case.json

目前程式是直接掃描：

```python
document_path = sorted(input_dir.glob("*.md"))
```

今天要改成：

```text
讀 case.json
根據 documents 清單逐一讀取 input 檔案
如果 extract_signals = true，呼叫 Claude 萃取 signals
如果 extract_signals = false，只保存文件 metadata，不萃取 signals
把 document_type / extract_signals / include_in_signal_stats 一起寫進 output JSON
```

會萃取 signals 的文件，輸出應該長這樣：

```json
{
  "source_file": "adidas_summary.md",
  "document_type": "brand_news",
  "source_entity": "Adidas",
  "extract_signals": true,
  "include_in_signal_stats": true,
  "signals": []
}
```

不萃取 signals 的文件，輸出應該長這樣：

```json
{
  "source_file": "company_summary.md",
  "document_type": "research_framing",
  "extract_signals": false,
  "include_in_signal_stats": false,
  "signals": []
}
```

## Step 3：不要萃取 research_framing 文件

如果文件是：

```text
extract_signals = false
```

就不要呼叫 Claude。

也就是：

```text
company_summary.md
→ 不做 signal extraction
→ 不進統計
→ 不進文件訊號列表
→ 只作為研究框架
```

原因很簡單：

```text
如果一份文件不是 evidence，就不應該被萃取成 evidence signal。
```

## Step 4：修改 02_generate_markdown.py 的統計邏輯

目前報告會把所有 signals 都拿來統計。

要改成只統計同時符合這兩個條件的文件：

```text
extract_signals = true
include_in_signal_stats = true
```

為 true 的文件。

概念：

```text
include_in_signal_stats = true
→ 進入 positive / negative / evidence 統計

include_in_signal_stats = false
→ 不進入統計，只能當研究背景或其他非統計資料
```

## Step 5：報告中加入研究框架

在 Markdown 報告前面加入一段：

```text
## 研究框架

本報告以 6768 志強-KY 為研究對象，觀察品牌端需求、庫存、訂單與公司端月營收訊號。
品牌端資料多屬間接推論，仍需公司端資料驗證。
```

這段可以代表 `company_summary.md` 的角色。

## Step 6：文件訊號列表只顯示 evidence 文件

在列出文件訊號時，只顯示：

```text
extract_signals = true
include_in_signal_stats = true
```

所以報告裡不應再出現：

```text
## company_summary.md
```

也不應再出現 Nike / Asics / Brooks 那幾筆一樣的背景 signal。

## Step 7：重新執行

執行：

```bash
source .venv/bin/activate
python experiments/01_extract_signals.py
python experiments/02_generate_markdown.py
```

## Step 8：檢查結果

檢查：

```text
outputs/6768_signals.json
outputs/6768_supply_chain_summary.md
```

要確認：

- `outputs/6768_signals.json` 每個 document 都有 `document_type`。
- `outputs/6768_signals.json` 每個 document 都有 `extract_signals`。
- `company_summary.md` 的 `include_in_signal_stats` 是 false。
- `company_summary.md` 的 `extract_signals` 是 false。
- `company_summary.md` 的 signals 是空陣列。
- Markdown 統計數字不再包含 `company_summary.md` 的 signals。
- Markdown 文件訊號列表不再列出 `company_summary.md`。
- Nike / Asics / Brooks 不再因為 company summary 出現重複背景 signal。

## 今天學完應該理解什麼

今天不是在學「加一個欄位」而已。

真正要學的是資料管線的責任分工：

```text
case.json
→ 定義每份資料的角色

01_extract_signals.py
→ 根據 metadata 決定哪些文件要萃取，並保存結構化訊號

02_generate_markdown.py
→ 根據 metadata 決定哪些訊號能進入統計與報告
```

這樣未來換成真實資料時，只要匯入流程能產生正確 metadata，後面的 pipeline 就不用依賴檔名猜測。

## 下一步，不是今天一定要做

完成這一步後，下一步才適合做權重：

```text
monthly_revenue + direct_evidence
→ 高權重

brand_news + indirect_inference
→ 中權重

research_framing
→ 不進入訊號統計，只作為研究框架
```
