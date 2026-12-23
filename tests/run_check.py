#!/usr/bin/env python3
r"""
🧪 run_check.py: `nikaia-vcf --check` against the hand-written answer key (tests/check/, made by
make_check_vcfs.py), and the privacy promise. Exact match or FAIL.

    nikaia build && python3 tests/run_check.py

The files in tests/check/ are made fresh from the answer key every time this runs. They aren't
in the repository: no .vcf goes up without a person saying yes to it, invented or not.

Three parts:
  1. every tests/check/<case>.vcf must print exactly <case>.expected
  2. 🔒 on those same files, no REF, ALT, INFO value or genotype may show up in the report
  3. 🔒 the same promise on 3000 made-up records whose columns have slipped (a lost tab, an extra
     tab, a stray ";"), because that is how somebody's genotype could end up where a field name
     belongs. Every value in them is a marker found nowhere else, so any leak is certain.
"""
import glob, os, random, re, subprocess, sys

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)
subprocess.run([sys.executable, os.path.join(here, "make_check_vcfs.py")], check=True, stdout=subprocess.DEVNULL)
binary = os.environ.get("NIKAIA_VCF", os.path.join(root, "target", "nikaia", "bin", "nikaia-vcf"))


def check(data):
    """Run --check on these bytes. Gives (exit code, report, error output)."""
    p = subprocess.run([binary, "--check"], input=data, capture_output=True, timeout=120)
    return p.returncode, p.stdout, p.stderr


def private_values(vcf):
    """Every REF, ALT, INFO value and genotype in a file, whole and in pieces. Pieces of one or two
    characters ("A", "10") are left out: the report's own words and counts contain those."""
    found = set()
    for line in vcf.decode("utf-8", "replace").splitlines():
        if line.startswith("#"):
            continue
        cols = line.split("\t")
        cells = cols[3:5] + cols[9:]
        cells += [entry.split("=", 1)[1] for entry in (cols[7].split(";") if len(cols) > 7 else []) if "=" in entry]
        for cell in cells:
            for part in [cell] + cell.split(":"):
                found.update([part] + part.split(","))
    return {v for v in found if len(v) >= 3}


def leaks(report, values):
    """Which of these values stand in the report as a word of their own?"""
    text = report.decode("utf-8", "replace")
    return sorted(v for v in values if re.search(r"(?<!\w)" + re.escape(v) + r"(?!\w)", text))


fails = 0


def verdict(ok, name, why=""):
    global fails
    fails += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"   {why}"))


# The leak finder itself has to work, or parts 2 and 3 would pass on anything
verdict(leaks(b"15\tREF\tbad-ref\tREF is AXT\n", {"AXT"}) == ["AXT"], "the leak finder finds a planted leak")

# 1 and 2: the answer key
cases = sorted(glob.glob(os.path.join(here, "check", "*.vcf")))
for path in cases:
    name = os.path.basename(path)[:-4]
    with open(path, "rb") as f:
        vcf = f.read()
    with open(path[:-4] + ".expected", "rb") as f:
        want = f.read()
    code, got, err = check(vcf)
    why = []
    if code != 0:
        why.append(f"exit {code}: {err.decode('utf-8', 'replace')[:200]}")
    if got != want:
        w, g = want.decode().splitlines(), got.decode("utf-8", "replace").splitlines()
        why += [f"missing: {l!r}" for l in w if l not in g] + [f"extra: {l!r}" for l in g if l not in w]
        why = why or ["same lines, different order or line endings"]
    verdict(not why, name, "; ".join(why))
    leaked = leaks(got, private_values(vcf))
    if leaked:
        verdict(False, f"{name}: 🔒 private values in the report", str(leaked))

# 3: slipped columns, with markers for values
rng = random.Random(20261222)
header = b"".join(open(os.path.join(here, "check", "clean.vcf"), "rb").readlines()[:14])
rows, markers = [], set()


def marker(kind):
    m = {"bases": lambda: "".join(rng.choice("ACGT") for _ in range(12)),
         "word": lambda: "Zq" + "".join(rng.choice("bcdfghjkl") for _ in range(8)),
         "number": lambda: str(rng.randrange(10**7, 10**8))}[kind]()
    markers.add(m)
    return m


for i in range(3000):
    genotype = f"{marker('number')}/{marker('number')}"
    info = [f"DP={marker('number')}", f"CSQ={marker('word')}", f"AF={marker('word')}", f"XX={marker('word')}"]
    rng.shuffle(info)
    info = ";".join(info)
    if rng.random() < 0.5:                              # a stray ";" inside a value
        info += ";" + marker("word")
    cols = ["1", str(i + 1), ".", marker("bases"), marker("bases"), rng.choice(["50", "."]), "PASS", info,
            "GT:AD:PL", f"{genotype}:{marker('number')},{marker('word')}:{marker('word')}"]
    slip = rng.randrange(6)
    at = rng.randrange(len(cols) - 1)
    if slip == 1:
        cols[at:at + 2] = [cols[at] + cols[at + 1]]     # a tab lost
    elif slip == 2:
        cols[at:at + 2] = [cols[at] + " " + cols[at + 1]]  # a tab turned into a space
    elif slip == 3:
        cols.insert(at, "")                             # an extra tab
    elif slip == 4:
        del cols[at]                                    # a column gone
    elif slip == 5:
        cols[at], cols[at + 1] = cols[at + 1], cols[at]    # two columns swapped
    rows.append("\t".join(cols))
code, got, err = check(header + "\n".join(rows).encode() + b"\n")
text = got.decode("utf-8", "replace")
leaked = sorted(m for m in markers if m in text)        # markers are unique, so anywhere counts
verdict(code == 0 and text.endswith("\n") and text.splitlines()[-1].startswith(f"checked\t{len(rows)}\t"),
        "slipped columns: every record read", f"exit {code} {err[:200]}")
verdict(text.count("\n") > 3000, "slipped columns: the report has plenty to say, so there was a chance to leak")
verdict(not leaked, f"slipped columns: 🔒 none of {len(markers)} private values in the report",
        f"{len(leaked)} leaked, e.g. {leaked[:3]}")

print(f"\n{fails} failure(s). ({len(cases)} answer-key cases, {len(rows)} slipped records)")
sys.exit(1 if fails else 0)
