import type { Hooks, PluginInput, Plugin as PluginInstance } from "@opencode-ai/plugin"
import type { PluginModule } from "./sdk"
import { Config } from "../config/config"
import { Bus } from "../bus"
import { Log } from "../util/log"
import { createOpencodeClient } from "@opencode-ai/sdk"
import { BunProc } from "../bun"
import { Flag } from "../flag/flag"
import { Session } from "../session"
import { NamedError } from "@opencode-ai/util/error"
import { CodexAuthPlugin } from "./codex"
import { CopilotAuthPlugin } from "./copilot"
import { gitlabAuthPlugin as GitlabAuthPlugin } from "opencode-gitlab-auth"
import { PoeAuthPlugin } from "opencode-poe-auth"
import { AIIconsPlugin } from "./ai-icons"
import { LanguagePlugin } from "./language"
import { Effect, Layer, ServiceMap } from "effect"
import { InstanceState } from "@/effect/instance-state"
import { makeRunPromise } from "@/effect/run-service"
import { PluginLoader } from "./loader"
import { PluginMeta } from "./meta"

function errorMessage(err: unknown): string {
  if (err instanceof Error) return err.message
  return String(err)
}

export namespace Plugin {
  const log = Log.create({ service: "plugin" })

  type State = {
    hooks: Hooks[]
  }

  // Hook names that follow the (input, output) => Promise<void> trigger pattern
  type TriggerName = {
    [K in keyof Hooks]-?: NonNullable<Hooks[K]> extends (input: any, output: any) => Promise<void> ? K : never
  }[keyof Hooks]

  export interface Interface {
    readonly trigger: <
      Name extends TriggerName,
      Input = Parameters<Required<Hooks>[Name]>[0],
      Output = Parameters<Required<Hooks>[Name]>[1],
    >(
      name: Name,
      input: Input,
      output: Output,
    ) => Effect.Effect<Output>
    readonly list: () => Effect.Effect<Hooks[]>
    readonly init: () => Effect.Effect<void>
  }

  export class Service extends ServiceMap.Service<Service, Interface>()("@opencode/Plugin") {}

  // Built-in plugins that are directly imported (not installed from npm)
  const INTERNAL_PLUGINS: PluginInstance[] = [
    AIIconsPlugin,
    LanguagePlugin,
    CodexAuthPlugin,
    CopilotAuthPlugin,
    GitlabAuthPlugin,
    PoeAuthPlugin,
  ]

  // Old npm package names for plugins that are now built-in — skip if users still have them in config
  const DEPRECATED_PLUGIN_PACKAGES = ["opencode-openai-codex-auth", "opencode-copilot-auth"]

  function isServerPlugin(value: unknown): value is PluginInstance {
    return typeof value === "function"
  }

  function getServerPlugin(value: unknown) {
    if (isServerPlugin(value)) return value
    if (!value || typeof value !== "object" || !("server" in value)) return
    if (!isServerPlugin(value.server)) return
    return value.server
  }

  function getLegacyPlugins(mod: Record<string, unknown>) {
    const seen = new Set<unknown>()
    const result: PluginInstance[] = []
    for (const entry of Object.values(mod)) {
      if (seen.has(entry)) continue
      seen.add(entry)
      const plugin = getServerPlugin(entry)
      if (!plugin) throw new TypeError("Plugin export is not a function")
      result.push(plugin)
    }
    return result
  }

  function publishPluginError(message: string) {
    Bus.publish(Session.Event.Error, { error: new NamedError.Unknown({ message }).toObject() })
  }

  async function applyPlugin(load: PluginLoader.Loaded, input: PluginInput, hooks: Hooks[]) {
    const { readV1Plugin, readPluginId, resolvePluginId } = await import("./shared")
    // v1 PluginModule format: default export { id, server() }
    const plugin = readV1Plugin(load.mod, load.spec, "server", "detect")
    if (plugin) {
      await resolvePluginId(load.source, load.spec, load.target, readPluginId(plugin.id, load.spec), load.pkg)
      hooks.push(await (plugin as unknown as PluginModule).server(input, load.options))
      return
    }

    // Legacy v0 format: named function exports
    for (const server of getLegacyPlugins(load.mod)) {
      hooks.push(await server(input, load.options))
    }
  }

