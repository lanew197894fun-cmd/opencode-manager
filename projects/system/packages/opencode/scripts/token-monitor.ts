#!/usr/bin/env bun
/**
 * Token 用量監控儀表板
 *
 * 直接讀取 opencode SQLite 資料庫，顯示各 provider/model 的 token 消耗與快取命中率。
 *
 * 用法:
 *   bun run scripts/token-monitor.ts              # 預設顯示最近 7 天
 *   bun run scripts/token-monitor.ts --days 30     # 最近 30 天
 *   bun run scripts/token-monitor.ts --days 0      # 今天
 *   bun run scripts/token-monitor.ts --all         # 全部歷史
 *   bun run scripts/token-monitor.ts --watch       # 持續監控（每 30 秒刷新）
 */

import { Database } from "bun:sqlite"

const HOME = process.env.HOME || process.env.USERPROFILE || ""
const DB_PATH = `${HOME}/.local/share/opencode/opencode-local.db`

const args = process.argv.slice(2)
const dayIdx = args.indexOf("--days")
const dayVal = dayIdx >= 0 ? parseInt(args[dayIdx + 1]) : 7
const showAll = args.includes("--all")
const watchMode = args.includes("--watch")
const days = showAll ? undefined : dayVal

function openDB() {
  const db = new Database(DB_PATH, { readonly: true })
  db.run("PRAGMA journal_mode = WAL")
  return db
}

interface ModelStat {
  msgs: number
  tokIn: number
  tokOut: number
  tokRsn: number
  cacheRead: number
  cacheWrite: number
  cost: number
}

