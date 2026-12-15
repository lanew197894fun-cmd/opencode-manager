import path from "node:path"
import { pathToFileURL } from "node:url"
import readline from "node:readline"
import { createRequire } from "node:module"

const [modulePath, pluginId, workspace, bridgeVersion] = process.argv.slice(2)
const hostVersion = bridgeVersion || process.env.OPENCODE_PYTHON_VERSION || '0.0.0'
if (!modulePath || !pluginId) throw new Error("usage: plugin_bridge.mjs <module> <id> [workspace]")
const root = path.resolve(workspace || process.cwd())
const requireFromPlugin = () => createRequire(path.resolve(path.dirname(path.resolve(modulePath)), "package.json"))
for (const key of ["log", "info", "warn", "error", "debug", "trace"]) console[key] = (...args) => process.stderr.write(args.map(String).join(" ") + "\n")

const loaded = await import(pathToFileURL(path.resolve(modulePath)).href)
const plugin = loaded.default || loaded
const tools = new Map()
let executionMode = "opencode"

function safeName(name) {
  return `${pluginId}__${name}`.replace(/[^a-zA-Z0-9_-]/g, "_").slice(0, 64)
}
function register(name, def, mode = executionMode) {
  if (!def || typeof def.execute !== "function") return
  const id = safeName(name)
  tools.set(id, { name: id, originalName: name, def, mode, inputSchema: def.parameters || schemaForZod(def.args || {}) })
}
function schemaForZod(args) {
  // Compatible OpenCode plugins use Zod. Resolve it relative to the plugin module.
  try {
    const req = requireFromPlugin()
    const zod = req("zod")
    return zod.toJSONSchema(zod.object(args))
  } catch {
    const properties = {}
    for (const [key, schema] of Object.entries(args)) {
      const d = schema?._def || {}
      const type = d.type || d.typeName || "string"
      properties[key] = type === "number" ? { type: "number" } : type === "boolean" ? { type: "boolean" } : type === "array" ? { type: "array", items: { type: "string" } } : { type: "string" }
      const description = d.description || schema?.description
      if (description) properties[key].description = description
    }
    return { type: "object", properties, required: Object.keys(properties), additionalProperties: false }
  }
}
if (typeof plugin.server === "function") {
  const hooks = await plugin.server({ directory: root, worktree: root, project: { id: "python", worktree: root, time: { initialized: Date.now() } } })
  for (const [name, def] of Object.entries(hooks?.tool || {})) register(name, def, "opencode")
} else if (typeof plugin.register === "function") {
  executionMode = "openclaw"
  const packageRoot = path.resolve(path.dirname(path.resolve(modulePath)), "..")
  const dbPath = process.env.OPENCODE_MEMORY_DB_PATH || path.resolve(packageRoot, "..", "..", ".opencode", "memory", "lancedb-pro")
  const embedding = {
    apiKey: process.env.MEMORY_EMBEDDING_API_KEY || process.env.OPENAI_API_KEY || "",
    baseURL: process.env.MEMORY_EMBEDDING_BASE_URL || "",
    model: process.env.MEMORY_EMBEDDING_MODEL || "text-embedding-3-small",
  }
  const api = {
    pluginConfig: { dbPath, embedding, enableManagementTools: true, selfImprovement: { enabled: true } },
    resolvePath: (value) => path.isAbsolute(value) ? value : path.resolve(root, value),
    logger: { debug: (...x) => console.debug(...x), info: (...x) => console.info(...x), warn: (...x) => console.warn(...x), error: (...x) => console.error(...x) },
    registerTool(factory) {
      const def = typeof factory === "function" ? factory({ agentId: process.env.OPENCODE_AGENT_ID || "opencode-python" }) : factory
      register(def?.name || "memory_tool", def, "openclaw")
    },
    registerMemoryRuntime() {},
    registerCli() {},
    on() {},
    config: {},
  }
  await plugin.register(api)
} else {
  throw new Error(`Plugin ${pluginId} has no supported server() or register() entrypoint`)
}

const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity })
for await (const line of rl) {
  let req
  try { req = JSON.parse(line) } catch { continue }
  if (req.method === "notifications/initialized") continue
  const reply = (result, error) => process.stdout.write(JSON.stringify({ jsonrpc: "2.0", id: req.id, ...(error ? { error } : { result }) }) + "\n")
  try {
    if (req.method === "initialize") {
      reply({ protocolVersion: req.params?.protocolVersion || "2024-11-05", capabilities: { tools: {} }, serverInfo: { name: pluginId, version: hostVersion } })
    } else if (req.method === "tools/list") {
      reply({ tools: [...tools.values()].map(({ name, def, inputSchema }) => ({ name, description: def.description || name, inputSchema })) })
    } else if (req.method === "tools/call") {
      const tool = tools.get(req.params?.name)
      if (!tool) throw new Error(`Unknown tool: ${req.params?.name}`)
      const args = req.params?.arguments || {}
      const result = tool.mode === "openclaw"
        ? await tool.def.execute(`opencode-python-${Date.now()}`, args, { agentId: process.env.OPENCODE_AGENT_ID || "opencode-python", workspaceDir: root })
        : await tool.def.execute(args)
      reply({ content: [{ type: "text", text: typeof result === "string" ? result : JSON.stringify(result) }], isError: false })
    } else if (req.method === "ping") {
      reply({})
    } else {
      reply(undefined, { code: -32601, message: `Method not found: ${req.method}` })
    }
  } catch (error) {
    reply({ content: [{ type: "text", text: String(error?.stack || error) }], isError: true })
  }
}
