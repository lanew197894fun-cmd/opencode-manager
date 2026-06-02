import { APICallError } from "ai"
import { STATUS_CODES } from "http"
import { iife } from "@/util/iife"
import type { ProviderID } from "./schema"

export namespace ProviderError {
  // Adapted from overflow detection patterns in:
  // https://github.com/badlogic/pi-mono/blob/main/packages/ai/src/utils/overflow.ts
  const OVERFLOW_PATTERNS = [
    /prompt is too long/i, // Anthropic
    /input is too long for requested model/i, // Amazon Bedrock
    /exceeds the context window/i, // OpenAI (Completions + Responses API message text)
    /input token count.*exceeds the maximum/i, // Google (Gemini)
    /maximum prompt length is \d+/i, // xAI (Grok)
    /reduce the length of the messages/i, // Groq
    /maximum context length is \d+ tokens/i, // OpenRouter, DeepSeek, vLLM
    /exceeds the limit of \d+/i, // GitHub Copilot
    /exceeds the available context size/i, // llama.cpp server
    /greater than the context length/i, // LM Studio
    /context window exceeds limit/i, // MiniMax
    /exceeded model token limit/i, // Kimi For Coding, Moonshot
    /context[_ ]length[_ ]exceeded/i, // Generic fallback
    /request entity too large/i, // HTTP 413
    /context length is only \d+ tokens/i, // vLLM
    /input length.*exceeds.*context length/i, // vLLM
  ]

  // Quota errors are NOT retryable - user needs to add credits or upgrade plan
  function isQuotaError(status?: number, body?: any): boolean {
    if (body?.error?.code === "insufficient_quota") return true
    if (status === 429) {
      const bodyStr = typeof body === "string" ? body : JSON.stringify(body ?? "")
      return (
        bodyStr.includes("FreeUsageLimitError") ||
        bodyStr.includes("insufficient_quota") ||
        bodyStr.includes("quota_exceeded") ||
        bodyStr.includes("usage limit") ||
        bodyStr.includes("free usage limit") ||
        bodyStr.includes("trial expired") ||
        bodyStr.includes("no remaining credits")
      )
    }
    return false
  }

  function isRateLimit(status?: number, body?: any): boolean {
    // Check explicit error codes first (highest priority)
    if (body?.error?.code === "rate_limit_exceeded") return true
    if (body?.error?.code === "too_many_requests") return true
    if (body?.error?.type === "too_many_requests") return true

    // For 429 status, require explicit rate limit indicators in response body
    // This prevents false positives from:
    // - Gateway/proxy 429 errors during provider initialization
    // - Temporary network issues returning 429 without actual quota exhaustion
    // - Public API key validation failures that return 429
    // NOTE: quota errors (FreeUsageLimitError, insufficient_quota, quota_exceeded, usage limit)
    // are NOT rate limits - they are handled by isQuotaError() and are not retryable.
    if (status === 429) {
      const bodyStr = typeof body === "string" ? body : JSON.stringify(body ?? "")
      const hasExplicitIndicator =
        bodyStr.includes("rate_limit") || bodyStr.includes("too_many_requests") || bodyStr.includes("limit exceeded")

      if (hasExplicitIndicator) return true

      // No explicit rate limit indicator → not a retryable rate limit
      // The error will be treated as a regular API error instead
      return false
    }

    return false
  }

  function isOpenAiErrorRetryable(e: APICallError) {
    const status = e.statusCode
    const body = json(e.responseBody)
    if (isRateLimit(status, body)) return true
    if (!status) return e.isRetryable
    // openai sometimes returns 404 for models that are actually available
    return status === 404 || e.isRetryable
  }

  // Providers not reliably handled in this function:
  // - z.ai: can accept overflow silently (needs token-count/context-window checks)
  function isOverflow(message: string) {
    if (OVERFLOW_PATTERNS.some((p) => p.test(message))) return true

    // Providers/status patterns handled outside of regex list:
    // - Cerebras: often returns "400 (no body)" / "413 (no body)"
    // - Mistral: often returns "400 (no body)" / "413 (no body)"
    return /^4(00|13)\s*(status code)?\s*\(no body\)/i.test(message)
  }

