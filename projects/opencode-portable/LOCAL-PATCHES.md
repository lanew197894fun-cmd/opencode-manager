# 本地修改追蹤（projects/system）

> 記錄所有**尚未提交到上游**的本地 patch，方便日後升級時重新套用或驗證。

---

## PATCH-001：補 User-Agent，修 free tier 403

| 項目     | 內容                                                           |
| -------- | -------------------------------------------------------------- |
| 日期     | 2026-10-17                                                     |
| 狀態     | ✅ 已驗證                                                      |
| lesson   | `2026-10-17-2249-bun-dev-free-tier-fix.md`                     |
| 影響範圍 | 僅 `bun dev`（dev build），已安裝版與 `bun build` 產物不受影響 |

### 症狀

`bun dev` 可啟動（TUI 與 `run` 皆可），但一發訊息就報：
`OpenCode's free tier can only be used from within OpenCode.`（HTTP 403 `FreeTierError`）
已安裝版 v1.19.3 同一模型正常。

### 根因（兩處）

1. **`src/session/llm.ts`** — opencode provider 分支只送 `x-opencode-*`，**漏了 `User-Agent`**。
   非 opencode 分支才有。實際送出 `ai-sdk/openai-compatible/0.1.0 ...` → 伺服端判定非官方客戶端。
2. **`src/installation/meta.ts`** — `VERSION` 讀 build-time `define` 的 `OPENCODE_VERSION`，
   dev 未注入 → fallback 為字串 `"local"`。

### 伺服端驗證規則（實測）

User-Agent 必須 `opencode/` 前綴 **且** 版本 ≥ 1.18.0：

| User-Agent                                        | 結果                |
| ------------------------------------------------- | ------------------- |
| `ai-sdk/openai-compatible/0.1.0 ...`              | 403 FreeTierError   |
| `opencode/local`                                  | 403 FreeTierError   |
| `opencode/1.3.2` / `1.10.0` / `1.15.0` / `1.17.0` | 426 UpgradeRequired |
| `opencode/1.18.0` / `1.19.3` / `999.999.999`      | 200                 |

**不需要**：真 access token（`Bearer public` 即可）、`x-opencode-org-id`、`x-opencode-session-id`

### 改動

**檔案 1**：`projects/system/packages/opencode/src/session/llm.ts`

```diff
         headers: {
           ...(input.model.providerID.startsWith("opencode")
             ? {
+                // opencode.ai 以 User-Agent 前綴判定 free tier 資格，缺少 `opencode/` 會回 403 FreeTierError
+                "User-Agent": `opencode/${Installation.VERSION}`,
                 "x-opencode-project": Instance.project.id,
                 "x-opencode-session": input.sessionID,
                 "x-opencode-request": input.user.id,
                 "x-opencode-client": Flag.OPENCODE_CLIENT,
+                "x-opencode-session-id": input.sessionID,
               }
             : {
                 "User-Agent": `opencode/${Installation.VERSION}`,
```

**檔案 2**：`projects/system/package.json`

```diff
-    "dev": "bun run --cwd packages/opencode --conditions=browser src/index.ts",
+    "dev": "bun run --cwd packages/opencode --define OPENCODE_VERSION='\"1.19.3\"' --define OPENCODE_CHANNEL='\"stable\"' --conditions=browser src/index.ts",
```

### 驗證指令

```bash
cd projects/system
bun dev run --model opencode/space-bunny-free "回覆OK"   # → OK
bun typecheck                                             # 需在 packages/opencode 內，session/llm.ts 0 錯誤
```

### 升級上游時注意

- 上游 v1.18.0+ 已自帶此邏輯，升級後本 patch **應移除**避免重複
- 若上游版本 ≥ 1.18.0 但 free tier 仍 403，檢查 `llm.ts` opencode 分支是否仍缺 `User-Agent`
- `package.json` 的 `--define` 版本號需與實際升級後的版本對齊（目前對齊已安裝版 1.19.3）

---

## PATCH-002：LanguageModelV2 型別斷言（同檔案既有改動）

| 項目 | 內容                                                                    |
| ---- | ----------------------------------------------------------------------- |
| 狀態 | 未獨立驗證（隨 TUI 重構批次一起）                                       |
| 說明 | `llm.ts` 隨 `ai` 套件升級需要 `model: language as LanguageModelV2` 斷言 |

```diff
         model: wrapLanguageModel({
-          model: language,
+          model: language as LanguageModelV2,
```

---

## 驗證紀錄

