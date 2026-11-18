import { type SQLiteBunDatabase } from "drizzle-orm/bun-sqlite"
import { type SQLiteTransaction } from "drizzle-orm/sqlite-core"
import { sql } from "drizzle-orm"
export * from "drizzle-orm"
import { Context } from "../util/context"
import { lazy } from "../util/lazy"
import { Global } from "../global"
import { Log } from "../util/log"
import { NamedError } from "@opencode-ai/util/error"
import { z } from "@/lib/zod"
import path from "path"
import { readFileSync, readdirSync, existsSync } from "fs"
import { Installation } from "../installation"
import { Flag } from "../flag/flag"
import { iife } from "@/util/iife"
import { init } from "#db"

declare const OPENCODE_MIGRATIONS: { sql: string; timestamp: number; name: string }[] | undefined

export const NotFoundError = NamedError.create(
  "NotFoundError",
  z.object({
    message: z.string(),
  }),
)

const log = Log.create({ service: "db" })

export namespace Database {
  export function getChannelPath() {
    const channel = Installation.CHANNEL
    if (["latest", "beta"].includes(channel) || Flag.OPENCODE_DISABLE_CHANNEL_DB)
      return path.join(Global.Path.data, "opencode.db")
    const safe = channel.replace(/[^a-zA-Z0-9._-]/g, "-")
    return path.join(Global.Path.data, `opencode-${safe}.db`)
  }

  export const Path = iife(() => {
    if (Flag.OPENCODE_DB) {
      if (Flag.OPENCODE_DB === ":memory:" || path.isAbsolute(Flag.OPENCODE_DB)) return Flag.OPENCODE_DB
      return path.join(Global.Path.data, Flag.OPENCODE_DB)
    }
    return getChannelPath()
  })

  export type Transaction = SQLiteTransaction<"sync", void>

  type Client = SQLiteBunDatabase

  type Journal = { sql: string; timestamp: number; name: string }[]

