# 架構插件提交指南

---

## 倉庫架構：independent（獨立架構）

### 目錄結構

```
projects/
├── .opencode/                        # 全域 opencode 設定（可跨裝置同步）
│   ├── opencode.json                 # 主要配置
│   ├── plugins/
│   │   ├── silence-clipboard/        # 靜音剪貼簿插件
│   │   └── model-router/             # 模型路由插件
│   └── skill/                        # 技能目錄
│
├── system/                           # 核心系統（opencode 本體）
│   └── packages/opencode/            # 主程式 + plugin 載入器
│
└── independent/                      # ★ 獨立架構（獨立開發、獨立部署）
    ├── opencode.json                 # 獨立環境配置（plugin 列表）
    ├── tui.json                      # TUI 配置
    ├── qwen2api-dev                  # qwen2api 開發測試區
    ├── qwen2api-plugin/              # Qwen2API 整合插件
    ├── plugins-system/               # 插件系統目錄
    │   ├── index.ts                  # KnowledgeSystemPlugin（知識庫/教訓/錯誤/對話工具）
    │   ├── language-switcher.ts      # 語言切換插件 ★ 本次新增
    │   └── language-switcher.tsx     # （舊 TUI 版，已失效，可刪除）
    └── system-repair-plugin/         # 系統修復插件 ★ 本次優化
        ├── openclaw.plugin.json      # ★ 新增：插件元數據
        ├── src/
        │   ├── index.ts             # 插件入口（7 個修復工具）
        │   ├── paths.ts             # ★ 新增：動態路徑管理器
        │   ├── auto-setup/index.js  # ★ 搬移：自動配置
        │   ├── killswitch.ts        # ★ 更新：改用 paths.ts
        │   ├── repair-git.ts        # ★ 更新：改用 paths.ts
        │   ├── repair-deps.ts       # ★ 更新：改用 paths.ts
        │   ├── repair-misc.ts       # ★ 更新：移除死程式碼
        │   └── startup-guard.ts     # ★ 更新：改用 paths.ts
        └── config.json              # 斷路器/修復開關配置
```

### 獨立架構原則

| 原則               | 說明                                                                                           |
| ------------------ | ---------------------------------------------------------------------------------------------- |
| **原碼共用**       | 所有插件原始碼存放於 `projects/independent/`，可納入 git 版本控制                              |
| **跨裝置同步**     | 配置檔案（`opencode.json`）中的 plugin 路徑使用 `file://` 絕對路徑，各裝置需依實際掛載點調整   |
| **軟連結模擬 npm** | 插件 `node_modules/` 透過 `auto-setup/index.js` 建立軟連結指向系統套件，無需實際 npm install   |
| **儲存位置**       | 語言設定寫入 `{project}/.opencode/language.json`，隨專案目錄同步                               |
| **動態路徑解析**   | `system-repair-plugin/src/paths.ts` 使用 `os.homedir()` + `git rev-parse` 動態解析，無寫死路徑 |

### 插件載入流程

```
opencode.json
  └── "plugin": [
        "file:///projects/independent/xxx/src/index.ts", ...
      ]
        ↓
packages/opencode/src/plugin/index.ts
  ├── 內建插件直接 import（Codex/Copilot/Gitlab/Poe）
  └── 外部插件 await import("file:///...")
        ├── Set<PluginInstance> 去重
        ├── hooks = await fn(input)
        └── Bus.subscribeAll + Config hook
```

---

## 提交策略建議

由於專案為全新初始化（尚無提交），建議拆分為 **4 個提交** 以保持歷史清晰：

```
① 核心系統：plugin 載入器簡化
② system-repair-plugin：完整插件優化
③ language-switcher：語言切換插件
④ 其餘既有插件（silence-clipboard、model-router、qwen2api）
```

---

## ① 核心系統 Plugin 載入器

**範圍**：`projects/system/packages/opencode/src/plugin/index.ts`

**變更摘要**：

- 移除 npm install 路徑（`BunProc.install`）
- 移除 `DEPRECATED_PLUGIN_PACKAGES` 跳過邏輯
- 移除 `Config.waitForDependencies()` 呼叫
- 移除 `Session`、`NamedError` import
- 簡化為純 `file://` 路徑 + 內建插件載入
- 保留 `Set<PluginInstance>` 去重、Bus 事件訂閱、Config hook

