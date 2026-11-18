// ── 自製 ULID ───────────────────────────────────────────────────────────────
// 取代 ulid 套件，零外部依賴
// ULID 規範：https://github.com/ulid/spec
// 26 字元 Crockford Base32，timestamp（48bit）+ random（80bit）
//
// 同步於 2026-06-17

const CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
const TIME_LEN = 10 // 48 bits → 10 chars in base32
const RAND_LEN = 16 // 80 bits → 16 chars in base32

function encodeBase32(buf: Uint8Array, len: number): string {
  let out = ""
  for (let i = 0; i < len; i++) {
    // Read 5 bits at a time from the buffer
    const bitOffset = i * 5
    const byteIdx = Math.floor(bitOffset / 8)
    const bitShift = bitOffset % 8
    let val: number
    if (bitShift <= 3) {
      val = (buf[byteIdx]! >> (3 - bitShift)) & 0x1f
    } else {
      val = ((buf[byteIdx]! << (bitShift - 3)) | (buf[byteIdx + 1]! >> (11 - bitShift))) & 0x1f
    }
    out += CROCKFORD[val]
  }
  return out
}

export function ulid(): string {
  const now = Date.now()
  const time = new Uint8Array(6)
  time[0] = (now / 2 ** 40) & 0xff
  time[1] = (now / 2 ** 32) & 0xff
  time[2] = (now / 2 ** 24) & 0xff
  time[3] = (now / 2 ** 16) & 0xff
  time[4] = (now / 2 ** 8) & 0xff
  time[5] = now & 0xff

  const random = new Uint8Array(10)
  crypto.getRandomValues(random)

  const timeStr = encodeBase32(time, TIME_LEN)
  const randStr = encodeBase32(random, RAND_LEN)
  return timeStr + randStr
}

export function isULID(id: string): boolean {
  return /^[0123456789ABCDEFGHJKMNPQRSTVWXYZ]{26}$/i.test(id)
}
