// ── 自製 MIME Type Lookup ──────────────────────────────────────────────────
// 取代 mime-types 套件（3.0.2），零外部依賴
// 只實作 lookup()，不實作 charset() / contentType()
//
// 同步於 2026-06-17

const mimeMap: Record<string, string> = {
  // 文字
  txt: "text/plain",
  html: "text/html",
  htm: "text/html",
  css: "text/css",
  csv: "text/csv",
  xml: "text/xml",
  yaml: "text/yaml",
  yml: "text/yaml",
  json: "application/json",
  md: "text/markdown",
  mdx: "text/mdx",

  // 程式碼
  js: "text/javascript",
  mjs: "text/javascript",
  cjs: "text/javascript",
  jsx: "text/jsx",
  ts: "text/typescript",
  mts: "text/typescript",
  cts: "text/typescript",
  tsx: "text/tsx",
  py: "text/x-python",
  rb: "text/x-ruby",
  rs: "text/x-rust",
  go: "text/x-go",
  java: "text/x-java",
  c: "text/x-c",
  cpp: "text/x-c++",
  h: "text/x-c",
  hpp: "text/x-c++",
  cs: "text/x-csharp",
  php: "text/x-php",
  swift: "text/x-swift",
  kt: "text/x-kotlin",
  scala: "text/x-scala",
  lua: "text/x-lua",
  sh: "text/x-shellscript",
  bash: "text/x-shellscript",
  zsh: "text/x-shellscript",
  pl: "text/x-perl",
  r: "text/x-r",
  dart: "text/x-dart",
  toml: "text/x-toml",
  dhall: "text/x-dhall",
  nix: "text/x-nix",

  // 圖片
  png: "image/png",
  jpg: "image/jpeg",
  jpeg: "image/jpeg",
  gif: "image/gif",
  svg: "image/svg+xml",
  webp: "image/webp",
  bmp: "image/bmp",
  ico: "image/x-icon",
  avif: "image/avif",
  heic: "image/heic",
  heif: "image/heif",

  // 字體
  woff: "font/woff",
  woff2: "font/woff2",
  ttf: "font/ttf",
  otf: "font/otf",
  eot: "application/vnd.ms-fontobject",

  // 音訊
  mp3: "audio/mpeg",
  wav: "audio/wav",
  ogg: "audio/ogg",
  flac: "audio/flac",
  aac: "audio/aac",
  m4a: "audio/mp4",
  wma: "audio/x-ms-wma",

  // 影片
  mp4: "video/mp4",
  webm: "video/webm",
  avi: "video/x-msvideo",
  mov: "video/quicktime",
  mkv: "video/x-matroska",

  // 文件
  pdf: "application/pdf",
  doc: "application/msword",
  docx: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  xls: "application/vnd.ms-excel",
  xlsx: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  ppt: "application/vnd.ms-powerpoint",
  pptx: "application/vnd.openxmlformats-officedocument.presentationml.presentation",

  // 壓縮
  zip: "application/zip",
  gz: "application/gzip",
  tar: "application/x-tar",
  bz2: "application/x-bzip2",
  xz: "application/x-xz",
  zst: "application/zstd",
  "7z": "application/x-7z-compressed",
  rar: "application/vnd.rar",

  // 其他
  wasm: "application/wasm",
  map: "application/json",
  lock: "application/json",
  sql: "text/x-sql",
  graphql: "text/x-graphql",
  proto: "text/x-protobuf",
  sum: "text/plain",
  log: "text/plain",
  env: "text/plain",
  gitignore: "text/plain",
  dockerignore: "text/plain",
  editorconfig: "text/plain",
  eslintrc: "application/json",
  prettierrc: "application/json",
}

export function lookup(filename: string): string | false {
  const idx = filename.lastIndexOf(".")
  if (idx < 0) return false
  const ext = filename.slice(idx + 1).toLowerCase()
  return mimeMap[ext] ?? false
}
