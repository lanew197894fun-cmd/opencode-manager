import type { TuiPlugin, TuiPluginApi, TuiPluginModule } from "@/plugin/sdk/tui"
import { createMemo, For, Show, createSignal } from "solid-js"

const id = "internal:sidebar-todo"

function View(props: { api: TuiPluginApi; session_id: string }) {
  const [open, setOpen] = createSignal(true)
  const theme = () => props.api.theme.current
  const list = createMemo(() => props.api.state.session.todo(props.session_id))
  const show = createMemo(() => list().length > 0 && list().some((item: any) => item.status !== "completed"))

  return (
    <Show when={show()}>
      <box>
        <box flexDirection="row" gap={1} onMouseDown={() => list().length > 2 && setOpen((x) => !x)}>
          <Show when={list().length > 2}>
            <text fg={theme().text}>{open() ? "▼" : "▶"}</text>
          </Show>
          <text fg={theme().text}>
            <b>Todo</b>
          </text>
        </box>
        <Show when={list().length <= 2 || open()}>
          <For each={list()}>
            {(item: any) => (
              <text fg={item.status === "completed" ? theme().textMuted : theme().text}>{item.content}</text>
            )}
          </For>
        </Show>
      </box>
    </Show>
  )
}

const tui: TuiPlugin = async (api) => {
  api.slots.register({
    order: 400,
    slots: {
      sidebar_content(_ctx: any, props: any) {
        return <View api={api} session_id={props.session_id} />
      },
    },
  } as any)
}

const plugin: TuiPluginModule & { id: string } = {
  id,
  tui,
}

export default plugin