**提交訊息建議**：

```
refactor(plugin): 移除 npm 安裝路徑，簡化為純 file:// 載入

- 移除 BunProc.install npm 套件安裝（目前所有插件皆使用 file://）
- 移除 DEPRECATED_PLUGIN_PACKAGES 跳過邏輯
- 移除 Config.waitForDependencies 相依
- 保留內建插件（Codex/Copilot/Gitlab/Poe）及去重機制
```

---

## ② system-repair-plugin

**範圍**：`projects/independent/system-repair-plugin/`

### 新增檔案

| 檔案                   | 說明                                                           |
| ---------------------- | -------------------------------------------------------------- |
| `openclaw.plugin.json` | 插件元數據（id/name/version/kind/hooks/configSchema）          |
| `src/paths.ts`         | 路徑集中管理器，使用 `os.homedir()` + `git rev-parse` 動態解析 |

### 修改檔案

| 檔案                   | 變更                                                                                     |
| ---------------------- | ---------------------------------------------------------------------------------------- |
| `src/index.ts`         | -（未異動）                                                                              |
| `src/repair-misc.ts`   | 移除死程式碼 `fixPackageJson()`、`typecheck()`；改用 `paths.ts`；簡化 import             |
| `src/repair-git.ts`    | `ROOT` → `paths.root`，`ROOT/projects/system` → `paths.systemDir`                        |
| `src/repair-deps.ts`   | `SYSTEM_NM`/`PLUGIN_DIR`/`PKG_DIR` → `paths.*`                                           |
| `src/killswitch.ts`    | `STATE_FILE` 寫死路徑 → `paths.stateFile`；移除 `existsSync` import                      |
| `src/startup-guard.ts` | `STATE_DIR`/`LOOP_MARKER`/`LAUNCH_LOG` → `paths.*`；修復軟連結 + qwen 檢查改用 `paths.*` |
| `package.json`         | `"setup"` script 路徑更新                                                                |

### 搬移檔案

| 來源                | 目的地                                      |
| ------------------- | ------------------------------------------- |
| `src/auto-setup.js` | `src/auto-setup/index.js`（**已刪除舊檔**） |

### 提交訊息建議

```
feat(system-repair): 優化插件架構，路徑動態化支援跨裝置

- 新增 openclaw.plugin.json 插件元數據
- 新增 src/paths.ts 集中管理所有路徑（os.homedir + git rev-parse）
- 移除 repair-misc.ts 死程式碼（fixPackageJson、未使用 typecheck）
- auto-setup.js 搬移至 auto-setup/index.js 符合標準結構
- 所有 TS 檔案改用 paths.ts，移除寫死路徑
```

---

## ③ language-switcher

**範圍**：`projects/independent/plugins-system/language-switcher.ts` + `projects/independent/opencode.json`

### 新增檔案

| 檔案                                  | 說明                       |
| ------------------------------------- | -------------------------- |
| `plugins-system/language-switcher.ts` | 正規語言切換插件（非 TUI） |

### 修改檔案

| 檔案                        | 變更                                                           |
| --------------------------- | -------------------------------------------------------------- |
| `independent/opencode.json` | plugin 路徑從 `language-switcher.tsx` → `language-switcher.ts` |

### 功能規格

| 工具/Hook                            | 功能                                                                 |
| ------------------------------------ | -------------------------------------------------------------------- |
| `language/set`                       | 切換語言（zh-TW/en/ja/ko），寫入 `{project}/.opencode/language.json` |
| `language/status`                    | 查看目前語言設定                                                     |
| `language/list`                      | 顯示語言選單（4 種語言 + 目前標記 ✅）                               |
| `experimental.chat.system.transform` | 自動注入語言指令 + 關鍵字觸發說明至 system prompt                    |

### 跨裝置儲存

```
優先：{project_dir}/.opencode/language.json  ← 可隨 git/雲端同步
備援：~/.opencode/language.json               ← 全域預設
```

### 關鍵字觸發

system prompt 指令使 AI 在使用者提到以下關鍵字時主動顯示選單：
`語言、切換語言、換語言、language、switch language` 及特定語言名稱

### 提交訊息建議

