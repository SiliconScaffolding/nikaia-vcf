// 🧪 The page in a real browser, inside the container with no network: node tests/browser.mjs [chromium|firefox|webkit]
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; 

export const root = path.resolve(import.meta.dirname, '..');
const kind = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css' };
export function serve() {
  const hits = [];
  const server = http.createServer((q, r) => {
    const f = path.join(root, 'site', q.url === '/' ? 'index.html' : decodeURIComponent(q.url.split('?')[0]));
    hits.push(q.method + ' ' + q.url);
    if (!f.startsWith(root + '/site/') || !fs.existsSync(f)) { r.writeHead(404); return r.end(); }
    r.writeHead(200, { 'content-type': kind[path.extname(f)] ?? 'application/octet-stream' }); fs.createReadStream(f).pipe(r);
  });
  return new Promise((go) => server.listen(0, '127.0.0.1', () => go({ server, hits, url: `http://127.0.0.1:${server.address().port}/` })));
}
export const FIELDS = ['samples', 'records', 'no-ALTs', 'SNPs', 'MNPs', 'indels', 'others', 'multiallelic sites', 'multiallelic SNP sites'];
export async function pick(page, file) {        // through the page itself, as a person would; what it then shows
  await page.setInputFiles('#file', file);
  await page.waitForFunction(() => document.getElementById('working').hidden, null, { timeout: 600000 });
  return page.evaluate(() => ({ problem: document.getElementById('problem').textContent, say: document.getElementById('say').textContent,
    note: document.getElementById('note').textContent, shown: !document.getElementById('done').hidden,
    counts: Object.fromEntries([...document.querySelectorAll('dd')].map((d) => [d.dataset.count, Number(d.textContent.replaceAll(',', ''))])) }));
}
