import { createSignal, type ParentProps } from "solid-js"
import { createSimpleContext } from "./helper"
import { createT, localeLabel, type LocaleCode } from "@/util/i18n"
import { writeLang, writeGlobalLang, type LangCode } from "@/util/language"

type Ctx = {
  code: LocaleCode
  t: (key: string) => string
  label: string
  set: (next: LocaleCode) => Promise<void>
}

export const { use: useT, provider: LocaleProvider } = createSimpleContext({
  name: "Locale",
  init: (props: { initial: LocaleCode }) => {
    const [code, setCode] = createSignal<LocaleCode>(props.initial)

    const ctx: Ctx = {
      get code() {
        return code()
      },
      t: (key: string) => createT(code())(key),
      get label() {
        return localeLabel(code())
      },
      async set(next: LocaleCode) {
        setCode(next)
        await writeLang(next as LangCode, process.cwd())
        await writeGlobalLang(next)
      },
    }
    return ctx
  },
})
