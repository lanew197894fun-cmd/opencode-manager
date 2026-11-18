# Bun shell migration plan — **已完成（2026-10 收尾）**

> **狀態：Phase 0–4 全部完成。** 本文件保留作為歷史決策紀錄與 API 參考，**不再是待辦清單**。
> 若你要動 `packages/opencode/src` 的程序呼叫，請直接看下方「現行 API 速查」，不要照舊版計畫施工。

---

## 現況（2026-10 實測，取代舊版基線）

| 項目                             | 舊計畫記載     | 實測現況                                                                     |
| :------------------------------- | :------------- | :--------------------------------------------------------------------------- |
| runtime `Bun.$` template tag     | 143 處 / 17 檔 | **0 處**                                                                     |
| `Bun.$` 直接引用                 | —              | **1 處**：`src/plugin/index.ts:142` 的 `$: Bun.$`（plugin 相容層，1.x 保留） |
| `src/util/process.ts`            | Phase 0 待實作 | **已完成**（186 行，`Process` namespace）                                    |
| `src/util/git.ts`                | Phase 0 待重構 | **已完成**，內部改呼叫 `Process.run`                                         |
| 高熱點檔案（Phase 1–3 共 10 檔） | 待遷移         | **全部已遷移**（`Process.*` 共 27 處）                                       |

---

## 現行 API 速查（`src/util/process.ts`）

> ⚠️ 舊計畫列出的 `Process.status` / `Process.shell` / `Process.git` / `Process.gitText` / `duration_ms` / `cmd` / `allowFailure` / `arrayBuffer()` **均不存在**。以下為唯一真實介面。

### `Process.run(cmd: string[], opts?: RunOptions): Promise<Result>`

- `cmd` **必須是陣列**（第一項為執行檔，其餘為參數）。舊計畫寫的「字串」是錯的。
- 成功回傳 `Result`；`code !== 0` 時**預設拋 `RunFailedError`**。
- 傳 `nothrow: true` 才回傳非 0 的 `Result`（舊計畫稱 `allowFailure`，名稱不同）。

### `Process.text(cmd, opts?): Promise<TextResult>`

回傳 `Result` 再加 `text: string`（**屬性，不是方法**）。

### `Process.lines(cmd, opts?): Promise<string[]>`

`text` 依 `\r?\n` 切分並過濾空行。

### `Process.spawn(cmd, opts?): Child`

長駐程序用。`Child` 額外帶 `exited: Promise<number>`。

### `Process.stop(proc: ChildProcess): Promise<void>`

Windows 走 `taskkill /T /F`，其他平台 `kill()`。

### `Result` 形狀（僅此四欄）

```ts
{
  code: number
  stdout: Buffer
  stderr: Buffer
}
// TextResult 額外：text: string
```

**沒有** `duration_ms`、**沒有** `cmd`。

### `Options` / `RunOptions`

```ts
Options:    cwd, env, stdin, stdout, stderr, shell, abort, kill, timeout
RunOptions: 上述去掉 stdout/stderr，再加 nothrow?: boolean
```

- `env` 傳 `null` → 完全清空環境；傳物件 → 與 `process.env` **合併**。
- `shell` 需刻意執行 shell 時才設（`true` 或指定 shell 路徑）。
- `timeout` 為整體逾時；觸發後先 `SIGTERM`（`kill` 可覆寫），10s 後 `SIGKILL`。

---

## git 呼叫（**不在** `Process` 底下）

`Process.git` / `Process.gitText` **不存在**。git 走 `src/util/git.ts` 的獨立函式：

```ts
import { git } from "../util/git"

const out = await git(["status", "--porcelain"], { cwd })
out.exitCode // number
out.text() // ⚠️ 這是「方法」，要加括號（與 Process.text 的屬性不同）
out.stdout // Buffer
out.stderr // Buffer
```

⚠️ **`text` 兩種形狀並存，最易寫錯**：

| 來源                | 取字串方式              |
| :------------------ | :---------------------- |
| `Process.text(...)` | `result.text`（屬性）   |
| `git(...)`          | `result.text()`（方法） |

`git()` 內部已 `nothrow: true`，且外層還有 `.catch()` 兜底（回 `exitCode: 1`、空輸出）——**它永不拋錯**，呼叫端不需要再包 try/catch。

---

## 決策（已完成，僅供追溯）

- 擴充 `src/util/process.ts`，不另建 exec 模組。
- git 與非 git 路徑同步分期遷移。
- plugin `$` 相容保留至 1.x，2.0 移除。

## 非目標

- 本輪不移除 plugin `$` 相容。
- 不改動指令語意（只為保留行為所需的最小調整）。

## 約束（仍有效）

- 分期遷移，禁止大爆炸式重寫。
- 行為漂移最小化。
- **shell-only 例外（仍保留，勿改）**：
  - `src/session/prompt.ts` 的 raw command 執行（`Process.text([cmd], { shell: sh, nothrow: true })`）
  - `src/worktree/index.ts` 的 worktree 啟動腳本

---

## 完成定義（已達成）

- `packages/opencode/src` 內 runtime `Bun.$` 已清除，僅剩：
  - 已核可的 shell-only 例外
  - plugin 相容路徑（1.x，`src/plugin/index.ts` 的 `$: Bun.$`）
- git 路徑統一走 `util/git.ts`。
- CI 與目標 smoke test 通過。
- 2.0 移除 plugin `$` 的任務已建立。

---

## 新增程式碼的規則

1. **禁止** `Bun.$`、禁止 `import { $ } from "bun"`。
2. 一般命令 → `Process.run` / `Process.text` / `Process.lines`。
3. git → `git()` from `src/util/git.ts`。
4. 長駐程序 → `Process.spawn` + `Process.stop`。
5. 需要 shell 語法（管線、重導向、變數展開）→ `Process.run(cmd, { shell: true })`，並在該處加註解說明原因。
6. 預期會失敗的命令 → 明確傳 `nothrow: true`，不要用 try/catch 吞錯。
