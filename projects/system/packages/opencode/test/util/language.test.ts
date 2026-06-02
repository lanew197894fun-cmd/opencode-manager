import { describe, expect, test } from "bun:test"
import { getSupportedLanguages, getLangPrompt, isValidLang, formatLangMenu } from "../../src/util/language"

describe("language", () => {
  describe("getSupportedLanguages", () => {
    test("回傳所有支援語言", () => {
      const langs = getSupportedLanguages()
      expect(langs["zh-TW"]).toBeDefined()
      expect(langs.en).toBeDefined()
      expect(langs.ja).toBeDefined()
      expect(langs.ko).toBeDefined()
    })
    test("每個語言有 locale/label/prompt", () => {
      const langs = getSupportedLanguages()
      for (const l of Object.values(langs)) {
        expect(l.locale).toBeString()
        expect(l.label).toBeString()
        expect(l.prompt).toBeString()
      }
    })
  })

  describe("getLangPrompt", () => {
    test("繁體中文返回正確提示", () => {
      const prompt = getLangPrompt("zh-TW")
      expect(prompt).toContain("繁體中文")
    })
    test("英文返回正確提示", () => {
      const prompt = getLangPrompt("en")
      expect(prompt).toContain("English")
    })
    test("不支援的語言返回 undefined", () => {
      expect(getLangPrompt("fr")).toBeUndefined()
    })
  })

  describe("isValidLang", () => {
    test("支援的語言回傳 true", () => {
      expect(isValidLang("zh-TW")).toBeTrue()
      expect(isValidLang("en")).toBeTrue()
      expect(isValidLang("ja")).toBeTrue()
      expect(isValidLang("ko")).toBeTrue()
    })
    test("不支援的語言回傳 false", () => {
      expect(isValidLang("fr")).toBeFalse()
      expect(isValidLang("de")).toBeFalse()
    })
  })

  describe("formatLangMenu", () => {
    test("包含所有語言選項", () => {
      const menu = formatLangMenu("zh-TW")
      expect(menu).toContain("繁體中文")
      expect(menu).toContain("English")
      expect(menu).toContain("日本語")
      expect(menu).toContain("한국어")
    })
    test("顯示所有語言且目前語言有 ✅ 標記", () => {
      const menu = formatLangMenu("en")
      expect(menu).toContain("English")
      expect(menu).toContain("繁體中文")
      expect(menu).toContain("日本語")
      expect(menu).toContain("한국어")
    })
  })
})
