/**
 * TUI Plugin 類型定義
 *
 * 這些類型對應 opencode-1.3.17 packages/plugin/src/tui.ts 的 API，
 * 因為 @opencode-ai/plugin workspace 套件無法引用 @opentui 類型，
 * 所以在這邊定義本地橋接版。
 */

import type { CliRenderer, ParsedKey, RGBA, SlotMode } from "@opentui/core"
import type { JSX, SolidPlugin } from "@opentui/solid"

export type { CliRenderer, SlotMode } from "@opentui/core"

export type TuiRouteCurrent =
  | { name: "home" }
  | { name: "session"; params: { sessionID: string; initialPrompt?: unknown } }
  | { name: string; params?: Record<string, unknown> }

export type TuiRouteDefinition = {
  name: string
  render: (input: { params?: Record<string, unknown> }) => JSX.Element
}

export type TuiCommand = {
  title: string
  value: string
  description?: string
  category?: string
  keybind?: string
  suggested?: boolean
  hidden?: boolean
  enabled?: boolean
  slash?: { name: string; aliases?: string[] }
  onSelect?: () => void
}

export type TuiKeybindMap = Record<string, string>

export type TuiKeybindSet = {
  readonly all: TuiKeybindMap
  get: (name: string) => string
  match: (name: string, evt: ParsedKey) => boolean
  print: (name: string) => string
}

export type TuiDialogStack = {
  replace: (render: () => JSX.Element, onClose?: () => void) => void
  clear: () => void
  setSize: (size: "medium" | "large" | "xlarge") => void
  readonly size: "medium" | "large" | "xlarge"
  readonly depth: number
  readonly open: boolean
}

export type TuiDialogSelectOption<Value = unknown> = {
  title: string
  value: Value
  description?: string
  footer?: string
  category?: string
  disabled?: boolean
  onSelect?: () => void
}

export type TuiThemeCurrent = {
  background: string
  backgroundElement: string
  backgroundHover: string
  border: string
  borderActive: string
  diffAdded: string
  diffRemoved: string
  error: string
  link: string
  searchResult: string
  success: string
  text: string
  textMuted: string
  warning: string
}

export type TuiTheme = {
  get current(): TuiThemeCurrent
  get selected(): string
  has: (name: string) => boolean
  set: (name: string) => void
  install: (jsonPath: string) => Promise<void>
  mode: () => "dark" | "light"
  get ready(): boolean
}

export type TuiSlotContext = { theme: TuiTheme }

export type TuiSlotProps<Name extends string = string> = {
  name: Name
  mode?: SlotMode
  children?: JSX.Element
  [key: string]: unknown
}

export type TuiSlotMap = Record<string, (ctx: TuiSlotContext, props: Record<string, unknown>) => JSX.Element>

export type TuiSlotPlugin = SolidPlugin<TuiSlotMap, TuiSlotContext> & { id: string }

export type TuiPluginMeta = {
  state: "first" | "same" | "updated"
  id: string
  source: string
  spec: string
  target: string
  first_time: number
  last_time: number
  time_changed: number
  load_count: number
  fingerprint: string
}

export type TuiPluginStatus = {
  id: string
  source: string
  spec: string
  target: string
  enabled: boolean
  active: boolean
}

export type TuiPluginInstallResult = {
  ok: boolean
  message?: string
  missing?: boolean
  dir?: string
  tui?: boolean
}

export type TuiDispose = () => void

export type TuiPluginApi = {
  t: (key: string) => string
  app: { get version(): string }
  command: {
    register: (cb: () => TuiCommand[]) => () => void
    trigger: (value: string) => void
    show: () => void
  }
  route: {
    register: (list: TuiRouteDefinition[]) => () => void
    navigate: (name: string, params?: Record<string, unknown>) => void
    get current(): TuiRouteCurrent
  }
  ui: {
    Dialog: (props: any) => JSX.Element
    DialogAlert: (props: any) => JSX.Element
    DialogConfirm: (props: any) => JSX.Element
    DialogPrompt: (props: any) => JSX.Element
    DialogSelect: <Value>(props: any) => JSX.Element
    Slot: <Name extends string>(props: TuiSlotProps<Name>) => JSX.Element
    Prompt: (props: any) => JSX.Element
    toast: (input: { title?: string; message: string; variant?: string; duration?: number }) => void
    dialog: TuiDialogStack
  }
  keybind: {
    match: (key: string, evt: ParsedKey) => boolean
    print: (key: string) => string
    create: (defaults: TuiKeybindMap, overrides?: Record<string, unknown>) => TuiKeybindSet
  }
  get tuiConfig(): Record<string, unknown>
  kv: {
    get: <T>(key: string, fallback: T) => T
    set: (key: string, value: unknown) => void
    get ready(): boolean
  }
  state: any
  get client(): any
  scopedClient: (workspaceID?: string) => any
  workspace: {
    current: () => string | undefined
    set: (workspaceID: string) => void
  }
  event: { on: (type: string, handler: (event: any) => void) => () => void }
  renderer: CliRenderer
  slots: { register: (plugin: TuiSlotPlugin) => string }
  plugins: {
    list: () => TuiPluginStatus[]
    activate: (id: string) => Promise<boolean>
    deactivate: (id: string) => Promise<boolean>
    add: (spec: string) => Promise<boolean>
    install: (spec: string, options?: { global?: boolean }) => Promise<TuiPluginInstallResult>
  }
  lifecycle: {
    signal: AbortSignal
    onDispose: (fn: TuiDispose) => () => void
  }
  theme: TuiTheme
}

export type TuiPlugin = (api: TuiPluginApi, options?: Record<string, unknown>, meta?: TuiPluginMeta) => Promise<void>

export type TuiPluginModule = {
  id?: string
  tui: TuiPlugin
}

export type TuiFeaturePlugin = {
  id: string
  tui: TuiPlugin
}
