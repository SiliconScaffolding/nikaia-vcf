#!/usr/bin/env python3
"""Take the counting code out of the command-line program, byte for byte, so the page counts with the same code.

    python3 web/sync_counting.py src/main.nika          write web/project/src/counting.nika
    python3 web/sync_counting.py src/main.nika --check  fail if it has drifted

Everything from the first counting constant to the line before `fn run_stats` is shared.
A Nikaia package sees every file in its src/ folder, so main.nika needs no import for it.
"""
import os, sys
here = os.path.dirname(os.path.abspath(__file__))
src = open(sys.argv[1], encoding="utf-8", newline="").read().replace("\r\n", "\n")
a = src.index("comptime LINE_CAP")
z = src.index("\nfn run_stats(")
out = ("// Made by sync_counting.py from nikaia-vcf/src/main.nika. Do not edit here: edit there, then sync.\n\n"
       + src[a:z].rstrip() + "\n")
bad = 0
for d in ("project",):
    p = os.path.join(here, d, "src", "counting.nika")
    if "--check" in sys.argv:
        same = os.path.exists(p) and open(p, encoding="utf-8").read() == out
        print(("same     " if same else "DRIFTED  ") + p); bad += not same
    else:
        open(p, "w", encoding="utf-8", newline="\n").write(out); print("wrote", p)
sys.exit(bad)
