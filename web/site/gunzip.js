// 📦 Opening .gz files, however many gzip pieces ("members") they are made of.
//
// A .vcf.gz is normally BGZF: tens of thousands of small gzip members back to back. The browser's own
// DecompressionStream reads one member; after that some browsers stop with an error and older ones may stop
// in silence. So members are walked here, and every member's checksum and length are checked.

export class GzipError extends Error {
  constructor(code, message) { super(message); this.name = 'GzipError'; this.code = code; }
}
const cut = () => new GzipError('truncated', 'The compressed file ends in the middle.');
const bad = (why) => new GzipError('damaged', 'The compressed data is damaged (' + why + ').');

const CRC = new Uint32Array(1024);          // four tables: four bytes at a time
for (let n = 0; n < 256; n++) {
  let c = n;
  for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  CRC[n] = c;
}
for (let n = 0; n < 768; n++) CRC[n + 256] = CRC[CRC[n] & 255] ^ (CRC[n] >>> 8);
function crc32(crc, b, from, to) {
  let c = ~crc, i = from;
  for (; i + 4 <= to; i += 4) {
    c ^= b[i] | (b[i + 1] << 8) | (b[i + 2] << 16) | (b[i + 3] << 24);
    c = CRC[768 + (c & 255)] ^ CRC[512 + ((c >>> 8) & 255)] ^ CRC[256 + ((c >>> 16) & 255)] ^ CRC[c >>> 24];
  }
  for (; i < to; i++) c = CRC[(c ^ b[i]) & 255] ^ (c >>> 8);
  return ~c >>> 0;
}

const LEN_BASE = [3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258];
const LEN_MORE = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0];
const DIST_BASE = [1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577];
const DIST_MORE = [0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13];
const ORDER = [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15];

const FAST = 10;                            // codes up to 10 bits are one table look-up; longer ones are walked
class Huffman {
  constructor() { this.fast = new Uint16Array(1 << FAST); this.count = new Uint16Array(16); this.symbol = new Uint16Array(288); }
  build(lengths, from, n) {
    const { fast, count, symbol } = this;
    count.fill(0); fast.fill(0);
    for (let i = 0; i < n; i++) count[lengths[from + i]]++;
    count[0] = 0;
    let left = 1, used = 0;
    for (let l = 1; l < 16; l++) { left = (left << 1) - count[l]; used += count[l]; if (left < 0) throw bad('code table'); }
    // an unfinished code is only legal when it has a single one-bit code (or none at all)
    if (left > 0 && !(used === 0 || (used === 1 && count[1] === 1))) throw bad('code table');
    const next = new Uint16Array(16), at = new Uint16Array(16);
    for (let l = 1, code = 0; l < 16; l++) { code = (code + count[l - 1]) << 1; next[l] = code; at[l] = at[l - 1] + count[l - 1]; }
    for (let i = 0; i < n; i++) {
      const l = lengths[from + i];
      if (l === 0) continue;
      symbol[at[l]++] = i;
      let code = next[l]++;
      if (l > FAST) continue;
      let r = 0;
      for (let k = 0; k < l; k++) { r = (r << 1) | (code & 1); code >>= 1; }
      for (; r < 1 << FAST; r += 1 << l) fast[r] = (i << 4) | l;
    }
  }
}
const FIXED = new Uint8Array(320);
FIXED.fill(8, 0, 144); FIXED.fill(9, 144, 256); FIXED.fill(7, 256, 280); FIXED.fill(8, 280, 288); FIXED.fill(5, 288, 320);

const WINDOW = 32768, ROOM = 1 << 18;
const NEED = 0, FULL = 1, END = 2;