  function message(providerID: ProviderID, e: APICallError) {
    return iife(() => {
      const msg = e.message
      if (msg === "") {
        if (e.responseBody) return e.responseBody
        if (e.statusCode) {
          const err = STATUS_CODES[e.statusCode]
          if (err) return err
        }
        return "Unknown error"
      }

      if (!e.responseBody || (e.statusCode && msg !== STATUS_CODES[e.statusCode])) {
        return msg
      }

      try {
        const body = JSON.parse(e.responseBody)
        // try to extract common error message fields
        const errMsg = body.message || body.error || body.error?.message
        if (errMsg && typeof errMsg === "string") {
          return `${msg}: ${errMsg}`
        }
      } catch {}

      // If responseBody is HTML (e.g. from a gateway or proxy error page),
      // provide a human-readable message instead of dumping raw markup
      if (/^\s*<!doctype|^\s*<html/i.test(e.responseBody)) {
        if (e.statusCode === 401) {
          return "Unauthorized: request was blocked by a gateway or proxy. Your authentication token may be missing or expired — try running `opencode auth login <your provider URL>` to re-authenticate."
        }
        if (e.statusCode === 403) {
          return "Forbidden: request was blocked by a gateway or proxy. You may not have permission to access this resource — check your account and provider settings."
        }
        return msg
      }

      return `${msg}: ${e.responseBody}`
    }).trim()
  }

  function formatWaitTime(seconds: number): string {
    if (seconds < 60) return `${seconds} 秒`
    if (seconds < 3600) return `${Math.ceil(seconds / 60)} 分鐘`
    if (seconds < 86400) return `${Math.ceil(seconds / 3600)} 小時`
    return `${Math.ceil(seconds / 86400)} 天`
  }

  function json(input: unknown) {
    if (typeof input === "string") {
      try {
        const result = JSON.parse(input)
        if (result && typeof result === "object") return result
        return undefined
      } catch {
        return undefined
      }
    }
    if (typeof input === "object" && input !== null) {
      return input
    }
    return undefined
  }

  export type ParsedStreamError =
    | {
        type: "context_overflow"
        message: string
        responseBody: string
      }
    | {
        type: "api_error"
        message: string
        isRetryable: false
        responseBody: string
      }

  export function parseStreamError(input: unknown): ParsedStreamError | undefined {
    const body = json(input)
    if (!body) return

    const responseBody = JSON.stringify(body)
    if (body.type !== "error") return

    switch (body?.error?.code) {
      case "context_length_exceeded":
        return {
          type: "context_overflow",
          message: "Input exceeds context window of this model",
          responseBody,
        }
      case "insufficient_quota":
        return {
          type: "api_error",
          message: "Quota exceeded. Check your plan and billing details.",
          isRetryable: false,
          responseBody,
        }
      case "usage_not_included":
        return {
          type: "api_error",
          message: "To use Codex with your ChatGPT plan, upgrade to Plus: https://chatgpt.com/explore/plus.",
          isRetryable: false,
          responseBody,
        }
      case "invalid_prompt":
        return {
          type: "api_error",
          message: typeof body?.error?.message === "string" ? body?.error?.message : "Invalid prompt.",
          isRetryable: false,
          responseBody,
        }
    }
  }

  export type ParsedAPICallError =
    | {
        type: "context_overflow"
        message: string
        responseBody?: string
      }
    | {
        type: "api_error"
        message: string
        statusCode?: number
        isRetryable: boolean
        responseHeaders?: Record<string, string>
        responseBody?: string
        metadata?: Record<string, string>
      }

