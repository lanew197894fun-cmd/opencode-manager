/**
 * shadow-store.ts — 影子範例儲存核心
 *
 * 儲存壓縮階段產生的「黃金標準」回應（大模型優質輸出），
 * 供後續蒸餾（distillation）使用：Few-Shot 注入、小模型訓練。
 *
 * 資料位置：Global.Path.data/shadow/
 */

import path from "path"
import fs from "fs/promises"
import { existsSync } from "fs"
import { Global } from "../global"

const SHADOW_DIR = path.join(Global.Path.data, "shadow")

export interface ShadowEntry {
  id: string
  ts: string
  sessionID: string
  prompt: string
  shadowResponse: string
  modelUsed: string
  taskType: string
  similarityScore: number | null
  usageCount: number
}

export interface ShadowStats {
  total: number
  byModel: Record<string, number>
  byTask: Record<string, number>
  oldest: string | null
  newest: string | null
  neverUsed: number
  avgSimilarity: number | null
}

async function ensureDir() {
  await fs.mkdir(SHADOW_DIR, { recursive: true })
}

function filePath(id: string) {
  return path.join(SHADOW_DIR, `${id}.json`)
}

let seq = 0
function nextId(): string {
  seq++
  return `shadow-${Date.now()}-${seq}`
}

/**
 * 儲存一筆影子範例（在 compaction 完成後呼叫）
 */
export async function storeShadow(input: {
  sessionID: string
  prompt: string
  shadowResponse: string
  modelUsed?: string
  taskType?: string
  similarityScore?: number | null
}): Promise<{ id: string }> {
  await ensureDir()
  const id = nextId()
  const entry: ShadowEntry = {
    id,
    ts: new Date().toISOString(),
    sessionID: input.sessionID,
    prompt: (input.prompt || "").slice(0, 500),
    shadowResponse: input.shadowResponse,
    modelUsed: input.modelUsed || "unknown",
    taskType: input.taskType || "general",
    similarityScore: input.similarityScore ?? null,
    usageCount: 0,
  }
  await fs.writeFile(filePath(id), JSON.stringify(entry, null, 2), "utf-8")
  return { id }
}

/**
 * 根據 prompt 相似度召回影子範例（關鍵字比對）
 */
export async function recallShadow(
  currentPrompt: string,
  limit = 3,
  taskType?: string,
  minSimilarity = 0,
): Promise<Array<{ prompt: string; shadowResponse: string; similarityScore: number }>> {
  await ensureDir()
  if (!existsSync(SHADOW_DIR)) return []

  const files = await fs.readdir(SHADOW_DIR)
  const jsonFiles = files.filter((f) => f.endsWith(".json"))

  const scored: Array<ShadowEntry & { matchScore: number }> = []
  for (const file of jsonFiles) {
    try {
      const raw = await fs.readFile(path.join(SHADOW_DIR, file), "utf-8")
      const data = JSON.parse(raw) as ShadowEntry
      if (taskType && data.taskType !== taskType) continue
      const score = calcSimilarity(currentPrompt, data.prompt)
      if (score < minSimilarity) continue
      scored.push({ ...data, matchScore: score })
    } catch {
      continue
    }
  }

  scored.sort((a, b) => b.matchScore - a.matchScore)
  const top = scored.slice(0, limit)

  // 更新使用次數
  for (const ex of top) {
    try {
      const fp = filePath(ex.id)
      const raw = await fs.readFile(fp, "utf-8")
      const data = JSON.parse(raw) as ShadowEntry
      data.usageCount = (data.usageCount || 0) + 1
      await fs.writeFile(fp, JSON.stringify(data, null, 2), "utf-8")
    } catch {}
  }

  return top.map(({ prompt, shadowResponse, matchScore }) => ({
    prompt,
    shadowResponse,
    similarityScore: matchScore,
  }))
}

/**
 * 影子範例統計
 */
