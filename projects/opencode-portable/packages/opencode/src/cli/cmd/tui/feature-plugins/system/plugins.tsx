import { Keybind } from "@/util/keybind"
import type { TuiPlugin, TuiPluginApi, TuiPluginModule, TuiPluginStatus } from "@/plugin/sdk/tui"
import { useKeyboard, useTerminalDimensions } from "@opentui/solid"
import { fileURLToPath } from "url"
import { DialogSelect, type DialogSelectOption } from "@tui/ui/dialog-select"
import { Show, createEffect, createMemo, createSignal } from "solid-js"

const id = "internal:plugin-manager"
const key = Keybind.parse("space").at(0)
const add = Keybind.parse("shift+i").at(0)
const tab = Keybind.parse("tab").at(0)

function state(api: TuiPluginApi, item: TuiPluginStatus) {
  if (!item.enabled) {
    return <span style={{ fg: api.theme.current.textMuted }}>{api.t("disabled")}</span>
  }

  return (
    <span style={{ fg: item.active ? api.theme.current.success : api.theme.current.error }}>
      {item.active ? api.t("active") : api.t("inactive")}
    </span>
  )
}

function source(spec: string) {
  if (!spec.startsWith("file://")) return
  return fileURLToPath(spec)
}

function meta(api: TuiPluginApi, item: TuiPluginStatus, width: number) {
  if (item.source === "internal") {
    if (width >= 120) return api.t("Built-in plugin")
    return api.t("Built-in")
  }
  const next = source(item.spec)
  if (next) return next
  return item.spec
}

function Install(props: { api: TuiPluginApi }) {
  const [global, setGlobal] = createSignal(false)
  const [busy, setBusy] = createSignal(false)

  useKeyboard((evt) => {
    if (evt.name !== "tab") return
    evt.preventDefault()
    evt.stopPropagation()
    if (busy()) return
    setGlobal((x) => !x)
  })

  const { api: a } = props
  return (
    <a.ui.DialogPrompt
      title={a.t("Install plugin")}
      placeholder="npm package name"
      busy={busy()}
      busyText={a.t("Installing plugin...")}
      description={() => (
        <box flexDirection="row" gap={1}>
          <text fg={a.theme.current.textMuted}>{a.t("scope:")}</text>
          <text fg={busy() ? a.theme.current.textMuted : a.theme.current.text}>
            {global() ? a.t("global") : a.t("local")}
          </text>
          <Show when={!busy()}>
            <text fg={a.theme.current.textMuted}>
              ({Keybind.toString(tab)} {a.t("toggle")})
            </text>
          </Show>
        </box>
      )}
      onConfirm={(raw: string) => {
        if (busy()) return
        const mod = raw.trim()
        if (!mod) {
          a.ui.toast({
            variant: "error",
            message: a.t("Plugin package name is required"),
          })
          return
        }

        setBusy(true)
        a.plugins
          .install(mod, { global: global() })
          .then((out) => {
            if (!out.ok) {
              a.ui.toast({
                variant: "error",
                message: out.message ?? a.t("Unknown error"),
              })
              if (out.missing) {
                a.ui.toast({
                  variant: "info",
                  message: a.t("Check npm registry/auth settings and try again."),
                })
              }
              show(a)
              return
            }

            a.ui.toast({
              variant: "success",
              message: `${a.t("Installed")} ${mod} (${global() ? a.t("global") : a.t("local")}: ${out.dir ?? ""})`,
            })
            if (!out.tui) {
              a.ui.toast({
                variant: "info",
                message: a.t("Package has no TUI target to load in this app."),
              })
              show(a)
              return
            }

            return a.plugins.add(mod).then((ok) => {
              if (!ok) {
                a.ui.toast({
                  variant: "warning",
                  message: a.t("Installed plugin, but runtime load failed. See console/logs; restart TUI to retry."),
                })
                show(a)
                return
              }

              a.ui.toast({
                variant: "success",
                message: `${a.t("Loaded")} ${mod} ${a.t("in current session.")}`,
              })
              show(a)
            })
          })
          .finally(() => {
            setBusy(false)
          })
      }}
      onCancel={() => {
        show(a)
      }}
    />
  )
}

function row(api: TuiPluginApi, item: TuiPluginStatus, width: number): DialogSelectOption<string> {
  return {
    title: item.id,
    value: item.id,
    category: item.source === "internal" ? api.t("Internal") : api.t("External"),
    description: meta(api, item, width),
    footer: state(api, item),
    disabled: item.id === id,
  }
}

function showInstall(api: TuiPluginApi) {
  api.ui.dialog.replace(() => <Install api={api} />)
}

function View(props: { api: TuiPluginApi }) {
  const size = useTerminalDimensions()
  const [list, setList] = createSignal(props.api.plugins.list())
  const [cur, setCur] = createSignal<string | undefined>()
  const [lock, setLock] = createSignal(false)

  createEffect(() => {
    const width = size().width
    if (width >= 128) {
      props.api.ui.dialog.setSize("xlarge")
      return
    }
    if (width >= 96) {
      props.api.ui.dialog.setSize("large")
      return
    }
    props.api.ui.dialog.setSize("medium")
  })

  const rows = createMemo(() =>
    [...list()]
      .sort((a, b) => {
        const x = a.source === "internal" ? 1 : 0
        const y = b.source === "internal" ? 1 : 0
        if (x !== y) return x - y
        return a.id.localeCompare(b.id)
      })
      .map((item) => row(props.api, item, size().width)),
  )

  const flip = (x: string) => {
    if (lock()) return
    const item = list().find((entry) => entry.id === x)
    if (!item) return
    setLock(true)
    const task = item.active ? props.api.plugins.deactivate(x) : props.api.plugins.activate(x)
    task
      .then((ok) => {
        if (!ok) {
          props.api.ui.toast({
            variant: "error",
            message: `${props.api.t("Failed to update plugin")} ${item.id}`,
          })
        }
        setList(props.api.plugins.list())
      })
      .finally(() => {
        setLock(false)
      })
  }

  return (
    <DialogSelect
      title={props.api.t("Plugins")}
      options={rows()}
      current={cur()}
      onMove={(item) => setCur(item.value)}
      keybind={[
        {
          title: props.api.t("toggle"),
          keybind: key,
          disabled: lock(),
          onTrigger: (item) => {
            setCur(item.value)
            flip(item.value)
          },
        },
        {
          title: props.api.t("install"),
          keybind: add,
          disabled: lock(),
          onTrigger: () => {
            showInstall(props.api)
          },
        },
      ]}
      onSelect={(item) => {
        setCur(item.value)
        flip(item.value)
      }}
    />
  )
}

function show(api: TuiPluginApi) {
  api.ui.dialog.replace(() => <View api={api} />)
}

const tui: TuiPlugin = async (api) => {
  api.command.register(() => [
    {
      title: api.t("Plugins"),
      value: "plugins.list",
      keybind: "plugin_manager",
      category: api.t("System"),
      onSelect() {
        show(api)
      },
    },
    {
      title: api.t("Install plugin"),
      value: "plugins.install",
      category: api.t("System"),
      onSelect() {
        showInstall(api)
      },
    },
  ])
}

const plugin: TuiPluginModule & { id: string } = {
  id,
  tui,
}

export default plugin
