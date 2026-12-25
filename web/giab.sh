#!/bin/bash
# The public GIAB HG002 file: bcftools, then the page in each browser. Everything in rootless containers, network off.
cd "$(dirname "$0")"; D=/mnt/nursery/nikaia-vcf-data/giab; N=HG002_GRCh38_1_22_v4.2.1_benchmark.vcf
mkdir -p big; uptime
podman run --rm --network=none --userns=keep-id -v $PWD/..:/work -v $D:/giab:ro localhost/nikaia-wasm:e8f8e6c bash -c "
  [ -s /work/web/big/$N ] || bgzip -dc /giab/$N.gz > /work/web/big/$N; stat -c '%s %n' /giab/$N.gz /work/web/big/$N
  echo bcftools \$(bcftools --version | head -1); time bcftools stats /giab/$N.gz | grep -P '^SN\t' | cut -f4 | tr '\n' ' '; echo
  echo command line; time /work/target/nikaia/bin/nikaia-vcf --stats < /work/web/big/$N | cut -f2 | tr '\n' ' '; echo"
for b in ${BROWSERS:-chromium firefox webkit}; do for f in /giab/$N.gz /work/web/big/$N; do echo "== $b $(basename $f)"
  podman run --rm --network=none --ipc=host --userns=keep-id -e HOME=/tmp -v $PWD/..:/work -v $D:/giab:ro localhost/nikaia-browser:1 node /work/web/tests/giab.mjs $b $f 3
done; done; uptime; echo ALL DONE
