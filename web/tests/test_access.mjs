// ♿ node tests/test_access.mjs [browser]: keyboard, spoken messages, narrow screens, dark and reduced motion, stopping, odd files.
import fs from 'node:fs'; import path from 'node:path'; import { createRequire } from 'node:module';
import { serve, pick, root } from './helpers.mjs';
const require = createRequire('/opt/t/'); const pw = require('playwright');
const which = process.argv[2] ?? 'chromium', big = process.argv[3];
let fails = 0; const check = (ok, name, why = '') => { fails += !ok; console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${ok ? '' : '   ' + why}`); };
const { server, url } = await serve(); const browser = await pw[which].launch();
const made = (n) => path.join(root, 'tests/made', n); fs.mkdirSync(path.join(root, 'logs/shots'), { recursive: true });
const id = (page) => page.evaluate(() => document.activeElement.id || document.activeElement.tagName);
const axe = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8');

for (const scheme of ['light', 'dark']) for (const width of [160, 320, 1280]) {   // 160 CSS px is a 320 px screen at 200% zoom
  const page = await (await browser.newContext({ viewport: { width, height: 700 }, colorScheme: scheme, reducedMotion: scheme === 'dark' ? 'reduce' : 'no-preference' })).newPage();
  await page.goto(url);
  const wide = () => page.evaluate(() => { const w = document.documentElement.clientWidth; return { over: document.documentElement.scrollWidth - w, out: [...document.querySelectorAll('main *, footer *')].filter((e) => e.getBoundingClientRect().right > w + 0.5).map((e) => e.id || e.tagName) }; });
  const judge = async (state) => {
    const w = await wide(); check(w.over <= 0 && !w.out.length, `${scheme} ${width}px, ${state}: nothing runs off the side`, JSON.stringify(w));
    await page.evaluate(axe); const r = await page.evaluate(() => axe.run());
    check(!r.violations.length, `${scheme} ${width}px, ${state}: axe finds no violation (${r.passes.length} rules passed)`, JSON.stringify(r.violations.map((v) => [v.id, v.nodes.map((n) => n.html.slice(0, 80))])));
    check(await page.evaluate(() => document.getAnimations().length) === 0, `${scheme} ${width}px, ${state}: nothing is animated`);
    await page.screenshot({ path: path.join(root, `logs/shots/${which}-${scheme}-${width}-${state}.png`), fullPage: true });
  };
  await judge('empty'); await pick(page, big && width === 160 && scheme === 'light' ? big : made('bgzf_no_end_marker.vcf.gz')); await judge('done');
  await pick(page, made('cut_bgzf.vcf.gz')); await judge('problem');
  await page.evaluate(() => { document.getElementById('working').hidden = false; document.getElementById('sofar').textContent = '45% read, 1,804,923 records so far'; document.getElementById('bar').value = 45; }); await judge('working');
  await page.context().close();
}
const page = await browser.newPage(); await page.goto(url);
await page.evaluate(() => { globalThis.spoken = []; for (const i of ['say', 'problem']) new MutationObserver(() => { const t = document.getElementById(i).textContent; if (t && spoken.at(-1) !== t) spoken.push(t); }).observe(document.getElementById(i), { childList: true }); });
await page.keyboard.press('Tab'); check(await id(page) === 'file', 'Tab goes straight to the file button', await id(page));
const outline = await page.evaluate(() => getComputedStyle(document.activeElement).outlineStyle); check(outline !== 'none', 'keyboard focus is visible', outline);
const open = async () => { const c = page.waitForEvent('filechooser', { timeout: 5000 }); await page.keyboard.press(which === 'webkit' ? 'Space' : 'Enter'); return c; };
await (await open()).setFiles(made('bgzf.vcf.gz')); await page.waitForSelector('#done:not([hidden])');
check((await page.evaluate(() => spoken)).at(-1).startsWith('Done. 60,000 records'), 'counted by keyboard alone, and said aloud', JSON.stringify(await page.evaluate(() => spoken)));
check(await id(page) === 'file', 'focus stays where the person left it', await id(page));
await (await open()).setFiles(made('bgzf.vcf.gz')); await page.waitForTimeout(800); check((await page.evaluate(() => spoken)).filter((t) => t.startsWith('Done')).length >= 1 && await page.isVisible('#done'), 'the same file can be picked twice');
if (which === 'chromium') console.log(await page.locator('body').ariaSnapshot());
if (big) {
  await page.evaluate(() => { spoken.length = 0; }); await page.focus('#file'); await page.setInputFiles('#file', big);
  await page.waitForSelector('#stop:visible'); await page.keyboard.press('Tab'); check(await id(page) === 'stop', 'while counting, the next Tab is Stop', await id(page));
  await page.waitForTimeout(1500); await page.keyboard.press('Enter'); await page.waitForTimeout(300);
  check(await page.isHidden('#working') && await page.isHidden('#done') && await id(page) === 'file', 'Stop from the keyboard stops, shows no half counts, and gives focus back', await id(page));
  check((await page.evaluate(() => spoken)).at(-1).startsWith('Stopped'), 'and says so');
  await page.setInputFiles('#file', big); await page.waitForTimeout(400); const r = await pick(page, made('small.vcf.gz'));
  await page.waitForTimeout(1500); check(await page.evaluate(() => document.querySelector('[data-count=records]').textContent) === '40', 'picking another file half way through shows only the new one', JSON.stringify(r));
  await page.evaluate(() => { spoken.length = 0; }); await pick(page, big); console.log('spoken during the big file:', JSON.stringify(await page.evaluate(() => spoken)));
}
// dropping
const drop = (names) => page.evaluate((names) => { const d = new DataTransfer(); for (const n of names) d.items.add(new File(['##fileformat=VCFv4.2\n#CHROM\tPOS\tID\tREF\tALT\nchr1\t1\t.\tA\tG\n'], n)); return !document.querySelector('footer').dispatchEvent(new DragEvent('drop', { bubbles: true, cancelable: true, dataTransfer: d })); }, names);
check(await drop(['made-up.vcf']), 'a dropped file is taken, not opened by the browser'); await page.waitForTimeout(300);
check(await page.evaluate(() => document.querySelector('[data-count=SNPs]').textContent) === '1', 'and counted'); await drop(['a.vcf', 'b.vcf']);
check((await page.textContent('#problem')).includes('one file at a time'), 'two files at once: asks for one');
// one 300 MB line, over the program's 256 MiB cap, between two ordinary records
const long = await page.evaluate(async () => {
  const { countFile } = await import('./reader.js'); const mb = new Uint8Array(1e6).fill(65), h = '##fileformat=VCFv4.2\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n', r = 'chr1\t1\t.\tA\tG\t.\t.\t';
  const x = await countFile(new File([h, r, '.\n', r, ...Array(300).fill(mb), '\n', r, '.\n'], 'x')); return x.counts.get('records') + ' ' + x.counts.get('SNPs');
}).catch((e) => String(e)); check(long === '3 3', 'a 300 MB line is counted, and the record after it', long);
if (which === 'chromium') { const seen = await page.evaluate(() => new Promise((go) => { new PerformanceObserver((l) => go(Math.round(l.getEntries()[0].duration))).observe({ entryTypes: ['longtask'] }); setTimeout(() => { const t = performance.now(); while (performance.now() - t < 120); }, 50); setTimeout(() => go(0), 2000); })); console.log('control: a deliberate 120 ms block is seen by the long-task observer as', seen, 'ms'); }
console.log(`\n${which}: ${fails} failed`); await browser.close(); server.close(); process.exit(fails ? 1 : 0);