  export function parseAPICallError(input: { providerID: ProviderID; error: APICallError }): ParsedAPICallError {
    const m = message(input.providerID, input.error)
    const body = json(input.error.responseBody)
    if (isOverflow(m) || input.error.statusCode === 413 || body?.error?.code === "context_length_exceeded") {
      return {
        type: "context_overflow",
        message: m,
        responseBody: input.error.responseBody,
      }
    }

    const metadata = input.error.url ? { url: input.error.url } : undefined

    // Quota errors are NOT retryable - user needs to add credits or upgrade plan
    // Check BEFORE rate limit since same status code (429) can be either
    if (isQuotaError(input.error.statusCode, body)) {
      const quotaMsg = iife(() => {
        // 提供更友善的配額錯誤訊息給小白用戶，並嘗試解析重置時間
        const bStr = typeof body === "string" ? body : JSON.stringify(body ?? "")

        // 嘗試從 header 或 body 中找出重置時間
        const resetTime = iife(() => {
          // 檢查 headers
          const headers = input.error.responseHeaders
          if (headers) {
            // x-ratelimit-reset (OpenAI/GitHub style)
            const resetHeader = headers["x-ratelimit-reset"] || headers["ratelimit-reset"]
            if (resetHeader) {
              const ts = Number.parseInt(resetHeader, 10)
              if (!Number.isNaN(ts)) {
                const waitSec = Math.max(0, ts - Math.floor(Date.now() / 1000))
                if (waitSec > 0 && waitSec < 86400) {
                  return formatWaitTime(waitSec)
                }
              }
            }
            // Retry-After (HTTP standard)
            const retryAfter = headers["retry-after"]
            if (retryAfter) {
              const sec = Number.parseFloat(retryAfter)
              if (!Number.isNaN(sec) && sec > 0 && sec < 86400) {
                return formatWaitTime(Math.ceil(sec))
              }
            }
          }
          // 檢查 body 中的 reset_at / reset_in
          try {
            const parsed = JSON.parse(bStr)
            if (parsed?.reset_at) {
              const resetDate = new Date(parsed.reset_at)
              const now = new Date()
              const diffSec = Math.max(0, Math.floor((resetDate.getTime() - now.getTime()) / 1000))
              if (diffSec > 0 && diffSec < 86400) {
                return formatWaitTime(diffSec)
              }
            }
            if (parsed?.reset_in_seconds) {
              const sec = Number.parseInt(parsed.reset_in_seconds, 10)
              if (!Number.isNaN(sec) && sec > 0 && sec < 86400) {
                return formatWaitTime(sec)
              }
            }
          } catch {}
          return null
        })

        if (bStr.includes("FreeUsageLimitError") || bStr.includes("free usage limit")) {
          return `免費額度已用盡。${resetTime ? `預計 ${resetTime} 後重置。` : "請升級方案或等待額度重置後再試。"}`
        }
        if (bStr.includes("insufficient_quota") || bStr.includes("no remaining credits")) {
          return `帳戶餘額不足。${resetTime ? `預計 ${resetTime} 後重置。` : "請儲值或檢查計費設定。"}`
        }
        if (bStr.includes("quota_exceeded") || bStr.includes("usage limit")) {
          return `使用量已達上限。${resetTime ? `預計 ${resetTime} 後重置。` : "請升級方案或聯繫支援。"}`
        }
        if (bStr.includes("trial expired")) {
          return "試用期已結束。請訂閱正式方案以繼續使用。"
        }
        return m // fallback to original message
      })
      return {
        type: "api_error",
        message: quotaMsg,
        statusCode: input.error.statusCode,
        isRetryable: false,
        responseHeaders: input.error.responseHeaders,
        responseBody: input.error.responseBody,
        metadata,
      }
    }

    const rateLimited = isRateLimit(input.error.statusCode, body)
    return {
      type: "api_error",
      message: m,
      statusCode: input.error.statusCode,
      isRetryable: rateLimited
        ? true
        : input.providerID.startsWith("openai")
          ? isOpenAiErrorRetryable(input.error)
          : input.error.isRetryable,
      responseHeaders: input.error.responseHeaders,
      responseBody: input.error.responseBody,
      metadata,
    }
  }
}
