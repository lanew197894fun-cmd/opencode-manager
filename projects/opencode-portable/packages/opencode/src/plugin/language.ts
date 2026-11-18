/**
 * language-plugin.ts — 語言切換系統插件
 *
 * 提供 language/set, language/list, language/status 工具，
 * 並在 chat.system.transform 鉤子中注入語言提示詞。
 *
 * 整合自 independent/plugins-system/language-switcher.ts
 * 改進：
 *   - 使用內部核心模組 src/util/language.ts
 *   - 使用統一日誌系統
 *   - 符合系統插件框架規範
 */

import type { Hooks, PluginInput } from "@opencode-ai/plugin"
import { tool } from "@opencode-ai/plugin"
import { z } from "@/lib/zod"
import {
  ensureLangConfig,
  readLang,
  writeLang,
  isValidLang,
  getSupportedLanguages,
  getLangPrompt,
  formatLangMenu,
  writeGlobalLang,
  type LangCode,
} from "../util/language"
import { Log } from "../util/log"
import { Instance } from "../project/instance"

const log = Log.create({ service: "plugin.language" })

function resolveDir(initDir: string): string {
  try {
    return Instance.directory || initDir
  } catch {
    return initDir
  }
}

export const LanguagePlugin: (input: PluginInput) => Promise<Hooks> = async (input) => {
  const initDir = input.directory

  // 啟動時自動初始化語言設定
  const initResult = await ensureLangConfig(initDir)
  if (initResult.isNew) {
    const label = getSupportedLanguages()[initResult.locale]?.label ?? initResult.locale
    log.info(`language auto-detected: ${label} (${initResult.locale})`)
  }

  // 讀取語言：優先使用目前 Instance 目錄，確保與 TUI 插件同步
  function readCurLang(): Promise<LangCode> {
    return readLang(resolveDir(initDir))
  }

  // 寫入語言：同時寫入目前 Instance 目錄 + 全域
  async function writeCurLang(code: LangCode): Promise<void> {
    const dir = resolveDir(initDir)
    await Promise.all([writeLang(code, dir), writeGlobalLang(code)])
  }

  return {
    tool: {
      "language/set": tool({
        description: "切換 AI 回覆語言 / Switch AI response language",
        args: {
          lang: z
            .enum(["zh-TW", "en", "ja", "ko"] as const)
            .describe("語言代碼：zh-TW=繁體中文, en=English, ja=日本語, ko=한국어"),
        },
        async execute(args) {
          if (!isValidLang(args.lang)) {
            return `❌ 不支援的語言：${args.lang}。可用：zh-TW, en, ja, ko`
          }
          await writeCurLang(args.lang as LangCode)
          const label = getSupportedLanguages()[args.lang]?.label ?? args.lang
          return `✅ 語言已切換為 ${label}（${args.lang}）\n從下一次回覆開始生效。`
        },
      }),

      "language/status": tool({
        description: "查看目前語言設定 / Check current language setting",
        args: {},
        async execute() {
          const current = await readCurLang()
          const langs = getSupportedLanguages()
          const info = langs[current]
          return `🌐 目前語言：${info?.label || current}（${current}）`
        },
      }),

      "language/list": tool({
        description: "列出所有可用語言 / List available languages",
        args: {},
        async execute() {
          const current = await readCurLang()
          return formatLangMenu(current)
        },
      }),
    },

    "experimental.chat.system.transform": async (_input, output) => {
      const current = await readCurLang()
      const prompt = getLangPrompt(current)
      if (prompt) output.system.unshift(prompt)

      // 語言切換功能 - 關鍵字觸發選單
      output.system.push(
        [
          "",
          "[語言切換功能]",
          "當使用者提到以下關鍵字時，你**必須主動**使用 `language/list` 顯示語言選單供使用者選擇：",
          "- 語言、切換語言、換語言、language、switch language",
          "- 特定的語言名稱如：中文、英文、日文、韓文、English、日本語、한국어",
          "",
          "可用工具：",
          "- `language/list`：顯示語言選單（列出所有語言 + 目前正在使用的標記）",
          "- `language/set`：切換到指定語言（參數：zh-TW/en/ja/ko）",
          "- `language/status`：查看目前語言設定",
          "",
          "流程：使用者提到關鍵字 → 你呼叫 language/list 顯示選單 → 使用者選擇 → 你呼叫 language/set 切換",
        ].join("\n"),
      )
    },
  }
}