/** Every decompressed byte of `file`, member after member. Each piece is only valid until the next is asked for. */
export async function* gunzipAll(file, { slice = 1 << 20, onRead = () => {} } = {}) {
  let input = new Uint8Array(0), ip = 0, end = 0, filePos = 0, eof = false;
  let bb = 0, bc = 0;                       // the bits read from `input` and not used yet
  const out = new Uint8Array(WINDOW + ROOM + 512);
  let op = 0, sent = 0, memberStart = 0, crc = 0, size = 0;
  const lit = new Huffman(), dist = new Huffman(), codes = new Huffman(), lengths = new Uint8Array(320);

  async function refill() {
    const next = new Uint8Array(await file.slice(filePos, filePos + slice).arrayBuffer());
    filePos += next.length;
    if (next.length === 0) { eof = true; return; }
    const from = Math.max(0, ip - 8);       // a few used bytes stay, so giveBack() can always step back to them
    const joined = new Uint8Array(end - from + next.length);
    joined.set(input.subarray(from, end)); joined.set(next, end - from);
    input = joined; ip -= from; end = joined.length;
    onRead(filePos);
  }
  const ensure = async (n) => { while (end - ip < n && !eof) await refill(); };
  const bits = (n) => {                     // at most 16 at a time
    while (bc < n) { if (ip >= end) throw cut(); bb |= input[ip++] << bc; bc += 8; }
    const v = bb & ((1 << n) - 1);
    bb >>>= n; bc -= n;
    return v;
  };
  const byte = () => { if (ip >= end) throw cut(); return input[ip++]; };
  const giveBack = () => { ip -= bc >> 3; bb = 0; bc = 0; };   // drop to a byte boundary
  function walk(h) {                        // one symbol of any length, bit by bit
    let code = 0, first = 0, index = 0;
    for (let l = 1; l < 16; l++) {
      code |= bits(1);
      const n = h.count[l];
      if (code - n < first) return h.symbol[index + (code - first)];
      index += n; first = (first + n) << 1; code <<= 1;
    }
    throw bad('unknown code');
  }

  function symbols() {                      // the hot loop: runs until it needs input, has a full window, or the block ends
    const lf = lit.fast, df = dist.fast, mask = (1 << FAST) - 1;
    for (;;) {
      if (op >= WINDOW + ROOM) return FULL;
      let sym, d;
      if (end - ip < 16) {
        if (!eof) return NEED;
        sym = walk(lit);                    // the last few bytes of the file: slow and careful
        if (sym < 256) { out[op++] = sym; continue; }
        if (sym === 256) return END;
        if (sym > 285) throw bad('length');
        const length = LEN_BASE[sym - 257] + bits(LEN_MORE[sym - 257]);
        d = walk(dist);
        if (d > 29) throw bad('distance');
        copy(DIST_BASE[d] + bits(DIST_MORE[d]), length);
        continue;
      }
      while (bc <= 24) { bb |= input[ip++] << bc; bc += 8; }
      let e = lf[bb & mask];
      if (e !== 0) { sym = e >> 4; e &= 15; bb >>>= e; bc -= e; } else sym = walk(lit);
      if (sym < 256) { out[op++] = sym; continue; }
      if (sym === 256) return END;
      if (sym > 285) throw bad('length');
      const length = LEN_BASE[sym - 257] + bits(LEN_MORE[sym - 257]);
      while (bc <= 24) { bb |= input[ip++] << bc; bc += 8; }
      e = df[bb & mask];
      if (e !== 0) { d = e >> 4; e &= 15; bb >>>= e; bc -= e; } else d = walk(dist);
      if (d > 29) throw bad('distance');
      copy(DIST_BASE[d] + bits(DIST_MORE[d]), length);
    }
  }
  function copy(back, length) {
    let from = op - back;
    if (from < memberStart) throw bad('distance');
    if (length > 24 && back >= length) { out.copyWithin(op, from, from + length); op += length; return; }
    const to = op + length;
    while (op < to) out[op++] = out[from++];
  }
  function flush() {                        // what is new since last time; the last 32 KiB stay as the window
    const piece = out.subarray(sent, op);
    crc = crc32(crc, out, sent, op); size = (size + piece.length) >>> 0; sent = op;
    return piece;
  }
  function slide() {
    if (op < WINDOW + ROOM) return;
    out.copyWithin(0, op - WINDOW, op);
    memberStart = Math.max(0, memberStart - (op - WINDOW));
    op = WINDOW; sent = WINDOW;
  }

  for (let member = 0; ; member++) {
    await ensure(18);
    if (member > 0) {                       // zero padding after the last member is allowed
      for (;;) {
        while (ip < end && input[ip] === 0) ip++;
        if (ip < end || eof) break;
        await refill();
      }
      if (ip >= end) return;
      await ensure(18);
    }
    if (byte() !== 0x1f || byte() !== 0x8b) throw bad(member ? 'something that is not gzip follows' : 'not gzip');
    if (byte() !== 8) throw bad('unknown method');
    const flags = byte();
    ip += 6;
    if (ip > end) throw cut();
    if (flags & 4) { const n = byte() | (byte() << 8); await ensure(n); ip += n; if (ip > end) throw cut(); }
    for (const flag of [8, 16]) if (flags & flag) for (;;) { await ensure(1); if (byte() === 0) break; }
    if (flags & 2) { await ensure(2); ip += 2; if (ip > end) throw cut(); }
    crc = 0; size = 0; memberStart = op;

    for (let last = 0; !last;) {
      await ensure(1024);                   // more than any block header can need
      last = bits(1);
      const type = bits(2);
      if (type === 0) {
        giveBack();
        await ensure(4);
        let n = byte() | (byte() << 8);
        if ((n ^ 0xffff) !== (byte() | (byte() << 8))) throw bad('stored length');
        while (n > 0) {
          await ensure(1);
          if (ip >= end) throw cut();
          const take = Math.max(0, Math.min(n, end - ip, WINDOW + ROOM - op));
          out.set(input.subarray(ip, ip + take), op);
          ip += take; op += take; n -= take;
          if (op >= WINDOW + ROOM) { yield flush(); slide(); }
        }
        continue;
      }
      if (type === 3) throw bad('block type');
      if (type === 1) { lit.build(FIXED, 0, 288); dist.build(FIXED, 288, 32); }
      else {
        const nl = bits(5) + 257, nd = bits(5) + 1, nc = bits(4) + 4;
        if (nl > 286 || nd > 30) throw bad('code table');
        lengths.fill(0);
        for (let i = 0; i < nc; i++) lengths[ORDER[i]] = bits(3);
        codes.build(lengths, 0, 19);
        lengths.fill(0, 0, 19);
        for (let i = 0; i < nl + nd;) {
          const s = walk(codes);
          if (s < 16) { lengths[i++] = s; continue; }
          if (s === 16 && i === 0) throw bad('code table');
          const v = s === 16 ? lengths[i - 1] : 0;
          let n = s === 16 ? 3 + bits(2) : s === 17 ? 3 + bits(3) : 11 + bits(7);
          if (i + n > nl + nd) throw bad('code table');
          while (n--) lengths[i++] = v;
        }
        if (lengths[256] === 0) throw bad('code table');
        lit.build(lengths, 0, nl); dist.build(lengths, nl, nd);
      }
      for (let s; (s = symbols()) !== END;) {
        if (s === NEED) await refill();
        else { yield flush(); slide(); }
      }
    }
    giveBack();
    await ensure(8);
    if (sent < op) yield flush();
    slide();
    const word = () => (byte() | (byte() << 8) | (byte() << 16) | (byte() << 24)) >>> 0;
    if (word() !== crc) throw bad('checksum');
    if (word() !== size) throw bad('length check');
  }
}

/** Is this the start of a BGZF file (what bgzip writes)? `head` is its first 18 bytes. */
export function isBgzf(head) {
  return head.length >= 18 && head[0] === 0x1f && head[1] === 0x8b && (head[3] & 4) !== 0 && head[12] === 66 && head[13] === 67;
}
/** bgzip ends a file with this empty member; without it the file may have been cut short. */
const BGZF_END = [31, 139, 8, 4, 0, 0, 0, 0, 0, 255, 6, 0, 66, 67, 2, 0, 27, 0, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0];
export async function hasBgzfEnd(file) {
  const t = new Uint8Array(await file.slice(Math.max(0, file.size - 28)).arrayBuffer());
  return t.length === 28 && t.every((b, i) => b === BGZF_END[i]);
}
