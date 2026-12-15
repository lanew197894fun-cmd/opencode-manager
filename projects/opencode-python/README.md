# opencode-python

`opencode-portable`（TS/Bun 版）的 Python 便攜版本：隔離 XDG/設定，專用於 qwen2api 代理。Python 主程式與核心工具皆為純 Python，**執行不需要 Bun、也不需要 Node**。

插件橋接預設關閉（`OPENCODE_PYTHON_ENABLE_TS_PLUGINS=1` 才啟用），僅在需要載入既有插件時才需要 JS 執行器：

- `.js`／`.mjs` 插件：優先使用 Node.js；若未安裝 Node.js 但有 Bun，可由 Bun 執行。
- `.ts`／`.mts`／`.cts` 插件：需 Bun（Node 無法直接執行）。
- 插件依賴（`node_modules`）只在啟用插件時才需要，主流程不讀取。

## 快速開始

```bash
cd /home/reamaster/opencode-manager/projects/opencode-python
./opencode-python.sh models
./opencode-python.sh doctor
./opencode-python.sh chat "你好"
```

## 隔離

- `XDG_*` 全指向 `./.opencode/xdg/*`
- `OPENCODE_CONFIG_DIR=./.opencode`
- `OPENCODE_DISABLE_PROJECT_CONFIG=1`、`OPENCODE_DISABLE_AUTOUPDATE=1`

不讀寫全域 `~/.config/opencode`；不寫入全域資料。金鑰解析順序：環境變數 → `.opencode/.env` → 唯讀 fallback `~/.local/share/opencode/auth.json`（TS 版 `opencode` 登入產生；可用 `OPENCODE_AUTH_PATH` 指定其他路徑）。

## 設定

- 設定檔：`.opencode/opencode.jsonc`（與 portable 同結構子集）
- 設定來源順序（後者覆蓋前者，物件深合併）：
  1. `.opencode/opencode.jsonc`
  2. `OPENCODE_CONFIG=/path/to/extra.jsonc`
  3. `OPENCODE_CONFIG_CONTENT='{"model":"qwen-proxy/qwen3.7-plus"}'`
- `disabled_providers`：列在其中的 provider 不會載入模型
- `permission`：套用於寫入類工具（`write`／`edit`／`knowledge_save`／`lesson_save`／`conversation_save`／`error_log`）與 `bash`。語義：
  - 字串規則 `"deny"`／`"allow"`／`"ask"`，或 `{"*": "ask"}` 全域設定
  - 物件規則依 glob 比對（`bash` 比命令、檔案工具比路徑），先命中者勝；例：`{"bash": {"git *": "allow", "rm *": "deny"}}`
  - `write` 會沿用 `edit` 規則（別名）；鍵與 `*` 皆無規則時沿用預設行為（`bash` 互動確認、其餘直接執行），不改變既有流程
  - `deny` 直接回錯誤給模型；`ask` 於 TTY 互動確認，非 TTY 一律拒絕
- 金鑰：私人檔案 `.opencode/.env`（已加入 `.gitignore`，權限 600）；支援 `OPENCODE_PROXY_KEY`、`QWEN2API_KEY`、`OPENCODE_API_KEY`、`OPENCODE_ZEN_API_KEY`
- 可先複製範本：`cp .opencode/.env.example .opencode/.env && chmod 600 .opencode/.env`
- 優先序：shell 環境變數 > `.opencode/.env` > `~/.local/share/opencode/auth.json`（唯讀 fallback）。`opencode.jsonc` 的 `apiKey` 欄位不會用來載入金鑰，請勿把秘密寫入 JSON 設定或程式碼

有 TS 版登入紀錄時可直接沿用；沒有時再編輯 `.opencode/.env`。`doctor` 會標示缺少金鑰的模型；不會印出金鑰內容。

### 設定檢查與初始化

```bash
./opencode-python.sh config                  # 人類可讀摘要（來源、模型、金鑰有無）
./opencode-python.sh config --json           # 機器可讀完整摘要
./opencode-python.sh config --validate       # 離線結構檢查（JSONC、baseURL、permission、金鑰）
./opencode-python.sh config --init           # 設定檔不存在時建立預設範本（不覆蓋）
```

