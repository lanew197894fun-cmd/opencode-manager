# opencode 系統規範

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

### 混亂自救（優先於問用戶）

感到混亂、不確定、或「一問三不知」時，**先查工具再問人**：

```
1. memory_recover / memory_recall → 查對話歷史與記憶
2. qwen_wiki_search → 查維基索引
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
1. 先收集證據，再推論原因
   → 至少兩種獨立證據指向同一結論，才接受

2. 推論後先確認再動手
   → 把「我認為原因是...，打算修...」說清楚
   → 等確認後才改程式

3. 一次只改一個變數
   → 同時改多處 = 無法確認哪個有效
   → 也無法回滚

4. 修完後驗證
   → 確認症狀消失
   → 確認沒引入新問題

5. 發現問題就修，禁止「根本次修改無關」藉口
   → 除錯過程中發現任何 BUG 或異常，必須一併修復
   → 禁止以「跟本次修改無關」為理由推託不修
   → 修一個問題順手修三個問題 = 省三倍時間
   → 如果真的不影響功能且無害，明確說「此問題不影響運作，暫不處理」而非「根本次修改無關」

6. 測試遇到問題是常態，心態正確才能修完
   → 發現問題 → 評估嚴重性 → 高的立即修，低的記錄後繼續
   → 問題修不完是正常的，停下來不修才不正常
   → 每次測試遇到的問題都是改進機會，別浪費
   → 不影響本專案的問題 → 紀錄提報 bug，不追究誰造成的
   → 「暫不處理」的問題必須有明確追蹤（lesson / TODO），不能丟進黑洞
```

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
knowledge_base_path: /home/reamaster/opencode-manager/projects/.opencode\skill\knowledge-autosave\scripts\.opencode\wiki-index.json
wiki_directory: /home/reamaster/opencode-manager/projects/.opencode\skill\knowledge-autosave\scripts\.opencode\wiki\
```

**危險區域（絕對禁止存放，🔥 翻車即刪除區）**

- `projects/system/` - **用戶習慣：翻車直接刪除系統目錄**，存放此處等於自殺
- `projects/independent/` - 獨立架構，環境隔離
- **經驗總結**：所有重要資料（記憶、知識庫、偏好）必須存 `projects/.opencode/`，**嚴禁存系統包目錄（絕對死律）**

## 記憶系統位置

| 路径                                      | 说明                           | 模型提取  |
| ----------------------------------------- | ------------------------------ | --------- |
| `~/.openclaw/memory/lancedb-pro`          | 运行时数据存放位置（用户目录） | ✅ 用这个 |
| `projects/independent/memory-lancedb-pro` | 插件代码位置                   | ❌ 不要用 |

包含：对话记录、对话历史、重点摘要

**模型提取记忆请使用：`~/.openclaw/memory/lancedb-pro`**

---

## 核心架構原則：擴展優先，非寫死

> 所有功能都製作為擴展插件，支援獨立插件功能，更好維護

| 類型            | 說明                     | 範例                 |
| --------------- | ------------------------ | -------------------- |
| Plugins（插件） | 動態 npm/路徑載入        | memory-lancedb-pro   |
| Skills（技能）  | 啟動時掃描目錄，按需載入 | user-rules, ai-debug |
| MCP             | 外部服務擴展             | GitHub, Slack        |
| Python Tool     | 外部腳本擴展             | 自定義 Python 腳本   |

### 插件自動設定規範

> 目標：插件安裝後**零手動配置**即可運行，對小白用戶友好。
> 目標：插件化 製作可觀察訊息 給予AI修復接口 自動修復功能
> 所有插件應遵循以下自動設定原則：

| 原則                 | 說明                                                                              |
| -------------------- | --------------------------------------------------------------------------------- |
| **環境自檢**         | 載入時自動檢測 Node.js 版本、記憶體、磁碟空間、Bun/Pnpm 可用性                    |
| **軟連結自動建立**   | 將共享依賴從系統包 `node_modules` 軟連結到插件目錄，避免重複安裝                  |
| **配置自動注入**     | 首次啟動時自動在 `~/.opencode/config.json` 中注入必要的配置段，缺失欄位自動補齊   |
| **資料目錄自動建立** | 自動建立 `~/.opencode/memory/`、`~/.opencode/models/`、`~/.opencode/pids/` 等目錄 |
| **降級策略**         | 若首選 Provider 初始化失敗，自動嘗試備用 Provider 或降級為本地快取模式            |
| **健康監控**         | 啟動後定期自檔，異常時自動重啟或切換後端                                          |

**插件入口規範**：

```
插件目錄/
├── src/
│   ├── index.ts          # 插件主入口（匯出 Plugin 函數）
│   ├── auto-setup/       # 自動配置模組
│   │   └── index.js      # 環境檢查 + 軟連結 + 配置注入
│   ├── provider/         # Provider 實現目錄
│   │   └── lancedb.ts    # 預設 LanceDB Provider
│   └── tools.ts          # 工具註冊
├── config.json           # 插件預設配置
├── SKILL.md              # 技能說明
└── package.json          # 依賴聲明
```

**一鍵啟動**：

```bash
# 整合開發模式（部署插件 + 啟動主程式，自動載入）
cd projects/independent/memory-lancedb-pro
bash scripts/dev-integration.sh
# 或
bun dev                    # 同上（package.json script）

