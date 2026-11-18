/**
 * Degenerate reasoning detection.
 *
 * Small models sometimes fall into a repetition loop while producing their
 * reasoning ("（執行）執行。好。我執行。") and keep going until the response
 * is cut off by the provider. Observed in the wild: a single reasoning part
 * reaching 171,533 characters, which is pure token waste.
 *
 * The detector works on the accumulated text and reports as soon as the
 * output becomes both long and repetitive, so the turn can be stopped early.
 */

export const MAX_REASONING_CHARS = 120_000
export const REASONING_DEGENERATE_THRESHOLD = 0.7
export const REASONING_MIN_CHUNKS = 10
export const REASONING_REPEAT_MIN_CHARS = 8_000

/**
 * Splits accumulated reasoning into comparable segments.
 * Short segments (pure punctuation / filler) are merged so that a loop of
 * "（執行）" counts as one repeated unit rather than many distinct lines.
 */
function segments(text: string): string[] {
  return text
    .split(/\n+/)
    .map((line) => line.trim())
    .filter((line) => line.length > 0)
}

/**
 * Returns a diagnostic reason when the reasoning looks degenerate, otherwise
 * undefined.
 *
 * `text` is the accumulated reasoning for the current assistant message.
 *
 * Two independent signals are used, because either one alone is too weak:
 * - repetition: the same short phrase loops over and over
 * - sheer size: the reasoning is far past any useful length
 */
export function detectDegenerateReasoning(text: string): string | undefined {
  if (!text) return undefined

  const lines = segments(text)
  if (lines.length >= REASONING_MIN_CHUNKS) {
    const unique = new Set(lines).size
    const ratio = unique / lines.length
    if (ratio < REASONING_DEGENERATE_THRESHOLD && text.length >= REASONING_REPEAT_MIN_CHARS) {
      return `推理退化重複（唯一段落率 ${(ratio * 100).toFixed(0)}%，長度 ${text.length} 字元）`
    }
    // Structured and varied: long is fine, no reason to cut it off.
    if (ratio >= REASONING_DEGENERATE_THRESHOLD) return undefined
  }

  if (text.length >= MAX_REASONING_CHARS) {
    return `推理長度達 ${text.length} 字元且缺乏結構`
  }
  return undefined
}
