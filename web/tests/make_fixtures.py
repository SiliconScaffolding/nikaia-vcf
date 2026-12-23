#!/usr/bin/env python3
"""Made-up VCFs in every compressed shape the page must open. Run inside the nikaia container (bgzip, bcftools).
Writes tests/made/ and tests/made/expected.json: bcftools' nine numbers, checked against the command-line program's."""
import gzip, json, os, random, subprocess, zlib
here = os.path.dirname(os.path.abspath(__file__)); out = os.path.join(here, "made"); os.makedirs(out, exist_ok=True)
rnd = random.Random(1222)
def vcf(n, samples):
    L = ["##fileformat=VCFv4.2", '##FILTER=<ID=PASS,Description="ok">', "##contig=<ID=chr1,length=248956422>", '##INFO=<ID=DP,Number=1,Type=Integer,Description="d">',
         '##FORMAT=<ID=GT,Number=1,Type=String,Description="g">', "##ALT=<ID=DEL,Description=\"d\">",
         "\t".join("#CHROM POS ID REF ALT QUAL FILTER INFO FORMAT".split() + [f"made_up_{i}" for i in range(samples)])]
    pos = 1000
    b = lambda k: "".join(rnd.choice("ACGT") for _ in range(k))
    for _ in range(n):
        pos += rnd.randint(1, 60); ref = b(rnd.choice([1, 1, 1, 1, 2, 3, 9]))
        alts = {rnd.choice([b(1), b(1), b(len(ref)), ref + b(2), b(4), "<DEL>", "*", b(120)]) for _ in range(rnd.choice([1, 1, 1, 2, 3]))} - {ref}
        alt = ",".join(sorted(alts)) or "."
        L.append("\t".join(["chr1", str(pos), ".", ref, alt, "50", "PASS", f"DP={rnd.randint(1, 99)}", "GT"] + [rnd.choice(["0/1", "1/1", "0/0"]) for _ in range(samples)]))
    return ("\n".join(L) + "\n").encode()
def put(name, data): open(os.path.join(out, name), "wb").write(data)
def bgzip(data, *args): return subprocess.run(["bgzip", "-c", *args], input=data, capture_output=True, check=True).stdout
def nine(data):
    p = subprocess.run(["bcftools", "stats", "-"], input=data, capture_output=True, check=True).stdout.decode()
    return [int(l.split("\t")[3]) for l in p.splitlines() if l.startswith("SN\t")]
def cli(data):
    p = subprocess.run(["/work/target/nikaia/bin/nikaia-vcf", "--stats"], input=data, capture_output=True, check=True).stdout.decode()
    return [int(l.split("\t")[1]) for l in p.splitlines()], p
a, wide = vcf(60000, 3), vcf(300, 30000)       # wide: lines of about 120 KB, longer than a gzip member
want = {}
ok = {
  "plain.vcf": a, "bgzf.vcf.gz": bgzip(a), "bgzf_wide.vcf.gz": bgzip(wide), "wide.vcf": wide,
  "bgzf_level0.vcf.gz": bgzip(a, "-l", "0"), "bgzf_level9.vcf.gz": bgzip(a, "-l", "9"),
  "one_member.vcf.gz": gzip.compress(a), "one_member_stored.vcf.gz": gzip.compress(a, 0), "one_member_fast.vcf.gz": gzip.compress(a, 1),
  "bgzf_no_end_marker.vcf.gz": bgzip(a)[:-28],
  "bgzf_then_gzip.vcf.gz": None, "many_members.vcf.gz": None, "same_member_twice.vcf.gz": None, "one_member_zero_padding.vcf.gz": gzip.compress(a) + bytes(512),
  "small.vcf.gz": bgzip(vcf(40, 2)), "no_last_newline.vcf": a[:-1], "no_last_newline.vcf.gz": bgzip(a[:-1]),
}
cutat = [0, 1, 70000, 70001, 900000, len(a)]
ok["many_members.vcf.gz"] = b"".join(gzip.compress(a[x:y]) for x, y in zip(cutat, cutat[1:]))
ok["bgzf_then_gzip.vcf.gz"] = bgzip(a[:500000])[:-28] + gzip.compress(a[500000:])
half = a; ok["same_member_twice.vcf.gz"] = gzip.compress(half) * 2
fixed = zlib.compressobj(9, zlib.DEFLATED, 31, 9, zlib.Z_FIXED); ok["fixed_codes.vcf.gz"] = fixed.compress(a) + fixed.flush()
named = bytearray(gzip.compress(a)); named[3] |= 8 | 16; ok["name_and_comment.vcf.gz"] = bytes(named[:10]) + b"made up.vcf\0a comment\0" + bytes(named[10:])
for name, data in ok.items():
    put(name, data)
    text = zlib_all = gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data
    n, printed = cli(text)
    if name != "same_member_twice.vcf.gz":       # bcftools will not read a second header; there the command-line program is the reference
        b = nine(text); assert b == n, (name, b, n)
    want[name] = printed
g, z = gzip.compress(a), bgzip(a)
broken = {"cut_bgzf.vcf.gz": z[: len(z) // 2 + 7], "cut_one_member.vcf.gz": g[: len(g) // 2], "cut_in_trailer.vcf.gz": g[:-3],
          "flipped_bgzf.vcf.gz": z[:90000] + bytes([z[90000] ^ 0x55]) + z[90001:], "flipped_one_member.vcf.gz": g[:90000] + bytes([g[90000] ^ 0x55]) + g[90001:],
          "garbage_after.vcf.gz": g + b"not gzip at all, sorry"}
for name, data in broken.items(): put(name, data)
put("empty.vcf", b""); put("not_a_vcf.txt", b"hello\nthis is a shopping list\n"); put("noise.bin", rnd.randbytes(3_000_000).replace(b"\x1f\x8b", b"xx"))
json.dump({"ok": want, "broken": sorted(broken)}, open(os.path.join(out, "expected.json"), "w"), indent=1)
print(len(ok), "readable,", len(broken), "broken; bcftools == command line on every one it can read")
