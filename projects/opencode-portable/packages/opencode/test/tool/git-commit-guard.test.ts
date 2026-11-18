import { describe, test, expect } from "bun:test"
import { findGitCommit } from "../../src/tool/git-commit-guard"

describe("git commit guard", () => {
  test("blocks plain git commit", () => {
    expect(findGitCommit("git commit")).toBeDefined()
    expect(findGitCommit("git commit -m 'fix'")).toBeDefined()
    expect(findGitCommit("git commit -am 'fix'")).toBeDefined()
  })

  test("blocks git commit with global flags", () => {
    expect(findGitCommit("git -C /tmp/repo commit -m 'x'")).toBeDefined()
    expect(findGitCommit("git --git-dir=/tmp/.git commit")).toBeDefined()
    expect(findGitCommit("git -c user.name=x commit")).toBeDefined()
  })

  test("blocks chained git commit", () => {
    expect(findGitCommit("git add . && git commit -m 'x'")).toBeDefined()
    expect(findGitCommit("ls; git commit")).toBeDefined()
    expect(findGitCommit("git status | grep x || git commit")).toBeDefined()
  })

  test("blocks absolute path to git", () => {
    expect(findGitCommit("/usr/bin/git commit -m 'x'")).toBeDefined()
  })

  test("allows read-only git commands", () => {
    expect(findGitCommit("git status")).toBeUndefined()
    expect(findGitCommit("git diff")).toBeUndefined()
    expect(findGitCommit("git log --oneline")).toBeUndefined()
    expect(findGitCommit("git show HEAD")).toBeUndefined()
    expect(findGitCommit("git add .")).toBeUndefined()
    expect(findGitCommit("git checkout main")).toBeUndefined()
  })

  test("does not block unrelated commands containing the word commit", () => {
    expect(findGitCommit("git commit --help")).toBeDefined()
    expect(findGitCommit("echo 'git commit'")).toBeUndefined()
    expect(findGitCommit("cat commit.txt")).toBeUndefined()
    expect(findGitCommit("npm run commit-message")).toBeUndefined()
  })

  test("handles empty input", () => {
    expect(findGitCommit("")).toBeUndefined()
    expect(findGitCommit("   ")).toBeUndefined()
  })

  test("does not block existing script-driven commit flows", () => {
    // (B) 千問代理發布腳本內建的 commit/push
    expect(findGitCommit("bun run qwen2api/script/publish.ts")).toBeUndefined()
    expect(findGitCommit("cd projects/independent/qwen2api-dev && bun run qwen2api/script/publish.ts")).toBeUndefined()
    // (C) 同步腳本的 auto commit
    expect(findGitCommit("bash sync-to-desktop.sh --wip")).toBeUndefined()
    expect(findGitCommit("sh sync-to-desktop.sh --wip")).toBeUndefined()
  })
})
