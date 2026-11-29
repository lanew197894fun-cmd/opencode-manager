import type { NamedError } from "@opencode-ai/util/error"
import { MessageV2 } from "./message-v2"
import { iife } from "@/util/iife"
import { SysLoad } from "@/util/load"

export namespace SessionRetry {
  export const RETRY_INITIAL_DELAY = 2000
  export const RETRY_BACKOFF_FACTOR = 2
  export const RETRY_MAX_DELAY_NO_HEADERS = 30_000 // 30 seconds
  export const RETRY_MAX_DELAY = 2_147_483_647 // max 32-bit signed integer for setTimeout
  export const MAX_RETRIES = 5 // 防止無限重試

  export async function sleep(ms: number, signal: AbortSignal): Promise<void> {
    return new Promise((resolve, reject) => {
      const abortHandler = () => {
        clearTimeout(timeout)
        reject(new DOMException("Aborted", "AbortError"))
      }
      const timeout = setTimeout(
        () => {
          signal.removeEventListener("abort", abortHandler)
          resolve()
        },
        Math.min(ms, RETRY_MAX_DELAY),
      )
      signal.addEventListener("abort", abortHandler, { once: true })
    })
  }

  export function delay(attempt: number, error?: MessageV2.APIError) {
    if (error) {
      const headers = error.data.responseHeaders
      if (headers) {
        const retryAfterMs = headers["retry-after-ms"]
        if (retryAfterMs) {
          const parsedMs = Number.parseFloat(retryAfterMs)
          if (!Number.isNaN(parsedMs)) {
            return parsedMs
          }
        }

        const retryAfter = headers["retry-after"]
        if (retryAfter) {
          const parsedSeconds = Number.parseFloat(retryAfter)
          if (!Number.isNaN(parsedSeconds)) {
            // convert seconds to milliseconds
            return Math.ceil(parsedSeconds * 1000)
          }
          // Try parsing as HTTP date format
          const parsed = Date.parse(retryAfter) - Date.now()
          if (!Number.isNaN(parsed) && parsed > 0) {
            return Math.ceil(parsed)
          }
        }

        return RETRY_INITIAL_DELAY * Math.pow(RETRY_BACKOFF_FACTOR, attempt - 1)
      }
    }

    // Only apply load multiplier to the default exponential backoff (no explicit retry-after header)
    const loadMul = SysLoad.retryMultiplier()
    return Math.min(
      Math.round(RETRY_INITIAL_DELAY * Math.pow(RETRY_BACKOFF_FACTOR, attempt - 1) * loadMul),
      RETRY_MAX_DELAY_NO_HEADERS,
    )
  }

  export function isQuotaError(error: ReturnType<NamedError["toObject"]>) {
    if (!MessageV2.APIError.isInstance(error)) return false
    const body = error.data.responseBody ?? ""
    const message = error.data.message
    const indicators = [
      "FreeUsageLimitError",
      "free usage limit",
      "insufficient_quota",
      "quota_exceeded",
      "usage limit",
      "no remaining credits",
    ]
    if (indicators.some((item) => body.includes(item) || message.includes(item))) return true
    return error.data.statusCode === 429 && /免費額度|額度已用盡|使用量已達上限/.test(message)
  }

  export function retryable(error: ReturnType<NamedError["toObject"]>) {
    // context overflow errors should not be retried
    if (MessageV2.ContextOverflowError.isInstance(error)) return undefined
    if (MessageV2.APIError.isInstance(error)) {
      if (!error.data.isRetryable) return undefined
      const body = error.data.responseBody ?? ""
      const statusCode = error.data.statusCode

      // Check for explicit free usage limit error (opencode.ai specific)
      // ParseAPICallError should mark this as isRetryable: false, but this
      // safety net ensures we never retry quota errors even if isRetryable is true.
      if (statusCode === 429 && body.includes("FreeUsageLimitError")) {
        return undefined
      }

      // Check for other explicit rate limit indicators
      // NOTE: quota errors (insufficient_quota, quota_exceeded, usage limit) are
      // handled by parseAPICallError as isRetryable: false, so they hit the early
      // return above before reaching this code. These checks are a safety net.
      if (statusCode === 429) {
        const hasRateLimitIndicator = body.includes("rate_limit") || body.includes("too_many_requests")

        if (hasRateLimitIndicator) {
          return "Rate limited by provider"
        }
      }

      // Provider overload detection
      if (error.data.message.includes("Overloaded")) {
        return "Provider is overloaded"
      }

      // Default: return the original error message
      return error.data.message
    }

    // NamedError.Unknown with transient SSE/network patterns → retry
    if (error.name === "Unknown" && typeof error.data?.message === "string") {
      const msg = error.data.message
      if (
        /(SSE read timed out|timed out after|read timed out|socket hang up|i\/o timeout|ETIMEDOUT|ECONNRESET|ECONNREFUSED|network (error|unreachable)|fetch failed|aborted)/i.test(
          msg,
        )
      ) {
        return `Transient error: ${msg.slice(0, 200)}`
      }
    }

    const json = iife(() => {
      try {
        if (typeof error.data?.message === "string") {
          const parsed = JSON.parse(error.data.message)
          return parsed
        }

        return JSON.parse(error.data.message)
      } catch {
        return undefined
      }
    })
    try {
      if (!json || typeof json !== "object") return undefined
      const code = typeof json.code === "string" ? json.code : ""

      if (json.type === "error" && json.error?.type === "too_many_requests") {
        return "Too Many Requests"
      }
      if (code.includes("exhausted") || code.includes("unavailable")) {
        return "Provider is overloaded"
      }
      if (json.type === "error" && json.error?.code?.includes("rate_limit")) {
        return "Rate Limited"
      }
      return JSON.stringify(json)
    } catch {
      return undefined
    }
  }
}
