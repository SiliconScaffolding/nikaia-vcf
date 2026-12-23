# The counts, in a web page

The nine numbers of `nikaia-vcf --stats`, for a file you pick in the browser. **The file never leaves the computer**, and that isn't only a promise: the page's own rules (`connect-src 'none'`) make the browser refuse to send anything from it.

- `site/`: the page. Any static web server can serve it. (Double-clicking `index.html` won't do; browsers block script modules from `file://`.)
- `project/`: the Nikaia library. `src/main.nika` is the browser's way in. `src/counting.nika` is copied byte for byte from the program by `sync_counting.py`, and `--check` says if it has drifted.
- `.vcf` and `.vcf.gz` both work. Browsers' own gzip reader stops at the second block of a bgzipped file, so `site/gunzip.js` reads all of them and checks each checksum. A damaged file is refused, with no counts.

## Measured, 2026-12-22

The public GIAB HG002 genome (4,048,342 records). All nine counts equal bcftools 1.16, in every run, in all three browsers.

| wall time, 3 runs | `.vcf.gz` (156 MB) | plain `.vcf` (2.8 GB) |
|---|---|---|
| Chromium 141 | 8.36, 8.18, 8.10 s | 4.47, 4.56, 4.26 s |
| Firefox 142 | 19.59, 22.79, 19.44 s | 8.45, 8.63, 8.38 s |
| WebKit 26.0 | 6.52, 6.41, 6.66 s | 3.63, 3.41, 3.40 s |

The machine was doing other work at the time, so these are approximate. WebAssembly memory was 1.3 MiB for the `.gz` and 3.3 MiB for the plain file. Tested on Linux in Playwright's browsers: its WebKit isn't Safari itself, and no phone, Windows browser or real screen reader has been tried yet.

## Rebuild and test

In rootless podman only; the images are in `ctx/` and `ctx-browser/`.

```sh
bash web/build.sh && bash web/make_site.sh
# then, in the nikaia image:  python3 web/tests/make_fixtures.py
# and in the browser image, network off:  node web/tests/test_page.mjs chromium ; node web/tests/test_access.mjs chromium
bash web/giab.sh      # the public genome, all three browsers
```
