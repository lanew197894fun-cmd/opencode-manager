/**
 * Git commit guard.
 *
 * The user commits from their own editor, so the agent must never run
 * `git commit` on its own. Prompt-level instructions ("NEVER commit changes
 * unless the user explicitly asks") are advisory only — a small model can
 * still emit a commit call. This guard blocks it at the tool layer instead.
 *
 * Read-only git commands (status, diff, log, show, ...) stay available.
 */

const COMMIT_SUBCOMMANDS = new Set(["commit"])

/** Strips the leading `git` and any global flags to find the subcommand. */
function gitSubcommand(tokens: string[]): string | undefined {
  let index = 0
  // skip global flags like -C <path>, -c <key=value>, --git-dir=...
  while (index < tokens.length) {
    const token = tokens[index]
    if (
      token === "-C" ||
      token === "-c" ||
      token === "--git-dir" ||
      token === "--work-tree" ||
      token === "--namespace"
    ) {
      index += 2
      continue
    }
    if (token.startsWith("--git-dir=") || token.startsWith("--work-tree=") || token.startsWith("--namespace=")) {
      index += 1
      continue
    }
    if (token.startsWith("-")) {
      index += 1
      continue
    }
    break
  }
  return tokens[index]
}

/**
 * Returns the offending command when the shell text contains a `git commit`
 * invocation, otherwise undefined.
 *
 * Handles: `git commit`, `git -C dir commit`, `git commit -m "..."`,
 * `git --git-dir=... commit`, and chained forms (`a && git commit`).
 */
export function findGitCommit(command: string): string | undefined {
  if (!command) return undefined
  // Split on shell separators so chained commands are inspected individually.
  const segments = command.split(/&&|\|\||;|\||\n/)
  for (const segment of segments) {
    const tokens = segment
      .split(/\s+/)
      .map((token) => token.replace(/^['"]|['"]$/g, ""))
      .filter((token) => token.length > 0)
    if (tokens.length === 0) continue
    const executable = tokens[0].split("/").pop()
    if (executable !== "git") continue
    const subcommand = gitSubcommand(tokens.slice(1))
    if (subcommand && COMMIT_SUBCOMMANDS.has(subcommand)) return segment.trim()
  }
  return undefined
}

export const GIT_COMMIT_BLOCKED_MESSAGE = [
  "git commit is blocked by the user's policy.",
  "The user commits from their own editor, so the agent must not create commits.",
  "You may still use read-only git commands (git status, git diff, git log, git show) for inspection.",
  "Finish the work, report what changed, and let the user commit.",
].join("\n")