`config --validate` 只做離線檢查，不發出網路請求；有 ERROR 時退出碼為 1。

## 知識庫（共用）

知識庫定義與索引格式沿用安全區 `projects/.opencode`（`knowledge/`、`skill/lesson/`、`wiki/`、`wiki-index.json`、`CHANGELOG.md`），以 Python 標準庫實作，**不需要 Bun／Node／node_modules**。根目錄可用 `OPENCODE_KNOWLEDGE_DIR` 覆寫。

```bash
./opencode-python.sh knowledge                      # 顯示知識根與索引狀態
./opencode-python.sh knowledge search 代理 金鑰      # 多詞為 AND
./opencode-python.sh knowledge list --project 系統 --limit 5
./opencode-python.sh knowledge read opencode-python --max-chars 800
./opencode-python.sh knowledge save --title "標題" --type wiki \
  --category 03-問題修復 --project 系統 --tags a,b --file 內容.md
./opencode-python.sh knowledge changelog "變更說明"   # 於今日 Fixed 追加一行
```

- 寫入採追加式：`wiki-index.json` 只 append entry／links／projectRefs；檔案或 id 已存在時直接報錯，不覆蓋。
- 索引與既有 JS 工具互通：Python 寫出的條目可被 `wiki-indexer search`／`knowledge-query --search` 讀到（已實測）。
- chat 內建工具（知識）：`knowledge_search`、`knowledge_ask`、`knowledge_related`、`knowledge_list`、`knowledge_read`、`knowledge_save`、`knowledge_evaluate`、`knowledge_dedup`、`lesson_save`、`lesson_check`、`fix_evaluate`。
- 品質工具：`evaluate knowledge`（0-100 分／星等）、`evaluate dedup`（標題相似度，預設 dry-run，lesson↔wiki 同標題不視為重複）、`evaluate fix`（修復頁四段檢查）。
- 尚未移植：`chat.message`／`session.idle` 自動召回與自動摘要 hooks（Python 版無對應生命週期）。

## 對話與錯誤紀錄（JSONL）

與知識庫同根（`OPENCODE_KNOWLEDGE_DIR` 可覆寫；`OPENCODE_CONVERSATION_DIR`／`OPENCODE_ERROR_DIR` 可各自指定）：

```bash
./opencode-python.sh conversation save --project 系統 --role user --file 訊息.txt
./opencode-python.sh conversation search chat_id 斷點 --project 系統 --days 7
./opencode-python.sh conversation read --limit 5
./opencode-python.sh conversation list
./opencode-python.sh session list --format table
./opencode-python.sh session read 系統 --limit 10
./opencode-python.sh session export 系統 --limit 50 > session.json
./opencode-python.sh session delete 系統
./opencode-python.sh error log "代理未啟動" --command "curl 127.0.0.1:3456" --result "refused"
./opencode-python.sh error list --since 2026-12-01
./opencode-python.sh lesson check
```

- 檔案位置：`conversations/<專案>.jsonl`、`errors/errors.jsonl`；追加式寫入，壞行自動跳過。
- `chat`／`repl` 每輪自動記錄 user／assistant（`OPENCODE_PYTHON_REPL_LOG=0` 可關閉；`OPENCODE_CONVERSATION_PROJECT` 指定專案；`OPENCODE_CONVERSATION_DAYS` 限制載入範圍）。
- `repl` 開場會注入最近 5 筆對話摘要到 system prompt，接續前次脈絡。

## 指令

- `models`：列出本機設定模型（標示 default/last）
- `model [id]`：顯示目前模型來源，或切換並記住模型
- `icons [key]`：AI 情境圖示對應（工作情境／插件／工具／工具前綴，本地查表；省略 key 列出全部）
- `doctor`：檢查設定結構與代理端點（`/v1/models`、`/v1/chat/completions` 簡測）
- `chat <訊息>`：送單次對話到選定模型
- `config`：顯示解析後設定摘要（`--json`／`--validate`／`--init`）
- `knowledge`：共用知識庫（`search`／`ask`／`related`／`list`／`read`／`save`／`changelog`）
- `conversation`：對話紀錄（`save`／`search`／`read`／`list`）
- `session`：對話 session 管理（`list`／`read`／`delete`／`export`）
- `error`：錯誤紀錄（`log`／`list`）
- `lesson`：`check` 檢查 lesson 的 `[環境]`／預防／相關段落
- `evaluate`：`knowledge` 評分／`dedup` 相似度／`fix` 修復頁四段

