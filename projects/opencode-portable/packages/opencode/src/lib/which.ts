// ── 自製 which ──────────────────────────────────────────────────────────────
// 取代 which 套件（6.0.1），零外部依賴
// 在 PATH 中尋找可執行檔，支援 Windows PATHEXT
//
// 同步於 2026-06-17

import { accessSync, constants } from "fs"
import { join, delimiter } from "path"

const X_OK = constants.X_OK

export type WhichOpts = {
  nothrow?: boolean
  path?: string
  pathExt?: string
}

export function which(cmd: string, opts?: WhichOpts): string | null {
  const envPath = opts?.path ?? process.env.PATH ?? ""
  const pathExt = opts?.pathExt ?? process.env.PATHEXT ?? ""
  const isWin = process.platform === "win32"

  const dirs = envPath.split(delimiter).filter(Boolean)
  const exts = isWin && pathExt ? pathExt.split(delimiter).filter(Boolean) : [""]

  for (const dir of dirs) {
    for (const ext of exts) {
      const full = join(dir, cmd + ext)
      try {
        accessSync(full, X_OK)
        return full
      } catch {
        continue
      }
    }
  }

  if (!opts?.nothrow) throw new Error(`not found: ${cmd}`)
  return null
}

export function whichSync(cmd: string, opts?: WhichOpts): string | null {
  return which(cmd, opts)
}

export default which
