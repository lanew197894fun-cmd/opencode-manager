import { BusEvent } from "@/bus/bus-event"
import { Bus } from "@/bus"
import { Session } from "."
import { SessionID, MessageID, PartID } from "./schema"
import { Instance } from "../project/instance"
import { Provider } from "../provider/provider"
import { MessageV2 } from "./message-v2"
import { z } from "@/lib/zod"
import { Token } from "../util/token"
import { Log } from "../util/log"
import { SysLoad } from "@/util/load"
import { SessionProcessor } from "./processor"
import { fn } from "@/util/fn"
import { Agent } from "@/agent/agent"
import { Plugin } from "@/plugin"
import { Config } from "@/config/config"
import { ProviderTransform } from "@/provider/transform"
import { ModelID, ProviderID } from "@/provider/schema"

export namespace SessionCompaction {
  const log = Log.create({ service: "session.compaction" })

  export const Event = {
    Compacted: BusEvent.define(
      "session.compacted",
      z.object({
        sessionID: SessionID.zod,
      }),
    ),
  }

  const COMPACTION_BUFFER = 30_000 // Increased from 20k to 30k to prevent false positives
  export const MAX_COMPACTION_RETRIES = 3

  export async function isOverflow(input: { tokens: MessageV2.Assistant["tokens"]; model: Provider.Model }) {
    const config = await Config.get()
    if (config.compaction?.auto === false) return false
    const context = input.model.limit.context
    if (context === 0) return false

    const count =
      input.tokens.total ||
      input.tokens.input + input.tokens.output + input.tokens.cache.read + input.tokens.cache.write

    const modelMaxOutput = input.model.limit.output || COMPACTION_BUFFER
    const reserved = config.compaction?.reserved ?? Math.min(COMPACTION_BUFFER, modelMaxOutput)
    const usable = input.model.limit.input
      ? Math.min(input.model.limit.input, context) - reserved
      : context - modelMaxOutput

    const maxTokens = config.compaction?.max_tokens
    const threshold = maxTokens ? Math.min(maxTokens, context - reserved) : usable
    return count >= threshold
  }

  const LOCAL_DIGEST_ITEM_LIMIT = 400
  const LOCAL_DIGEST_TOTAL_LIMIT = 6000
  const MIN_VALID_SUMMARY_LENGTH = 50

  export function validSummary(parts: { type: string; text?: string }[]) {
    const text = parts
      .filter((part) => part.type === "text")
      .map((part) => part.text ?? "")
      .join("")
      .trim()
    if (text.length < MIN_VALID_SUMMARY_LENGTH) return false
    if (text.startsWith("⚠️")) return false
    return true
  }

  function digestText(text: string, limit: number) {
    const clean = text.replace(/\s+/g, " ").trim()
    return clean.length > limit ? clean.slice(0, limit) + "…" : clean
  }

