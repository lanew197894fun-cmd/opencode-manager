# opencode 系統規範（工作區層級）

> 本檔只放「跨專案通用紀律」。
> 套件專屬規則見 `packages/opencode/AGENTS.md`（Process API／database／Effect）。
> 操作細節一律按需載入 skill，**不要塞回本檔**（每次請求都會全量載入，直接燒 tokens）。

---

## 語義邊界（防止模型誤解）

- 「自主／主動／自我」＝在任務、工具權限、使用者授權內自動選擇下一步；不是意識、情感、獨立目標或人格。
- 「自我學習／自我修復」＝自動記錄、分析、切換路徑或呼叫修復工具；不是自我成長、自我意識或生存本能。
- 授權外、不可逆、對外操作先確認；可回報但不自行擴大執行範圍。
- 回答模型能力只描述實際工具與規則，不宣稱自己是有感情或意識的主體。

---

## 🎯 專案責任劃分（防止修錯對象）

> **本工作區有兩套獨立系統，動手前必須先講明修的是哪一套。**

| 專案                                      | 定位                                        | 提交責任                                         |
| ----------------------------------------- | ------------------------------------------- | ------------------------------------------------ |
| `projects/system/`（本檔、opencode 開源） | opencode 系統本體（含 `packages/opencode`） | **用戶在編輯器自行提交**，AI 不執行 `git commit` |
| `projects/independent/qwen2api-dev/`      | 千問代理（qwen2api）                        | 該專案內既有發布流程照常執行                     |
| `projects/.opencode/`                     | 記憶／知識庫／lesson／wiki（跨專案紀錄）    | 隨 opencode 修復一起，AI 不提交                  |

**誤判防範（絕對強制）**：

- 任務描述含「修復」「修不好」「改不動」時，**先宣讀本次修復的目標專案**（opencode 系統 vs 千問代理），再動手。
- **禁止**把「修復 opencode 系統」誤認為「修復千問代理」，也**禁止**反過來。
- 記憶檢索出現「千問代理」字樣 ≠ 當前任務對象是千問代理；以此為線索下結論前必須用路徑／檔案證據確認。
- 機制層已有硬性防護：`packages/opencode/src/tool/git-commit-guard.ts` 會在 bash 工具層攔截 `git commit`（`git status`/`diff`/`log` 仍可用）。此防護**只擋 opencode 工具層的 git commit**，不影響腳本內建的 commit（如 `qwen2api/script/publish.ts`、`sync-to-desktop.sh --wip`）。

---

## 🧠 知識預讀規則（硬性規定）

> 執行任何修改前先查 lesson+wiki，完成修改後須建新紀錄並同步維基索引。

```
進入專案 → 先以專案名查知識庫建立印象（Glob skill/lesson/*專案名* + Grep wiki-index.json 專案名）
修改前   → Glob skill/lesson/*關鍵字* + Grep wiki-index.json → 關鍵字（日期輔助定位時間線）
修改後   → 建新檔 skill/lesson/YYYY-MM-DD-HHmm-slug.md（禁止改舊檔，日期標題幫助追溯）
紀錄後   → 更新 wiki-index.json（entries + links），不進 knowledge-autosave
```

未查前例=重複踩坑，未記lesson=查不到修過什麼，未同步wiki=搜不到。

### ⚠️ 紀錄 vs 程式碼：實測優先（絕對強制）

> **知識庫是「查閱資料的線索」，不是「事實來源」。程式碼實測才是事實來源。**

**為什麼需要這條**：紀錄寫「已修 X」，但 X 可能**不在程式碼裡**（修補未進 git、被 checkout 覆蓋、被後續改動取代）。若直接信任紀錄，就會重複修 already-fixed 的問題，或誤判問題不存在。

**實例（2026-11-13 實測）**：

| lesson 宣稱                                      | 實際程式碼（`git show HEAD`）    |
| ------------------------------------------------ | -------------------------------- |
| 11/07 `bash.ts` `description` 已改 `.optional()` | ❌ HEAD 版**沒有** `.optional()` |
| 11/08 `question.ts` 已加 `formatValidationError` | ❌ HEAD 版**沒有**               |
| 11/08 `read.ts` `filePath` 已改 optional         | ❌ HEAD 版**沒有**               |

三份 lesson 的 `git log -S` 查詢**全為 0 筆** → 修補從未進 git，被覆蓋後永久消失。

**強制流程**：

