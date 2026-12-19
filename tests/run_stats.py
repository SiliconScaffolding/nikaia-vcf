#!/usr/bin/env python3
r"""
🧪 run_stats.py: `nikaia-vcf --stats` against the oracle's answers (tests/expected_stats.json,
recorded from bcftools by oracle_counts.py) for every VCF in tests/counting/. Exact match or FAIL.

    nikaia build && python3 tests/run_stats.py
"""
import json, os, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)
binary = os.environ.get("NIKAIA_VCF", os.path.join(root, "target", "nikaia", "bin", "nikaia-vcf"))
d = json.load(open(os.path.join(here, "expected_stats.json"), encoding="utf-8"))
fails = 0
for name, want in sorted(d["cases"].items()):
    with open(os.path.join(here, "counting", name + ".vcf"), "rb") as f:
        p = subprocess.run([binary, "--stats"], stdin=f, capture_output=True, timeout=60)
    got = {}
    for line in p.stdout.decode("utf-8", "replace").splitlines():
        k, _, v = line.partition("\t")
        got[k] = int(v) if v.isdigit() else v
    bad = [f"{k}: want {want[k]} got {got.get(k)}" for k in d["fields"] if k in want and got.get(k) != want[k]]
    ok = p.returncode == 0 and not bad
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else "   " + "; ".join(bad) + (f" (exit {p.returncode}: {p.stderr.decode()[:200]})" if p.returncode else "")))
print(f"\n{fails} failure(s). ({len(d['cases'])} oracle cases, {d['oracle']})")
sys.exit(1 if fails else 0)