repl 內建本地指令：`/help`、`/models`、`/model <id>`、`/icon <情境>`、`/icons`、`/skin`、`/skin list`、`/skin <名稱>`、`/skin reload`、`/exit`。

## 啟動介面與皮膚

進入 `repl` 時（TTY）會先印出啟動畫面：ASCII logo、模型、工作區、知識庫、目前皮膚與工具圖示，以及常用指令。非 TTY 或 `--no-banner` 時改印單行摘要，避免污染管線。`chat` 不印啟動畫面。

```bash
./opencode-python.sh repl                       # 預設皮膚
./opencode-python.sh repl --no-banner           # 不印啟動畫面
./opencode-python.sh repl --model qwen-proxy/qwen3.7-plus
```

內建皮膚：`default`（青藍）、`mono`（灰階）、`slate`（冷藍）、`ares`（紅銅）。切換方式：

- repl 內：`/skin list` 看清單、`/skin ares` 切換並重印啟動畫面、`/skin reload` 重讀 `skin.json`
- 環境變數：`OPENCODE_PYTHON_SKIN_NAME=slate`
- 自訂皮膚檔：`./.opencode/skins/<名稱>.json`（與內建同名時優先使用檔案）

皮膚欄位在原有 `prompt_symbol`／`tool_prefix`／`working`／`thinking`／`tool_emojis` 之外，新增：

- `colors`：`banner_border`／`banner_title`／`banner_accent`／`banner_dim`／`banner_text`／`ui_accent`／`ui_label`／`ui_ok`／`ui_error`／`ui_warn`／`prompt`（`#rrggbb`，以 24-bit ANSI 上色；`NO_COLOR` 自動停用）
- `spinner`：`waiting_faces`、`thinking_faces`、`thinking_verbs`、`wings`（左右翅膀成對）
- `branding`：`agent_name`／`welcome`／`goodbye`／`response_label`／`help_header`／`prompt_symbol`
- `banner_logo`／`banner_hero`：覆寫 ASCII logo 或附加主視覺文字

工具圖示為單一來源：`opencode_python/registry.py` 的 `TOOL_EMOJIS`；解析順序為皮膚 `tool_emojis` → registry → 工具前綴 → 預設 `📦`。

## 執行回饋與思考顯示

- 等待模型時顯示工作指示器（TTY 才啟用，非 TTY 不輸出，避免污染管線）；臉譜、思考動詞與翅膀由皮膚決定；工具執行前先清除指示行。
- 模型回傳 `reasoning_content`／`reasoning`／`reasoning_details` 時，以皮膚的思考圖示與動詞顯示（預設 `🧠 思考`），不混入答案本文。
- `chat` 與 `repl` 共用同一套回饋。

## skin（顯示覆寫）

可用內建名稱或 `.opencode/skin.json`（`OPENCODE_PYTHON_SKIN` 可指定其他路徑；`OPENCODE_PYTHON_SKIN_NAME` 指定內建或 `skins/<名稱>.json`）：

```json
{
  "name": "my-skin",
  "description": "自訂皮膚",
  "prompt_symbol": "> ",
  "tool_prefix": "┊",
  "working": "⏳",
  "thinking": "🧠",
  "tool_emojis": { "read": "📕", "bash": "🐚" },
  "colors": { "banner_border": "#38bdf8", "banner_title": "#5ee7ff" },
  "spinner": {
    "waiting_faces": ["⠋", "⠙", "⠹"],
    "thinking_faces": ["🧠", "💭"],
    "thinking_verbs": ["思考中", "分析中"],
    "wings": [["⟪", "⟫"]]
  },
  "branding": {
    "agent_name": "My Agent",
    "welcome": "輸入訊息開始對話。",
    "goodbye": "再見。",
    "response_label": " My Agent ",
    "help_header": "可用指令",
    "prompt_symbol": "> "
  }
}
```

缺檔或 JSON 壞掉時回預設值，不中斷執行；repl 內 `/skin reload` 重新載入。