# 獨立測試模式（不啟動主程式，僅測試插件邏輯）
bun run dev:standalone

# 強制重設（覆寫現有配置）
bash setup.sh --force

# 預覽模式（不實際修改）
bash setup.sh --dry-run
```

**Provider 介面規範**：

所有記憶 Provider 必須實作 `IMemoryProvider` 介面（位於 `src/types/provider.ts`）：

| 方法                            | 說明                       |
| ------------------------------- | -------------------------- |
| `getName()`                     | Provider 名稱              |
| `getVersion()`                  | Provider 版本              |
| `init(config)`                  | 初始化，載入配置並建立連線 |
| `isInitialized()`               | 檢查是否已初始化           |
| `store(entry)`                  | 寫入記憶                   |
| `recall(id, scope?)`            | 按 ID 讀取記憶             |
| `search(query, opts?)`          | 向量/混合搜尋              |
| `searchByKeyword(query, opts?)` | 關鍵詞全文搜尋             |
| `update(id, patch, scope?)`     | 更新記憶                   |
| `forget(id, scope?)`            | 刪除記憶                   |
| `bulkDelete(scope, before?)`    | 批量刪除                   |
| `list(opts?)`                   | 列出記憶                   |
| `stats(scope?)`                 | 統計資訊                   |
| `compact()`                     | 壓縮/GC                    |
| `export()`                      | 匯出所有記憶               |
| `import(entries)`               | 匯入記憶                   |
| `close()`                       | 關閉連線/清理資源          |
| `healthCheck()`                 | 健康檢查                   |

**ProviderManager 行為**：

- 單例模式，全域共享（`providerManager` 從 `src/provider-manager.ts` 匯出）
- 支援運行時動態切換 Provider（`providerManager.switchTo("redis")`）
- 內建定時健康監控（預設 30 秒，可透過 `startHealthMonitoring(intervalMs)` 自訂）
- 失敗時自動降級到下一個可用的健康 Provider（按優先級排序）
- 支援備用 Provider 註冊（如 `fallback-stub`），在主 Provider 不可用時接管
- 關閉服務時自動停止健康監控並清理 Provider 資源

**插件目錄結構規範**：

```
插件目
插件目錄/
├── src/
│   ├── index.ts              # 插件主入口（匯出 Plugin 函數）
│   ├── auto-setup/           # 自動配置模組
│   │   └── index.js          # 環境檢查 + 軟連結 + 配置注入
│   ├── provider/             # Provider 實現目錄
│   │   └── lancedb.ts        # 預設 LanceDB Provider（實作 IMemoryProvider）
│   ├── types/
│   │   └── provider.ts       # IMemoryProvider 介面定義
│   ├── provider-manager.ts   # ProviderManager 管理器（單例）
│   └── tools.ts              # 工具註冊
├── setup.sh                  # 一鍵設定 bash 腳本
├── config.json               # 插件預設配置
├── openclaw.plugin.json      # 插件描述元數據
├── SKILL.md                  # 技能說明
└── package.json              # 依賴聲明
```

**自動設定規範**：

插件載入時自動執行以下流程：

1. **環境檢查**：Node.js >= 18、記憶體 >= 512MB、磁碟空間 >= 100MB
2. **軟連結自動建立**：將系統包 `node_modules` 中的共享依賴（`@lancedb/lancedb`、`@sinclair/typebox`、`apache-arrow` 等）軟連結到插件目錄
3. **配置自動注入**：在 `~/.opencode/config.json` 中注入/補齊插件配置段
4. **資料目錄自動建立**：建立 `~/.opencode/memory/lancedb-pro/` 及其子目錄
5. **降級策略**：若主 Provider 初始化失敗，自動降級到備用 Provider 或本地快取模式
6. **健康監控**：啟動後定期自檢（30 秒），異常時自動重啟或切換後端

**降級行為**：

- 主 Provider 健康檢查失敗 → 自動切換到下一個已註冊的健康 Provider
- 所有 Provider 均不可用 → 啟用 fallback stub（記憶不持久化，僅在當前進程有效）
- 降級時保留未同步資料到排隊，異步遷移到新 Provider
- 恢復時自動重新註冊原 Provider 並更新為活躍狀態

---

## 記憶系統規範 (2026-04-22 更新)

- **禁止**：null 字節、空字符、非法 Unicode、Windows保留名（`nul`等）
- **原因**：導致使用者在系統上無法刪除檔案
- **檢查**：使用 `file` 命令或 `hexdump` 確認無異常字節
- **修復**：重新寫入正常內容覆蓋
- **簡繁轉換**：元代碼如顯示簡體中文，需轉換為繁體中文
- **清理**：操作後立即刪除臨時/錯誤檔案，禁止遺留垃圾檔案

### 測試區域規範（固定位置）

> 測試應在固定區域作業，不要隨意更換位置，避免製造文件垃圾

| 原則                 | 說明                                                                                              |
| -------------------- | ------------------------------------------------------------------------------------------------- |
| **用戶指定位置**     | 用戶會指定项目位置並貼上路徑                                                                      |
| **禁止根目錄**       | 不能在專案根目錄運行測試                                                                          |
| **用完清理**         | 測試產生的臨時檔案應主動刪除                                                                      |
| **集中管理**         | 測試檔案集中在 `test/` 目錄                                                                       |
| **確認啟動**         | 執行操作前讓使用者確認（編譯除外）；如需自行開啟，應先聲明告知（顯示故障碼/錯誤信息則可直接顯示） |
| **編譯優先現有工具** | 不要自己寫新的編譯腳本，使用者環境可能缺少依賴，浪費時間排查（**絕對強制**）                      |
| **不修改現有腳本**   | 不要修改測試腳本的中文顯示；除非使用者明確要求幫忙修改                                            |
| **避免過度主動**     | 不要主動去啟動或修改代碼；修改原代碼後無法啟動是常見問題，應先確認使用者需求                      |
| **區分意圖**         | 使用者告知啟動方式 ≠ 要你幫忙啟動；只需確認理解方式，無需主動執行                                 |

### 執行測試命令

```bash
# 用戶指定位置後，在指定目錄執行
cd <用戶指定的路徑>
bun test

