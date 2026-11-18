import { describe, test, expect } from "bun:test"
import {
  detectDegenerateReasoning,
  MAX_REASONING_CHARS,
  REASONING_REPEAT_MIN_CHARS,
} from "../../src/session/reasoning-degenerate"

describe("degenerate reasoning detection", () => {
  test("ignores short reasoning", () => {
    expect(detectDegenerateReasoning("讓我先看看檔案結構。\n然後讀取相關程式碼。")).toBeUndefined()
  })

  test("ignores empty input", () => {
    expect(detectDegenerateReasoning("")).toBeUndefined()
  })

  test("detects the observed repetition loop", () => {
    const loop = Array.from({ length: 6000 }, () => "（執行）").join("\n")
    const reason = detectDegenerateReasoning(loop)
    expect(reason).toBeDefined()
    expect(reason).toContain("退化重複")
  })

  test("detects repetition before the absolute size limit", () => {
    const loop = Array.from({ length: 2000 }, () => "（執行）").join("\n")
    expect(loop.length).toBeGreaterThan(REASONING_REPEAT_MIN_CHARS)
    expect(loop.length).toBeLessThan(MAX_REASONING_CHARS)
    expect(detectDegenerateReasoning(loop)).toBeDefined()
  })

  test("detects long reasoning without structure", () => {
    const text = "x".repeat(MAX_REASONING_CHARS + 10)
    const reason = detectDegenerateReasoning(text)
    expect(reason).toBeDefined()
    expect(reason).toContain("缺乏結構")
  })

  test("allows long but varied reasoning", () => {
    const varied = Array.from({ length: 5000 }, (_, i) => `步驟 ${i}：檢查第 ${i} 個檔案的第 ${i * 3} 行內容`).join(
      "\n",
    )
    expect(varied.length).toBeGreaterThan(MAX_REASONING_CHARS)
    expect(detectDegenerateReasoning(varied)).toBeUndefined()
  })

  test("tolerates minor repetition below the threshold", () => {
    const lines = Array.from({ length: 100 }, (_, i) => `段落 ${i}`)
    const text = lines.join("\n")
    expect(detectDegenerateReasoning(text)).toBeUndefined()
  })
})
