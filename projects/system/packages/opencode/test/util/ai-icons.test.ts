import { describe, expect, test } from "bun:test"
import {
  getWorkIcon,
  getPluginIcon,
  getToolIcon,
  getStatusIcon,
  getAIIcon,
  getDisplayWidth,
  registerIcons,
  getAllIcons,
} from "../../src/util/ai-icons"

describe("ai-icons", () => {
  // ─── work icons ───
  describe("getWorkIcon", () => {
    test("精確匹配", () => {
      expect(getWorkIcon("code_review")).toBe("🔍")
    })
    test("部分匹配", () => {
      expect(getWorkIcon("I need to code review this")).toBe("🔍")
    })
    test("大小寫不敏感", () => {
      expect(getWorkIcon("CODE REVIEW")).toBe("🔍")
    })
    test("連字符/底線/空格皆可", () => {
      expect(getWorkIcon("code-review")).toBe("🔍")
      expect(getWorkIcon("code review")).toBe("🔍")
    })
    test("未匹配時回預設", () => {
      expect(getWorkIcon("unknown task")).toBe("🤖")
    })
    test("debugging 匹配", () => {
      expect(getWorkIcon("debugging something")).toBe("🐛")
    })
    test("deployment 匹配", () => {
      expect(getWorkIcon("deployment")).toBe("🚀")
    })
  })

  // ─── plugin icons ───
  describe("getPluginIcon", () => {
    test("精確匹配插件名稱", () => {
      expect(getPluginIcon("memory")).toBe("🧠")
    })
    test("部分匹配", () => {
      expect(getPluginIcon("memory-lancedb-pro")).toBe("🧠")
    })
    test("AI 關鍵字推斷", () => {
      expect(getPluginIcon("my-ai-plugin")).toBe("🤖")
    })
    test("知識庫推斷", () => {
      expect(getPluginIcon("knowledge-base")).toBe("📚")
    })
    test("未匹配時回預設", () => {
      expect(getPluginIcon("something-else")).toBe("🤖")
    })
  })

  // ─── tool prefix icons ───
  describe("getToolIcon", () => {
    test("前綴匹配", () => {
      expect(getToolIcon("knowledge/save")).toBe("📚")
    })
    test("部分匹配前綴", () => {
      expect(getToolIcon("debug/mode")).toBe("🔧")
    })
    test("未匹配時回預設", () => {
      expect(getToolIcon("unknown/tool")).toBe("🤖")
    })
  })

  // ─── status icons ───
  describe("getStatusIcon", () => {
    test("active", () => expect(getStatusIcon("active")).toBe("✅"))
    test("inactive", () => expect(getStatusIcon("inactive")).toBe("⏸️"))
    test("development", () => expect(getStatusIcon("development")).toBe("🔧"))
    test("error", () => expect(getStatusIcon("error")).toBe("❌"))
    test("unknown", () => expect(getStatusIcon("unknown")).toBe("❓"))
    test("status_debug", () => expect(getStatusIcon("status_debug")).toBe("🔧"))
  })

  // ─── unified getAIIcon ───
  describe("getAIIcon", () => {
    test("系統狀態精確匹配", () => {
      expect(getAIIcon("status_debug")).toBe("🔧")
    })
    test("工作情境匹配", () => {
      expect(getAIIcon("code review")).toBe("🔍")
    })
    test("工具前綴匹配（斜線分隔）", () => {
      expect(getAIIcon("knowledge/save")).toBe("📚")
    })
    test("未匹配時回預設", () => {
      expect(getAIIcon("completely unknown thing")).toBe("🤖")
    })
  })

  // ─── display width ───
  describe("getDisplayWidth", () => {
    test("ascii 字元寬度為 1", () => {
      expect(getDisplayWidth("abc")).toBe(3)
    })
    test("emoji 寬度為 2", () => {
      expect(getDisplayWidth("🔍")).toBe(2)
      expect(getDisplayWidth("🚀")).toBe(2)
    })
    test("混合字串", () => {
      expect(getDisplayWidth("a🔍b")).toBe(4)
    })
    test("CJK 字元寬度為 2", () => {
      expect(getDisplayWidth("測試")).toBe(4)
    })
  })

  // ─── registerIcons (擴展 API) ───
  describe("registerIcons", () => {
    test("註冊自定義工作圖示", () => {
      registerIcons("work", { my_custom: "🎯" })
      expect(getWorkIcon("my_custom")).toBe("🎯")
    })
    test("註冊自定義插件圖示", () => {
      registerIcons("plugin", { my_plugin: "🎯" })
      expect(getPluginIcon("my_plugin")).toBe("🎯")
    })
    test("註冊自定義工具前綴圖示", () => {
      registerIcons("tool", { custom_tool: "🎯" })
      expect(getToolIcon("custom_tool/foo")).toBe("🎯")
    })
    test("註冊自定義狀態圖示", () => {
      registerIcons("status", { custom_status: "🎯" })
      expect(getStatusIcon("custom_status")).toBe("🎯")
    })
    test("擴充圖示不影響既有基底", () => {
      expect(getWorkIcon("code_review")).toBe("🔍")
    })
  })

  // ─── getAllIcons ───
  describe("getAllIcons", () => {
    test("回傳完整合併的圖示表", () => {
      const all = getAllIcons()
      expect(all.code_review).toBe("🔍")
      expect(all.memory).toBe("🧠")
      expect(all.status_debug).toBe("🔧")
    })
  })
})
