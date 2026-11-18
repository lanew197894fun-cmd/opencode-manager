import type { TuiPluginApi, TuiSlotContext, TuiSlotProps } from "@/plugin/sdk/tui"
import { createSlot, createSolidSlotRegistry, type JSX, type SolidPlugin } from "@opentui/solid"

type Slot = <Name extends string>(props: TuiSlotProps<Name>) => JSX.Element | null

export type HostPluginApi = TuiPluginApi
export type HostSlots = {
  register: {
    (plugin: SolidPlugin<any, TuiSlotContext>): () => void
  }
}

function empty<Name extends string>(_props: TuiSlotProps<Name>) {
  return null
}

let view: Slot = empty

export const Slot: Slot = (props: any) => view(props)

export function setupSlots(api: HostPluginApi): HostSlots {
  const reg = createSolidSlotRegistry<any, TuiSlotContext>(
    api.renderer,
    {
      theme: api.theme,
    },
    {
      onPluginError(event) {
        console.error("[tui.slot] plugin error", {
          plugin: event.pluginId,
          slot: event.slot,
          phase: event.phase,
          source: event.source,
          message: event.error.message,
        })
      },
    },
  )

  const slot = createSlot<any, TuiSlotContext>(reg)
  view = (props: any) => slot(props)
  return {
    register(plugin: SolidPlugin<any, TuiSlotContext>) {
      if (!plugin || typeof plugin !== "object") return () => {}
      if (typeof (plugin as any).id !== "string") return () => {}
      return reg.register(plugin)
    },
  }
}