export async function shadowStats(): Promise<ShadowStats> {
  await ensureDir()
  if (!existsSync(SHADOW_DIR)) {
    return { total: 0, byModel: {}, byTask: {}, oldest: null, newest: null, neverUsed: 0, avgSimilarity: null }
  }

  const files = await fs.readdir(SHADOW_DIR)
  const jsonFiles = files.filter((f) => f.endsWith(".json"))

  const byModel: Record<string, number> = {}
  const byTask: Record<string, number> = {}
  let oldest: string | null = null
  let newest: string | null = null
  let neverUsed = 0
  let totalSimilarity = 0
  let simCount = 0
  let corrupted = 0

  for (const file of jsonFiles) {
    try {
      const raw = await fs.readFile(path.join(SHADOW_DIR, file), "utf-8")
      const data = JSON.parse(raw) as ShadowEntry
      if (!data || !data.id) {
        corrupted++
        continue
      }

      const m = data.modelUsed || "unknown"
      byModel[m] = (byModel[m] || 0) + 1
      const t = data.taskType || "general"
      byTask[t] = (byTask[t] || 0) + 1
      if (!oldest || data.ts < oldest) oldest = data.ts
      if (!newest || data.ts > newest) newest = data.ts
      if (!data.usageCount) neverUsed++
      if (data.similarityScore != null) {
        totalSimilarity += data.similarityScore
        simCount++
      }
    } catch {
      corrupted++
    }
  }

  return {
    total: jsonFiles.length,
    byModel,
    byTask,
    oldest,
    newest,
    neverUsed,
    avgSimilarity: simCount > 0 ? Number((totalSimilarity / simCount).toFixed(3)) : null,
  }
}

/**
 * 搜尋影子範例內容
 */
export async function searchShadow(
  keyword: string,
  limit = 10,
): Promise<
  Array<{
    id: string
    ts: string
    prompt: string
    modelUsed: string
    taskType: string
    usageCount: number
    rank: number
  }>
> {
  await ensureDir()
  if (!existsSync(SHADOW_DIR)) return []

  const files = await fs.readdir(SHADOW_DIR)
  const jsonFiles = files.filter((f) => f.endsWith(".json"))
  const kw = keyword.toLowerCase()
  const results: Array<ShadowEntry & { rank: number }> = []

  for (const file of jsonFiles) {
    try {
      const raw = await fs.readFile(path.join(SHADOW_DIR, file), "utf-8")
      const data = JSON.parse(raw) as ShadowEntry
      if (!data || !data.id) continue

      const searchable = [data.prompt, data.shadowResponse, data.modelUsed, data.taskType].join(" ").toLowerCase()
      if (!searchable.includes(kw)) continue

      let rank = searchable.includes(kw) ? 1 : 0
      if (data.prompt.toLowerCase().includes(kw)) rank += 2
      results.push({ ...data, rank })
    } catch {}
  }

  results.sort((a, b) => b.rank - a.rank)
  return results.slice(0, limit).map(({ id, ts, prompt, modelUsed, taskType, usageCount, rank }) => ({
    id,
    ts,
    prompt: prompt.slice(0, 120),
    modelUsed,
    taskType,
    usageCount,
    rank,
  }))
}

/**
 * 清理影子範例
 */
