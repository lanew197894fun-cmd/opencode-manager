/**
 * distillation/index.ts — 蒸餾系統主模組
 *
 * 當 session compaction 完成時自動捕捉大模型的「黃金標準」輸出，
 * 儲存為影子範例（shadow examples），供後續蒸餾、Few-Shot 注入使用。
 *
 * 整合點：
 * - Bus.subscribe(Compacted) → 自動儲存壓縮摘要為影子範例
 *
 * 使用方式：
 *   import { Distillation } from "@/distillation"
 *   await Distillation.init()  // 在 session 初始化時呼叫
 */

import { Bus } from "../bus"
import { Log } from "../util/log"
import { SessionCompaction } from "../session/compaction"
import { Session } from "../session"
import * as ShadowStore from "./shadow-store"

export namespace Distillation {
  const log = Log.create({ service: "distillation" })

  let initialized = false

  /** 影子範例儲存 */
  export const storeShadow = ShadowStore.storeShadow
  /** 召回影子範例 */
  export const recallShadow = ShadowStore.recallShadow
  /** 影子範例統計 */
  export const shadowStats = ShadowStore.shadowStats
  /** 搜尋影子範例 */
  export const searchShadow = ShadowStore.searchShadow
  /** 清理影子範例 */
  export const cleanupShadow = ShadowStore.cleanupShadow
  /** 計算相似度 */
  export const calcSimilarity = ShadowStore.calcSimilarity

  /**
   * 初始化蒸餾系統 — 註冊 bus listener 在 compaction 發生時自動捕捉範例
   * idempotent，僅首次呼叫生效。
   */
  export async function init(): Promise<void> {
    if (initialized) return
    initialized = true

    log.info("distillation system initializing")

    Bus.subscribe(SessionCompaction.Event.Compacted, async (event) => {
      const { sessionID } = event.properties
      try {
        const msgs = await Session.messages({ sessionID })
        const compactMsg = msgs.find((m: any) => m.info.role === "assistant" && m.info.summary === true)

        if (!compactMsg) {
          log.debug("compaction event but no summary message found", { sessionID })
          return
        }

        const textParts = compactMsg.parts.filter((p: any) => p.type === "text")
        if (!textParts.length) {
          log.debug("compaction message has no text parts", { sessionID })
          return
        }

        const shadowResponse = textParts
          .map((p: any) => p.text || "")
          .join("\n")
          .trim()
        if (!shadowResponse || shadowResponse.length < 50) {
          log.debug("compaction summary too short, skipping shadow store", {
            sessionID,
            len: shadowResponse.length,
          })
          return
        }

        const userMsgs = msgs.filter(
          (m: any) => m.info.role === "user" && !m.parts.some((p: any) => p.type === "compaction"),
        )
        const latestPrompt = userMsgs.length > 0 ? userMsgs[userMsgs.length - 1] : null
        const prompt = latestPrompt
          ? latestPrompt.parts
              .map((p: any) => (p.type === "text" ? p.text : ""))
              .join(" ")
              .slice(0, 500)
          : "session compaction summary"

        const providerID = (compactMsg.info as any).providerID || "unknown"
        const modelID = (compactMsg.info as any).modelID || "unknown"
        const modelUsed = `${providerID}/${modelID}`

        const result = await ShadowStore.storeShadow({
          sessionID,
          prompt,
          shadowResponse,
          modelUsed,
          taskType: "compaction-summary",
        })

        log.info("shadow example captured from compaction", {
          sessionID,
          id: result.id,
          modelUsed,
          responseLen: shadowResponse.length,
        })
      } catch (err) {
        log.warn("failed to capture shadow example from compaction", {
          sessionID,
          error: err instanceof Error ? err.message : String(err),
        })
      }
    })

    log.info("distillation system ready")
  }

  /**
   * 檢查蒸餾系統是否已初始化
   */
  export function isInitialized(): boolean {
    return initialized
  }
}
