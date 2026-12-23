#!/bin/bash
# Build the program and the page's library inside a rootless container that sees only this folder (cargo fetches crates, so the network is on).
cd "$(dirname "$0")"
podman run --rm --userns=keep-id -v "$PWD/..":/work:rw localhost/nikaia-wasm:3d98507 bash -c '
set -x
(cd /work/web/project && nikaia build --release) ; echo "wasm exit $?"
(cd /work && nikaia build --release) ; echo "cli exit $?"'
