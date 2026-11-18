/**
 * ai-icons.ts — AI 情境圖示系統
 *
 * 四層圖示映射：
 *   1. 工作情境 (work) — code_review → 🔍, debugging → 🐛
 *   2. 插件類型 (plugin) — memory → 🧠, ai → 🤖
 *   3. 工具前綴 (tool) — knowledge → 📚, error → 🐛
 *   4. 插件關鍵字 (keyword) — lancedb → 🗄️, gemini → 🤖
 *
 * 擴展 API：
 *   - registerIcons() — 外部插件可注入自定義圖示
 *   - getAllIcons() — 取得完整註冊表（用於除錯/工具顯示）
 */

// ─── 工作情境圖示 ───

const BASE_WORK_ICONS: Record<string, string> = {
  // ── 完整 key ──
  site_inspection: "🦺",
  coffee_run: "☕",
  data_analysis: "📉",
  bug_fixing: "🕷️",
  client_call: "🤙",
  code_review: "🔍",
  deployment: "🚀",
  testing: "🧪",
  documentation: "📝",
  planning: "📋",
  debugging: "🐛",
  research: "🔬",
  meeting: "🤝",
  brainstorm: "💡",
  thinking: "🧠",
  writing: "✍️",
  reading: "📖",
  learning: "📚",
  idle: "⏸️",
  error: "😵",
  celebrating: "🎉",
  smoko: "🚬☕",
  arvo: "☀️⛱️",
  barbie: "🍖🔥",
  straya: "🇦🇺🦘",
  ute: "🛻🛠️",
  reckon: "🧠🤔",

  // ── 動詞/短 alias（自然語言輸入更易命中） ──
  deploy: "🚀",
  analyse: "📉",
  analyze: "📉",
  fix: "🕷️",
  review: "🔍",
  inspect: "🦺",
  plan: "📋",
  document: "📝",
  test: "🧪",
  debug: "🐛",
  meet: "🤝",
  think: "🧠",
  write: "✍️",
  read: "📖",
  learn: "📚",
  celebrate: "🎉",
}

// ─── 插件類型圖示 ───

const BASE_PLUGIN_ICONS: Record<string, string> = {
  memory: "🧠",
  "memory-lancedb-pro": "🧠",
  ai: "🤖",
  qwen2api: "🤖",
  llm: "🤖",
  system: "⚙️",
  plugins: "🧩",
  "plugins-system": "🧩",
  ui: "🎨",
  knowledge: "📚",
  dev: "🔧",
  developer: "🔧",
  scaffold: "🏗️",
  security: "🔒",
  network: "🌐",
  data: "📊",
  test: "🧪",
  autonomous: "🤔",
  "autonomous-decision": "🤔",
  monitor: "📡",
  tool: "🛠️",
  git: "🐙",
  github: "🐙",
  chat: "💬",
  proxy: "🔁",
  bridge: "🌉",
  plugin_development: "🔌",
}

// ─── 工具前綴圖示 ───

const BASE_TOOL_PREFIX_ICONS: Record<string, string> = {
  knowledge: "📚",
  memory: "🧠",
  lesson: "⚠️",
  error: "🐛",
  conversation: "💬",
  debug: "🔧",
  system: "⚙️",
  plugin: "🧩",
  self: "🔄",
  tool: "🛠️",
}

// ─── 插件關鍵字 → 圖示 ───

const BASE_KEYWORD_ICONS: Record<string, string> = {
  memory: "🧠",
  lancedb: "🗄️",
  vector: "📐",
  qwen: "🤖",
  ai: "🤖",
  llm: "🤖",
  openai: "🤖",
  claude: "🤖",
  gemini: "🤖",
  plugin: "🧩",
  system: "⚙️",
  scaffold: "🏗️",
  knowledge: "📚",
  wiki: "📖",
  doc: "📝",
  test: "🧪",
  stability: "🛡️",
  autonomous: "🤔",
  decision: "⚖️",
  monitor: "📡",
  debug: "🔧",
  repair: "🛠️",
  chat: "💬",
  proxy: "🔁",
  bridge: "🌉",
  git: "🐙",
  github: "🐙",
  security: "🔒",
  auth: "🔑",
  data: "📊",
  analytics: "📈",
  network: "🌐",
  api: "🔌",
  tool: "🛠️",
  util: "🔧",
}

