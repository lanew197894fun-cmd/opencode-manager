# opencode-portable — 千問代理專用辨析版本客戶端

本目錄是**千問代理（qwen2api）專用**的 opencode 客戶端，與全域 `~/.config/opencode`、`~/.local/share/opencode` 完全隔離。目的：版本與設定分流，避免千問模型與通用 opencode 混淆。

## 啟動

```bash
cd /home/reamaster/opencode-manager/projects/opencode-portable
./opencode-portable.sh            # 進入 TUI
./opencode-portable.sh models     # 列出可用模型
```

啟動器（`opencode-portable.sh`）做的事：

1. `XDG_CONFIG_HOME/DATA_HOME/CACHE_HOME/STATE_HOME` 全部指向 `<portable>/.opencode/xdg/`
2. `OPENCODE_CONFIG_DIR=<portable>/.opencode`，`OPENCODE_DISABLE_PROJECT_CONFIG=1`（只讀自己的設定，不往上找、不讀全域）
3. 直接跑 portable 原始碼（`bun run --cwd packages/opencode --conditions=browser src/index.ts`），以取得已合併的 11 月修復。版本號顯示 `local`（**不同於**全域 1.19.x）。辨析用 dist binary 仍保留於 `packages/opencode/dist/` 但**不在執行路徑上**。

## 設定

`.opencode/opencode.jsonc` 宣告千問專用 provider：

| provider     | baseURL             | 模型                                                          | limit.context / output |
| ------------ | ------------------- | ------------------------------------------------------------- | ---------------------- |
| `qwen-proxy` | `127.0.0.1:3456/v1` | `qwen3.6-plus`                                                | 16000 / 8192           |
| `qwen`       | `127.0.0.1:3000/v1` | `qwen3.7-plus`、`qwen3.7-plus-thinking`、`qwen3.8-omni-flash` | 16000 / 8192           |

`limit.context=16000` 貼近 chat-proxy 實際上限，讓 opencode 在 7808 token（`16000-8192`）提前 compaction，避免一路送到 68K 被 proxy 砍断造成失憶。與全域 `~/.config/opencode/opencode.jsonc` 保持一致。

## 隔離驗證（2026-11-17 實測）

- `./opencode-portable.sh models` 正確列出三個千問模型
- migration 寫入 `<portable>/.opencode/xdg/data/opencode/opencode-dev.db`
- 全域 `~/.local/share/opencode/opencode-local.db` mtime 未變（03:06 → 03:12 仍 03:06）

## 模型對應現況（2026-11-17 實測）

代理商 `/v1/models` 實際回報（3456 與 3000 相同）：`qwen3.7-plus`、`qwen3.7-plus-thinking`、`qwen3.7-plus-search`、`qwen3.7-plus-thinking-search`、`qwen3.7-plus-image`、`qwen3.7-plus-video`、`qwen3.7-plus-image-edit`。

| 客戶端設定 ID        | 3456                        | 3000   | 備註                           |
| -------------------- | --------------------------- | ------ | ------------------------------ |
| `qwen3.6-plus`       | 映射為 `qwen3.8-omni-flash` | 空回應 | 已非代理真實模型，僅相容保留   |
| `qwen3.8-omni-flash` | OK                          | OK     | 代理未在 models 列出，但可呼叫 |
| `qwen3.7-plus`       | OK                          | OK     | 代理真實模型，推薦選此         |

> 3456 需 `Authorization: Bearer <你的金鑰>`，無 key 回 401（非故障）。金鑰請透過環境變數 `OPENCODE_PROXY_KEY`（或 `QWEN2API_KEY`）提供，勿寫入檔案。
>
> 代理偶發 `upstream_waf_challenge`（IP 級風控，`retry_after_seconds:30`）或 `上游繁忙`，屬上游短暫狀態、非客戶端設定問題，稍後重試即可。`./opencode-portable-doctor.sh` 會正確標示為 `[WARN]` 而非 `[FAIL]`。

## 注意

- `packages/opencode/package.json` 的 `version: 1.3.2`、`randomField`、假 scripts 為辨析標記，**请勿清理**（刻意保留以區別全域版本）。
- 真實執行檔版本以 `./opencode-portable.sh --version` 為準（跑原始碼顯示 `local`）。
