import type { ParsedKey } from "@opentui/core"
import type { TuiPluginApi, TuiRouteDefinition, TuiSlotProps, TuiDialogSelectOption } from "@/plugin/sdk/tui"
import type { useCommandDialog } from "../component/dialog-command"
import type { useKeybind } from "../context/keybind"
import type { useRoute } from "../context/route"
import type { useSDK } from "../context/sdk"
import type { useSync } from "../context/sync"
import type { useTheme } from "../context/theme"
import { Dialog as DialogUI, type useDialog } from "../ui/dialog"
import { createPluginKeybind } from "../context/plugin-keybinds"
import type { useKV } from "../context/kv"
import { DialogAlert } from "../ui/dialog-alert"
import { DialogConfirm } from "../ui/dialog-confirm"
import { DialogPrompt } from "../ui/dialog-prompt"
import { DialogSelect, type DialogSelectOption as SelectOption } from "../ui/dialog-select"
import { Prompt } from "../component/prompt"
import { Slot as HostSlot } from "./slots"
import type { useToast } from "../ui/toast"
import { Installation } from "@/installation"
import { createOpencodeClient, type OpencodeClient } from "@opencode-ai/sdk/v2"
import { hasTheme } from "../context/theme"

type RouteEntry = {
  key: symbol
  render: TuiRouteDefinition["render"]
}

export type RouteMap = Map<string, RouteEntry[]>

type Input = {
  command: ReturnType<typeof useCommandDialog>
  tuiConfig: Record<string, unknown>
  dialog: ReturnType<typeof useDialog>
  keybind: ReturnType<typeof useKeybind>
  kv: ReturnType<typeof useKV>
  route: ReturnType<typeof useRoute>
  routes: RouteMap
  bump: () => void
  sdk: ReturnType<typeof useSDK>
  sync: ReturnType<typeof useSync>
  theme: ReturnType<typeof useTheme>
  toast: ReturnType<typeof useToast>
  renderer: TuiPluginApi["renderer"]
  t: (key: string) => string
}

type TuiHostPluginApi = TuiPluginApi & {
  map: Map<string | undefined, OpencodeClient>
  dispose: () => void
}

function routeRegister(routes: RouteMap, list: TuiRouteDefinition[], bump: () => void) {
  const key = Symbol()
  for (const item of list) {
    const prev = routes.get(item.name) ?? []
    prev.push({ key, render: item.render })
    routes.set(item.name, prev)
  }
  bump()

  return () => {
    for (const item of list) {
      const prev = routes.get(item.name)
      if (!prev) continue
      const next = prev.filter((x) => x.key !== key)
      if (!next.length) {
        routes.delete(item.name)
        continue
      }
      routes.set(item.name, next)
    }
    bump()
  }
}

function routeNavigate(route: ReturnType<typeof useRoute>, name: string, params?: Record<string, unknown>) {
  if (name === "home") {
    route.navigate({ type: "home" })
    return
  }

  if (name === "session") {
    const sessionID = params?.sessionID
    if (typeof sessionID !== "string") return
    route.navigate({ type: "session", sessionID })
    return
  }

  route.navigate({ type: "plugin" as any, id: name, data: params } as any)
}

function routeCurrent(route: ReturnType<typeof useRoute>): TuiPluginApi["route"]["current"] {
  if (route.data.type === "home") return { name: "home" }
  if (route.data.type === "session") {
    return {
      name: "session",
      params: {
        sessionID: route.data.sessionID,
        initialPrompt: route.data.initialPrompt,
      },
    }
  }

  const d = route.data as any
  return {
    name: d.type === "plugin" ? d.id : "home",
    params: d.type === "plugin" ? d.data : undefined,
  }
}

function mapOption<Value>(item: TuiDialogSelectOption<Value>): SelectOption<Value> {
  return {
    ...item,
    onSelect: () => item.onSelect?.(),
  }
}

function pickOption<Value>(item: SelectOption<Value>): TuiDialogSelectOption<Value> {
  return {
    title: item.title,
    value: item.value,
    description: item.description,
    footer: item.footer as string | undefined,
    category: item.category,
    disabled: item.disabled,
  }
}

function mapOptionCb<Value>(cb?: (item: TuiDialogSelectOption<Value>) => void) {
  if (!cb) return
  return (item: SelectOption<Value>) => cb(pickOption(item))
}

function stateApi(sync: ReturnType<typeof useSync>): TuiPluginApi["state"] {
  return {
    get ready() {
      return sync.ready
    },
    get config() {
      return sync.data.config
    },
    get provider() {
      return sync.data.provider
    },
    get path() {
      return sync.data.path
    },
    get vcs() {
      if (!sync.data.vcs) return
      return {
        branch: sync.data.vcs.branch,
      }
    },
    workspace: {
      list() {
        return sync.data.workspaceList
      },
      get(workspaceID: string) {
        return sync.workspace.get(workspaceID)
      },
    },
    session: {
      count() {
        return sync.data.session.length
      },
      diff(sessionID: string) {
        return sync.data.session_diff[sessionID] ?? []
      },
      todo(sessionID: string) {
        return sync.data.todo[sessionID] ?? []
      },
      messages(sessionID: string) {
        return sync.data.message[sessionID] ?? []
      },
      status(sessionID: string) {
        return sync.data.session_status[sessionID]
      },
      permission(sessionID: string) {
        return sync.data.permission[sessionID] ?? []
      },
      question(sessionID: string) {
        return sync.data.question[sessionID] ?? []
      },
    },
    part(messageID: string) {
      return sync.data.part[messageID] ?? []
    },
    lsp() {
      return sync.data.lsp.map((item: any) => ({ id: item.id, root: item.root, status: item.status }))
    },
    mcp() {
      return Object.entries(sync.data.mcp)
        .sort(([a], [b]) => a.localeCompare(b))
        .map(([name, item]: [string, any]) => ({
          name,
          status: item.status,
          error: item.status === "failed" ? item.error : undefined,
        }))
    },
  }
}

