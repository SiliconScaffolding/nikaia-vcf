#!/usr/bin/env python3
r"""
🔮 oracle_counts.py: ask bcftools (the oracle) what its `stats` SN section says for every VCF in
tests/counting/, and write the answers to tests/expected_stats.json.

The expected answers for `nikaia-vcf stats` are bcftools' answers, recorded here, never typed by
hand. Run it inside the build container, so the bcftools version is the one the spec names:

    python3 tests/oracle_counts.py
"""
import json, os, re, subprocess

here = os.path.dirname(os.path.abspath(__file__))
FIELDS = ["samples", "records", "no-ALTs", "SNPs", "MNPs", "indels", "others",
          "multiallelic sites", "multiallelic SNP sites"]

def sn(path):
    p = subprocess.run(["bcftools", "stats", path], capture_output=True, text=True)
    got = {"bcftools_exit": p.returncode}
    for line in p.stdout.splitlines():
        m = re.match(r"^SN\t0\tnumber of (.+):\t(\d+)$", line)
        if m and m.group(1) in FIELDS:
            got[m.group(1)] = int(m.group(2))
    if p.returncode:
        got["bcftools_stderr"] = p.stderr.strip().splitlines()[-1:]
    return got

version = subprocess.run(["bcftools", "--version"], capture_output=True, text=True).stdout.splitlines()[0]
results = {"oracle": version, "fields": FIELDS, "cases": {}}
folder = os.path.join(here, "counting")
for name in sorted(os.listdir(folder)):
    if name.endswith(".vcf"):
        results["cases"][name[:-4]] = sn(os.path.join(folder, name))
with open(os.path.join(here, "expected_stats.json"), "w", encoding="utf-8") as f:
    json.dump(results, f, indent=1)
print(version)
for name, got in results["cases"].items():
    nums = " ".join(f"{k.split()[-1][:6]}={got.get(k, '-')}" for k in FIELDS[1:])
    print(f"{name:20s} exit={got['bcftools_exit']} {nums}")