function run() {
  const db = openDB()

  // 條件: assistant 訊息且有 token 資料
  const whereClause = `WHERE json_extract(data, '$.role') = 'assistant'
    AND json_extract(data, '$.tokens.input') IS NOT NULL
    ${days !== undefined ? `AND time_created >= ${Date.now() - days * 86400000}` : ""}`

  const rows = db
    .query(
      `
    SELECT
      json_extract(data, '$.providerID') AS provider,
      json_extract(data, '$.modelID') AS model,
      json_extract(data, '$.cost') AS cost,
      json_extract(data, '$.tokens.input') AS tok_in,
      json_extract(data, '$.tokens.output') AS tok_out,
      json_extract(data, '$.tokens.reasoning') AS tok_rsn,
      json_extract(data, '$.tokens.cache.read') AS cache_read,
      json_extract(data, '$.tokens.cache.write') AS cache_write,
      json_extract(data, '$.tokens.total') AS tok_total,
      time_created
    FROM message
    ${whereClause}
    ORDER BY time_created
  `,
    )
    .all() as Array<{
    provider: string
    model: string
    cost: number
    tok_in: number
    tok_out: number
    tok_rsn: number
    cache_read: number
    cache_write: number
    tok_total: number
    time_created: number
  }>

  db.close()

  if (rows.length === 0) {
    console.log("無資料")
    return
  }

  // ── 依 model key 聚合 ──
  const modelMap = new Map<string, ModelStat>()
  const dayMap = new Map<string, { tokIn: number; tokOut: number; cost: number }>()

  for (const r of rows) {
    const key = `${r.provider || "?"}/${r.model || "?"}`
    const prev = modelMap.get(key) || { msgs: 0, tokIn: 0, tokOut: 0, tokRsn: 0, cacheRead: 0, cacheWrite: 0, cost: 0 }
    prev.msgs++
    prev.tokIn += r.tok_in || 0
    prev.tokOut += r.tok_out || 0
    prev.tokRsn += r.tok_rsn || 0
    prev.cacheRead += r.cache_read || 0
    prev.cacheWrite += r.cache_write || 0
    prev.cost += r.cost || 0
    modelMap.set(key, prev)

    const day = new Date(r.time_created).toISOString().slice(0, 10)
    const dPrev = dayMap.get(day) || { tokIn: 0, tokOut: 0, cost: 0 }
    dPrev.tokIn += r.tok_in || 0
    dPrev.tokOut += r.tok_out || 0
    dPrev.cost += r.cost || 0
    dayMap.set(day, dPrev)
  }

  // ── 全域總計 ──
  let totMsgs = 0,
    totIn = 0,
    totOut = 0,
    totRsn = 0,
    totCr = 0,
    totCw = 0,
    totCost = 0
  for (const s of modelMap.values()) {
    totMsgs += s.msgs
    totIn += s.tokIn
    totOut += s.tokOut
    totRsn += s.tokRsn
    totCr += s.cacheRead
    totCw += s.cacheWrite
    totCost += s.cost
  }
  const totAll = totIn + totOut + totRsn + totCr + totCw
  const cacheHitRate = totCr + totCw > 0 ? (totCr / (totCr + totCw)) * 100 : 0

  // ---- 輸出 ----
  const W = 58

  function sep(c = "─") {
    return c.repeat(W)
  }

  function row(lbl: string, val: string) {
    const pad = W - lbl.length - val.length
    return ` ${lbl}${" ".repeat(Math.max(0, pad))}${val}`
  }

  function fmt(n: number): string {
    if (n >= 1_000_000_000) return `${(n / 1_000_000_000).toFixed(2)}B`
    if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(2)}M`
    if (n >= 1_000) return `${(n / 1_000).toFixed(1)}K`
    return n.toLocaleString()
  }

  const now = new Date()
  const periodLabel = days !== undefined ? `最近 ${days === 0 ? "今天" : `${days} 天`}` : "全部歷史"

  console.log()
  console.log(`  ${"═".repeat(W)}`)
  console.log(`  ${"TOKEN 用量監控".padStart((W + 14) / 2)}`)
  console.log(`  ${periodLabel.padStart((W + periodLabel.length) / 2)}`)
  console.log(`  ${`${now.toISOString().slice(0, 19).replace("T", " ")}`.padStart((W + 22) / 2)}`)
  console.log(`  ${"═".repeat(W)}`)
  console.log()

  // ── 摘要 ──
  console.log(`  ┌─${sep("─")}─┐`)
  console.log(`  │  ${"📊 摘要".padEnd(W)}  │`)
  console.log(`  ├─${sep("─")}─┤`)
  console.log(`  │${row("訊息數", totMsgs.toLocaleString())}  │`)
  console.log(`  │${row("Input tokens", fmt(totIn))}  │`)
  console.log(`  │${row("Output tokens", fmt(totOut))}  │`)
  console.log(`  │${row("Reasoning tokens", fmt(totRsn))}  │`)
  console.log(`  │${row("Cache read (命中)", fmt(totCr))}  │`)
  console.log(`  │${row("Cache write (寫入)", fmt(totCw))}  │`)
  console.log(`  │${row("總 tokens", fmt(totAll))}  │`)
  console.log(`  │${row("快取命中率", `${cacheHitRate.toFixed(1)}%`)}  │`)
  console.log(`  │${row("總花費", `$${totCost.toFixed(4)}`)}  │`)
  console.log(`  └─${sep("─")}─┘`)
  console.log()

  // ── Model 排行 ──
  const sorted = [...modelMap.entries()].sort((a, b) => b[1].tokIn - a[1].tokIn)

  console.log(`  ┌─${sep("─")}─┐`)
  console.log(`  │  ${"🤖 Model 用量排行".padEnd(W)}  │`)
  console.log(`  ├─${sep("─")}─┤`)

  for (const [key, s] of sorted) {
    const total = s.tokIn + s.tokOut + s.tokRsn + s.cacheRead + s.cacheWrite
    const hitRate = s.cacheRead + s.cacheWrite > 0 ? (s.cacheRead / (s.cacheRead + s.cacheWrite)) * 100 : 0
    const pct = totAll > 0 ? (total / totAll) * 100 : 0

    console.log(`  │  ${key.padEnd(W - 6)}  │`)
    console.log(`  │${row("  訊息數", `${s.msgs}`)}  │`)
    console.log(`  │${row("  Input", fmt(s.tokIn))}  │`)
    console.log(`  │${row("  Output", fmt(s.tokOut))}  │`)
    console.log(`  │${row("  快取命中率", `${hitRate.toFixed(1)}%`)}  │`)
    console.log(`  │${row("  佔比", `${pct.toFixed(1)}%`)}  │`)
    console.log(`  │${row("  花費", `$${s.cost.toFixed(4)}`)}  │`)
    console.log(`  ├─${sep("─")}─┤`)
  }

  // 移除最後一個分隔線，加底部邊框
  const moveUp = "\x1B[1A"
  process.stdout.write(moveUp.repeat(1))
  console.log(`  └─${sep("─")}─┘`)
  console.log()

  // ── 每日趨勢（最近 14 天）──
  const sortedDays = [...dayMap.entries()].sort((a, b) => a[0].localeCompare(b[0]))
  const recentDays = sortedDays.slice(-14)

  if (recentDays.length > 0) {
    console.log(`  ┌─${sep("─")}─┐`)
    console.log(`  │  ${"📅 每日趨勢（最近 14 天）".padEnd(W)}  │`)
    console.log(`  ├─${sep("─")}─┤`)

    const maxTok = Math.max(...recentDays.map(([, v]) => v.tokIn + v.tokOut))
    const barMax = 20

    for (const [day, v] of recentDays) {
      const total = v.tokIn + v.tokOut
      const barLen = maxTok > 0 ? Math.max(1, Math.floor((total / maxTok) * barMax)) : 1
      const bar = "▓".repeat(barLen) + "░".repeat(Math.max(0, barMax - barLen))
      const label = day.slice(5) // MM-DD
      console.log(`  │  ${label} ${bar} ${fmt(total).padStart(8)} │`)
    }
    console.log(`  └─${sep("─")}─┘`)
    console.log()
  }

  // ── 總結 ──
  console.log(`  ${"─".repeat(W)}`)
  console.log(`  DB: ${DB_PATH}`)
  console.log(`  資料筆數: ${rows.length} 條 assistant 訊息`)
  console.log()
}

if (watchMode) {
  console.clear()
  run()
  setInterval(() => {
    console.clear()
    run()
  }, 30_000)
} else {
  run()
}