function appApi(): TuiPluginApi["app"] {
  return {
    get version() {
      return Installation.VERSION
    },
  }
}

export function createTuiApi(input: Input): TuiHostPluginApi {
  const map = new Map<string | undefined, OpencodeClient>()
  const scoped: TuiPluginApi["scopedClient"] = (workspaceID) => {
    const hit = map.get(workspaceID)
    if (hit) return hit

    const next = createOpencodeClient({
      baseUrl: input.sdk.url,
      fetch: input.sdk.fetch,
      directory: input.sync.data.path.directory || input.sdk.directory,
      experimental_workspaceID: workspaceID,
    })
    map.set(workspaceID, next)
    return next
  }
  const workspace: TuiPluginApi["workspace"] = {
    current() {
      return input.sdk.workspaceID
    },
    set(workspaceID: string) {
      input.sdk.setWorkspace(workspaceID)
    },
  }
  const lifecycle: TuiPluginApi["lifecycle"] = {
    signal: new AbortController().signal,
    onDispose() {
      return () => {}
    },
  }

  return {
    t: input.t,
    app: appApi(),
    command: {
      register(cb) {
        input.command.register(() => cb() as any)
        return () => {}
      },
      trigger(value) {
        input.command.trigger(value)
      },
      show() {
        input.command.show()
      },
    },
    route: {
      register(list) {
        return routeRegister(input.routes, list, input.bump)
      },
      navigate(name, params) {
        routeNavigate(input.route, name, params)
      },
      get current() {
        return routeCurrent(input.route)
      },
    },
    ui: {
      Dialog(props: any) {
        return (
          <DialogUI size={props.size} onClose={props.onClose}>
            {props.children}
          </DialogUI>
        )
      },
      DialogAlert(props: any) {
        return <DialogAlert {...(props as any)} />
      },
      DialogConfirm(props: any) {
        return <DialogConfirm {...(props as any)} />
      },
      DialogPrompt(props: any) {
        return <DialogPrompt {...props} description={props.description} />
      },
      DialogSelect(props: any) {
        return (
          <DialogSelect
            title={props.title}
            placeholder={props.placeholder}
            options={props.options.map(mapOption)}
            flat={props.flat}
            onMove={mapOptionCb(props.onMove)}
            onFilter={props.onFilter}
            onSelect={mapOptionCb(props.onSelect)}
            skipFilter={props.skipFilter}
            current={props.current}
            keybind={props.keybind}
          />
        )
      },
      Slot<Name extends string>(props: TuiSlotProps<Name>) {
        return <HostSlot {...(props as any)} />
      },
      Prompt(props: any) {
        return (
          <Prompt
            sessionID={props.sessionID}
            workspaceID={props.workspaceID}
            visible={props.visible}
            disabled={props.disabled}
            onSubmit={props.onSubmit}
            ref={props.ref}
            hint={props.hint}
            showPlaceholder={props.showPlaceholder}
          />
        )
      },
      toast(inputToast: any) {
        input.toast.show({
          title: inputToast.title,
          message: inputToast.message,
          variant: inputToast.variant ?? "info",
          duration: inputToast.duration,
        })
      },
      dialog: {
        replace(render: any, onClose?: any) {
          input.dialog.replace(render, onClose)
        },
        clear() {
          input.dialog.clear()
        },
        setSize(size: any) {
          input.dialog.setSize(size)
        },
        get size() {
          return input.dialog.size
        },
        get depth() {
          return input.dialog.stack.length
        },
        get open() {
          return input.dialog.stack.length > 0
        },
      },
    },
    keybind: {
      match(key: string, evt: ParsedKey) {
        return (input.keybind.match(key, evt) ?? false) as boolean
      },
      print(key: string) {
        return input.keybind.print(key)
      },
      create(defaults: any, overrides?: any) {
        return createPluginKeybind(input.keybind as any, defaults, overrides)
      },
    },
    get tuiConfig() {
      return input.tuiConfig
    },
    kv: {
      get(key, fallback) {
        return input.kv.get(key, fallback)
      },
      set(key, value) {
        input.kv.set(key, value)
      },
      get ready() {
        return input.kv.ready
      },
    },
    state: stateApi(input.sync),
    get client() {
      return input.sdk.client
    },
    scopedClient: scoped,
    workspace,
    event: input.sdk.event as any,
    renderer: input.renderer,
    slots: {
      register() {
        throw new Error("slots.register is only available in plugin context")
      },
    },
    plugins: {
      list() {
        return []
      },
      async activate() {
        return false
      },
      async deactivate() {
        return false
      },
      async add() {
        return false
      },
      async install() {
        return {
          ok: false,
          message: "plugins.install is only available in plugin context",
        }
      },
    },
    lifecycle,
    theme: {
      get current() {
        return input.theme.theme as any
      },
      get selected() {
        return input.theme.selected
      },
      has(name: string) {
        return hasTheme(name)
      },
      set(name: string) {
        return input.theme.set(name)
      },
      async install(_jsonPath: string) {
        throw new Error("theme.install is only available in plugin context")
      },
      mode() {
        return input.theme.mode()
      },
      get ready() {
        return input.theme.ready
      },
    },
    map,
    dispose() {
      map.clear()
    },
  }
}