  // Pure local digest of a conversation. No LLM involved. Used when the
  // summarizer model is unavailable (quota exhausted, provider error) so the
  // session can still be compacted instead of dying with "stop".
  export function localDigest(messages: MessageV2.WithParts[]) {
    let goal = ""
    const activity: string[] = []
    let todos = ""
    let total = 0

    for (const msg of messages) {
      if (msg.info.role === "assistant" && msg.info.summary) continue
      for (const part of msg.parts) {
        if (part.type === "text") {
          if (!part.text.trim()) continue
          if (part.synthetic) continue
          if (!goal && msg.info.role === "user") goal = digestText(part.text, LOCAL_DIGEST_ITEM_LIMIT)
          continue
        }
        if (part.type !== "tool" || part.state.status !== "completed") continue
        if (part.tool === "todowrite") {
          todos = digestText(part.state.output, LOCAL_DIGEST_ITEM_LIMIT)
          continue
        }
        const entry = `${part.tool}: ${digestText(part.state.title || part.state.output, LOCAL_DIGEST_ITEM_LIMIT)}`
        if (total + entry.length > LOCAL_DIGEST_TOTAL_LIMIT) continue
        activity.push(entry)
        total += entry.length
      }
    }

    // Newest first: the most recent activity matters most after compaction.
    const recent: string[] = []
    let recentTotal = 0
    for (let i = messages.length - 1; i >= 0; i--) {
      const msg = messages[i]
      if (msg.info.role === "assistant" && msg.info.summary) continue
      for (const part of msg.parts) {
        if (part.type === "text") {
          if (!part.text.trim()) continue
          if (part.synthetic) continue
          const entry = `${msg.info.role}: ${digestText(part.text, LOCAL_DIGEST_ITEM_LIMIT)}`
          if (recentTotal + entry.length > LOCAL_DIGEST_TOTAL_LIMIT) continue
          recent.push(entry)
          recentTotal += entry.length
          continue
        }
        if (part.type !== "tool" || part.state.status !== "completed") continue
        if (part.tool === "todowrite") continue
        const entry = `${part.tool}: ${digestText(part.state.title || part.state.output, LOCAL_DIGEST_ITEM_LIMIT)}`
        if (recentTotal + entry.length > LOCAL_DIGEST_TOTAL_LIMIT) continue
        recent.push(entry)
        recentTotal += entry.length
      }
    }

    const lines = ["---", "## Goal", goal || "(no user request captured)", "", "## Recent activity"]
    if (recent.length === 0) lines.push("- (no activity captured)")
    else for (const entry of recent) lines.push(`- ${entry}`)
    lines.push("", "## Todos")
    lines.push(todos || "- (none recorded)")
    lines.push("", "## Note", "Local fallback digest — summarization model unavailable, no LLM summary produced.")
    lines.push("---")
    return lines.join("\n")
  }

  // Writes a locally generated summary in place of the LLM summary and keeps
  // the session alive. The assistant message is marked finished (no error) so
  // the prompt loop can continue with the digest as context.
  export async function localFallback(input: {
    message: MessageV2.Assistant
    messages: MessageV2.WithParts[]
    sessionID: SessionID
  }) {
    const digest = localDigest(input.messages)
    await Session.updatePart({
      id: PartID.ascending(),
      messageID: input.message.id,
      sessionID: input.sessionID,
      type: "text",
      synthetic: true,
      text: digest,
      time: {
        start: Date.now(),
        end: Date.now(),
      },
    })
    input.message.error = undefined
    input.message.finish = "stop"
    await Session.updateMessage(input.message)
    log.warn("compaction_local_fallback", {
      sessionID: input.sessionID,
      messageID: input.message.id,
    })
    Bus.publish(Event.Compacted, { sessionID: input.sessionID })
    return "continue" as const
  }

  export const PRUNE_MINIMUM = 20_000
  export const PRUNE_PROTECT = 40_000

  const PRUNE_PROTECTED_TOOLS = ["skill"]

  // goes backwards through parts until there are 40_000 tokens worth of tool
  // calls. then erases output of previous tool calls. idea is to throw away old
  // tool calls that are no longer relevant.
  export async function prune(input: { sessionID: SessionID }) {
    const config = await Config.get()
    if (config.compaction?.prune === false) return
    log.info("pruning")
    const msgs = await Session.messages({ sessionID: input.sessionID })
    let total = 0
    let pruned = 0
    const toPrune = []
    let turns = 0

    loop: for (let msgIndex = msgs.length - 1; msgIndex >= 0; msgIndex--) {
      const msg = msgs[msgIndex]
      if (msg.info.role === "user") turns++
      if (turns < 2) continue
      if (msg.info.role === "assistant" && msg.info.summary) break loop
      for (let partIndex = msg.parts.length - 1; partIndex >= 0; partIndex--) {
        const part = msg.parts[partIndex]
        if (part.type === "tool")
          if (part.state.status === "completed") {
            if (PRUNE_PROTECTED_TOOLS.includes(part.tool)) continue

            if (part.state.time.compacted) break loop
            const estimate = Token.estimate(part.state.output)
            total += estimate
            if (total > PRUNE_PROTECT) {
              pruned += estimate
              toPrune.push(part)
            }
          }
      }
    }
    log.info("found", { pruned, total })
    if (pruned > PRUNE_MINIMUM) {
      for (const part of toPrune) {
        if (part.state.status === "completed") {
          part.state.time.compacted = Date.now()
          await Session.updatePart(part)
        }
      }
      log.info("pruned", { count: toPrune.length })
    }
  }