// ─── 狀態圖示 ───

const STATUS_ICONS: Record<string, string> = {
  active: "✅",
  inactive: "⏸️",
  development: "🔧",
  installed: "📦",
  error: "❌",
  status_debug: "🔧",
}

const DEFAULT_ICON = "🤖"

// ─── 擴展註冊表（插件可注入） ───

let extraWorkIcons: Record<string, string> = {}
let extraPluginIcons: Record<string, string> = {}
let extraToolIcons: Record<string, string> = {}
let extraKeywordIcons: Record<string, string> = {}
let extraStatusIcons: Record<string, string> = {}

/** 合併基底 + 擴充 */
function merged<T>(base: Record<string, T>, extra: Record<string, T>): Record<string, T> {
  return { ...base, ...extra }
}

// ─── 擴展 API ───

/**
 * 註冊自定義圖示（插件擴展用）
 *
 * @param category  類別: "work" | "plugin" | "tool" | "keyword" | "status"
 * @param icons     圖示映射表
 *
 * @example
 * registerIcons("work", { my_custom_task: "🎯" })
 * registerIcons("plugin", { my_plugin: "🎯" })
 */
export function registerIcons(
  category: "work" | "plugin" | "tool" | "keyword" | "status",
  icons: Record<string, string>,
): void {
  switch (category) {
    case "work":
      extraWorkIcons = { ...extraWorkIcons, ...icons }
      break
    case "plugin":
      extraPluginIcons = { ...extraPluginIcons, ...icons }
      break
    case "tool":
      extraToolIcons = { ...extraToolIcons, ...icons }
      break
    case "keyword":
      extraKeywordIcons = { ...extraKeywordIcons, ...icons }
      break
    case "status":
      extraStatusIcons = { ...extraStatusIcons, ...icons }
      break
  }
}

/** 取得完整合併後的工作情境圖示表 */
export function getWorkIcons(): Record<string, string> {
  return merged(BASE_WORK_ICONS, extraWorkIcons)
}

/** 取得完整合併後的插件類型圖示表 */
export function getPluginIcons(): Record<string, string> {
  return merged(BASE_PLUGIN_ICONS, extraPluginIcons)
}

/** 取得完整合併後的工具前綴圖示表 */
export function getToolPrefixIcons(): Record<string, string> {
  return merged(BASE_TOOL_PREFIX_ICONS, extraToolIcons)
}

/** 取得完整合併後的關鍵字圖示表 */
export function getKeywordIcons(): Record<string, string> {
  return merged(BASE_KEYWORD_ICONS, extraKeywordIcons)
}

/** 取得完整合併後的狀態圖示表 */
export function getStatusIcons(): Record<string, string> {
  return merged(STATUS_ICONS, extraStatusIcons)
}

/** 取得所有註冊圖示（展平為單一 map，用於除錯/工具顯示） */
export function getAllIcons(): Record<string, string> {
  return {
    ...getWorkIcons(),
    ...getPluginIcons(),
    ...getToolPrefixIcons(),
    ...getKeywordIcons(),
    ...getStatusIcons(),
  }
}

// ─── Emoji 寬度計算 ───

/** CLI 環境中 Emoji 寬度計算（全形 = 2，半形 = 1） */
export function getDisplayWidth(text: string): number {
  let w = 0
  for (const ch of text) {
    const code = ch.codePointAt(0)!
    if (
      (code >= 0x1f300 && code <= 0x1f9ff) ||
      (code >= 0x2600 && code <= 0x26ff) ||
      (code >= 0x2700 && code <= 0x27bf) ||
      (code >= 0x1100 && code <= 0x115f) ||
      (code >= 0x2e80 && code <= 0x303e) ||
      (code >= 0x3040 && code <= 0xa4cf) ||
      (code >= 0xac00 && code <= 0xd7a3) ||
      (code >= 0xff00 && code <= 0xff60)
    ) {
      w += 2
    } else {
      w += 1
    }
  }
  return w
}

