import { describe, expect, test } from "bun:test"
import { Process } from "../../src/util/process"
import { tmpdir } from "../fixture/fixture"

function worker(source: string) {
  return `
import * as S from ${JSON.stringify(new URL("../../src/distillation/shadow-store.ts", import.meta.url).pathname)}
${source}
`
}

function runWithIsolatedData(xdg: string, source: string) {
  return Process.run([process.execPath, "-e", worker(source)], {
    env: { XDG_DATA_HOME: xdg },
    cwd: new URL("../..", import.meta.url).pathname,
  })
}

function json(result: Awaited<ReturnType<typeof runWithIsolatedData>>) {
  if (result.code !== 0) throw new Error(result.stderr.toString())
  return JSON.parse(result.stdout.toString())
}

describe("distillation.calcSimilarity", () => {
  test("完全相同 / 完全不同 / 空字串", async () => {
    await using tmp = await tmpdir()
    const data = json(
      await runWithIsolatedData(
        tmp.path,
        `console.log(JSON.stringify({
          same: S.calcSimilarity("測試 修復 千問", "測試 修復 千問"),
          diff: S.calcSimilarity("測試 修復 千問", "天氣 預報 台北"),
          emptyA: S.calcSimilarity("", "測試"),
          emptyB: S.calcSimilarity("測試", ""),
          bothEmpty: S.calcSimilarity("", ""),
          caseInsensitive: S.calcSimilarity("Qwen API", "qwen api"),
        }))`,
      ),
    )
    expect(data.same).toBe(1)
    expect(data.diff).toBe(0)
    expect(data.emptyA).toBe(0)
    expect(data.emptyB).toBe(0)
    expect(data.bothEmpty).toBe(0)
    expect(data.caseInsensitive).toBe(1)
  })

  test("CJK bigram 部分重疊介於 0 與 1", async () => {
    await using tmp = await tmpdir()
    const data = json(
      await runWithIsolatedData(
        tmp.path,
        `const score = S.calcSimilarity("修復 千問 代理 啟動", "修復 千問 代理 連線")
console.log(JSON.stringify({ score }))`,
      ),
    )
    expect(data.score).toBeGreaterThan(0)
    expect(data.score).toBeLessThan(1)
  })
})