  export async function process(input: {
    parentID: MessageID
    messages: MessageV2.WithParts[]
    sessionID: SessionID
    abort: AbortSignal
    auto: boolean
    overflow?: boolean
  }) {
    // Skip auto-compaction when system is severely overloaded — running an LLM
    // call for summarization would only make CPU contention worse.
    if (input.auto && SysLoad.saturation() > 1.5) {
      log.warn("compaction_skipped_overloaded", {
        saturation: SysLoad.saturation().toFixed(2),
      })
      return
    }

    if (input.abort.aborted) return "stop"

    const userMessage = input.messages.findLast((m) => m.info.id === input.parentID)!.info as MessageV2.User

    let messages = input.messages
    let replay: MessageV2.WithParts | undefined
    if (input.overflow) {
      const idx = input.messages.findIndex((m) => m.info.id === input.parentID)
      for (let i = idx - 1; i >= 0; i--) {
        const msg = input.messages[i]
        if (msg.info.role === "user" && !msg.parts.some((p) => p.type === "compaction")) {
          replay = msg
          messages = input.messages.slice(0, i)
          break
        }
      }
      const hasContent =
        replay && messages.some((m) => m.info.role === "user" && !m.parts.some((p) => p.type === "compaction"))
      if (!hasContent) {
        replay = undefined
        messages = input.messages
      }
    }

    const agent = await Agent.get("compaction")
    const model = agent.model
      ? await Provider.getModel(agent.model.providerID, agent.model.modelID)
      : await Provider.getModel(userMessage.model.providerID, userMessage.model.modelID)
    const msg = (await Session.updateMessage({
      id: MessageID.ascending(),
      role: "assistant",
      parentID: input.parentID,
      sessionID: input.sessionID,
      mode: "compaction",
      agent: "compaction",
      variant: userMessage.variant,
      summary: true,
      path: {
        cwd: Instance.directory,
        root: Instance.worktree,
      },
      cost: 0,
      tokens: {
        output: 0,
        input: 0,
        reasoning: 0,
        cache: { read: 0, write: 0 },
      },
      modelID: model.id,
      providerID: model.providerID,
      time: {
        created: Date.now(),
      },
    })) as MessageV2.Assistant
    const processor = SessionProcessor.create({
      assistantMessage: msg,
      sessionID: input.sessionID,
      model,
      abort: input.abort,
    })
    // Allow plugins to inject context or replace compaction prompt
    const compacting = await Plugin.trigger(
      "experimental.session.compacting",
      { sessionID: input.sessionID },
      { context: [], prompt: undefined },
    )
    const defaultPrompt = `You are a helpful AI assistant tasked with summarizing conversations.

Your task is to generate a structured summary of the conversation above. Focus exclusively on creating this summary. Ignore any questions, conversational elements, or reasoning processes that do not contribute to the summary.

The summary must include:
- What was done
- What is currently being worked on
- Which files are being modified
- What needs to be done next
- Key user requests, constraints, or preferences that should persist
- Important technical decisions and why they were made

Output ONLY the summary in the following structure:
---
## Goal
[What goal(s) is the user trying to accomplish?]

## Instructions
- [Important instructions from the user]
- [Relevant plans or specs]

## Discoveries
[Notable things learned during the conversation]

## Accomplished
[Work completed, work in progress, work remaining]

## Relevant files / directories
[Structured list of relevant files/directories]
---

Do not include any reasoning, thinking process, or conversational filler. Output only the structured summary.`

    const promptText = compacting.prompt ?? [defaultPrompt, ...compacting.context].join("\n\n")
    const msgs = structuredClone(messages)
    await Plugin.trigger("experimental.chat.messages.transform", {}, { messages: msgs })
    const result = await processor.process({
      user: userMessage,
      agent,
      abort: input.abort,
      sessionID: input.sessionID,
      tools: {},
      system: [],
      messages: [
        ...MessageV2.toModelMessages(msgs, model, { stripMedia: true }),
        {
          role: "user",
          content: [
            {
              type: "text",
              text: promptText,
            },
          ],
        },
      ],
      model,
    })

    // Summarizer failure (quota exhausted, provider error) or context overflow
    // must not kill the session. Fall back to a locally generated digest so the
    // conversation can still be compacted and the prompt loop can continue.
    // A short/placeholder summary (e.g. proxy "⚠️ no upstream") must also be
    // rejected: filterCompacted treats any finished summary as a valid boundary
    // and would silently drop the earlier history.
    const summaryParts = await MessageV2.parts(processor.message.id)
    const invalidSummary = !validSummary(summaryParts)
    const failed = result === "compact" || !!processor.message.error || invalidSummary
    if (failed) {
      log.warn("compaction_fallback", {
        sessionID: input.sessionID,
        reason:
          result === "compact"
            ? "context_overflow"
            : invalidSummary
              ? "invalid_summary"
              : processor.message.error?.name,
      })
      try {
        await localFallback({
          message: processor.message,
          messages: input.messages,
          sessionID: input.sessionID,
        })
      } catch (fallbackError) {
        log.error("compaction_local_fallback_failed", {
          sessionID: input.sessionID,
          error: String(fallbackError),
        })
        Bus.publish(Session.Event.Error, {
          sessionID: input.sessionID,
          error: MessageV2.fromError(fallbackError, { providerID: model.providerID }),
        })
        throw fallbackError
      }
    }

    if ((result === "continue" || failed) && input.auto) {
      if (replay) {
        const original = replay.info as MessageV2.User
        const replayMsg = await Session.updateMessage({
          id: MessageID.ascending(),
          role: "user",
          sessionID: input.sessionID,
          time: { created: Date.now() },
          agent: original.agent,
          model: original.model,
          format: original.format,
          tools: original.tools,
          system: original.system,
          variant: original.variant,
        })
        for (const part of replay.parts) {
          if (part.type === "compaction") continue
          const replayPart =
            part.type === "file" && MessageV2.isMedia(part.mime)
              ? { type: "text" as const, text: `[Attached ${part.mime}: ${part.filename ?? "file"}]` }
              : part
          await Session.updatePart({
            ...replayPart,
            id: PartID.ascending(),
            messageID: replayMsg.id,
            sessionID: input.sessionID,
          })
        }
      } else {
        const continueMsg = await Session.updateMessage({
          id: MessageID.ascending(),
          role: "user",
          sessionID: input.sessionID,
          time: { created: Date.now() },
          agent: userMessage.agent,
          model: userMessage.model,
        })
        const text =
          (input.overflow
            ? "The previous request exceeded the provider's size limit due to large media attachments. The conversation was compacted and media files were removed from context. If the user was asking about attached images or files, explain that the attachments were too large to process and suggest they try again with smaller or fewer files.\n\n"
            : "") +
          "Continue if you have next steps, or stop and ask for clarification if you are unsure how to proceed."
        await Session.updatePart({
          id: PartID.ascending(),
          messageID: continueMsg.id,
          sessionID: input.sessionID,
          type: "text",
          synthetic: true,
          text,
          time: {
            start: Date.now(),
            end: Date.now(),
          },
        })
      }
    }
    if (failed) return "continue"
    Bus.publish(Event.Compacted, { sessionID: input.sessionID })
    return "continue"
  }

  export const create = fn(
    z.object({
      sessionID: SessionID.zod,
      agent: z.string(),
      model: z.object({
        providerID: ProviderID.zod,
        modelID: ModelID.zod,
      }),
      auto: z.boolean(),
      overflow: z.boolean().optional(),
    }),
    async (input) => {
      const msg = await Session.updateMessage({
        id: MessageID.ascending(),
        role: "user",
        model: input.model,
        sessionID: input.sessionID,
        agent: input.agent,
        time: {
          created: Date.now(),
        },
      })
      await Session.updatePart({
        id: PartID.ascending(),
        messageID: msg.id,
        sessionID: msg.sessionID,
        type: "compaction",
        auto: input.auto,
        overflow: input.overflow,
      })
    },
  )
}