// ─── 解析函數 ───

/**
 * 根據字串取得對應的工作情境圖示。
 * 支援部分匹配，大小寫不敏感。
 */
export function getWorkIcon(context: string): string {
  const key = context.toLowerCase().replace(/[\s_-]+/g, "_")
  const icons = getWorkIcons()
  for (const [k, icon] of Object.entries(icons)) {
    if (key.includes(k)) return icon
  }
  return DEFAULT_ICON
}

/**
 * 根據插件名稱/ID 取得對應的插件類型圖示。
 * 精確匹配 → 部分匹配 → 特徵推斷（含中英文關鍵字）。
 */
export function getPluginIcon(name: string): string {
  const key = name.toLowerCase()
  const icons = getPluginIcons()
  // 精確匹配優先
  if (icons[key]) return icons[key]
  // 部分匹配
  for (const [k, icon] of Object.entries(icons)) {
    if (key.includes(k)) return icon
  }
  // 特徵推斷（中英文關鍵字）
  if (key.includes("memory") || key.includes("記憶")) return "🧠"
  if (key.includes("ai") || key.includes("llm") || key.includes("qwen")) return "🤖"
  if (key.includes("plugin") || key.includes("系統")) return "🧩"
  if (key.includes("knowledge") || key.includes("知識")) return "📚"
  if (key.includes("test") || key.includes("測試")) return "🧪"
  if (key.includes("dev") || key.includes("開發")) return "🔧"
  if (key.includes("monitor") || key.includes("監控")) return "📡"
  if (key.includes("security") || key.includes("安全")) return "🔒"
  return DEFAULT_ICON
}

/**
 * 根據工具名稱前綴取得類別圖示。
 * 取 `/` 前的前綴比對。
 */
export function getToolIcon(name: string): string {
  const prefix = name.split("/")[0]
  const icons = getToolPrefixIcons()
  if (icons[prefix]) return icons[prefix]
  return DEFAULT_ICON
}

/** 根據插件狀態取得狀態圖示 */
export function getStatusIcon(status: string): string {
  const icons = getStatusIcons()
  if (icons[status]) return icons[status]
  return "❓"
}

/**
 * 統一的 AI 情境圖示查找（多層匹配）。
 * 匹配順序：精確系統關鍵字 → 工作情境 → 插件類型 → 工具前綴 → 預設
 */
export function getAIIcon(context: string): string {
  const key = context.toLowerCase()

  // 1. 精確關鍵字匹配（狀態、系統）— 正規化版本
  const normalized = key.replace(/[\s_-]+/g, "_")
  const statusIcons = getStatusIcons()
  for (const [k, icon] of Object.entries(statusIcons)) {
    if (normalized === k || normalized.startsWith(`${k}_`) || normalized.endsWith(`_${k}`)) {
      return icon
    }
  }

  // 2. 工作情境匹配 — 使用正規化後的 key（空格/連字符→底線）
  const workMatch = tryMatch(normalized, getWorkIcons())
  if (workMatch) return workMatch

  // 3. 插件類型匹配
  const pluginMatch = tryMatch(normalized, getPluginIcons())
  if (pluginMatch) return pluginMatch

  // 4. 工具前綴匹配（對 / 分隔的工具名稱）
  if (normalized.includes("/")) {
    const prefix = normalized.split("/")[0]
    const toolIcons = getToolPrefixIcons()
    if (toolIcons[prefix]) return toolIcons[prefix]
  }

  return DEFAULT_ICON
}

function tryMatch(key: string, icons: Record<string, string>): string | null {
  // 長 key 優先匹配，避免 "dev" 誤搶 "plugin_development"
  const sorted = Object.entries(icons).sort(([a], [b]) => b.length - a.length)
  for (const [k, icon] of sorted) {
    if (key.includes(k)) return icon
  }
  return null
}
