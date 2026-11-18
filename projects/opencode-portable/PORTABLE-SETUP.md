# 攜帶版設定

千問代理專用攜帶版 opencode 的安裝、設定與啟動指南。

本文中的 `<portable>` 代表 repo 內的 `projects/opencode-portable` 目錄。

---

## 確認用途

這是千問代理（qwen2api）專用的 opencode 客戶端。

與全域 `~/.config/opencode`、`~/.local/share/opencode` 完全隔離，目的在於版本與設定分流，避免千問模型與通用 opencode 混淆。

版本號顯示 `local`，不同於全域的 1.19.x。

真實執行版本以 `./opencode-portable.sh --version` 為準。

---

## 檢查前置需求

先確認 `bun` 可用：

```bash
bun --version
```

qwen2api proxy 需在 `127.0.0.1:3456` 與/或 `127.0.0.1:3000` 運行。

API 金鑰透過環境變數提供，勿寫入任何檔案：

```bash
export OPENCODE_PROXY_KEY='你的金鑰'
# 或
export QWEN2API_KEY='你的金鑰'
```

---

## 取得與安裝

從個人 repo 的 `dev` 分支取得：

```bash
git clone -b dev https://github.com/lanew197894fun-cmd/opencode-manager
cd opencode-manager/projects/opencode-portable
```

`node_modules` 未進版控，需依 `bun.lock` 安裝依賴：

```bash
bun install
```

---

## 調整設定

設定檔為 `.opencode/opencode.jsonc`，宣告兩個千問專用 provider，皆使用 npm 套件 `@ai-sdk/openai-compatible`。

| provider     | baseURL                  | 模型                                                          |
| ------------ | ------------------------ | ------------------------------------------------------------- |
| `qwen-proxy` | `http://127.0.0.1:3456/v1` | `qwen3.6-plus`                                              |
| `qwen`       | `http://127.0.0.1:3000/v1` | `qwen3.8-omni-flash`、`qwen3.7-plus`、`qwen3.7-plus-thinking` |

所有模型皆設 `limit.context = 16000`、`output = 8192`。

`limit.context=16000` 貼近 chat-proxy 實際上限，讓 opencode 在 7808 token（`16000-8192`）提前 compaction，避免一路送到 68K 被 proxy 砍斷造成失憶；此值與全域設定一致。

`autoupdate: false` 是因為跑原始碼時版本號為 `local`，與線上版不符會誤報「版本更新」，故關閉背景更新提示（sh 與 bun dev 皆生效）。

金鑰請走環境變數，不要寫進此檔。

---

## 啟動與驗證

進入 TUI：

```bash
cd <portable>
./opencode-portable.sh
```

列出可用模型，預期出現 `qwen3.8-omni-flash`、`qwen3.7-plus`、`qwen3.7-plus-thinking`：

```bash
./opencode-portable.sh models
```

執行唯讀健檢：

```bash
./opencode-portable-doctor.sh
```

啟動器會做以下事：

- `XDG_CONFIG_HOME/DATA_HOME/CACHE_HOME/STATE_HOME` 指向 `<portable>/.opencode/xdg/`
- `OPENCODE_CONFIG_DIR=<portable>/.opencode`、`OPENCODE_DISABLE_PROJECT_CONFIG=1`（只讀自己的設定，不往上找、不讀全域）
- `OPENCODE_DISABLE_AUTOUPDATE=1`（關閉更新檢查）
- 注入 `--define OPENCODE_VERSION='"1.19.3"'`、`--define OPENCODE_CHANNEL='"stable"'`
- 執行 `bun run --cwd packages/opencode --conditions=browser src/index.ts`

doctor 預期輸出以 `=== opencode-portable doctor ===` 開頭，依次檢查五個面向：啟動器與設定檔、模型設定、代理連線（`/v1/models`）、模型可用性（chat 探測 port 3456）、XDG 隔離目錄。

結果以 `[OK]`、`[WARN]`、`[FAIL]`、`[INFO]` 標示，並以 `=== 結束（唯讀，未修改任何檔案）===` 收尾。

---

## 驗證隔離

四個 XDG 變數全部指向 `<portable>/.opencode/xdg/`：

- `XDG_CONFIG_HOME` → `xdg/config`
- `XDG_DATA_HOME` → `xdg/data`
- `XDG_CACHE_HOME` → `xdg/cache`
- `XDG_STATE_HOME` → `xdg/state`

資料庫落在 `<portable>/.opencode/xdg/data/opencode/opencode-dev.db`。

實測（`./opencode-portable.sh models`）全域 `~/.local/share/opencode/opencode-local.db` 的 mtime 不變（03:06 → 03:12 仍為 03:06）。

---

## 排除故障

**403「額度用盡 / 免費額度已用盡」**：opencode.ai 官方 server 以 User-Agent 版本判定 free tier 資格，需 ≥ 1.18.0；跑原始碼預設 `VERSION=local` 會被擋。啟動器已注入 `OPENCODE_VERSION=1.19.3` 與 channel `stable`。

**401**：金鑰問題。3456 需 `Authorization: Bearer <你的金鑰>`，請檢查 `OPENCODE_PROXY_KEY` 或 `QWEN2API_KEY`；無 key 回 401 屬預期，非故障。

**`upstream_waf_challenge`**：上游 IP 級風控（`retry_after_seconds:30`）或「上游繁忙」，屬短暫狀態、非客戶端設定問題，稍後重試即可。doctor 會標為 `[WARN]` 而非 `[FAIL]`。

---

## 對應模型

`qwen3.7-plus` 是代理商回報的真實模型，3456 與 3000 皆可用，推薦選此。

`qwen3.8-omni-flash` 兩端口皆可用，代理商雖未在 `/v1/models` 列出，仍可呼叫。

`qwen3.6-plus` 僅相容保留：3456 會映射為 `qwen3.8-omni-flash`，3000 回空回應，已非代理真實模型。

代理商 `/v1/models` 實際回報（3456 與 3000 相同）：`qwen3.7-plus`、`qwen3.7-plus-thinking`、`qwen3.7-plus-search`、`qwen3.7-plus-thinking-search`、`qwen3.7-plus-image`、`qwen3.7-plus-video`、`qwen3.7-plus-image-edit`。

---

## 檢視目錄結構

真正執行路徑是 `packages/opencode/src`，透過 `bun run --cwd packages/opencode --conditions=browser src/index.ts` 啟動，以取得合併的 11 月修復。

`packages/opencode/dist/` 的辨析用 binary 僅保留，不被提交（`.gitignore` 排除 `dist/`）也不在執行路徑上。

`.gitignore` 排除本機執行期與敏感資料：`.dev`、`node_modules`、`xdg`、`memory`、`DB`（`*.db`、`*.db-shm`、`*.db-wal`）、`*.log`、`*.deb`、`*.bun-build`。

放行的設定檔僅有 `.opencode/opencode.jsonc`、`package.json`、`bun.lock`、`language.json`、`env.d.ts`。