describe("distillation.shadow-store", () => {
  test("storeShadow 寫入、recallShadow 依 taskType 召回、統計與清理", async () => {
    await using tmp = await tmpdir()
    const data = json(
      await runWithIsolatedData(
        tmp.path,
        `const prompt = "測試 千問 模型認知 協助修復 qwen2api-dev 跨裝置 啟動路徑"
const r1 = await S.storeShadow({
  sessionID: "ses_test",
  prompt,
  shadowResponse: "用戶要求修復 qwen2api-dev，重點是跨裝置指啟動路徑而非連線。先讀 ARCHITECTURE.md 再查找硬編碼路径。".repeat(3),
  modelUsed: "qwen-proxy/Qwen3.6-Max-Preview",
  taskType: "max-preview-distillation",
})
const r2 = await S.storeShadow({
  sessionID: "ses_test",
  prompt: "完全不同的主題 天氣 預報 台北",
  shadowResponse: "今天台北多雲午後有雨，氣溫 22 到 28 度，記得帶傘。".repeat(4),
  modelUsed: "qwen-proxy/Qwen3.6-Max-Preview",
  taskType: "weather",
})
const recall = await S.recallShadow(prompt, 3, "max-preview-distillation")
const stats = await S.shadowStats()
const search = await S.searchShadow("qwen2api")
const cleaned = await S.cleanupShadow({ maxAgeDays: 90, minUsage: 0, maxExamples: 200 })
console.log(JSON.stringify({
  ids: [r1.id, r2.id],
  recall,
  stats,
  searchCount: search.length,
  cleaned,
}))`,
      ),
    )
    expect(data.ids[0]).toMatch(/^shadow-/)
    expect(data.recall.length).toBe(1)
    expect(data.recall[0].prompt).toContain("qwen2api-dev")
    expect(data.recall[0].similarityScore).toBeGreaterThan(0.5)
    expect(data.stats.total).toBe(2)
    expect(data.stats.byTask["max-preview-distillation"]).toBe(1)
    expect(data.stats.byTask["weather"]).toBe(1)
    expect(data.stats.byModel["qwen-proxy/Qwen3.6-Max-Preview"]).toBe(2)
    expect(data.searchCount).toBeGreaterThanOrEqual(1)
    expect(data.cleaned.kept).toBe(2)
  }, 30000)

  test("storeShadow 預設值與 prompt 截斷至 500 字", async () => {
    await using tmp = await tmpdir()
    const data = json(
      await runWithIsolatedData(
        tmp.path,
        `const longPrompt = "修復".repeat(400)
const { id } = await S.storeShadow({
  sessionID: "ses_default",
  prompt: longPrompt,
  shadowResponse: "足夠長的影子回應內容".repeat(8),
})
const path = await import("path")
const raw = JSON.parse(await (await import("fs/promises")).readFile(
  path.join(process.env.XDG_DATA_HOME, "opencode", "shadow", id + ".json"),
  "utf-8",
))
console.log(JSON.stringify({ entry: raw, promptLen: raw.prompt.length }))`,
      ),
    )
    expect(data.entry.modelUsed).toBe("unknown")
    expect(data.entry.taskType).toBe("general")
    expect(data.entry.similarityScore).toBeNull()
    expect(data.entry.usageCount).toBe(0)
    expect(data.promptLen).toBe(500)
  }, 30000)

  test("recallShadow 遵守 limit 且累加 usageCount", async () => {
    await using tmp = await tmpdir()
    const data = json(
      await runWithIsolatedData(
        tmp.path,
        `for (let i = 0; i < 3; i++) {
  await S.storeShadow({
    sessionID: "ses_limit",
    prompt: "相同主題 " + i,
    shadowResponse: "影子回應內容 " + i,
    modelUsed: "test/model",
    taskType: "limit-test",
  })
}
const first = await S.recallShadow("相同主題", 2, "limit-test")
const statsAfter = await S.shadowStats()
console.log(JSON.stringify({ count: first.length, neverUsed: statsAfter.neverUsed }))`,
      ),
    )
    expect(data.count).toBe(2)
    expect(data.neverUsed).toBe(1)
  }, 30000)

  test("recallShadow 無資料或 taskType 不符時回傳空陣列", async () => {
    await using tmp = await tmpdir()
    const data = json(
      await runWithIsolatedData(
        tmp.path,
        `const empty = await S.recallShadow("任何查詢")
await S.storeShadow({
  sessionID: "ses_filter",
  prompt: "測試主題",
  shadowResponse: "影子回應內容",
  taskType: "weather",
})
const filtered = await S.recallShadow("測試主題", 3, "coding")
console.log(JSON.stringify({ empty, filtered }))`,
      ),
    )
    expect(data.empty).toEqual([])
    expect(data.filtered).toEqual([])
  }, 30000)

  test("recallShadow minSimilarity 門檻過濾低相似度且向後相容", async () => {
    await using tmp = await tmpdir()
    const data = json(
      await runWithIsolatedData(
        tmp.path,
        `await S.storeShadow({ sessionID: "ses_thr", prompt: "修復 千問 代理 啟動 路徑", shadowResponse: "回應", taskType: "thr" })
await S.storeShadow({ sessionID: "ses_thr", prompt: "天氣 預報 台北 下雨", shadowResponse: "回應", taskType: "thr" })
const query = "修復 千問 代理 啟動 路徑"
const noThreshold = await S.recallShadow(query, 3, "thr")
const withThreshold = await S.recallShadow(query, 3, "thr", 0.6)
console.log(JSON.stringify({ noThreshold: noThreshold.length, withThreshold: withThreshold.length, score: withThreshold[0]?.similarityScore }))`,
      ),
    )
    expect(data.noThreshold).toBe(2)
    expect(data.withThreshold).toBe(1)
    expect(data.score).toBe(1)
  }, 30000)

  test("shadowStats 空目錄與損壞檔不崩潰", async () => {
    await using tmp = await tmpdir()
    const data = json(
      await runWithIsolatedData(
        tmp.path,
        `const fs = await import("fs/promises")
const path = await import("path")
const empty = await S.shadowStats()
const dir = path.join(process.env.XDG_DATA_HOME, "opencode", "shadow")
await fs.writeFile(path.join(dir, "broken.json"), "not-json")
await fs.writeFile(path.join(dir, "no-id.json"), JSON.stringify({ prompt: "x" }))
await S.storeShadow({ sessionID: "ses_stats", prompt: "統計", shadowResponse: "回應", similarityScore: 0.75 })
const stats = await S.shadowStats()
console.log(JSON.stringify({ empty, stats }))`,
      ),
    )
    expect(data.empty.total).toBe(0)
    expect(data.empty.byModel).toEqual({})
    expect(data.empty.avgSimilarity).toBeNull()
    expect(data.stats.total).toBe(3)
    expect(data.stats.byModel.unknown).toBe(1)
    expect(data.stats.byTask.general).toBe(1)
    expect(data.stats.avgSimilarity).toBe(0.75)
    expect(data.stats.oldest).toBeTruthy()
  }, 30000)

  test("searchShadow 依關鍵字排序並截斷 prompt", async () => {
    await using tmp = await tmpdir()
    const data = json(
      await runWithIsolatedData(
        tmp.path,
        `await S.storeShadow({
  sessionID: "ses_search",
  prompt: "在回應中提及關鍵字 alpha",
  shadowResponse: "內文提到 alpha",
  taskType: "search-test",
})
await S.storeShadow({
  sessionID: "ses_search",
  prompt: "完全無關的主題",
  shadowResponse: "沒有關鍵字",
  taskType: "search-test",
})
const results = await S.searchShadow("ALPHA")
console.log(JSON.stringify({ results }))`,
      ),
    )
    expect(data.results.length).toBe(1)
    expect(data.results[0].prompt).toContain("alpha")
    expect(data.results[0].prompt.length).toBeLessThanOrEqual(120)
  }, 30000)

  test("cleanupShadow 移除超限最舊範例並保留上限", async () => {
    await using tmp = await tmpdir()
    const data = json(
      await runWithIsolatedData(
        tmp.path,
        `for (let i = 0; i < 5; i++) {
  await S.storeShadow({ sessionID: "ses_cleanup", prompt: "範例 " + i, shadowResponse: "回應 " + i })
}
const result = await S.cleanupShadow({ maxAgeDays: 90, minUsage: 0, maxExamples: 2 })
const stats = await S.shadowStats()
console.log(JSON.stringify({ result, total: stats.total }))`,
      ),
    )
    expect(data.result.removed).toBe(3)
    expect(data.result.kept).toBe(2)
    expect(data.total).toBe(2)
    expect(data.result.reason).toContain("超出上限")
  }, 30000)

  test("cleanupShadow 空資料不移除任何範例", async () => {
    await using tmp = await tmpdir()
    const data = json(await runWithIsolatedData(tmp.path, `console.log(JSON.stringify(await S.cleanupShadow()))`))
    expect(data.removed).toBe(0)
    expect(data.kept).toBe(0)
  }, 30000)
})

