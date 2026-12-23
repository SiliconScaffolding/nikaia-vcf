#!/usr/bin/env python3
r"""
🧱 run_robust.py: `nikaia-vcf --check` must never fall over. Junk goes in; every time it has to
  - end normally (exit 0) and say nothing on the error channel,
  - print exactly one `checked <records> <problems>` line, as the last line,
  - and that line's problem count has to equal the number of problem lines above it.

    nikaia build && python3 tests/run_robust.py          # about a minute; needs 1 GB of free memory
    python3 tests/run_robust.py --seed 7                 # other junk than usual

The junk is random but the same every time (fixed seed), so a failure can be run again. A failing
input is saved to /tmp/robust-fail-<n>.vcf. All of it is made up.
"""
import glob, os, random, re, subprocess, sys

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)
binary = os.environ.get("NIKAIA_VCF", os.path.join(root, "target", "nikaia", "bin", "nikaia-vcf"))
seed = int(sys.argv[sys.argv.index("--seed") + 1]) if "--seed" in sys.argv else 20261222
rng = random.Random(seed)

runs = fails = 0
SUMMARY = re.compile(rb"checked\t(\d+)\t(\d+)\n\Z")
PROBLEM = re.compile(rb"\d+\t[^\t\n]+\t[a-z0-9-]+\t[^\t\n]+\n")


def wrong(data):
    """Run it once; say what is wrong with the result, or nothing."""
    try:
        p = subprocess.run([binary, "--check"], input=data, capture_output=True, timeout=300)
    except subprocess.TimeoutExpired:
        return "still running after 5 minutes"
    if p.returncode != 0 or p.stderr:
        return f"exit {p.returncode}, stderr {p.stderr[:200]!r}"
    m = SUMMARY.search(p.stdout)
    if not m:
        return f"no summary at the end: {p.stdout[-100:]!r}"
    lines = p.stdout.splitlines(keepends=True)[:-1] if p.stdout.count(b"\n") < 1000 else p.stdout.split(b"\n")[:-2]
    lines = [l if l.endswith(b"\n") else l + b"\n" for l in lines]
    odd = [l for l in lines if not PROBLEM.fullmatch(l)]
    if odd:
        return f"not a problem line: {odd[0][:200]!r}"
    if len(lines) != int(m.group(2)):
        return f"{len(lines)} problem lines, but the summary says {int(m.group(2))}"
    return ""


def group(name, inputs):
    """Run a family of inputs and print one line for all of them."""
    global runs, fails
    n = bad = 0
    first = ""
    for data in inputs:
        n += 1
        why = wrong(data)
        if why:
            bad += 1
            path = f"/tmp/robust-fail-{fails + bad}.vcf"
            with open(path, "wb") as f:
                f.write(data)
            first = first or f"{why}  (saved: {path})"
    runs += n
    fails += bad
    print(f"{'FAIL' if bad else 'PASS'}  {name}: {n} inputs" + (f", {bad} bad: {first}" if bad else ""), flush=True)


files = [open(p, "rb").read() for p in sorted(glob.glob(os.path.join(here, "check", "*.vcf")))]
clean = open(os.path.join(here, "check", "clean.vcf"), "rb").read()
header = b"".join(clean.splitlines(keepends=True)[:14])
record = [b"1", b"100", b".", b"A", b"C", b"50", b"PASS", b"DP=10", b"GT:AD:PL", b"0/1:5,5:0,10,100"]


def with_column(i, value):
    """The clean file with one more record, whose column `i` is `value`."""
    cols = list(record)
    cols[i] = value
    return header + b"\t".join(cols) + b"\n"


def junk(n, alphabet=None):
    return bytes(rng.choices(alphabet, k=n)) if alphabet else rng.randbytes(n)


