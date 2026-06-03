import os from "os"

export namespace SysLoad {
  const CPU_CNT = os.cpus().length
  // Cache loadavg reads to avoid hammering /proc in hot paths
  let cache = { la: 0 as number, ts: 0 }

  /** Read 1-min loadavg, cached for 2s */
  function loadavg(): number {
    const now = Date.now()
    if (now - cache.ts < 2000) return cache.la
    cache = { la: os.loadavg()[0], ts: now }
    return cache.la
  }

  /** Normalised saturation: 0=idle, <1=ok, 1=at capacity, >1=overloaded */
  export function saturation(): number {
    return loadavg() / CPU_CNT
  }

  /** Adaptive chunk timeout based on system load (ms) */
  export function chunkTimeout(base: number): number {
    const sat = saturation()
    // Scale timeout up when the system is struggling — slower CPU needs more patience
    if (sat > 1.5) return Math.round(base * 3) // severe: 3x timeout
    if (sat > 1.0) return Math.round(base * 2) // overloaded: 2x
    if (sat > 0.7) return Math.round(base * 1.3) // busy: 30% more
    return base // normal
  }

  /** Suggested max concurrent LLM requests (1 per N cores available) */
  export function maxConcurrency(): number {
    const sat = saturation()
    if (sat > 1.5) return 1 // barely keeping up
    if (sat > 0.8) return 2 // moderate
    return 3 // plenty of headroom
  }

  /** Retry backoff multiplier: wait longer when system is loaded */
  export function retryMultiplier(): number {
    // Deterministic in test env — prevents flaky delay assertions
    if (process.env.NODE_ENV === "test") return 1.0
    const sat = saturation()
    if (sat > 1.5) return 2.5
    if (sat > 1.0) return 1.8
    if (sat > 0.7) return 1.3
    return 1.0
  }

  /** Human-readable status string */
  export function status(): string {
    const la = loadavg()
    const sat = saturation()
    if (sat > 1.5) return `🔴 overloaded (load ${la.toFixed(1)}/${CPU_CNT} cores)`
    if (sat > 1.0) return `🟡 busy (load ${la.toFixed(1)}/${CPU_CNT} cores)`
    if (sat > 0.7) return `🟢 moderate (load ${la.toFixed(1)}/${CPU_CNT} cores)`
    return `⚪ idle (load ${la.toFixed(1)}/${CPU_CNT} cores)`
  }
}
