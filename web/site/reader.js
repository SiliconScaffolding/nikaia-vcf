// 🧬 One file in, nine counts out. The page owns the file; the counting is Nikaia's (vcfcount.js).
import * as vcfcount from './vcfcount.js';
import { MODULE_BASE64 } from './vcfcount.wasm.js';
import { gunzipAll, isBgzf, hasBgzfEnd, GzipError } from './gunzip.js';

let ready = null;
/** Starts the WebAssembly module. It is carried inside a script, so the page never needs to fetch anything. */
export function start() {
  ready ??= vcfcount.load(Uint8Array.from(atob(MODULE_BASE64), (c) => c.charCodeAt(0)));
  return ready;
}

// Does this browser's gunzip say so when a second member follows, or stop in silence? Asked once, with 48 bytes.
let gunzipIsHonest = null;
export function browserGunzip() {
  gunzipIsHonest ??= (async () => {
    if (typeof DecompressionStream !== 'function') return 'none';
    const a = [31, 139, 8, 0, 0, 0, 0, 0, 0, 255, 1, 1, 0, 254, 255, 97, 0x43, 0xbe, 0xb7, 0xe8, 1, 0, 0, 0];
    try {
      const said = await new Response(new Blob([new Uint8Array([...a, ...a])]).stream().pipeThrough(new DecompressionStream('gzip'))).text();
      return said === 'aa' ? 'reads all' : 'stops silently';
    } catch { return 'stops with an error'; }
  })();
  return gunzipIsHonest;
}

async function* plain(file, slice, onRead) {
  for (let at = 0; at < file.size; at += slice) {
    const piece = new Uint8Array(await file.slice(at, at + slice).arrayBuffer());
    onRead(Math.min(file.size, at + slice));
    yield piece;
  }
}
async function* nativeGunzip(file, onRead) {
  let read = 0;
  const watch = new TransformStream({ transform(piece, to) { read += piece.length; onRead(read); to.enqueue(piece); } });
  const reader = file.stream().pipeThrough(watch).pipeThrough(new DecompressionStream('gzip')).getReader();
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) return;
      yield value;
    }
  } finally { reader.cancel().catch(() => {}); }
}

// Lets the page draw and answer a key press. (A message, not a timer: timers are slowed in a background tab.)
const channel = new MessageChannel(), waiting = [];
channel.port1.onmessage = () => waiting.shift()?.();
const breathe = () => new Promise((go) => { waiting.push(go); channel.port2.postMessage(0); });

const looksLikeVcf = (b) => new TextDecoder('latin1').decode(b).startsWith('##fileformat=VCF');

/**
 * Counts `file`. Options: `slice` bytes read at a time; `feed` bytes handed to the counter at a time
 * (tests cut the text everywhere with it); `gunzip` 'browser', 'own' (gunzip.js) or 'nikaia' to force one; `onProgress(read, records)`; `signal`.
 */
export async function countFile(file, { slice = 1 << 20, feed = Infinity, gunzip, onProgress = () => {}, signal } = {}) {
  await start();
  const head = new Uint8Array(await file.slice(0, 18).arrayBuffer());
  const zipped = head[0] === 0x1f && head[1] === 0x8b;
  const bgzf = isBgzf(head);
  const run = async (how) => {
    let read = 0, size = 0, first = new Uint8Array(0), pause = performance.now() + 40;
    const onRead = (n) => { read = n; };
    const inside = how === 'nikaia';         // the file's own bytes go in, and Nikaia unpacks them
    const step = inside ? Math.min(feed, 65536) : feed;     // 64 kB of a .gz can be a megabyte of text
    const pieces = how === 'plain' || inside ? plain(file, slice, onRead)
      : how === 'browser' ? nativeGunzip(file, onRead) : gunzipAll(file, { slice, onRead });
    const counter = inside ? new vcfcount.ZippedCounter() : new vcfcount.Counter();
    try {
      for await (const piece of pieces) {
        if (first.length < 16) first = new Uint8Array([...first, ...piece.subarray(0, 16)]);
        size += piece.length;
        for (let at = 0; at < piece.length; at += step) {
          counter.feed(step < piece.length ? piece.subarray(at, at + step) : piece);
          if (performance.now() > pause) {
            onProgress(read, Number(counter.records()));
            await breathe();
            signal?.throwIfAborted();
            pause = performance.now() + 40;
          }
        }
      }
      if (inside) { counter.end(); size = Number(counter.size()); first = counter.head(); }
      signal?.throwIfAborted();
      const text = counter.report();
      const counts = new Map(text.trimEnd().split('\n').map((line) => line.split('\t')).map(([k, v]) => [k, Number(v)]));
      return { text, counts, size, how, zipped, bgzf, vcf: looksLikeVcf(first), ended: !bgzf || await hasBgzfEnd(file) };
    } catch (e) {
      if (e?.code === 'VCFCOUNT_E_CUTSHORT') throw new GzipError('truncated', 'The compressed file ends in the middle.');
      if (e?.code === 'VCFCOUNT_E_DAMAGED') throw new GzipError('damaged', `The compressed data is damaged (${e.message.split('\n')[0]}).`);
      throw e;
    } finally {
      try { counter.close(); } catch { /* a counter that failed is thrown away with its module, below */ }
    }
  };
  try {
    if (!zipped) return await run('plain');
    if (gunzip) return await run(gunzip);
    // Many members: walk them here. One member (ordinary gzip): the browser's gunzip is the quicker one,
    // and if it stops part way, start again with Nikaia's, which reads any number of members.
    if (bgzf || (await browserGunzip()) !== 'stops with an error') return await run('nikaia');
    try { return await run('browser'); } catch (e) {
      if (signal?.aborted || e?.code?.startsWith?.('VCFCOUNT')) throw e;
      return await run('nikaia');
    }
  } catch (e) {
    if (!signal?.aborted && !(e instanceof GzipError)) { try { vcfcount.shutdown(); vcfcount.init(); } catch { ready = null; } }
    throw e;
  }
}
