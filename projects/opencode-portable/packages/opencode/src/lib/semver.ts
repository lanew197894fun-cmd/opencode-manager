// ── 自製 semver ────────────────────────────────────────────────────────────
// 取代 semver 套件（^7.6.3），零外部依賴
// 只實作專案需要的函式：valid / major / minor / satisfies / lt / gt
//
// 同步於 2026-06-17

const SEMVER_RE = /^(\d+)\.(\d+)\.(\d+)(?:-([\da-zA-Z-]+(?:\.[\da-zA-Z-]+)*))?(?:\+([\da-zA-Z-]+(?:\.[\da-zA-Z-]+)*))?$/

export interface SemVer {
  major: number
  minor: number
  patch: number
  prerelease: string[]
  build: string[]
}

function parse(s: string): SemVer | null {
  const m = SEMVER_RE.exec(s)
  if (!m) return null
  return {
    major: parseInt(m[1]!, 10),
    minor: parseInt(m[2]!, 10),
    patch: parseInt(m[3]!, 10),
    prerelease: m[4] ? m[4].split(".") : [],
    build: m[5] ? m[5].split(".") : [],
  }
}

function compareVer(a: SemVer, b: SemVer): number {
  if (a.major !== b.major) return a.major - b.major
  if (a.minor !== b.minor) return a.minor - b.minor
  if (a.patch !== b.patch) return a.patch - b.patch
  // prerelease: absent > present
  if (a.prerelease.length && !b.prerelease.length) return -1
  if (!a.prerelease.length && b.prerelease.length) return 1
  for (let i = 0; i < Math.max(a.prerelease.length, b.prerelease.length); i++) {
    const ap = a.prerelease[i]
    const bp = b.prerelease[i]
    if (ap === undefined) return -1
    if (bp === undefined) return 1
    const an = parseInt(ap, 10)
    const bn = parseInt(bp, 10)
    if (!isNaN(an) && !isNaN(bn)) {
      if (an !== bn) return an - bn
    } else if (ap !== bp) {
      return ap < bp ? -1 : 1
    }
  }
  return 0
}

export function valid(s: string): string | null {
  return SEMVER_RE.test(s) ? s : null
}

export function major(s: string): number {
  const v = parse(s)
  if (!v) throw new Error(`Invalid semver: ${s}`)
  return v.major
}

export function minor(s: string): number {
  const v = parse(s)
  if (!v) throw new Error(`Invalid semver: ${s}`)
  return v.minor
}

export function patch(s: string): number {
  const v = parse(s)
  if (!v) throw new Error(`Invalid semver: ${s}`)
  return v.patch
}

export function lt(a: string, b: string): boolean {
  const va = parse(a)
  const vb = parse(b)
  if (!va || !vb) throw new Error(`Invalid semver: ${a} or ${b}`)
  return compareVer(va, vb) < 0
}

export function gt(a: string, b: string): boolean {
  const va = parse(a)
  const vb = parse(b)
  if (!va || !vb) throw new Error(`Invalid semver: ${a} or ${b}`)
  return compareVer(va, vb) > 0
}

export function eq(a: string, b: string): boolean {
  const va = parse(a)
  const vb = parse(b)
  if (!va || !vb) throw new Error(`Invalid semver: ${a} or ${b}`)
  return compareVer(va, vb) === 0
}

// ── Range parsing (minimal, only for ^ ~ >= <= > <  and simple AND) ──────

interface Comparator {
  op: string // >=, <=, >, <, =, ^, ~,
  ver: SemVer
}

function parseComparator(s: string): Comparator | null {
  s = s.trim()
  const m = s.match(/^(>=|<=|>|<|=|\^|~)?(\d+\.\d+\.\d+(?:-[\da-zA-Z.-]+)?)/)
  if (!m) return null
  const op = m[1] || "="
  const ver = parse(m[2]!)
  if (!ver) return null
  return { op, ver }
}

function satisfiesComparator(v: SemVer, c: Comparator): boolean {
  switch (c.op) {
    case "=":
      return compareVer(v, c.ver) === 0
    case ">":
      return compareVer(v, c.ver) > 0
    case ">=":
      return compareVer(v, c.ver) >= 0
    case "<":
      return compareVer(v, c.ver) < 0
    case "<=":
      return compareVer(v, c.ver) <= 0
    case "^": {
      // ^1.2.3 := >=1.2.3 <2.0.0
      // ^0.2.3 := >=0.2.3 <0.3.0
      // ^0.0.3 := >=0.0.3 <0.0.4
      const upper: SemVer = {
        major: c.ver.major,
        minor: c.ver.major > 0 ? 0 : c.ver.minor > 0 ? c.ver.minor + 1 : 0,
        patch: c.ver.major > 0 || c.ver.minor > 0 ? 0 : c.ver.patch + 1,
        prerelease: [],
        build: [],
      }
      return compareVer(v, c.ver) >= 0 && compareVer(v, upper) < 0
    }
    case "~": {
      // ~1.2.3 := >=1.2.3 <1.3.0
      const upper: SemVer = {
        major: c.ver.major,
        minor: c.ver.minor + 1,
        patch: 0,
        prerelease: [],
        build: [],
      }
      return compareVer(v, c.ver) >= 0 && compareVer(v, upper) < 0
    }
    default:
      return false
  }
}

export function satisfies(version: string, range: string): boolean {
  const v = parse(version)
  if (!v) return false

  // Handle simple range with AND (spaces): ">=1.0.0 <2.0.0"
  // Split by && or spaces that are between comparators
  const parts = range.split(/\s+/).filter(Boolean)
  const comparators: Comparator[] = []
  let i = 0
  while (i < parts.length) {
    const part = parts[i]!
    // Check if next part looks like another comparator
    if (/^(>=|<=|>|<|=|\^|~)/.test(part)) {
      const c = parseComparator(part)
      if (c) comparators.push(c)
      i++
    } else if (parts[i + 1] && /^(>=|<=|>|<)/.test(parts[i + 1]!)) {
      // Current is a version, next is an operator - skip
      i++
    } else {
      // Just a version (bare number range), treat as satisfied by exact
      const c = parseComparator("=" + part)
      if (c) comparators.push(c)
      i++
    }
  }

  if (comparators.length === 0) return false
  return comparators.every((c) => satisfiesComparator(v, c))
}

export default { valid, major, minor, patch, satisfies, lt, gt, eq }
