// 🖐️ The page: pick or drop a file, watch it being read, read the nine counts.
import { countFile, start } from './reader.js';

const $ = (id) => document.getElementById(id);
const number = new Intl.NumberFormat('en-US');
const NAMES = [
  ['samples', 'Samples', 'people or specimens with their own column'],
  ['records', 'Records', 'lines of data, one per place in the genome'],
  ['no-ALTs', 'No ALTs', 'records that list no change'],
  ['SNPs', 'SNPs', 'one letter swapped for another'],
  ['MNPs', 'MNPs', 'several letters in a row swapped'],
  ['indels', 'Indels', 'letters inserted or deleted'],
  ['others', 'Others', 'larger or mixed changes'],
  ['multiallelic sites', 'Multiallelic sites', 'places with more than one alternative'],
  ['multiallelic SNP sites', 'Multiallelic SNP sites', 'the same, where every one is a SNP'],
];
const size = (n) => n < 1000 ? `${n} bytes` : n < 1e6 ? `${(n / 1e3).toFixed(1)} kB` : n < 1e9 ? `${(n / 1e6).toFixed(1)} MB` : `${(n / 1e9).toFixed(2)} GB`;

let current = null;                          // the file being read now, if any

async function count(file) {
  current?.abort();
  const mine = current = new AbortController();
  $('done').hidden = true;
  $('problem').textContent = '';
  $('which').textContent = `${file.name} (${size(file.size)})`;
  $('bar').value = 0;
  $('sofar').textContent = '';
  $('working').hidden = false;
  $('say').textContent = `Reading ${file.name}.`;
  let drawn = performance.now(), said = 0;
  const began = performance.now();
  try {
    const found = await countFile(file, {
      signal: mine.signal,
      onProgress(read, records) {
        if (current !== mine || performance.now() - drawn < 1000) return;    // once a second is plenty
        drawn = performance.now();
        const percent = Math.floor(100 * read / file.size);
        $('bar').value = percent;
        $('sofar').textContent = `${percent}% read, ${number.format(records)} records so far`;
        const quarter = Math.floor(percent / 25) * 25;
        if (quarter > said && quarter < 100) { said = quarter; $('say').textContent = `${quarter}% read.`; }
      },
    });
    if (current !== mine) return;
    show(file, found, (performance.now() - began) / 1000);
  } catch (e) {
    if (current !== mine) return;            // stopped, or another file was picked
    finish();
    $('say').textContent = '';
    $('problem').textContent = explain(e);
  }
}

function explain(e) {
  if (e?.name === 'GzipError') return `${e.message} No counts are shown, because they would be incomplete.`;
  if (e?.name === 'NotReadableError' || e?.name === 'NotFoundError') return 'The browser could not read this file. It may have moved or changed, or it may be a folder.';
  return `The counting stopped: ${e?.message || e}`;
}

function finish() {
  current = null;
  const hadFocus = document.activeElement === $('stop');
  $('working').hidden = true;
  if (hadFocus) ($('done').hidden ? $('file') : $('done-title')).focus();
}

function show(file, found, seconds) {
  const records = found.counts.get('records');
  $('about').textContent = `${file.name}: ${size(file.size)}${found.zipped ? `, ${size(found.size)} once unpacked` : ''}, read in ${seconds.toFixed(1)} seconds.`;
  $('counts').replaceChildren(...NAMES.map(([key, name, what]) => {
    const row = document.createElement('div'), dt = document.createElement('dt'), hint = document.createElement('span'), dd = document.createElement('dd');
    hint.textContent = what;
    dt.append(name, ' ', hint);
    dd.textContent = number.format(found.counts.get(key));
    dd.dataset.count = key;
    row.append(dt, dd);
    return row;
  }));
  $('note').textContent = !found.vcf ? 'This file does not start the way a VCF file does, so these counts may mean nothing.'
    : !found.ended ? 'This file has no end marker, so it may have been cut short. The counts cover what is there.' : '';
  $('done').hidden = false;
  finish();
  $('say').textContent = `Done. ${number.format(records)} records counted. ${$('note').textContent}`;
}

$('file').addEventListener('change', (event) => {
  const [file] = event.target.files;
  if (file) count(file);
});
$('file').addEventListener('click', (event) => { event.target.value = ''; });    // so the same file can be picked again
$('stop').addEventListener('click', () => {
  current?.abort();
  finish();
  $('say').textContent = 'Stopped. No counts are shown.';
});

// A file dropped anywhere on the page is counted; without this the browser would open it instead.
const carriesFiles = (event) => event.dataTransfer?.types.includes('Files');
addEventListener('dragover', (event) => { if (carriesFiles(event)) { event.preventDefault(); $('drop').classList.add('over'); } });
addEventListener('dragleave', (event) => { if (!event.relatedTarget) $('drop').classList.remove('over'); });
addEventListener('drop', (event) => {
  if (!carriesFiles(event)) return;
  event.preventDefault();
  $('drop').classList.remove('over');
  const { files } = event.dataTransfer;
  if (files.length === 1) return void count(files[0]);
  $('problem').textContent = files.length ? 'Please drop one file at a time.' : 'That was not a file.';
});

start().catch((e) => { $('problem').textContent = `This browser could not start the counter: ${e?.message || e}`; });
