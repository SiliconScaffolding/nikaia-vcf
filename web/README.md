# The counts, in a web page

The nine numbers of `nikaia-vcf --stats`, for a file you pick in the browser. **The file never leaves the computer**, and that isn't only a promise: the page's own rules (`connect-src 'none'`) make the browser refuse to send anything from it.

- `site/`: the page. Any static web server can serve it. (Double-clicking `index.html` won't do; browsers block script modules from `file://`.)
- `project/`: the Nikaia library. `src/main.nika` is the browser's way in. `src/counting.nika` is copied byte for byte from the program by `sync_counting.py`, and `--check` says if it has drifted.
- `.vcf` and `.vcf.gz` both work. Browsers' own gzip reader stops at the second block of a bgzipped file, so Nikaia's own `gzip` package reads all of them inside the counter and checks each checksum. A damaged file is refused, with no counts. (`site/gunzip.js`, which did this before, is still there: `gunzip: 'own'` in `reader.js`.)

## Measured, 2026-12-22

The public GIAB HG002 genome (4,048,342 records). All nine counts equal bcftools 1.16, in every run, in all three browsers.

| wall time, 3 runs | `.vcf.gz` (156 MB) | plain `.vcf` (2.8 GB) |
|---|---|---|
| Chromium 141 | 8.36, 8.18, 8.10 s | 4.47, 4.56, 4.26 s |
| Firefox 142 | 19.59, 22.79, 19.44 s | 8.45, 8.63, 8.38 s |
| WebKit 26.0 | 6.52, 6.41, 6.66 s | 3.63, 3.41, 3.40 s |

The machine was doing other work at the time, so these are approximate. WebAssembly memory was 1.3 MiB for the `.gz` and 3.3 MiB for the plain file. Tested on Linux in Playwright's browsers: its WebKit isn't Safari itself, and no phone, Windows browser or real screen reader has been tried yet.

## Unpacking with Nikaia's `gzip` package, 2026-12-25

The same `.vcf.gz` at Nikaia `e8f8e6cba`, 3 runs each, load average 1.1 to 1.4. All nine counts are the same in every run, and the whole unpacked text (2,836,801,603 bytes) has the same SHA-256 from both.

| wall time | `gunzip.js` | Nikaia's `gzip` |
|---|---|---|
| Chromium 141 | 7.95, 7.99, 8.03 s | 3.26, 3.25, 3.30 s |
| Firefox 142 | 18.59, 18.78, 18.77 s | 20.50, 20.39, 21.13 s |
| WebKit 26.0 | 6.30, 6.21, 6.25 s | 3.34, 3.26, 3.30 s |

**Firefox is about 10% slower with it**, also when Firefox is started without the test driver (17.7 to 18.0 s against 20.3 s). We don't know why. The WebAssembly grows from 205,772 to 337,907 bytes.

## Rebuild and test

In rootless podman only; the images are in `ctx/` and `ctx-browser/`.

```sh
bash web/build.sh && bash web/make_site.sh
# then, in the nikaia image:  python3 web/tests/make_fixtures.py
# and in the browser image, network off:  node web/tests/test_page.mjs chromium ; node web/tests/test_access.mjs chromium
bash web/giab.sh      # the public genome, all three browsers
```
