// ── 自製 XDG Base Directory ────────────────────────────────────────────────
// 取代 xdg-basedir 套件，零外部依賴
// 參照 XDG Base Directory Specification
//
// 同步於 2026-06-17

import { homedir } from "os"
import { join } from "path"

const home = homedir()

function envOr(key: string, fallback: string): string {
  return process.env[key] || fallback
}

export const xdgData = envOr("XDG_DATA_HOME", join(home, ".local", "share"))
export const xdgConfig = envOr("XDG_CONFIG_HOME", join(home, ".config"))
export const xdgState = envOr("XDG_STATE_HOME", join(home, ".local", "state"))
export const xdgCache = envOr("XDG_CACHE_HOME", join(home, ".cache"))
export const xdgRuntime = envOr("XDG_RUNTIME_DIR", join(home, ".local", "run"))
export const xdgDataDirs = envOr("XDG_DATA_DIRS", "/usr/local/share:/usr/share")
export const xdgConfigDirs = envOr("XDG_CONFIG_DIRS", "/etc/xdg")
