// 🏁 node tests/giab.mjs <browser> <file> <runs>: the public GIAB file through the page. A new browser every run.
import fs from 'node:fs'; import { createRequire } from 'node:module';
import { serve, pick, FIELDS } from './helpers.mjs';
const require = createRequire('/opt/t/'); const pw = require('playwright');
const [which, file, runs] = process.argv.slice(2);
const { server, hits, url } = await serve();
const mib = (b) => (b / 1048576).toFixed(0);
function processes() {                            // resident memory of the browser's processes, from /proc
  let all = 0, biggest = 0;
  for (const p of fs.readdirSync('/proc')) if (/^\d+$/.test(p) && Number(p) !== process.pid) try {
    const s = fs.readFileSync(`/proc/${p}/smaps_rollup`, 'latin1'), c = fs.readFileSync(`/proc/${p}/cmdline`, 'latin1');
    if (!/chrom|headless_shell|firefox|webkit|WebKit|MiniBrowser|WPE/i.test(c)) continue;
    const pss = 1024 * Number(/^Pss:\s+(\d+)/m.exec(s)[1]); all += pss;
    if (/--type=renderer|-contentproc.* tab$|WebProcess/.test(c.replaceAll('\0', ' ').trim())) biggest = Math.max(biggest, pss);
  } catch { /* the process ended while we looked */ }
  return { all, biggest };
}
for (let run = 1; run <= Number(runs); run++) {
  const browser = await pw[which].launch(); const page = await browser.newPage();
  await page.addInitScript(() => {
    const real = WebAssembly.instantiate; WebAssembly.instantiate = async (...a) => { const r = await real(...a); globalThis.testMemory = (r.instance ?? r).exports.memory; return r; };
    globalThis.longest = 0; globalThis.longTasks = 0;
    try { new PerformanceObserver((l) => { for (const e of l.getEntries()) { longest = Math.max(longest, e.duration); longTasks++; } }).observe({ entryTypes: ['longtask'] }); } catch {}
  });
  let after = 0, watching = false; page.on('request', () => { if (watching) after++; });
  const cdp = which === 'chromium' ? await page.context().newCDPSession(page) : null;
  let cdpAfter = 0; if (cdp) { await cdp.send('Network.enable'); cdp.on('Network.requestWillBeSent', () => { if (watching) cdpAfter++; }); }
  await page.goto(url); await page.waitForLoadState('networkidle');
  watching = true; const served = hits.length, idle = processes(); let peak = { all: 0, biggest: 0 }, heap = 0, seen = [];
  const timer = setInterval(() => { const n = processes(); peak.all = Math.max(peak.all, n.all); peak.biggest = Math.max(peak.biggest, n.biggest);
    if (cdp) cdp.send('Runtime.getHeapUsage').then((h) => { heap = Math.max(heap, h.usedSize + (h.backingStorageSize ?? 0)); }).catch(() => {});
    if (run === 1) page.evaluate(() => document.getElementById('sofar').textContent).then((t) => { if (t && seen.at(-1) !== t) seen.push(t); }).catch(() => {}); }, 250);
  const t = performance.now(), got = await pick(page, file), wall = (performance.now() - t) / 1000; clearInterval(timer);
  await page.waitForTimeout(500);
  const inside = await page.evaluate(() => ({ about: document.getElementById('about').textContent, wasm: testMemory?.buffer.byteLength, longest, longTasks }));
  console.log(JSON.stringify({ browser: which + ' ' + browser.version(), run, wall_s: Number(wall.toFixed(2)), nine: FIELDS.map((f) => got.counts[f]).join(' '), problem: got.problem, note: got.note, about: inside.about,
    page_process_MiB: { idle: mib(idle.biggest), peak: mib(peak.biggest) }, all_processes_MiB: { idle: mib(idle.all), peak: mib(peak.all) }, js_heap_and_buffers_peak_MiB: mib(heap), wasm_memory_MiB: (inside.wasm / 1048576).toFixed(2),
    longest_task_ms: Math.round(inside.longest), tasks_over_50ms: inside.longTasks, requests_while_counting: { page: after, devtools: cdpAfter, server: hits.length - served } }));
  if (run === 1) console.log('progress seen:', seen.length, 'texts:', seen.slice(0, 2).join(' | '), '...', seen.at(-1));
  await browser.close();
}
server.close(); process.exit(0);