# 錯誤：在根目錄執行（禁止）
bun test  # 不要這樣做！
```

### 範例：Lin880（天堂 880）專案

| 項目   | 值                              |
| ------ | ------------------------------- |
| 名稱   | LinServer880-Dist               |
| 路徑   | `D:\880\LinServer880-Dist-main` |
| Java   | JDK 21                          |
| 資料庫 | MariaDB 10.x / MySQL            |

**編譯規範**：

- 路徑：`D:\880\LinServer880-Dist-main`
- 動作：編譯原始碼後塞回免打包模式
- 禁止：幫用戶啟動
- 結果：需查看時告知用戶自行開啟

```bash
# 免打包模式測試（用戶指定路徑）
D:\880\LinServer880-Dist-main\LinServer880-Dist\開發免打包模式.bat
```

---

## 記憶系統規範 (2026-04-22 更新)

### 單一記憶源原則

- **只能使用** `memory-lancedb-pro` 作為記憶系統
- **禁止使用** 舊的 `memory.ts` 和 `memory-pro.ts`（已刪除）
- ⚠️ **數據位置已更換**：`projects/.opencode/memory/lancedb-pro`（D槽專案目錄）
- **禁止** 使用舊系統碟路徑 `~/.openclaw/memory/lancedb-pro`

### 記憶工具 (14個)

| 工具                  | 功能       |
| --------------------- | ---------- |
| `memory_recall`       | 檢索記憶   |
| `memory_store`        | 儲存記憶   |
| `memory_forget`       | 刪除記憶   |
| `memory_update`       | 更新記憶   |
| `memory_stats`        | 統計       |
| `memory_list`         | 列表       |
| `memory_promote`      | 提升優先級 |
| `memory_archive`      | 歸檔       |
| `memory_compact`      | 壓縮       |
| `memory_explain_rank` | 排名解釋   |
| `memory_debug`        | 調試       |

### 決策原則

- **原則**: 單一記憶源原則
- **觸發**: 當存在多個功能重複的插件時
- **行動**: 保留最完整/原作者的版本，刪除重複

### 更新紀錄

- 2026-04-22: 整合為單一記憶系統，刪除 memory.ts、memory-pro.ts

### 相關文檔

- 技能文檔：`.opencode/skill/memory-lancedb-pro/SKILL.md`
- 經驗總結：`.opencode/skill/lesson/memory-restructuring-complete.md`
- 維基索引：`.opencode/skill/lesson/memory-wiki-index.md`

---

## ⚠️ 追蹤紀律（強制）— 禁止斷追蹤

> **上次教訓**：2026-06-14 ~ 2026-07-19 有 37 天無紀錄，導致不知改過什麼。

### 強制規則

```
修改完成後 → 必須執行以下兩項（缺一不可）：