describe("distillation.index", () => {
  test("Distillation 重新導出全部 shadow-store API 且初始化幂等", async () => {
    await using tmp = await tmpdir()
    const data = json(
      await runWithIsolatedData(
        tmp.path,
        `const D = await import(${JSON.stringify(new URL("../../src/distillation/index.ts", import.meta.url).pathname)})
const I = await import(${JSON.stringify(new URL("../../src/project/instance.ts", import.meta.url).pathname)})
const api = ["storeShadow", "recallShadow", "shadowStats", "searchShadow", "cleanupShadow", "calcSimilarity"]
const exported = api.map((name) => typeof D.Distillation[name])
const before = D.Distillation.isInitialized()
await I.Instance.provide({
  directory: process.env.XDG_DATA_HOME,
  fn: async () => {
    await D.Distillation.init()
    const afterFirst = D.Distillation.isInitialized()
    await D.Distillation.init()
    const afterSecond = D.Distillation.isInitialized()
    console.log(JSON.stringify({ exported, before, afterFirst, afterSecond }))
  },
})`,
      ),
    )
    expect(data.exported.every((t: string) => t === "function")).toBe(true)
    expect(data.before).toBe(false)
    expect(data.afterFirst).toBe(true)
    expect(data.afterSecond).toBe(true)
  }, 30000)
})
