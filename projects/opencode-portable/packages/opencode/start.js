#!/usr/bin/env bun
// start.js - qwen2api-dev service orchestrator (single-terminal mode)
// Kills old processes, starts all services in same terminal.
// Never exits prematurely - stays open until Ctrl+C.

const { spawn, execSync } = require("child_process")
const { existsSync, mkdirSync, openSync, writeSync, closeSync, readdirSync, unlinkSync } = require("fs")
const { join } = require("path")
const os = require("os")

const ROOT = __dirname
const LOGS = join(ROOT, "logs")
const children = []

// ---- helpers ----

const BUN = (() => {
  if (os.platform() === "win32") {
    for (const x of ["bun.exe", join(os.homedir(), ".bun", "bin", "bun.exe")]) {
      try {
        execSync(`where ${x} 2>nul`, { stdio: "pipe" })
        return x
      } catch {}
    }
    return "bun.exe"
  }
  return "bun"
})()

function killByPort(port) {
  if (!port) return
  try {
    if (os.platform() === "win32") {
      const out = execSync(`netstat -ano | findstr ":${port}"`, { encoding: "utf8", timeout: 3000 })
      for (const line of out.split("\n").filter(Boolean)) {
        const m = line.match(/(\d+)\s*$/)
        if (m) {
          const pid = m[1]
          try {
            execSync(`taskkill /F /PID ${pid} 2>nul`)
            console.log(`[start] killed PID ${pid} on port ${port}`)
          } catch {}
        }
      }
    } else {
      execSync(`lsof -ti :${port} | xargs -r kill -9 2>/dev/null`, { timeout: 3000 })
    }
  } catch {}
}

function cleanLogs() {
  try {
    if (existsSync(LOGS)) {
      for (const f of readdirSync(LOGS)) {
        try {
          unlinkSync(join(LOGS, f))
        } catch {}
      }
    }
  } catch {}
}

// ---- unified launch ----

function launch(srv) {
  try {
    mkdirSync(LOGS, { recursive: true })
    const logFd = openSync(join(LOGS, `${srv.name}.log`), "a")
    const errFd = openSync(join(LOGS, `${srv.name}.err`), "a")

    const proc = spawn(srv.cmd[0], srv.cmd.slice(1), {
      cwd: srv.cwd,
      env: { ...process.env, ...srv.env },
      stdio: ["ignore", "pipe", "pipe"],
      windowsHide: true,
    })

    const prefix = srv.name.padEnd(15)

    proc.stdout.on("data", (data) => {
      writeSync(logFd, data)
      for (const line of data.toString().split("\n").filter(Boolean)) console.log(`  [${prefix}] ${line}`)
    })

    proc.stderr.on("data", (data) => {
      writeSync(errFd, data)
      for (const line of data.toString().split("\n").filter(Boolean)) console.error(`  [${prefix}] ${line}`)
    })

    proc.on("exit", (code, sig) => {
      closeSync(logFd)
      closeSync(errFd)
      console.log(`[start] ${srv.name} exited (${sig ? `signal ${sig}` : `code ${code}`})`)
      const idx = children.indexOf(proc)
      if (idx >= 0) children.splice(idx, 1)
    })

    proc.on("error", (err) => console.error(`[start] ${srv.name} error:`, err.message))

    children.push(proc)
    console.log(`[start] ${srv.name} started (PID: ${proc.pid})`)
  } catch (err) {
    console.error(`[start] Failed to launch ${srv.name}: ${err.message}`)
  }
}

// ---- services ----

const SRV = [
  {
    name: "qwen2api",
    port: 3000,
    cwd: join(ROOT, "qwen2api"),
    cmd: [BUN, "src/start.js", "--force"],
    env: { API_KEY: "sk-123456" },
  },
  {
    name: "chat-proxy",
    port: 3456,
    cwd: join(ROOT, "qwen2api-plugin"),
    cmd: [BUN, "start-proxy-dist.js"],
    env: { API_KEY: "sk-123456", PROXY_LOG_LEVEL: "info" },
  },
  { name: "qwen2api-cli", port: 4377, cwd: join(ROOT, "qwen2api"), cmd: [BUN, "src/index.ts"], env: {} },
  {
    name: "telegram-bridge",
    port: null,
    cwd: join(ROOT, "telegram-memory-bridge"),
    cmd: [BUN, "src/index.ts"],
    env: {},
  },
]

// ---- cleanup ----

function cleanup() {
  console.log("\n[start] Shutting down...")
  for (const proc of children) {
    try {
      if (os.platform() === "win32") execSync(`taskkill /PID ${proc.pid} /T /F 2>nul`)
      else proc.kill("SIGTERM")
    } catch {}
  }
  if (children.length) console.log(`[start] Stopped ${children.length} service(s)`)
  process.exit(0)
}

process.on("SIGINT", cleanup)
process.on("SIGTERM", cleanup)

// ---- main ----

async function main() {
  try {
    console.log(`[start] qwen2api-dev (${os.platform()}, bun ${BUN})`)
    console.log(`[start] Logs: ${LOGS}`)

    console.log("[start] Cleaning old processes...")
    for (const s of SRV) killByPort(s.port)
    await new Promise((r) => setTimeout(r, 2000))

    cleanLogs()
    console.log("[start] Logs cleaned")

    for (const s of SRV) {
      launch(s)
      await new Promise((r) => setTimeout(r, 1500))
    }

    console.log("[start] All services launched.")
    console.log(`[start] Ports: 3000 (qwen2api), 3456 (chat-proxy), 4377 (qwen2api CLI)`)
  } catch (err) {
    console.error("[start] Startup error:", err.message)
  }

  console.log("[start] Press Ctrl+C to stop.")
  await new Promise(() => {})
}

main().catch((err) => {
  console.error("[start] Unhandled:", err.message)
})
