#!/usr/bin/env bun
import solidPlugin from "@opentui/solid/bun-plugin"
import path from "path"
import fs from "fs"
import { fileURLToPath, pathToFileURL } from "url"

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)
const dir = path.resolve(__dirname, "..")
process.chdir(dir)

const outdir = path.join(dir, ".dev")
fs.mkdirSync(outdir, { recursive: true })

const workerOut = path.join(outdir, "cli/cmd/tui/worker.js")
fs.mkdirSync(path.dirname(workerOut), { recursive: true })

// Load migrations for the OPENCODE_MIGRATIONS define
import pkg from "../package.json" with { type: "json" }
const migrationDirs = (
  await fs.promises.readdir(path.join(dir, "migration"), { withFileTypes: true })
)
  .filter((entry) => entry.isDirectory() && /^\d{14}/.test(entry.name))
  .map((entry) => entry.name)
  .sort()

const migrations = await Promise.all(
  migrationDirs.map(async (name) => {
    const file = path.join(dir, "migration", name, "migration.sql")
    const sql = await Bun.file(file).text()
    const match = /^(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})/.exec(name)
    const timestamp = match
      ? Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3]), Number(match[4]), Number(match[5]), Number(match[6]))
      : 0
    return { sql, timestamp, name }
  }),
)

const result = await Bun.build({
  target: "bun",
  entrypoints: ["./src/index.ts", "./src/cli/cmd/tui/worker.ts"],
  plugins: [solidPlugin],
  outdir,
  define: {
    OPENCODE_WORKER_PATH: JSON.stringify(pathToFileURL(workerOut).href),
    OPENCODE_MIGRATIONS: JSON.stringify(migrations),
    OPENCODE_VERSION: JSON.stringify(pkg.version),
  },
})

if (!result.success) {
  console.error("Build failed")
  for (const log of result.logs) console.error(log)
  process.exit(1)
}

const outputs = Object.fromEntries(
  result.outputs.map((o) => [path.relative(outdir, o.path), o.path]),
)

const mainOut = outputs["index.js"]
if (!mainOut) {
  console.error("Expected main output not found. Outputs:", Object.keys(outputs))
  process.exit(1)
}

const child = Bun.spawn([process.execPath, mainOut, ...process.argv.slice(2)], {
  stdio: ["inherit", "inherit", "inherit"],
  env: { ...process.env },
})

const exitCode = await child.exited
process.exit(exitCode)
