/**
 * ai-icons-plugin.ts — AI 情境圖示系統插件封裝
 *
 * 將 ai-icons 核心模組包裝為系統插件，提供：
 * 1. plugin/icon 工具 — 查詢任何文字對應的 Emoji 圖示
 * 2. config 鉤子 — 從設定中讀取自定義圖示映射
 * 3. 擴展註冊 API — 其他插件可透過 registerIcons() 注入自定義圖示
 */

import type { Hooks, PluginInput } from "@opencode-ai/plugin"
import { tool } from "@opencode-ai/plugin"
import { z } from "@/lib/zod"
import {
  registerIcons,
  getWorkIcon,
  getPluginIcon,
  getToolIcon,
  getStatusIcon,
  getAIIcon,
  getAllIcons,
} from "../util/ai-icons"
import { Log } from "../util/log"

const log = Log.create({ service: "plugin.ai-icons" })

/** 從設定物件讀取自定義圖示映射 */
function loadCustomIcons(cfg: Record<string, any>): void {
  const custom = cfg?.icons
  if (!custom || typeof custom !== "object") return

  const categories = ["work", "plugin", "tool", "keyword", "status"] as const
  for (const cat of categories) {
    if (custom[cat] && typeof custom[cat] === "object") {
      registerIcons(cat, custom[cat])
      log.info(`loaded custom ${cat} icons`, { count: Object.keys(custom[cat]).length })
    }
  }
}

export const AIIconsPlugin: (input: PluginInput) => Promise<Hooks> = async (_input) => {
  log.info("ai-icons plugin loaded")

  return {
    tool: {
      "plugin/icon": tool({
        description: "查詢 AI 工作情境/插件/工具對應的 Emoji 圖示（由 ai-icons 模組驅動）",
        args: {
          query: z.string().describe("查詢關鍵字（插件名稱、工作情境、工具名稱或任意文字）"),
          type: z
            .enum(["auto", "work", "plugin", "tool", "status"])
            .optional()
            .describe("查詢類型：auto=自動偵測, work=工作情境, plugin=插件, tool=工具, status=狀態"),
        },
        async execute(args) {
          const q = String(args.query ?? "").toLowerCase()
          const mode = (args.type ?? "auto") as "auto" | "work" | "plugin" | "tool" | "status"

          let out = `🔍 圖示查詢: "${args.query}"\n${"─".repeat(40)}\n\n`

          if (mode === "auto") {
            const icon = getAIIcon(q)
            out += `${icon}  ${args.query}\n`
            out += `\n${"─".repeat(40)}\n💡 自動匹配結果`
            out += `\n💡 使用 type=work/plugin/tool/status 指定查詢類別`
          } else {
            const results: Array<{ icon: string; source: string }> = []
            // mode is narrowed to "work" | "plugin" | "tool" | "status" here
            results.push({ icon: gettersByMode(mode, q), source: mode })
            const seen = new Set<string>()
            for (const r of results) {
              if (seen.has(r.icon)) continue
              seen.add(r.icon)
              out += `${r.icon}  ${r.source}: ${args.query}\n`
            }
          }

          out += `\n💡 圖示來源: ai-icons (內建情境圖示系統)`
          return out
        },
      }),
    },

    config: async (cfg: Record<string, any>) => {
      loadCustomIcons(cfg)
    },
  }
}

function gettersByMode(mode: "work" | "plugin" | "tool" | "status", key: string): string {
  switch (mode) {
    case "work":
      return getWorkIcon(key)
    case "plugin":
      return getPluginIcon(key)
    case "tool":
      return getToolIcon(key)
    case "status":
      return getStatusIcon(key)
  }
}
