import type { TuiPlugin, TuiPluginApi, TuiPluginModule } from "@/plugin/sdk/tui"
import { readLang, writeLang, writeGlobalLang, getSupportedLanguages, type LangCode } from "@/util/language"
import { DialogSelect, type DialogSelectOption } from "@tui/ui/dialog-select"
import { Log } from "@/util/log"

const id = "internal:language-switcher"
const log = Log.create({ service: "tui.plugin.language" })

function getDir(api: TuiPluginApi): string {
  const pathDir = (api.state as any).path?.directory as string | undefined
  return pathDir || process.cwd()
}

const tui: TuiPlugin = async (api) => {
  api.command.register(() => [
    {
      title: api.t("Switch Language"),
      value: "language.switch",
      category: api.t("System"),
      onSelect() {
        showDialog(api)
      },
    },
  ])
}

async function showDialog(api: TuiPluginApi) {
  const dir = getDir(api)
  log.info("language switcher dir", { dir })
  const current = await readLang(dir)
  const langs = getSupportedLanguages()

  const options: DialogSelectOption<string>[] = Object.entries(langs).map(([code, info]) => ({
    title: info.label,
    value: code,
    description: code,
    category: code === current ? api.t("Current") : api.t("Available"),
    onSelect(ctx) {
      if (code === current) {
        ctx.clear()
        return
      }
      // 寫入專案目錄（與 LanguagePlugin transform hook 讀取的路徑一致）
      // + 全域目錄作為 fallback
      writeLang(code as LangCode, dir)
        .then(() => writeGlobalLang(code))
        .then(() => {
          api.ui.toast({ message: `${api.t("Language switched to")} ${info.label}`, variant: "success" })
          log.info("language switched", { code, dir })
        })
        .catch((err) => {
          log.error("failed to write language", { error: err })
          api.ui.toast({
            message: `${api.t("Failed")}: ${err instanceof Error ? err.message : String(err)}`,
            variant: "error",
          })
        })
      ctx.clear()
    },
  }))

  api.ui.dialog.replace(() => <DialogSelect title={api.t("Switch Language")} options={options} current={current} />)
}

const plugin: TuiPluginModule & { id: string } = { id, tui }
export default plugin
