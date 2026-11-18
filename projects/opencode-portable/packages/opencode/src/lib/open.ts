// ── 自製 open ──────────────────────────────────────────────────────────────
// 取代 open 套件（10.1.2），零外部依賴
// 多平台 URL/檔案開啟：macOS open, Linux xdg-open, Windows start
// 不回傳子行程，內部吞掉錯誤（fire-and-forget）
//
// 同步於 2026-06-17

import { spawn } from "child_process"
import { platform } from "os"

const os = platform()

function spawnOpen(cmd: string, args: string[]): void {
  try {
    const proc = spawn(cmd, args, { stdio: "ignore", detached: true })
    proc.unref()
  } catch {
    // 安靜吞掉，開啟瀏覽器是 best-effort
  }
}

export default async function open(target: string): Promise<void> {
  if (os === "darwin") spawnOpen("open", [target])
  else if (os === "win32") spawnOpen("cmd.exe", ["/c", "start", "", target])
  else spawnOpen("xdg-open", [target])
}

export function openSync(target: string): void {
  spawnOpen(
    os === "darwin" ? "open" : os === "win32" ? "cmd.exe" : "xdg-open",
    os === "win32" ? ["/c", "start", "", target] : [target],
  )
}