  function time(tag: string) {
    const match = /^(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})/.exec(tag)
    if (!match) return 0
    return Date.UTC(
      Number(match[1]),
      Number(match[2]) - 1,
      Number(match[3]),
      Number(match[4]),
      Number(match[5]),
      Number(match[6]),
    )
  }

  function migrations(dir: string): Journal {
    const dirs = readdirSync(dir, { withFileTypes: true })
      .filter((entry) => entry.isDirectory())
      .map((entry) => entry.name)

    const sql = dirs
      .map((name) => {
        const file = path.join(dir, name, "migration.sql")
        if (!existsSync(file)) return
        return {
          sql: readFileSync(file, "utf-8"),
          timestamp: time(name),
          name,
        }
      })
      .filter(Boolean) as Journal

    return sql.sort((a, b) => a.timestamp - b.timestamp)
  }

  // Upstream (release 1.19.x) tracks applied migrations in the `migration`
  // table (`id` = migration name, `time_completed` = epoch ms). Older
  // snapshots used drizzle's `__drizzle_migrations` table instead, which
  // makes a build re-run every migration against a database created by the
  // released binary and crash on `CREATE TABLE ... already exists`.
  // Tracking by migration name keeps both databases compatible.
  function applyMigrations(db: Client, entries: Journal) {
    db.run(sql.raw("CREATE TABLE IF NOT EXISTS `migration` (`id` TEXT PRIMARY KEY, `time_completed` INTEGER NOT NULL)"))
    // Back-compat: databases created by the released binary track applied
    // migrations in drizzle's `__drizzle_migrations` table. Import those names
    // so they are not re-applied (which would crash on CREATE TABLE ... exists).
    const hasLegacy = db.all(
      sql.raw("SELECT 1 FROM `sqlite_master` WHERE `type` = 'table' AND `name` = '__drizzle_migrations'"),
    ).length
    if (hasLegacy) {
      const legacy = db
        .all(sql.raw("SELECT `name` FROM `__drizzle_migrations` WHERE `name` IS NOT NULL"))
        .map((row) => (row as { name: string }).name)
      for (const name of legacy) {
        db.run(sql`INSERT OR IGNORE INTO \`migration\` (\`id\`, \`time_completed\`) VALUES (${name}, ${Date.now()})`)
      }
    }
    const rows = db.all(sql.raw("SELECT `id` FROM `migration`")) as unknown as { id: string }[]
    const applied = new Set(rows.map((row) => row.id))
    const pending = entries.filter((item) => !applied.has(item.name)).sort((a, b) => a.timestamp - b.timestamp)
    if (pending.length === 0) return
    log.info("pending migrations", { count: pending.length, names: pending.map((item) => item.name) })
    for (const item of pending) {
      db.run(sql.raw("BEGIN"))
      try {
        for (const statement of item.sql.split("--> statement-breakpoint")) {
          const trimmed = statement.trim()
          if (!trimmed) continue
          db.run(sql.raw(trimmed))
        }
        db.run(sql`INSERT INTO \`migration\` (\`id\`, \`time_completed\`) VALUES (${item.name}, ${Date.now()})`)
        db.run(sql.raw("COMMIT"))
      } catch (err) {
        db.run(sql.raw("ROLLBACK"))
        throw err
      }
    }
  }

  export const Client = lazy(() => {
    log.info("opening database", { path: Path })

    const db = init(Path)

    db.run("PRAGMA journal_mode = WAL")
    db.run("PRAGMA synchronous = NORMAL")
    db.run("PRAGMA busy_timeout = 5000")
    db.run("PRAGMA cache_size = -64000")
    db.run("PRAGMA foreign_keys = ON")
    db.run("PRAGMA wal_checkpoint(PASSIVE)")

    // Apply schema migrations
    const entries =
      typeof OPENCODE_MIGRATIONS !== "undefined"
        ? OPENCODE_MIGRATIONS
        : migrations(path.join(import.meta.dirname, "../../migration"))
    if (entries.length > 0) {
      log.info("applying migrations", {
        count: entries.length,
        mode: typeof OPENCODE_MIGRATIONS !== "undefined" ? "bundled" : "dev",
      })
      if (!Flag.OPENCODE_SKIP_MIGRATIONS) {
        applyMigrations(db, entries)
      }
    }

    return db
  })

  export function close() {
    Client().$client.close()
    Client.reset()
  }

  export type TxOrDb = Transaction | Client

  const ctx = Context.create<{
    tx: TxOrDb
    effects: (() => void | Promise<void>)[]
  }>("database")

  export function use<T>(callback: (trx: TxOrDb) => T): T {
    try {
      return callback(ctx.use().tx)
    } catch (err) {
      if (err instanceof Context.NotFound) {
        const effects: (() => void | Promise<void>)[] = []
        const result = ctx.provide({ effects, tx: Client() }, () => callback(Client()))
        for (const effect of effects) effect()
        return result
      }
      throw err
    }
  }

  export function effect(fn: () => any | Promise<any>) {
    try {
      ctx.use().effects.push(fn)
    } catch {
      fn()
    }
  }

  type NotPromise<T> = T extends Promise<any> ? never : T

  export function transaction<T>(
    callback: (tx: TxOrDb) => NotPromise<T>,
    options?: {
      behavior?: "deferred" | "immediate" | "exclusive"
    },
  ): NotPromise<T> {
    try {
      return callback(ctx.use().tx)
    } catch (err) {
      if (err instanceof Context.NotFound) {
        const effects: (() => void | Promise<void>)[] = []
        const result = Client().transaction(
          (tx: TxOrDb) => {
            return ctx.provide({ tx, effects }, () => callback(tx))
          },
          { behavior: options?.behavior },
        )
        for (const effect of effects) effect()
        return result as NotPromise<T>
      }
      throw err
    }
  }
}
