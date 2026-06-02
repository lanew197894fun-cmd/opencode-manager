/**
 * language.ts — 語言切換核心模組
 *
 * 處理：
 *   1. 語言設定檔管理（專案級 + 全域級）
 *   2. 系統語言智慧偵測
 *   3. 支援語言的定義與提示詞模板
 *   4. 設定檔自動初始化與修復
 */

import { readFile, writeFile, mkdir, rename } from "node:fs/promises"
import { join, dirname } from "node:path"
import { existsSync } from "node:fs"
import { homedir } from "node:os"

// ─── 支援語言定義 ───

export type Lang = {
  locale: string
  label: string
  prompt: string
}

const LANGS: Record<string, Lang> = {
  "zh-TW": {
    locale: "zh-TW",
    label: "繁體中文",
    prompt: "你必須使用繁體中文（台灣）回覆。避免使用簡體字和英文（技術術語除外）。風格簡潔、重點先行。",
  },
  en: {
    locale: "en",
    label: "English",
    prompt:
      "You must respond in English. Be concise and direct. Proactively check for issues rather than asking for error messages.",
  },
  ja: {
    locale: "ja",
    label: "日本語",
    prompt:
      "日本語で返信してください。簡潔で直接的なスタイル。エラーメッセージを求めず積極的に問題を確認してください。",
  },
  ko: {
    locale: "ko",
    label: "한국어",
    prompt:
      "한국어로 응답하십시오. 간결하고 직접적인 스타일. 오류 메시지를 요청하지 말고 적극적으로 문제를 확인하십시오.",
  },
}

export type LangCode = keyof typeof LANGS

// ─── 路徑 ───

function projPath(dir: string): string {
  return join(dir, ".opencode", "language.json")
}

function globalPath(): string {
  return join(homedir(), ".opencode", "language.json")
}

// ─── 系統語言智慧偵測 ───

function detectSystemLocale(): LangCode {
  const envLang = process.env.LANG || process.env.LC_ALL || ""
  if (envLang.includes("zh_TW") || envLang.includes("zh-Hant")) return "zh-TW"
  if (envLang.includes("ja")) return "ja"
  if (envLang.includes("ko")) return "ko"
  if (envLang.includes("en")) return "en"
  return "zh-TW"
}

// ─── 設定檔管理 ───

/** 取得所有支援語言 */
export function getSupportedLanguages(): Record<LangCode, Lang> {
  return { ...LANGS } as Record<LangCode, Lang>
}

/** 取得語系提示詞 */
export function getLangPrompt(locale: string): string | undefined {
  return LANGS[locale]?.prompt
}

/** 自動初始化語言設定檔（首次使用自動建立） */
export async function ensureLangConfig(dir: string): Promise<{ locale: LangCode; isNew: boolean }> {
  const p = projPath(dir)
  const d = dirname(p)
  if (!existsSync(d)) await mkdir(d, { recursive: true })

  if (existsSync(p)) {
    try {
      const raw = await readFile(p, "utf8")
      const config = JSON.parse(raw)
      if (LANGS[config.locale]) {
        return { locale: config.locale, isNew: false }
      }
    } catch {
      // JSON 解析失敗，備份舊檔
      try {
        await rename(p, p + ".bak")
      } catch {
        // ignore
      }
    }
  }

  const defaultLocale = detectSystemLocale()
  await writeFile(p, JSON.stringify({ locale: defaultLocale, autoDetected: true }, null, 2))
  return { locale: defaultLocale, isNew: true }
}

/** 讀取目前語言設定（專案級優先，fallback 到全域級） */
export async function readLang(dir: string): Promise<LangCode> {
  for (const p of [projPath(dir), globalPath()]) {
    try {
      const raw = await readFile(p, "utf8")
      const locale = JSON.parse(raw).locale
      if (LANGS[locale]) return locale
    } catch {
      continue
    }
  }
  return "zh-TW"
}

/** 寫入語言設定（寫到專案級，可跨裝置同步） */
export async function writeLang(locale: LangCode, dir: string): Promise<void> {
  const p = projPath(dir)
  const d = dirname(p)
  if (!existsSync(d)) await mkdir(d, { recursive: true })
  await writeFile(p, JSON.stringify({ locale }, null, 2))
}

/** 驗證語言代碼是否支援 */
export function isValidLang(locale: string): locale is LangCode {
  return locale in LANGS
}

/** 寫入全域語言設定（~/.opencode/language.json） */
export async function writeGlobalLang(code: string): Promise<void> {
  const p = join(homedir(), ".opencode", "language.json")
  const d = join(homedir(), ".opencode")
  if (!existsSync(d)) await mkdir(d, { recursive: true })
  await writeFile(p, JSON.stringify({ locale: code }, null, 2))
}

/** 格式化語言選單輸出（用於 language/list 工具） */
export function formatLangMenu(current: string): string {
  let out = "🌐 **語言選單**\n\n"
  for (const [code, l] of Object.entries(LANGS)) {
    const mark = code === current ? " ✅" : ""
    out += `  \`${code}\`  ${l.label}${mark}\n`
  }
  out += `\n💡 使用 language/set <code> 切換語言`
  return out
}