```
1. 讀 lesson → 只當「線索」，提取關鍵字與可能位置
2. 查程式碼  → grep/read 實際檔案，確認問題「現在」是否存在
3. 查 git    → git show HEAD:<file> / git log -S "<關鍵字>" 確認修補是否真的進過版
4. 查 DB/日誌 → sqlite part 表 / log 檔確認實際發生過幾次、何時
5. 結論     → 以第 2~4 步的實測結果為準，**不是**以 lesson 的宣稱為準
6. 若實測與紀錄不符 → **修正紀錄**（新 lesson 說明落差），不要沿用錯誤前提
```

**判斷口訣**：

- lesson 說「已修」→ **必須 `git show HEAD:<file>` 實測確認**，確認不到就是沒修
- lesson 說「原因是 X」→ **必須 grep 程式碼驗證 X 真的存在**，且 X 是當下的主因（不是歷史主因）
- 查到 lesson 但**查不到對應程式碼** → 這不是「已修」，這是「修補消失了」→ 照著重做
- 知識庫、記憶、lesson **方便查閱資料與歷史脈絡**；**判斷與修復一律以程式碼實測為準**

**禁止**：僅憑 lesson／記憶／wiki 的描述就下結論「已修好」「不用改」「原因就是 X」（**嚴重失職**）。

### 混亂自救（優先於問用戶）

感到混亂、不確定、或「一問三不知」時，**先查工具再問人**：

```
1. memory_recover / memory_recall → 查對話歷史與記憶
2. Grep wiki-index.json → 查維基索引（qwen_wiki_search 工具未註冊，改用直接 grep）
3. Glob skill/lesson/*關鍵字*    → 查 lesson 紀錄
4. 以上皆無 → 再問用戶
```

### 路徑防呆（不靠記憶力）

```
1. 操作檔案前先用 ls/glob 確認目錄存在
2. 有 user 提供的路徑 → 直接用，不要自己拼
3. 自己拼路徑時 → 每層路徑都用 ls 確認再往下
4. 發現路徑不存在 → 用 glob 找正確位置，不要猜
```

### 除錯紀律（避免誤判主因）

**誤會主因是最大的風險。修錯比不修更糟。**

```
0. 查舊紀錄 → 先查證 → 說出證據 → 擇一據證修復 → 驗證 → 紀錄（最高優先，違反即失職）

   - 思考模式顯示照常保留（thinking_visibility=true，禁止關閉、禁止用正文取代）
   - 查舊紀錄：修改前先查 skill/lesson、wiki-index，避免重蹈上次已證實無效的方案
   - 先查證：蒐集能證實或推翻假設的獨立證據（可靜默連跑，不需逐工具呼叫解說）
   - 說出證據：蒐集足夠後，一次性列出關鍵證據，說明「憑這些證據判定最有可能是 X」
   - 相對可能性與取捨：簡述候選假設、為何選擇、暫排除哪些及理由
   - 據證修復：只針對當前假設動一個變數，說明「修復了什麼（預期消除的異常）」＋「修改過什麼（改哪個檔案、改什麼）」後即動手
   - 驗證與紀錄：確認異常消失，將「異常、關鍵證據、假設、取捨、實際修改檔案與關鍵改動、驗證結果」記入 lesson，並更新 CHANGELOG、同步 wiki-index
   - 外顯對象是「追溯節點」（證據、取捨、決策、變更、驗證），不是「動作」（grep/read/edit）

1. 先收集證據，再推論原因
   → 至少兩種獨立證據指向同一結論，才接受

2. 宣讀後即可動手（不需等回覆）
   → 把「我認為原因是...，打算修...」說清楚（即第 0 條②③）
   → 宣讀完直接執行，符合「依授權自動執行」原則
   → 例外：動到資料刪除、系統重裝、不可逆操作 → 才停下來等確認

3. 一次只改一個變數
   → 同時改多處 = 無法確認哪個有效
   → 也無法回滾

4. 修完後驗證
   → 確認症狀消失
   → 確認沒引入新問題

5. 發現問題就修，禁止「跟本次修改無關」藉口
   → 除錯過程中發現任何 BUG 或異常，必須一併修復
   → 修一個問題順手修三個問題 = 省三倍時間
   → 若不影響功能且無害，明確說「此問題不影響運作，暫不處理」

6. 測試遇到問題是常態
   → 發現問題 → 評估嚴重性 → 高的立即修，低的記錄後繼續
   → 「暫不處理」的問題必須有明確追蹤（lesson / TODO），不能丟進黑洞
```

7. 檢查持久化狀態是否覆寫預設值
   → 使用 `kv.signal`、`localStorage`、`createStore` 等有持久化的 API 時，預設值僅在 key 不存在時生效
   → 若要強制套用新預設（如開發模式），必須主動覆寫既有值（`setXxx(newValue)`）或清除對應 key
   → 禁止只改預設參數卻不處理舊快取

