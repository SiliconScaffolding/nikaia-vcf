// 🧪 node tests/test_page.mjs [chromium|firefox|webkit]   (inside the browser container, network off)
import fs from 'node:fs'; import path from 'node:path'; import { createRequire } from 'node:module';
import { serve, pick, root, FIELDS } from './helpers.mjs';
const require = createRequire('/opt/t/'); const pw = require('playwright');
const which = process.argv[2] ?? 'chromium';
let fails = 0, passes = 0;
const check = (ok, name, why = '') => { ok ? passes++ : fails++; if (!ok || !name.startsWith('.')) console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${ok ? '' : '   ' + why}`); };
const { server, hits, url } = await serve();
const browser = await pw[which].launch();
const page = await browser.newPage();
const requests = [], errors = [];
page.on('request', (q) => requests.push(q.url())); page.on('pageerror', (e) => errors.push(String(e)));
page.on('console', (m) => { if (['error', 'warning'].includes(m.type())) errors.push(m.text()); });
await page.goto(url); await page.waitForLoadState('networkidle');
console.log(which, browser.version(), '| two gzip members:', await page.evaluate(async () => (await import('./reader.js')).browserGunzip()));
const loaded = requests.length, served = hits.length;
console.log('page load:', hits.join(', '));

// 1. the 35 oracle files, picked through the page
const oracle = JSON.parse(fs.readFileSync(path.join(root, '../tests/expected_stats.json')));
let same = 0; const cases = Object.entries(oracle.cases);
for (const [name, want] of cases) {
  const got = await pick(page, path.join(root, '../tests/counting', name + '.vcf'));
  const bad = FIELDS.filter((f) => f in want && got.counts[f] !== want[f]);
  check(got.shown && !bad.length, '.' + name, JSON.stringify([bad, got])); same += got.shown && !bad.length;
}
check(same === 35 && cases.length === 35, `${same} of ${cases.length} oracle files equal expected_stats.json, through the page`);

// 2. the same bytes in different chunk sizes: read size and feed size both
const made = JSON.parse(fs.readFileSync(path.join(root, 'tests/made/expected.json')));
const inPage = (file, options) => page.evaluate(async ([b64, options]) => {
  const { countFile } = await import('./reader.js');
  const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
  const o = { ...options, feed: options.feed ?? Infinity };
  try { const r = await countFile(new File([bytes], 'x'), o); return r.text; } catch (e) { return `${e.name} ${e.code ?? ''} ${e.message}`; }
}, [fs.readFileSync(file).toString('base64'), options]);
for (const feed of [1, 7, 65536, 1048576]) {
  let ok = 0;
  for (const [name, want] of cases) {
    const text = await inPage(path.join(root, '../tests/counting', name + '.vcf'), { slice: feed, feed });
    const got = Object.fromEntries(text.trimEnd().split('\n').map((l) => l.split('\t')));
    ok += FIELDS.every((f) => !(f in want) || Number(got[f]) === want[f]);
  }
  check(ok === 35, `${ok} of 35 with chunks of ${feed} bytes`);
  // `slice` 1 on a 2 MB file is two million file reads, so there only the feed is cut to 1 byte
  for (const name of ['plain.vcf', 'no_last_newline.vcf', 'bgzf.vcf.gz'])
    check(await inPage(path.join(root, 'tests/made', name), { slice: Math.max(feed, 4096), feed }) === made.ok[name], `${name}, chunks of ${feed} bytes`);
}
for (const slice of [1, 2, 3, 5, 17, 97]) {        // both gunzips, their input cut anywhere (small file: 1 byte per read)
  const small = path.join(root, 'tests/made/small.vcf.gz');
  for (const gunzip of ['own', 'nikaia']) check(await inPage(small, { slice, gunzip }) === made.ok['small.vcf.gz'], `${gunzip} gunzip, reading ${slice} bytes at a time`);
}
// 3. every compressed shape, through the page
const numbers = (text) => Object.fromEntries(text.trimEnd().split('\n').map((l) => l.split('\t')).map(([k, v]) => [k, Number(v)]));
for (const [name, want] of Object.entries(made.ok)) {
  const got = await pick(page, path.join(root, 'tests/made', name)), w = numbers(want);
  check(got.shown && FIELDS.every((f) => got.counts[f] === w[f]), name, JSON.stringify(got));
  if (name === 'bgzf_no_end_marker.vcf.gz') check(got.note.includes('no end marker'), 'a missing end marker is said', got.note);
  if (name === 'bgzf.vcf.gz') check(got.note === '', 'a whole file gets no warning', got.note);
}
for (const [name, want] of Object.entries(made.ok)) if (name.endsWith('.gz'))
  for (const gunzip of ['own', 'nikaia']) check(await inPage(path.join(root, 'tests/made', name), { gunzip }) === want, `${gunzip} gunzip on ${name}`);
for (const how of ['own', 'nikaia', 'browser']) check(await inPage(path.join(root, 'tests/made/one_member.vcf.gz'), { gunzip: how }) === made.ok['one_member.vcf.gz'], `one member, ${how} gunzip`);
for (const name of made.broken) {
  const got = await pick(page, path.join(root, 'tests/made', name));
  check(!got.shown && got.problem.length > 20, `${name}: refused, "${got.problem}"`, JSON.stringify(got));
}
for (const name of ['empty.vcf', 'not_a_vcf.txt', 'noise.bin']) {
  const got = await pick(page, path.join(root, 'tests/made', name));
  check(got.shown && got.note.includes('does not start'), `${name}: says it does not look like a VCF`, JSON.stringify(got));
}
// 4. nothing was requested after the page loaded, and the page cannot send
check(requests.length === loaded && hits.length === served, `no request after load (browser saw ${requests.length - loaded}, server saw ${hits.length - served})`, requests.slice(loaded).join(' '));
check(requests.every((u) => u.startsWith(url) || u.startsWith('data:')), 'every load request went to the page\'s own address');
const tries = await page.evaluate(async (url) => {
  const no = async (f) => { try { await f(); return 'SENT'; } catch { return 'blocked'; } };
  return { fetch: await no(() => fetch('/?leak')), beacon: navigator.sendBeacon('/?leak') ? 'queued' : 'refused', image: await new Promise((go) => { const i = new Image(); i.onload = () => go('SENT'); i.onerror = () => go('blocked'); i.src = '/leak.png'; }) };
}, url);
await page.waitForTimeout(300);
check(tries.fetch === 'blocked' && tries.image === 'blocked' && hits.length === served, `the browser refuses to send: ${JSON.stringify(tries)}, server saw ${hits.length - served}`);
// (Firefox logs the stop at a second gzip member even though the page expects and handles it.)
const own = errors.filter((e) => !/Content.Security|content security|leak|Refused|blocked|Unexpected input after the end of stream/i.test(e));
check(own.length === 0, 'no script errors', own.join(' | '));
console.log(`\n${which}: ${passes} passed, ${fails} failed`);
await browser.close(); server.close(); process.exit(fails ? 1 : 0);