export async function cleanupShadow(
  opts: {
    maxAgeDays?: number
    minUsage?: number
    maxExamples?: number
  } = {},
): Promise<{ removed: number; kept: number; reason: string }> {
  await ensureDir()
  if (!existsSync(SHADOW_DIR)) return { removed: 0, kept: 0, reason: "no_data" }

  const maxAgeDays = opts.maxAgeDays ?? 90
  const minUsage = opts.minUsage ?? 0
  const maxExamples = opts.maxExamples ?? 200
  const cutoff = Date.now() - maxAgeDays * 86400000

  let entries: Array<{ file: string; mtimeMs: number; ts: number; usage: number }> = []
  const files = await fs.readdir(SHADOW_DIR)
  const jsonFiles = files.filter((f) => f.endsWith(".json"))

  for (const file of jsonFiles) {
    try {
      const fp = path.join(SHADOW_DIR, file)
      const raw = await fs.readFile(fp, "utf-8")
      const data = JSON.parse(raw) as ShadowEntry
      const mtimeMs = (await fs.stat(fp)).mtimeMs
      entries.push({
        file,
        mtimeMs,
        ts: new Date(data.ts || 0).getTime(),
        usage: data.usageCount || 0,
      })
    } catch {
      // 無法讀取 → 直接刪除
      try {
        await fs.unlink(path.join(SHADOW_DIR, file))
      } catch {}
    }
  }

  let removed = 0
  const reasons: string[] = []

  // Phase 1: 刪除過舊且使用次數低的
  const before = entries.length
  entries = entries.filter((e) => {
    if (e.ts < cutoff && e.usage <= minUsage) {
      try {
        fs.unlink(path.join(SHADOW_DIR, e.file))
      } catch {}
      removed++
      return false
    }
    return true
  })
  if (removed > 0) reasons.push(`刪除 ${removed} 筆過舊/低使用率範例`)

  // Phase 2: 若總數仍超過上限，刪除最舊的
  const kept = entries.length
  if (kept > maxExamples) {
    const sorted = entries.sort((a, b) => a.mtimeMs - b.mtimeMs)
    const toRemove = sorted.slice(0, kept - maxExamples)
    for (const { file } of toRemove) {
      try {
        await fs.unlink(path.join(SHADOW_DIR, file))
      } catch {}
      removed++
    }
    reasons.push(`超出上限 ${maxExamples}，刪除 ${toRemove.length} 筆最舊範例`)
  }

  return {
    removed,
    kept: Math.min(kept, maxExamples),
    reason: reasons.length ? reasons.join("；") : "無需清理",
  }
}

const INJECTION_TAG_NAMES = ["memory-recall", "system-reminder", "distillation-examples", "environment-context"]
const INJECTION_TAGS = INJECTION_TAG_NAMES.map(
  (name) => new RegExp(`<${name}>[\\s\\S]*?(<\\/${name}>|(?=<[a-z-]+>)|$)`, "gi"),
)

export function stripInjectedContext(text: string): string {
  let result = text
  let matched = false
  for (const tag of INJECTION_TAGS) {
    if (result.match(tag)) matched = true
    result = result.replace(tag, " ")
  }
  if (!matched) return text.trim()
  return result
    .replace(/[ \t]+/g, " ")
    .replace(/\n{3,}/g, "\n\n")
    .trim()
}

/**
 * 計算兩段文字的相似度（支援 CJK bigram）
 */
export function calcSimilarity(a: string, b: string): number {
  if (!a || !b) return 0
  a = stripInjectedContext(a)
  b = stripInjectedContext(b)
  if (!a || !b) return 0

  const tokenize = (s: string): string[] => {
    const hasCJK = /[\u4e00-\u9fff\u3400-\u4dbf]/.test(s)
    if (!hasCJK) return s.toLowerCase().split(/\s+/).filter(Boolean)

    const tokens: string[] = []
    const eng = s.match(/[a-zA-Z0-9_\-./]+/g) || []
    for (const e of eng) tokens.push(e.toLowerCase())

    const cjk = s.replace(/[a-zA-Z0-9_\-./\s]+/g, "")
    for (let i = 0; i < cjk.length - 1; i++) tokens.push(cjk.slice(i, i + 2))
    if (cjk.length === 1) tokens.push(cjk)
    return tokens.filter(Boolean)
  }

  const tokensA = new Set(tokenize(a))
  const tokensB = new Set(tokenize(b))
  const intersection = [...tokensA].filter((t) => tokensB.has(t))
  const union = new Set([...tokensA, ...tokensB])
  return union.size > 0 ? intersection.length / union.size : 0
}
