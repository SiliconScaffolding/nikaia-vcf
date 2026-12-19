#!/usr/bin/env python3
r"""
🧪 make_counting_vcfs.py: tiny made-up VCFs, each asking bcftools ONE counting question.

The spec says `nikaia-vcf stats` must print exactly what `bcftools stats` prints in its SN
section. How bcftools counts some things (one SNP or two at a multi-allelic site? does `*` or
`<NON_REF>` count, and as what?) is not something to guess, so each question gets its own file
and the oracle answers it (tests/oracle_counts.py records the answers).

Every record here is invented: chromosome "1" of a made-up 1 Mb contig, one sample "S1".
No real person's data.

    python3 tests/make_counting_vcfs.py      # writes tests/counting/*.vcf
"""
import os

HEADER = """##fileformat=VCFv4.2
##contig=<ID=1,length=1000000>
##INFO=<ID=AF,Number=A,Type=Float,Description="Allele frequency (made up)">
##ALT=<ID=DEL,Description="Deletion">
##ALT=<ID=NON_REF,Description="Any other allele">
##FORMAT=<ID=GT,Number=1,Type=String,Description="Genotype">
#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tS1
"""

def rec(pos, ref, alt, gt="0/1"):
    return f"1\t{pos}\t.\t{ref}\t{alt}\t50\tPASS\t.\tGT\t{gt}\n"

# name -> (why, records). One question per file.
CASES = {
    "snp_one":            ("one plain SNP", [rec(100, "A", "C")]),
    "snp_two_sites":      ("two SNPs at two sites", [rec(100, "A", "C"), rec(200, "G", "T")]),
    "mnp":                ("same-length change of 2 bases", [rec(100, "AC", "GT")]),
    "ins":                ("insertion", [rec(100, "A", "AT")]),
    "del":                ("deletion", [rec(100, "AT", "A")]),
    "no_alt":             ("ALT is '.' (a reference call)", [rec(100, "A", ".", "0/0")]),
    "multi_snp":          ("A -> C,G: one site, two SNP alleles", [rec(100, "A", "C,G", "1/2")]),
    "multi_mixed":        ("A -> C,AT: one SNP allele and one indel allele", [rec(100, "A", "C,AT", "1/2")]),
    "multi_indel":        ("A -> AT,ATT: two indel alleles", [rec(100, "A", "AT,ATT", "1/2")]),
    "symbolic_del":       ("symbolic <DEL>", [rec(100, "A", "<DEL>")]),
    "non_ref":            ("gVCF <NON_REF> alone", [rec(100, "A", "<NON_REF>", "0/0")]),
    "snp_plus_non_ref":   ("a SNP plus <NON_REF> (gVCF style)", [rec(100, "A", "C,<NON_REF>")]),
    "star":               ("spanning deletion *", [rec(100, "A", "*")]),
    "snp_plus_star":      ("a SNP plus *", [rec(100, "A", "C,*", "1/2")]),
    "lowercase":          ("lower-case bases a -> c", [rec(100, "a", "c")]),
    "breakend":           ("a breakend allele", [rec(100, "G", "G]1:500]")]),
    "complex_same_len":   ("ACG -> TCA: same length, 2 bases differ", [rec(100, "ACG", "TCA")]),
    "complex_diff_len":   ("ACG -> T: different length, first base differs", [rec(100, "ACG", "T")]),
    # 🗣️ Lumen's review, 2026-12-18 16:34: cases whose answer he expects to surprise us
    "trim_to_snp":        ("AT -> GT: length 2, one base differs (htslib may trim to a SNP)", [rec(100, "AT", "GT")]),
    "trim_mnp":           ("AT -> GC: length 2, both differ", [rec(100, "AT", "GC")]),
    "trim_indel":         ("AT -> AGT: an insertion inside", [rec(100, "AT", "AGT")]),
    "multi_snp_indel":    ("A -> G,AT: does one site count as BOTH a SNP and an indel?", [rec(100, "A", "G,AT", "1/2")]),
    "multi_three":        ("A -> G,C,AT: is it a multiallelic SNP site?", [rec(100, "A", "G,C,AT", "1/2")]),
    "gvcf_star_symbolic": ("<*>, the other gVCF 'any other allele'", [rec(100, "A", "<*>", "0/0")]),
    "case_same_base":     ("a -> A: same base, different case", [rec(100, "a", "A")]),
    "case_snp":           ("a -> g: lower-case REF, real SNP", [rec(100, "a", "g")]),
    # 🗣️ Lumen's adversarial review, 2026-12-19 08:08: four claimed bugs + two case questions
    "ref_block_dot":      ("REF=AT, ALT=. (a gVCF reference block)", [rec(100, "AT", ".", "0/0")]),
    "bnd_insert":         ("breakend with inserted sequence: A -> AT[1:500[", [rec(100, "A", "AT[1:500[")]),
    "bnd_mismatch":       ("breakend with a different anchor base: A -> C[1:500[", [rec(100, "A", "C[1:500[")]),
    "bnd_trailing":       ("breakend written bracket-first: A -> ]1:500]A", [rec(100, "A", "]1:500]A")]),
    "five_col_crlf":      ("a 5-column record ending in CR LF", "CRLF5"),
    "ten_col_crlf":       ("a normal record ending in CR LF", "CRLF10"),
    "trim_case_1":        ("at -> aT (lower-case REF, case differs only)", [rec(100, "at", "aT")]),
    "trim_case_2":        ("at -> gT (lower-case REF, one real change)", [rec(100, "at", "gT")]),
    "two_samples_header": ("header names 2 samples, record has 1 (bcftools' view of a broken file)",
                           None),
}

here = os.path.dirname(os.path.abspath(__file__))
out = os.path.join(here, "counting")
os.makedirs(out, exist_ok=True)
index = []
for name, (why, records) in CASES.items():
    if records is None:
        text = HEADER.replace("\tS1\n", "\tS1\tS2\n") + rec(100, "A", "C")
    elif records == "CRLF5":
        text = HEADER.replace("\tFORMAT\tS1\n", "\n").replace("\tQUAL\tFILTER\tINFO\n", "\n") + "1\t100\t.\tA\tG\r\n"
    elif records == "CRLF10":
        text = HEADER + rec(100, "A", "G").replace("\n", "\r\n")
    else:
        text = HEADER + "".join(records)
    with open(os.path.join(out, name + ".vcf"), "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    index.append(f"{name}\t{why}")
with open(os.path.join(out, "INDEX.tsv"), "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(index) + "\n")
print(f"wrote {len(CASES)} VCFs to {out}")