| 日期       | 指令                                                     | 結果                                                  |
| ---------- | -------------------------------------------------------- | ----------------------------------------------------- |
| 2026-10-17 | `bun dev run --model opencode/space-bunny-free "回覆OK"` | `OK`                                                  |
| 2026-10-17 | `bun dev`（偽 TTY `script -qec`）                        | 正常渲染，0 error                                     |
| 2026-10-17 | `bun typecheck`（packages/opencode）                     | `session/llm.ts` 0 錯誤（其他 49 個為既有未提交檔案） |

---

## PATCH-003：修復「上下文 % 不下降 + 無限壓縮」三項根本原因

| 項目     | 內容                                                                                                                                   |
| -------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| 日期     | 2026-11-17                                                                                                                             |
| 狀態     | ✅ 測試通過（compaction 26/26、metrics 5/5）                                                                                           |
| 備份基準 | `/home/reamaster/下載/opencode-portable`（未修改原始發行版）                                                                           |
| 症狀     | 與千問模型對話時 % 不下降、每 1~2 則訊息就觸發一次 compression，context 卡在 5~6 萬反覆壓縮                                            |
| 根因     | `max_tokens=100000` 被 `limit.input` 下壓到 5.7 萬；摘要訊息的 token 被算進 %；`MAX_COMPACTION_RETRIES` 定義了卻沒用，無法攔截無限壓縮 |

### 改動 1 — `packages/opencode/src/session/compaction.ts` (`isOverflow`)

`max_tokens` 改為**絕對閾值**，不再被 `limit.input` 下壓：

```diff
-    const usable = input.model.limit.input
-      ? input.model.limit.input - reserved
-      : context - ProviderTransform.maxOutputTokens(input.model)
-    return count >= usable
+    const usable = input.model.limit.input
+      ? Math.min(input.model.limit.input, context) - reserved
+      : context - modelMaxOutput
+
+    const maxTokens = config.compaction?.max_tokens
+    const threshold = maxTokens ? Math.min(maxTokens, context - reserved) : usable
+    return count >= threshold
```

效果：`min(100000, 292000)=100000`，讓 10 萬設定真正生效；不再卡在 `limit.input - reserved ≈ 5.7 萬`。

### 改動 2 — `packages/opencode/src/session/prompt.ts`（連續壓縮斷路器）

`MAX_COMPACTION_RETRIES` 正式啟用：在 `prompt()` 迴圈以 `autoCompactionCount` 計數，連續自動壓縮達上限即停並回報錯誤，避免無限迴圈。每輪使用者任務開始時歸零。

```diff
     let step = 0
+    let autoCompactionCount = 0
...
       if (lastFinished && lastFinished.summary !== true && isOverflow(...)) {
+        if (autoCompactionCount >= SessionCompaction.MAX_COMPACTION_RETRIES) {
+          Bus.publish(Session.Event.Error, { ... "Auto-compaction triggered N times without reducing context..." })
+          break
+        }
+        autoCompactionCount++
         await SessionCompaction.create({ ... auto: true })
         continue
       }
```

### 改動 3 — `packages/app/src/components/session/session-context-metrics.ts`（% 計算）

略過 `summary: true` 的壓縮摘要訊息（它回報的是壓縮**前**的完整 context token，導致 % 居高不下）：

```diff
 const lastAssistantWithTokens = (messages: Message[]) => {
   for (let i = messages.length - 1; i >= 0; i--) {
     const msg = messages[i]
     if (msg.role !== "assistant") continue
+    if (msg.summary) continue
     if (tokenTotal(msg) <= 0) continue
     return msg
   }
 }
```

### 新增回歸測試

- `test/session/compaction.test.ts`：`max_tokens` 為絕對閾值（不被 `limit.input` 下壓）、達 10 萬即觸發
- `packages/app/.../session-context-metrics.test.ts`：壓縮摘要訊息不計入 %，壓縮後 % 真正下降

### 驗證指令

```bash
cd packages/opencode
env -u OPENCODE_CONFIG_DIR -u OPENCODE_DISABLE_PROJECT_CONFIG bun test test/session/compaction.test.ts   # 26 pass
cd ../app
bun test src/components/session/session-context-metrics.test.ts   # 5 pass
```

> 註：測試需 unset 工作階段的 `OPENCODE_CONFIG_DIR` / `OPENCODE_DISABLE_PROJECT_CONFIG`，否則真實全域 `.opencode/opencode.jsonc`（`max_tokens=100000`）會滲入測試。

### 升級上游時注意

- 上游若已让 `max_tokens` 成為絕對閾值、且 % 計算已排除 summary，本 patch 可移除
- 斷路器上限 `MAX_COMPACTION_RETRIES = 3` 可依需求調整

---

## 相關文件

- `docs/SYSTEM-CHANGELOG.md` — 全域變更時間線
- `.opencode/skill/lesson/` — 詳細經驗紀錄
- `.opencode/wiki-index.json` — 知識索引
