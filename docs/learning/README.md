# AI 做中學筆記規則

這個資料夾用來記錄每週練習時「我需要真正理解什麼」。

AI 可以幫忙產生程式碼、整理流程、補齊樣板，但每週都要留下短筆記，避免只完成專案卻沒有學到核心概念。

## 每週筆記格式

每週新增一個檔案：

```text
docs/learning/week-01.md
docs/learning/week-02.md
...
```

每份筆記保持精簡，建議只包含：

```text
1. 本週目標
2. 今天要做什麼
3. 我需要理解的概念
4. AI 可以代做的部分
5. 我不能跳過的部分
6. 補知識方向
7. 完成標準
```

## 原則

- 不重複貼大量 code，code 直接看專案檔案。
- 不寫長篇教科書，只留下完成任務前後最該理解的觀念。
- AI 產生的核心邏輯，要能用自己的話解釋。
- 每週只推進一個主要能力，不同時開太多功能。
- 遇到新工具時，只先學本週會用到的最小知識。

## 協作方式

之後只要任務需要寫程式，AI 不能直接把重要核心都寫完。  
AI 需要先提供：

```text
1. 接下來要寫哪個檔案
2. 這段程式在專案中的作用
3. 需要寫哪些程式步驟
4. 哪些部分是核心學習點，建議使用者自己手打
5. 哪些部分是 boilerplate，可以交給 AI 直接完成
```

使用者再判斷：

```text
重要：使用者自己手打，AI 提供教學與檢查
不重要：交給 AI 直接完成
```

### 建議使用者手打的部分

- Pydantic schema
- extraction prompt
- LLM tool schema
- validation flow
- graph-guided retrieval logic
- RAG citation logic
- evaluation logic

### 可以交給 AI 代做的部分

- 資料夾結構
- `__init__.py`
- `requirements.txt`
- 基本 script 參數處理
- FastAPI route boilerplate
- CRUD boilerplate
- 簡單文件更新

## Real LLM 執行規則

依使用者明確偏好，AI 協作者不得代為執行會呼叫真實 LLM provider 的指令。

AI 可以：

```text
解釋測試目的
準備可貼上的指令
檢查使用者貼回的 output
執行 mock provider 與不產生 API 費用的本地驗證
```

真實 Claude 或其他付費 provider 的指令由使用者親自執行。除非使用者日後明確
撤回這項規則，不能把「幫我準備 LLM 測試」解讀成授權 AI 直接呼叫 API。
