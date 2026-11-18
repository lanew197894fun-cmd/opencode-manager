// ── 自製 minimatch ─────────────────────────────────────────────────────────
// 取代 minimatch 套件（10.0.3），零外部依賴
// 只實作 minimatch()，不實作 filter / makeRe
// 支援：*, ?, {a,b}, ** (globstar), dot 選項
//
// 同步於 2026-06-17

function escapeRE(s: string): string {
  return s.replace(/[.+^${}()|[\]\\]/g, "\\$&")
}

function globToRegex(pattern: string, dot: boolean): RegExp {
  let src = "^"
  let i = 0
  const len = pattern.length

  while (i < len) {
    const ch = pattern[i]!

    if (ch === "\\") {
      src += escapeRE(pattern[i + 1] ?? "")
      i += 2
      continue
    }

    if (ch === "/" && pattern.startsWith("**/", i)) {
      // **/ at start or after /
      src += "(?:.+/)?"
      i += 3
      continue
    }

    if (ch === "/" && pattern.endsWith("/**", i + 1)) {
      // /** at end
      src += "(?:/.+)?"
      i += 3
      continue
    }

    if (pattern.slice(i, i + 2) === "**") {
      // standalone ** (matches everything including slashes)
      src += ".*"
      i += 2
      continue
    }

    if (ch === "*") {
      src += "[^/]*"
      i++
      continue
    }

    if (ch === "?") {
      src += "[^/]"
      i++
      continue
    }

    if (ch === "{") {
      const end = pattern.indexOf("}", i)
      if (end > i) {
        const inner = pattern.slice(i + 1, end)
        const parts = inner.split(",")
        const alts = parts.map((p) => globToRegex(p, dot).source.slice(1, -1))
        src += "(?:" + alts.join("|") + ")"
        i = end + 1
        continue
      }
    }

    if (ch === "." && !dot) {
      // If not dot mode, . must match literally at start
      src += "\\."
      i++
      continue
    }

    src += escapeRE(ch)
    i++
  }

  src += "$"
  return new RegExp(src)
}

export interface MinimatchOpts {
  dot?: boolean
}

export function minimatch(filepath: string, pattern: string, opts?: MinimatchOpts): boolean {
  const dot = opts?.dot ?? false
  // Quick optimization for literal matches
  if (pattern === filepath) return true

  // Handle negation patterns
  let negate = false
  let pat = pattern
  if (pat.startsWith("!")) {
    negate = true
    pat = pat.slice(1)
  }

  const re = globToRegex(pat, dot)
  const result = re.test(filepath)
  return negate ? !result : result
}
