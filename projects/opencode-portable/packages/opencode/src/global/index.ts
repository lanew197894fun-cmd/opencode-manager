import fs from "fs"
import { xdgData, xdgCache, xdgConfig, xdgState } from "xdg-basedir"
import path from "path"
import os from "os"

const app = "opencode"

const data = path.join(xdgData!, app)
const cache = path.join(xdgCache!, app)
const config = path.join(xdgConfig!, app)
const state = path.join(xdgState!, app)

const CACHE_VERSION = "21"

fs.mkdirSync(data, { recursive: true })
fs.mkdirSync(config, { recursive: true })
fs.mkdirSync(state, { recursive: true })
fs.mkdirSync(path.join(data, "log"), { recursive: true })
fs.mkdirSync(path.join(cache, "bin"), { recursive: true })

const versionFile = path.join(cache, "version")
let currentVersion: string
try {
  currentVersion = fs.readFileSync(versionFile, "utf-8")
} catch {
  currentVersion = "0"
}

if (currentVersion !== CACHE_VERSION) {
  try {
    const contents = fs.readdirSync(cache)
    for (const item of contents) {
      fs.rmSync(path.join(cache, item), { recursive: true, force: true })
    }
  } catch {}
  fs.writeFileSync(versionFile, CACHE_VERSION)
}

const log = path.join(data, "log")
const bin = path.join(cache, "bin")

export namespace Global {
  export const Path = {
    get home() {
      return process.env.OPENCODE_TEST_HOME || os.homedir()
    },
    data,
    log,
    bin,
    cache,
    config,
    state,
  }
}
