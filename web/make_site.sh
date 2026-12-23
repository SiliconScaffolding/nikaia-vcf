#!/bin/bash
# Put the freshly built library next to the page. The .wasm goes in as text inside a script, so that the
# page can forbid itself every network request (connect-src 'none') and still start.
cd "$(dirname "$0")"
L=project/target/nikaia/c-library
cp $L/vcfcount.js site/vcfcount.js
{ echo "// Made by make_site.sh from vcfcount.wasm ($(stat -c %s $L/vcfcount.wasm) bytes, sha256 $(sha256sum $L/vcfcount.wasm | cut -c1-64)). Do not edit."
  echo "export const MODULE_BASE64 = '$(base64 -w0 $L/vcfcount.wasm)';"; } > site/vcfcount.wasm.js
ls -la site
