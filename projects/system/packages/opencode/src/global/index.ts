import fs from "fs/promises"
import { xdgData, xdgCache, xdgConfig, xdgState } from "xdg-basedir"
import path from "path"
import os from "os"
import { Filesystem } from "../util/filesystem"

const app = "opencode"

const data = path.join(xdgData!, app)
const cache = path.join(xdgCache!, app)
const config = path.join(xdgConfig!, app)
const state = path.join(xdgState!, app)

const CACHE_VERSION = "21"
let initialized = false

async function ensureInitialized() {
  if (initialized) return
  initialized = true

  await Promise.all([
    fs.mkdir(data, { recursive: true }),
    fs.mkdir(config, { recursive: true }),
    fs.mkdir(state, { recursive: true }),
    fs.mkdir(path.join(data, "log"), { recursive: true }),
    fs.mkdir(path.join(cache, "bin"), { recursive: true }),
  ])

  const version = await Filesystem.readText(path.join(cache, "version")).catch(() => "0")

  if (version !== CACHE_VERSION) {
    try {
      const contents = await fs.readdir(cache)
      await Promise.all(
        contents.map((item) =>
          fs.rm(path.join(cache, item), {
            recursive: true,
            force: true,
          }),
        ),
      )
    } catch (e) {}
    await Filesystem.write(path.join(cache, "version"), CACHE_VERSION)
  }
}

export namespace Global {
  export const Path = {
    get home() {
      return process.env.OPENCODE_TEST_HOME || os.homedir()
    },
    get data() {
      void ensureInitialized()
      return data
    },
    get bin() {
      void ensureInitialized()
      return path.join(cache, "bin")
    },
    get log() {
      void ensureInitialized()
      return path.join(data, "log")
    },
    get cache() {
      void ensureInitialized()
      return cache
    },
    get config() {
      void ensureInitialized()
      return config
    },
    get state() {
      void ensureInitialized()
      return state
    },
  }
}