1. 更新 docs/SYSTEM-CHANGELOG.md（在對應模組表格新增一行）
2. 建立 lesson 檔案（projects/.opencode/skill/lesson/YYYY-MM-DD-HHmm-slug.md）
```

### 簡化記錄模板

**lesson 檔案**（複製貼上即可）：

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

**SYSTEM-CHANGELOG.md**（一行即可）：

```markdown
| 日期 | 簡述 | lesson 檔名 |
```

### 觸發時機

| 時機 | 動作 |
|------|------|
| 修完 bug | ✅ 必須記錄 |
| 新增功能 | ✅ 必須記錄 |
| 重構/優化 | ✅ 必須記錄 |
| 純語法修正 | ⚠️ 可跳過（但建議記錄） |
| 查詢/觀看 | ❌ 不需記錄 |

---

# opencode database guide

## Database

- **Schema**: Drizzle schema lives in `src/**/*.sql.ts`.
- **Naming**: tables and columns use snake*case; join columns are `<entity>_id`; indexes are `<table>*<column>\_idx`.
- **Migrations**: generated by Drizzle Kit using `drizzle.config.ts` (schema: `./src/**/*.sql.ts`, output: `./migration`).
- **Command**: `bun run db generate --name <slug>`.
- **Output**: creates `migration/<timestamp>_<slug>/migration.sql` and `snapshot.json`.
- **Tests**: migration tests should read the per-folder layout (no `_journal.json`).

# opencode Effect rules

Use these rules when writing or migrating Effect code.

See `specs/effect-migration.md` for the compact pattern reference and examples.

## Core

- Use `Effect.gen(function* () { ... })` for composition.
- Use `Effect.fn("Domain.method")` for named/traced effects and `Effect.fnUntraced` for internal helpers.
- `Effect.fn` / `Effect.fnUntraced` accept pipeable operators as extra arguments, so avoid unnecessary outer `.pipe()` wrappers.
- Use `Effect.callback` for callback-based APIs.
- Prefer `DateTime.nowAsDate` over `new Date(yield* Clock.currentTimeMillis)` when you need a `Date`.

## Schemas and errors

- Use `Schema.Class` for multi-field data.
- Use branded schemas (`Schema.brand`) for single-value types.
- Use `Schema.TaggedErrorClass` for typed errors.
- Use `Schema.Defect` instead of `unknown` for defect-like causes.
- In `Effect.gen` / `Effect.fn`, prefer `yield* new MyError(...)` over `yield* Effect.fail(new MyError(...))` for direct early-failure branches.

## Runtime vs Instances

- Use the shared runtime for process-wide services with one lifecycle for the whole app.
- Use `src/effect/instances.ts` for per-directory or per-project services that need `InstanceContext`, per-instance state, or per-instance cleanup.
- If two open directories should not share one copy of the service, it belongs in `Instances`.
- Instance-scoped services should read context from `InstanceContext`, not `Instance.*` globals.

## Preferred Effect services

- In effectified services, prefer yielding existing Effect services over dropping down to ad hoc platform APIs.
- Prefer `FileSystem.FileSystem` instead of raw `fs/promises` for effectful file I/O.
- Prefer `ChildProcessSpawner.ChildProcessSpawner` with `ChildProcess.make(...)` instead of custom process wrappers.
- Prefer `HttpClient.HttpClient` instead of raw `fetch`.
- Prefer `Path.Path`, `Config`, `Clock`, and `DateTime` when those concerns are already inside Effect code.
- For background loops or scheduled tasks, use `Effect.repeat` or `Effect.schedule` with `Effect.forkScoped` in the layer definition.

## Instance.bind — ALS for native callbacks

`Instance.bind(fn)` captures the current Instance AsyncLocalStorage context and restores it synchronously when called.

Use it for native addon callbacks (`@parcel/watcher`, `node-pty`, native `fs.watch`, etc.) that need to call `Bus.publish`, `Instance.state()`, or anything that reads `Instance.directory`.

You do not need it for `setTimeout`, `Promise.then`, `EventEmitter.on`, or Effect fibers.

```typescript
const cb = Instance.bind((err, evts) => {
  Bus.publish(MyEvent, { ... })
})
nativeAddon.subscribe(dir, cb)
```