def mutated():
    """A test file with a few bytes changed, removed, doubled or moved."""
    data = bytearray(rng.choice(files) or b"\n")
    for _ in range(rng.randint(1, 12)):
        at = rng.randrange(len(data) + 1)
        what = rng.randrange(4)
        if what == 0:
            data[at:at + 1] = bytes([rng.choice(b"\t\n\r:;,=/|<>[].*\"\\#\x00\xff0A-") if rng.random() < 0.7 else rng.randrange(256)])
        elif what == 1:
            del data[at:at + rng.randint(1, 30)]
        elif what == 2:
            data[at:at] = data[at:at + rng.randint(1, 60)]
        else:
            start = rng.randrange(len(data) + 1)
            data[at:at] = data[start:start + rng.randint(1, 60)]
    return bytes(data)


# the characters a VCF is built from: junk made of these gets much further in than plain noise
VCF_BYTES = b"\t\t\t\t\t\t\n:;,=/|<>[].*\"\\#0123456789ACGTNacgtn-+eE\r\xff"
MB = 1000 * 1000

group("empty and nearly empty", [b"", b"\n", b"\r\n", b"\r", b"\n\n\n", b"#", b"##", b"##=", b"##\n", b"#CHROM", b"\t", b"\t" * 7,
                                 b"\t" * 9, b"\x00", b"\xff", b"\xef\xbb\xbf", b"\xef\xbb\xbf" + clean, b"##INFO=<", b"##INFO=<ID=",
                                 b"##INFO=<ID=\\", b"##INFO=<\"\\"])
group("random bytes", (junk(rng.randint(1, 20000)) for _ in range(300)))
group("random VCF characters", (junk(rng.randint(1, 20000), VCF_BYTES) for _ in range(300)))
group("random VCF characters after a good header", (header + junk(rng.randint(1, 20000), VCF_BYTES) for _ in range(300)))
group("one column full of junk", (with_column(i, junk(rng.randint(0, 200), VCF_BYTES[6:]).replace(b"\n", b"")) for i in range(10) for _ in range(60)))
group("every test file, cut off at every 7th byte", (f[:k] for f in files for k in range(0, len(f), 7)))
group("test files with bytes changed, lost and doubled", (mutated() for _ in range(3000)))
group("one line of 20 MB", [
    b"A" * 20 * MB, b"\t" * 20 * MB, b"\xff" * 20 * MB, b"#" * 20 * MB, b"##" + b"=" * 20 * MB,
    b"##INFO=<ID=" + b"X" * 20 * MB + b">\n" + clean,
    b"##INFO=<" + b"ID=x," * 4 * MB,
    b"#CHROM" + b"\tS" * 10 * MB + b"\n",
    clean.replace(b"\tS1\n", b"\t" + b"S" * 20 * MB + b"\n") + b"\t".join(record[:9] + [b"0/9"]) + b"\n"])
group("one column of 20 MB", [
    with_column(0, b"1" * 20 * MB), with_column(1, b"9" * 20 * MB), with_column(3, b"A" * 20 * MB), with_column(4, b"C" * 20 * MB),
    with_column(4, b"C," * 1 * MB + b"C"), with_column(5, b"9" * 20 * MB), with_column(6, b"q;" * 1 * MB),
    with_column(7, b";" * 20 * MB), with_column(7, b"CSQ=" + b"," * 20 * MB), with_column(7, b"DP=" + b"x," * 1 * MB),
    with_column(7, b"DB;" * 5 * MB), with_column(8, b"GT:" * 1 * MB), with_column(9, b":" * 20 * MB),
    with_column(9, b"1/" * 10 * MB + b"1:5,5:0"), with_column(9, b"0/" + b"9" * 20 * MB)])
group("names that never repeat (100,000 of each)", [
    header + b"".join(b"c%d\t1\t.\tA\tC\t.\tf%d\tK%d=1\tGT:k%d\t0/1\n" % (i, i, i, i) for i in range(100000))])
group("one line of 300 MB", [header + b"\t".join(record[:7] + [b"CSQ=" + b"x" * 300 * MB] + record[8:]) + b"\n"])

print(f"\n{fails} failure(s). ({runs} inputs, seed {seed})")
sys.exit(1 if fails else 0)
