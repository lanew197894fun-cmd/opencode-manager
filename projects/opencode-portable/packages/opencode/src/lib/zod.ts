// ── 單一 zod 引入點 ──────────────────────────────────────────────────────────
// 鎖定 zod v4 統一版本，所有檔案從此 import
// 禁止直接 import from "zod/v4" 或 "zod/v4"
//
// 用法：
//   import { z } from "@/lib/zod"
//   import { z, type ZodType } from "@/lib/zod"
//
// 同步於 2026-06-17（若 zod 升級需確認相容性）

export { z } from "zod/v4"
export type { ZodType, ZodObject } from "zod/v4"
