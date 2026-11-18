/**
 * Plugin SDK 橋接層
 *
 * 補足 @opencode-ai/plugin v1.3.2 缺少的類型定義，
 * 這些類型來自 opencode-1.3.17 的 packages/plugin/src/index.ts。
 *
 * 提供 v1 PluginModule 格式支援：
 * ```ts
 * export default { id: "my-plugin", server: async (input, opts) => ({ ...hooks }) }
 * ```
 */

import type { Plugin, PluginInput, Hooks, ToolDefinition } from "@opencode-ai/plugin"

export type { Plugin, PluginInput, Hooks, ToolDefinition }

/** v1 PluginModule: default export object with id + server/tui */
export type PluginModule = {
  id?: string
  server: Plugin
  tui?: never
}

export type TuiPluginModule = {
  id?: string
  tui: (api: any, options?: Record<string, unknown>, meta?: any) => Promise<void>
  server?: never
}

export type PluginOptions = Record<string, unknown>

/** 插件配置項：字串或 [spec, options] 元組 */
export type ConfigPluginSpec = string | [string, PluginOptions]

/** OpenCode 安裝版本 */
export const SDK_VERSION = "1.3.2"
