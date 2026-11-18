// ── 自製 gray-matter ───────────────────────────────────────────────────────
// 取代 gray-matter 套件（4.0.3），零外部依賴
// 實作 parse()（callable）和 .stringify()（method on the function）
//
// 同步於 2026-06-17

export interface GrayMatterResult {
  data: Record<string, any>
  content: string
  isEmpty: boolean
}

function parseYAML(src: string): Record<string, unknown> {
  const out: Record<string, unknown> = {}
  for (const line of src.split(/\r?\n/)) {
    const trimmed = line.trim()
    if (!trimmed || trimmed.startsWith("#")) continue
    const idx = trimmed.indexOf(":")
    if (idx < 0) continue
    const key = trimmed.slice(0, idx).trim()
    let val: unknown = trimmed.slice(idx + 1).trim()
    if (val === "true") val = true
    else if (val === "false") val = false
    else if (val === "null" || val === "~") val = null
    else if (/^\d+$/.test(val as string)) val = Number(val)
    else if (/^\d+\.\d+$/.test(val as string)) val = Number(val)
    else {
      const s = val as string
      if ((s.startsWith('"') && s.endsWith('"')) || (s.startsWith("'") && s.endsWith("'"))) {
        val = s.slice(1, -1)
      }
    }
    if (key) out[key] = val
  }
  return out
}

function encodeYAML(val: unknown): string {
  if (val === null || val === undefined) return "null"
  if (typeof val === "boolean") return val ? "true" : "false"
  if (typeof val === "number") return String(val)
  if (Array.isArray(val)) return `[${val.map(encodeYAML).join(", ")}]`
  const s = String(val)
  if (/[:\n#\[\]{}]/.test(s) || s === "" || s === "true" || s === "false" || s === "null") {
    return JSON.stringify(s)
  }
  return s
}

function parseFn(content: string): GrayMatterResult {
  const match = content.match(/^---\r?\n([\s\S]*?)\r?\n---\r?\n?/)
  if (!match) {
    return { data: {}, content, isEmpty: true }
  }
  const raw = match[1]!
  const data = parseYAML(raw)
  const body = content.slice(match[0].length)
  return { data, content: body, isEmpty: Object.keys(data).length === 0 }
}

function stringifyFn(content: string, data?: Record<string, unknown>): string {
  if (!data || Object.keys(data).length === 0) return content
  const lines = ["---"]
  for (const [key, val] of Object.entries(data)) {
    lines.push(`${key}: ${encodeYAML(val)}`)
  }
  lines.push("---")
  if (content) lines.push("", content)
  return lines.join("\n")
}

// gray-matter 的預設匯出是 callable function
// 用法：matter(content) → {data, content, isEmpty}
//       matter.stringify(content, data) → string
const matter = parseFn as typeof parseFn & { stringify: typeof stringifyFn }
matter.stringify = stringifyFn

export default matter
export { parseFn as parse, stringifyFn as stringify }
