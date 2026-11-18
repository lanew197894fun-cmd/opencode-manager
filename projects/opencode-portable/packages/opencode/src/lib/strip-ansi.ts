// ── 自製 strip-ansi ─────────────────────────────────────────────────────────
// 取代 strip-ansi 套件（7.1.2），零外部依賴
// 遵循 embed-server.ts 模式：只用 Node.js 內建模組
//
// 同步於 2026-06-17（若 ANSI 標準有變需更新正則）

const ansiRegex =
  /[\u001b\u009b][[\]()#;?]*(?:(?:(?:(?:;[-a-zA-Z\d\/#&.:=?%@~_]+)*|[a-zA-Z\d]+(?:;[-a-zA-Z\d\/#&.:=?%@~_]*)*)?\u0007)|(?:(?:\d{1,4}(?:;\d{0,4})*)?[\dA-PR-TZcf-nq-uy=><~]))/g

export function stripAnsi(text: string): string {
  return text.replace(ansiRegex, "")
}

export default stripAnsi