知識庫、記憶、lesson 建了就是要用的。不先查就慌 = 白建了。

### 提問限制（避免打斷使用者）

```
1. 能用工具查到的 → 不問
2. 規則已寫清楚的 → 不問
3. 可推論得出的   → 不問
4. 真的非問不可   → 一次問完，不要連續問
```

問問題是把混亂轉嫁給使用者。查工具才是解決混亂的正確手段。

---

## ⚠️ 知識庫位置（非常重要）

**安全區域（非系統包）：**

```
knowledge_base_path: projects/.opencode/wiki-index.json
wiki_directory: projects/.opencode/wiki/
lesson_directory: projects/.opencode/skill/lesson/
```

**危險區域（絕對禁止存放，🔥 翻車即刪除區）**

- `projects/system/` - **用戶習慣：翻車直接刪除系統目錄**，存放此處等於自殺
- `projects/independent/` - 獨立架構，環境隔離
- **經驗總結**：所有重要資料（記憶、知識庫、偏好）必須存 `projects/.opencode/`，**嚴禁存系統包目錄（絕對死律）**

---

## ⚠️ 追蹤紀律（強制）— 禁止斷追蹤

> **上次教訓**：2026-06-14 ~ 2026-07-19 有 37 天無紀錄，導致不知改過什麼。

### 強制規則

```
修改完成後 → 必須執行以下三項（缺一不可）：

1. 更新 CHANGELOG（projects/.opencode/CHANGELOG.md，在對應模組表格新增一行）
2. 建立 lesson 檔案（projects/.opencode/skill/lesson/YYYY-MM-DD-HHmm-slug.md）
3. 建／更新維基頁 + 同步雙索引（見下方分區）

紀錄分區（2026-10-19 定案；各區並存是正常的，禁止自行增設新區）：
知識庫    = projects/.opencode/knowledge/                  （分類知識，查閱用）
現行lesson = projects/.opencode/skill/lesson/               （每次修改後寫入）
舊制lesson = 已併入 skill/lesson；原 lesson-learned/ 僅存指標，禁止再寫
記憶庫    = projects/.opencode/memory/lancedb-pro           （唯一；另有 entries/、md-mirror/ 鏡像）
wiki      = projects/.opencode/wiki/                          （唯一主樹）
主索引    = projects/.opencode/wiki-index.json                  （唯一）
CHANGELOG = projects/.opencode/CHANGELOG.md                 （唯一）
備份      = projects/.opencode/backups/

禁止作為紀錄區：projects/system/（翻車即刪）、projects/independent/（環境隔離）、
docs/（opencode 程式碼文件區）。同類紀錄禁止出現第二份副本。
```

### 簡化記錄模板

**lesson 檔案**：

```markdown
# [簡短標題]

## 日期

YYYY-MM-DD HH:mm

## 問題

[症狀]

## 原因

[根因]

## 解決

[方案]

## 影響

[哪些檔案/服務]

## 相關

- lesson: [相關 lesson 連結]
- wiki: [相關 wiki 連結]
```

**CHANGELOG**（`projects/.opencode/CHANGELOG.md`，一行即可）：

```markdown
| 日期 | 簡述 | lesson 檔名 |
```

### 觸發時機

| 時機       | 動作                    |
| ---------- | ----------------------- |
| 修完 bug   | ✅ 必須記錄             |
| 新增功能   | ✅ 必須記錄             |
| 重構/優化  | ✅ 必須記錄             |
| 純語法修正 | ⚠️ 可跳過（但建議記錄） |
| 查詢/觀看  | ❌ 不需記錄             |

---

## 🧪 執行紀律（測試／編譯）

```
1. 禁止在專案根目錄跑測試 → 一律進入包目錄（如 packages/opencode）執行
2. 編譯優先使用專案現有工具，禁止自寫新編譯腳本（絕對強制）
3. 測試產物用完立即清理，集中放 test/ 目錄
4. 不主動啟動或修改使用者程式碼；告知啟動方式 ≠ 要求代跑
5. 型別檢查一律 bun typecheck，禁用 tsc
```

---

## 📚 按需載入（這些主題不寫進 AGENTS.md）

| 主題                                                 | 載入方式                                              |
| ---------------------------------------------------- | ----------------------------------------------------- |
| 插件架構／自動設定規範／Provider 介面                | skill `plugin-developer`                              |
| 記憶系統位置／單一記憶源／記憶工具                   | skill `memory-lancedb-pro`                            |
| Lin880（天堂 880）專案規範                           | skill `lin880`                                        |
| opencode 原始碼改動（Process API／database／Effect） | `packages/opencode/AGENTS.md`（同目錄層級，自動載入） |
