#!/bin/bash
# 🏁 nikaia-vcf --stats vs bcftools stats on the public GIAB HG002 benchmark VCF.
# Run inside the build container (bcftools comes with it). Downloads nothing personal:
# the file is NIST's public reference genome.
#
#   URL: https://ftp-trace.ncbi.nlm.nih.gov/ReferenceSamples/giab/release/AshkenazimTrio/HG002_NA24385_son/NISTv4.2.1/GRCh38/HG002_GRCh38_1_22_v4.2.1_benchmark.vcf.gz
set -e
F=${1:-/data/giab/HG002_GRCh38_1_22_v4.2.1_benchmark.vcf.gz}
B=${NIKAIA_VCF:-target/nikaia/bin/nikaia-vcf}
bgzip -dc "$F" > /tmp/hg002.vcf                      # both tools read the SAME plain-text file
echo "file: $(basename "$F"), $(stat -c %s /tmp/hg002.vcf) bytes uncompressed"
echo "bcftools: $(bcftools --version | head -1)"
echo "nikaia: $(cd /home/nik/nikaia 2>/dev/null && git log -1 --format='%h %cd' --date=short)"
bcftools stats /tmp/hg002.vcf | grep -P '^SN\t' | sed 's/^SN\t0\tnumber of //; s/:\t/\t/' > /tmp/bt.sn
"$B" --stats < /tmp/hg002.vcf > /tmp/nk.sn
echo "== the nine numbers (bcftools | nikaia-vcf)"; paste /tmp/bt.sn /tmp/nk.sn
diff <(cut -f2 /tmp/bt.sn) <(cut -f2 /tmp/nk.sn) > /dev/null && echo "IDENTICAL" || echo "DIFFERENT"
echo "== wall time, 3 runs each"
for i in 1 2 3; do /bin/bash -c "time bcftools stats /tmp/hg002.vcf > /dev/null" 2>&1 | grep real | sed 's/^/bcftools  /'; done
for i in 1 2 3; do /bin/bash -c "time $B --stats < /tmp/hg002.vcf > /dev/null" 2>&1 | grep real | sed 's/^/nikaia    /'; done