```
feat(language): 新增語言切換插件（跨裝置、關鍵字觸發）

- 建立正規 Plugin（非 TUI），解決舊 .tsx 無法載入問題
- 3 個工具：language/set、language/status、language/list
- system.transform hook 自動注入語言指令至 system prompt
- 跨裝置儲存：優先寫入專案 .opencode/，備援 ~/.opencode/
- 關鍵字觸發選單機制
```

---

## ④ 其餘既有插件（無異動，僅列出供參考）

| 插件                | 位置                                           | 說明                   |
| ------------------- | ---------------------------------------------- | ---------------------- |
| `silence-clipboard` | `.opencode/plugins/silence-clipboard/index.js` | 靜音剪貼簿 console.log |
| `model-router`      | `.opencode/plugins/model-router/index.js`      | 關鍵字自動切換 agent   |
| `qwen2api-plugin`   | `independent/qwen2api-plugin/src/index.js`     | Qwen2API 整合          |

---

## ⚠️ 提交前安全審計

### 風險 1：`apiKey` 寫死在 Config 檔案

**發現**：`projects/.opencode/opencode.json` 第 59、116 行包含：

```json
"apiKey": "sk-123456"
```

**處理方式**：

- 若為測試用假值 → 替換為環境變數 `$QWEN_DIRECT_KEY` / `$QWEN_PROXY_KEY`
- 或提交前手動移除該欄位（設定檔中的 `"env"` 已指向環境變數，`apiKey` 為備用值可刪）

### 風險 2：無 `.gitignore`（會提交大量垃圾）

**發現**：根目錄無 `.gitignore`，以下目錄/檔案會被誤提交：
| 項目 | 大小 | 風險 |
|------|------|------|
| `projects/independent/qwen2api/.chrome-qwen-profile/` | **257MB** | Chrome 瀏覽器設定檔（含 cookies、擴充功能） |
| `*/node_modules/` | 大量 | 套件快取，不應提交 |
| `*/dist/` | 大量 | 編譯產出 |
| `*.log` | - | 日誌檔 |
| `data.json`, `data_template.json` | - | 可能含敏感資料 |

**需建立 `.gitignore` 後再提交**
（見下方建議內容）

### 風險 3：舊版 TUI 插件殘留

**發現**：`*.tsx` 檔案（TUI 插件）無對應類型宣告，會產生 LSP 錯誤。建議提交前確認是否需要保留：

- `plugins-system/language-switcher.tsx`（已被 `.ts` 取代，**可刪除**）
- `plugins-system/hot-plug.tsx`、`auto-repair.tsx` 等

---

## 建議 `.gitignore` 內容

在 `/home/reamaster/opencode-manager/.gitignore` 建立：

```gitignore
# Dependencies
node_modules/
.pnp
.pnp.js

# Build output
dist/
build/

# Environment
.env
.env.local
.env.*.local

# Logs
*.log
npm-debug.log*
bun-debug.log*

# OS
.DS_Store
Thumbs.db

# IDE
.vscode/settings.json
.idea/

# Chrome profile (qwen2api browser emulation)
.chrome-qwen-profile/

# Runtime data
*.data.json
data/

# Test artifacts
test-logs/

# Project specific - sensitive data
projects/.opencode/opencode.json
projects/independent/tui.json
```

> **注意**：如果 `opencode.json` 不含敏感資訊，可從 gitignore 中移除，改為提交後再手動填入 `apiKey`。

---

## 驗證命令

提交前執行以下確認無誤：

```bash
# 核心系統類型檢查
cd projects/system/packages/opencode && bun typecheck

# system-repair-plugin 類型檢查
cd projects/independent/system-repair-plugin && bunx tsc --noEmit

# language-switcher 編譯檢查
cd projects/independent/plugins-system && bun build --check language-switcher.ts
```

## git 操作

```bash
# 初始提交（全部）
git add -A && git commit -m "初始建置：核心系統 + 獨立插件架構"

# 或依上述拆分提交：
git add projects/system/packages/opencode/src/plugin/index.ts
git commit -m "refactor(plugin): 移除 npm 安裝路徑，簡化為純 file:// 載入"

git add projects/independent/system-repair-plugin/
git commit -m "feat(system-repair): 優化插件架構，路徑動態化支援跨裝置"

git add projects/independent/plugins-system/language-switcher.ts \
        projects/independent/opencode.json
git commit -m "feat(language): 新增語言切換插件（跨裝置、關鍵字觸發）"

git add -A && git commit -m "chore: 其餘既有插件與環境配置"
```