  export const layer = Layer.effect(
    Service,
    Effect.gen(function* () {
      const state = yield* InstanceState.make<State>(
        Effect.fn("Plugin.state")(function* (ctx) {
          const hooks: Hooks[] = []

          yield* Effect.promise(async () => {
            const { Server } = await import("../server/server")

            const client = createOpencodeClient({
              baseUrl: "http://localhost:4096",
              directory: ctx.directory,
              headers: Flag.OPENCODE_SERVER_PASSWORD
                ? {
                    Authorization: `Basic ${Buffer.from(`${Flag.OPENCODE_SERVER_USERNAME ?? "opencode"}:${Flag.OPENCODE_SERVER_PASSWORD}`).toString("base64")}`,
                  }
                : undefined,
              fetch: async (...args) => Server.Default().fetch(...args),
            })
            const cfg = await Config.get()
            const input: PluginInput = {
              client,
              project: ctx.project,
              worktree: ctx.worktree,
              directory: ctx.directory,
              get serverUrl(): URL {
                return Server.url ?? new URL("http://localhost:4096")
              },
              $: Bun.$,
            }

            // Load built-in internal plugins
            for (const plugin of INTERNAL_PLUGINS) {
              log.info("loading internal plugin", { name: plugin.name })
              const init = await plugin(input).catch((err) => {
                log.error("failed to load internal plugin", { name: plugin.name, error: err })
              })
              if (init) hooks.push(init)
            }

            // Load external plugins via PluginLoader with timeout protection
            const plugins = cfg.plugin ?? []
            if (plugins.length) await Config.waitForDependencies()

            const PLUGIN_LOAD_TIMEOUT_MS = 30000 // 30 seconds per plugin batch
            const PLUGIN_LOAD_MAX_RETRIES = 3
            let loaded: PluginLoader.Loaded[] = []

            for (let attempt = 1; attempt <= PLUGIN_LOAD_MAX_RETRIES; attempt++) {
              try {
                const loadPromise = PluginLoader.loadExternal({
                  items: plugins,
                  kind: "server",
                  report: {
                    start(candidate) {
                      log.info("loading plugin", { path: candidate.plan.spec })
                    },
                    missing(candidate, _retry, message) {
                      log.warn("plugin has no server entrypoint", { path: candidate.plan.spec, message })
                    },
                    error(candidate, _retry, stage, error, resolved) {
                      const spec = candidate.plan.spec
                      const cause = error instanceof Error ? (error.cause ?? error) : error
                      const message = stage === "load" ? errorMessage(error) : errorMessage(cause)
                      const parsed = { pkg: spec, version: "" }
                      try {
                        const { parsePluginSpecifier } = require("./shared")
                        Object.assign(parsed, parsePluginSpecifier(spec))
                      } catch {}

                      if (stage === "install") {
                        log.error("failed to install plugin", {
                          pkg: parsed.pkg,
                          version: parsed.version,
                          error: message,
                        })
                        publishPluginError(`Failed to install plugin ${parsed.pkg}@${parsed.version}: ${message}`)
                        return
                      }

                      if (stage === "compatibility") {
                        log.warn("plugin incompatible", { path: spec, error: message })
                        publishPluginError(`Plugin ${spec} skipped: ${message}`)
                        return
                      }

                      log.error("failed to load plugin", { path: spec, target: resolved?.entry, error: message })
                      publishPluginError(`Failed to load plugin ${spec}: ${message}`)
                    },
                  },
                })

                const timeoutPromise = new Promise<PluginLoader.Loaded[]>((resolve) => {
                  setTimeout(() => {
                    log.warn("plugin loading timed out", { timeoutMs: PLUGIN_LOAD_TIMEOUT_MS, attempt })
                    resolve([])
                  }, PLUGIN_LOAD_TIMEOUT_MS)
                })

                loaded = await Promise.race([loadPromise, timeoutPromise])
                if (loaded.length > 0 || attempt === PLUGIN_LOAD_MAX_RETRIES) break
                log.info(`plugin loading retry ${attempt}/${PLUGIN_LOAD_MAX_RETRIES}`)
                await new Promise((r) => setTimeout(r, 2000 * attempt)) // exponential backoff
              } catch (err) {
                const message = errorMessage(err)
                log.error("plugin loading failed", { error: message, attempt })
                if (attempt === PLUGIN_LOAD_MAX_RETRIES) {
                  publishPluginError(
                    `Plugin loading failed after ${PLUGIN_LOAD_MAX_RETRIES} attempts: ${message}. System will continue without external plugins.`,
                  )
                  loaded = []
                } else {
                  log.info(`plugin loading retry ${attempt}/${PLUGIN_LOAD_MAX_RETRIES}`)
                  await new Promise((r) => setTimeout(r, 2000 * attempt))
                }
              }
            }

            for (const load of loaded) {
              if (!load) continue

              // Track plugin metadata
              try {
                const { readV1Plugin, readPluginId } = await import("./shared")
                const plugin = readV1Plugin(load.mod, load.spec, "server", "detect")
                const id = plugin?.id ? readPluginId(plugin.id, load.spec) : undefined
                const resolvedId = id ?? (load.pkg?.json?.name as string) ?? load.spec
                await PluginMeta.touch(load.spec, load.target, resolvedId)
              } catch (err) {
                log.warn("failed to track plugin metadata", { path: load.spec, error: err })
              }

              // Keep plugin execution sequential so hook registration and execution
              // order remains deterministic across plugin runs.
              try {
                await applyPlugin(load, input, hooks)
              } catch (err) {
                const message = errorMessage(err)
                log.error("failed to load plugin", { path: load.spec, error: message })
                await Bus.publish(Session.Event.Error, {
                  error: new NamedError.Unknown({
                    message: `Failed to load plugin ${load.spec}: ${message}`,
                  }).toObject(),
                })
              }
            }

            // Notify plugins of current config
            for (const hook of hooks) {
              try {
                await (hook as any).config?.(cfg)
              } catch (err) {
                log.error("plugin config hook failed", { error: err })
              }
            }
          })

          // Subscribe to bus events, clean up when scope is closed
          const unsub = yield* Effect.acquireRelease(
            Effect.sync(() =>
              Bus.subscribeAll(async (input) => {
                for (const hook of hooks) {
                  hook["event"]?.({ event: input })
                }
              }),
            ),
            (unsub) => Effect.sync(unsub),
          )

          return { hooks }
        }),
      )

      const trigger = Effect.fn("Plugin.trigger")(function* <
        Name extends TriggerName,
        Input = Parameters<Required<Hooks>[Name]>[0],
        Output = Parameters<Required<Hooks>[Name]>[1],
      >(name: Name, input: Input, output: Output) {
        if (!name) return output
        const s = yield* InstanceState.get(state)
        for (const hook of s.hooks) {
          const fn = hook[name] as any
          if (!fn) continue
          yield* Effect.promise(async () => fn(input, output))
        }
        return output
      })

      const list = Effect.fn("Plugin.list")(function* () {
        const s = yield* InstanceState.get(state)
        return s.hooks
      })

      const init = Effect.fn("Plugin.init")(function* () {
        yield* InstanceState.get(state)
      })

      return Service.of({ trigger, list, init })
    }),
  )

  const runPromise = makeRunPromise(Service, layer)

  export async function trigger<
    Name extends TriggerName,
    Input = Parameters<Required<Hooks>[Name]>[0],
    Output = Parameters<Required<Hooks>[Name]>[1],
  >(name: Name, input: Input, output: Output): Promise<Output> {
    return runPromise((svc) => svc.trigger(name, input, output))
  }

  export async function list(): Promise<Hooks[]> {
    return runPromise((svc) => svc.list())
  }

  export async function init() {
    return runPromise((svc) => svc.init())
  }
}
