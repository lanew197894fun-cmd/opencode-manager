# System Architecture

## 專案結構

- `packages/opencode/` — opencode 主套件（TypeScript, Effect, Drizzle）
- `packages/app/` — 應用層
- `packages/sdk/` — SDK

## 核心依賴

- **Effect** — 函數式程式設計、錯誤處理、依賴注入
- **Zod** — Schema 驗證
- **Drizzle ORM** — 資料庫操作
- **@ai-sdk/provider** — AI Provider 抽象層

## 變更紀錄

| 日期       | 變更內容                             | 說明                                                                                                                                        |
| ---------- | ------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------- |
| 2026-07-07 | fix: zod `reason` validation error   | `StepFinishPart.reason` 改為 `.default("stop")`，`processor.ts` 加上 `?? "stop"` fallback，防止 provider 未提供 finishReason 時觸發驗證錯誤 |
| 2026-07-07 | fix: qwen2api-plugin circuit breaker | 啟動 qwen2api 服務（port 3000），清除斷路器連續失敗累積                                                                                     |
| 2026-10-21 | fix: 壓縮後噴滯留訊息（403 後備順序） | `session/compaction.ts` 確定性後備（403/context_overflow localFallback）提前至「建立 continue 使用者訊息」之前，以 `fellBack` 決定 `result`，消除 `prompt.ts:332`「No user message found」throw 與 session 停滯；typecheck 0、compaction test 28 pass；紀錄見 `projects/.opencode/skill/lesson/2026-10-21-0530-compaction-fallback-before-continue.md` |

## 變更範圍

- `packages/opencode/src/session/message-v2.ts` — `StepFinishPart.reason` 加上 `.default("stop")`
- `packages/opencode/src/session/processor.ts` — `reason: value.finishReason` 加上 `?? "stop"` fallback

## 外部依賴

- `projects/independent/qwen2api-dev/qwen2api/` — qwen2api 服務（port 3000）

最後更新: 2026-07-07
