#!/usr/bin/env python3
r"""
🩺 make_check_vcfs.py: tiny made-up VCFs, each with ONE kind of problem, and the report
`nikaia-vcf check` must print for it, written by hand BEFORE the checker exists.

bcftools has no "list every problem" mode to copy, so there is no oracle for `check`. The
answer key is this file: each case says exactly which lines `check` prints, in which order,
with which words. If the checker and this file disagree, one of them is wrong, and we decide
which out loud (SPEC.md, "nikaia-vcf check").

Every record is invented: contigs "1" and "2" of a made-up 1 Mb genome, one sample "S1".
No real person's data.

    python3 tests/make_check_vcfs.py      # writes tests/check/<case>.vcf and <case>.expected

📏 The rules this answer key pins (also written into SPEC.md):
  - One line per problem: line, column, kind, detail, tab-separated. Then `checked <records> <problems>`.
  - Problems on one line come out in column order: (whole line) CHROM POS ID REF ALT QUAL FILTER
    INFO FORMAT then each sample. Within a column, left to right.
  - A value of exactly "." is "missing" and is never counted or type-checked.
  - Trailing FORMAT subfields left off a sample are legal (VCF 4.3 §1.6.2).
  - Things that would repeat on every line are said ONCE: `trailing-cr` (first line only),
    `undeclared-contig` (first line of each contig), `no-column-header` (first data line).
  - A line with too few columns gets `too-few-columns` and nothing else (we can't know what's in it).
  - `detail` never contains REF, ALT, INFO values or genotypes. It may name field keys,
    FILTER names and counts: those are the file's vocabulary, not the person's data.
"""
import os

HEADER = [
    "##fileformat=VCFv4.2",
    "##contig=<ID=1,length=1000000>",
    "##contig=<ID=2,length=1000000>",
    '##INFO=<ID=AF,Number=A,Type=Float,Description="Allele frequency (made up)">',
    '##INFO=<ID=DP,Number=1,Type=Integer,Description="Depth (made up)">',
    '##INFO=<ID=DB,Number=0,Type=Flag,Description="In a database (made up)">',
    '##INFO=<ID=CSQ,Number=.,Type=String,Description="Consequences, any count (made up)">',
    '##INFO=<ID=END,Number=1,Type=Integer,Description="End of a reference block">',
    '##ALT=<ID=NON_REF,Description="Any other allele">',
    '##FILTER=<ID=q10,Description="Quality below 10 (made up)">',
    '##FORMAT=<ID=GT,Number=1,Type=String,Description="Genotype">',
    '##FORMAT=<ID=AD,Number=R,Type=Integer,Description="Allele depths">',
    '##FORMAT=<ID=PL,Number=G,Type=Integer,Description="Genotype likelihoods">',
    "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tS1",
]


def rec(chrom="1", pos="100", id_=".", ref="A", alt="C", qual="50", filt="PASS",
        info="DP=10", fmt="GT", *samples):
    """One data line. Defaults make a clean record; each case changes ONE thing."""
    cols = [chrom, str(pos), id_, ref, alt, qual, filt, info]
    if fmt is not None:
        cols.append(fmt)
        cols.extend(samples if samples else ["0/1"])
    return "\t".join(cols)


def hdr(replace=None, drop_chrom=False):
    """The standard header, optionally with one line replaced, or with no #CHROM line."""
    h = list(HEADER)
    if replace:
        i, line = replace
        h[i] = line
    if drop_chrom:
        h = h[:-1]
    return h


# Each case: (why, header lines, data lines, expected problems).
# A problem is (line, column, kind, detail). `line` may be "rN" = the Nth data line (1-based),
# so inserting a header line can't silently shift the answer key.
CASES = {
    "clean": (
        "every field used, every field right: the report is just the summary",
        hdr(), [
            rec("1", 0, ".", "N", ".", ".", ".", ".", "GT", "0/0"),  # POS 0 (telomere) and all-missing are legal
            rec("1", 100, "rs1", "A", "C", "50", "PASS", "AF=0.5;DP=10;DB", "GT:AD:PL", "0/1:5,5:0,10,100"),
        ], []),

    "empty_file": ("zero bytes", [], [], [(1, "-", "no-fileformat", "file is empty")]),

    "no_fileformat": (
        "first line is some other meta line",
        hdr(replace=(0, "##source=madeup")), [rec()],
        [(1, "-", "no-fileformat", "first line is not ##fileformat=VCFv4.x")]),

    "old_fileformat": (
        "VCFv3.3 is not 4.x",
        hdr(replace=(0, "##fileformat=VCFv3.3")), [rec()],
        [(1, "-", "no-fileformat", "first line is not ##fileformat=VCFv4.x")]),

    "bad_header_line": (
        "a ## line with no '=', and one that opens < and never closes it",
        HEADER[:-1] + ["##this meta line has no equals sign",
                       '##INFO=<ID=XX,Number=1,Type=Integer'] + HEADER[-1:],
        [rec()],
        [(len(HEADER), "-", "bad-header-line", "meta line has no ="),
         (len(HEADER) + 1, "-", "bad-header-line", "meta line opens < and never closes it")]),

    "no_column_header": (
        "data before the #CHROM line (checked as if there were no samples)",
        hdr(drop_chrom=True), [rec(fmt=None), rec(pos=200, fmt=None)],
        [("r1", "-", "no-column-header", "data before the #CHROM line")]),

    "too_few_columns": (
        "7 columns; the next line is fine",
        hdr(), ["1\t100\t.\tA\tC\t50\tPASS", rec(pos=200)],
        [("r1", "-", "too-few-columns", "7 columns, a data line needs 8")]),

    "sample_count": (
        "FORMAT but no sample column, then two sample columns for one named sample",
        hdr(), [rec(fmt="GT").rsplit("\t", 1)[0], rec("1", 200, ".", "A", "C", "50", "PASS", "DP=10", "GT", "0/1", "1/1")],
        [("r1", "-", "sample-count", "0 sample columns, #CHROM names 1"),
         ("r2", "-", "sample-count", "2 sample columns, #CHROM names 1")]),

    "bad_pos": (
        "POS not a number, then legal 0, then negative",
        hdr(), [rec(pos="x10"), rec(pos="0"), rec(pos="-5")],
        [("r1", "POS", "bad-pos", "POS is not an integer >= 0"),
         ("r3", "POS", "bad-pos", "POS is not an integer >= 0")]),

    "bad_ref": (
        "REF empty, REF with an X, REF '.', then lower-case acgtn (legal)",
        hdr(), [rec(pos=100, ref=""), rec(pos=200, ref="AXT"), rec(pos=300, ref="."),
                rec(pos=400, ref="acgtn", alt="C")],
        [("r1", "REF", "bad-ref", "REF is empty"),
         ("r2", "REF", "bad-ref", "REF has a character that is not A/C/G/T/N"),
         ("r3", "REF", "bad-ref", "REF has a character that is not A/C/G/T/N")]),

    "bad_alt": (
        "ALT 'Z'; an unclosed <DEL; an empty allele between commas",
        hdr(), [rec(pos=100, alt="Z"), rec(pos=200, alt="C,<DEL"), rec(pos=300, alt="C,,G")],
        [("r1", "ALT", "bad-alt", "ALT allele 1 is not bases, ., *, <ID> or a breakend"),
         ("r2", "ALT", "bad-alt", "ALT allele 2 is not bases, ., *, <ID> or a breakend"),
         ("r3", "ALT", "bad-alt", "ALT allele 2 is not bases, ., *, <ID> or a breakend")]),

    "legal_alts": (
        "every legal ALT shape: lower-case, *, <DEL>, <*>, both breakend kinds",
        hdr(), [rec(pos=100, alt="c,*"), rec(pos=200, alt="<DEL>"), rec(pos=300, alt="<*>"),
                rec(pos=400, alt="A[1:500["), rec(pos=500, alt="]1:500]A"), rec("1", 600, ".", "A", ".", "50", "PASS", "DP=10", "GT", "0/0")],
        []),

    "undeclared": (
        "an INFO key and a FORMAT key with no header line, each used twice: said once per key",
        hdr(), [rec(pos=100, info="DP=10;XX=1"), rec("1", 200, ".", "A", "C", "50", "PASS", "DP=10", "GT:ZZ", "0/1:3"),
                rec(pos=300, info="XX=2"), rec("1", 400, ".", "A", "C", "50", "PASS", "DP=10", "GT:ZZ", "0/1:4")],
        [("r1", "INFO", "undeclared", "INFO/XX has no ##INFO line"),
         ("r2", "FORMAT", "undeclared", "FORMAT/ZZ has no ##FORMAT line")]),

    "bad_number": (
        "A, R, G and 1 each with the wrong count; then four legal edge cases",
        hdr(), [
            rec("1", 100, ".", "A", "C,G", "50", "PASS", "AF=0.5", "GT", "1/2"),
            rec("1", 200, ".", "A", "C", "50", "PASS", "DP=10", "GT:AD", "0/1:5"),
            rec("1", 300, ".", "A", "C", "50", "PASS", "DP=10", "GT:PL", "0/1:0,10"),
            rec("1", 400, ".", "A", "C", "50", "PASS", "DP=10,11", "GT", "0/1"),
            # ✅ legal from here: missing '.', trailing subfields left off, haploid G, missing GT
            rec("1", 500, ".", "A", "C,G", "50", "PASS", "AF=.", "GT", "1/2"),
            rec("1", 600, ".", "A", "C", "50", "PASS", "DP=10", "GT:AD:PL", "0/1"),
            rec("1", 700, ".", "A", "C", "50", "PASS", "DP=10", "GT:PL", "1:0,10"),
            rec("1", 800, ".", "A", "C", "50", "PASS", "DP=10", "PL", "0,10,100"),
        ],
        [("r1", "INFO", "bad-number", "INFO/AF has 1 values, Number=A needs 2"),
         ("r2", "sample:S1", "bad-number", "FORMAT/AD has 1 values, Number=R needs 2"),
         ("r3", "sample:S1", "bad-number", "FORMAT/PL has 2 values, Number=G needs 3"),
         ("r4", "INFO", "bad-number", "INFO/DP has 2 values, Number=1 needs 1")]),

    "bad_type": (
        "Integer, Float and a Flag with a value; then legal floats",
        hdr(), [
            rec(pos=100, info="DP=ten"),
            rec(pos=200, info="AF=abc"),
            rec("1", 300, ".", "A", "C", "50", "PASS", "DP=10", "GT:AD", "0/1:5,x"),
            rec(pos=400, info="DB=1"),
            rec(pos=500, info="AF=1e-05;DP=10"),
            rec(pos=600, info="AF=-0.5E+2"),
        ],
        [("r1", "INFO", "bad-type", "INFO/DP value 1 is not an Integer"),
         ("r2", "INFO", "bad-type", "INFO/AF value 1 is not a Float"),
         ("r3", "sample:S1", "bad-type", "FORMAT/AD value 2 is not an Integer"),
         ("r4", "INFO", "bad-type", "INFO/DB is a Flag and has a value")]),

    # 🗣️ Lumen's review, 2026-12-19 08:32: shapes real GATK / gnomAD / imputed files hit constantly
    "legal_real_world": (
        "all legal: same POS twice, Number=., missing GT shapes, 2-ALT diploid G=6, "
        "element '.', Inf/NaN in a Float, END on a <NON_REF> block",
        hdr(), [
            rec("1", 100, ".", "A", "C", "50", "PASS", "CSQ=x", "GT", "0/1"),
            rec("1", 100, ".", "A", "G", "50", "PASS", "CSQ=a,b,c,d,e", "GT", "./1"),
            rec("1", 200, ".", "A", "C", "50", "PASS", "DP=10", "GT", ".|0"),
            rec("1", 300, ".", "A", "C", "50", "PASS", "DP=10", "GT:PL", ".:0,10"),
            rec("1", 400, ".", "A", "C,G", "50", "PASS", "AF=.,0.5", "GT:AD:PL", "1/2:5,.,3:0,1,2,3,4,5"),
            rec("1", 500, ".", "A", "C", "50", "PASS", "AF=Inf", "GT", "0/1"),
            rec("1", 600, ".", "A", "C", "50", "PASS", "AF=NaN", "GT", "0/1"),
            rec("1", 700, ".", "A", "C", "50", "PASS", "AF=-Inf", "GT", "0/1"),
            rec("1", 800, ".", "A", "<NON_REF>", ".", ".", "END=900", "GT", "0/0"),
        ], []),

    "site_only": (
        "8 columns, no FORMAT, no samples (the gnomAD / ClinVar shape): legal",
        HEADER[:-1] + ["#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO"],
        [rec(pos=100, fmt=None), rec(pos=200, info="AF=0.1", fmt=None)], []),

    "element_dot_counts": (
        "a '.' inside a list still counts toward Number=: AF=.,.,. with 2 ALTs is 3 values",
        hdr(), [rec("1", 100, ".", "A", "C,G", "50", "PASS", "AF=.,.,.", "GT", "1/2")],
        [("r1", "INFO", "bad-number", "INFO/AF has 3 values, Number=A needs 2")]),

    "bare_key": (
        "an Integer INFO key with no =value",
        hdr(), [rec(pos=100, info="DP")],
        [("r1", "INFO", "bad-type", "INFO/DP has no value and is not a Flag")]),

    "not_utf8": (
        "a 0xFF byte in the ID column (byte 9 of the line)",
        hdr(), [rec(id_="rs\udcff1")],   # surrogateescape -> raw 0xFF on write
        [("r1", "-", "not-utf8", "byte 9 is not UTF-8")]),

    "unsorted": (
        "POS goes backwards in contig 1; then contig 1 starts again after contig 2",
        hdr(), [rec("1", 200), rec("1", 100), rec("2", 50), rec("1", 300)],
        [("r2", "POS", "unsorted", "POS goes backwards within its CHROM"),
         ("r4", "CHROM", "unsorted", "this CHROM's block starts again after another CHROM")]),

    "undeclared_contig": (
        "two records on contig 3, which has no ##contig line: said once",
        hdr(), [rec("3", 100), rec("3", 200)],
        [("r1", "CHROM", "undeclared-contig", "CHROM has no ##contig line")]),

    "undeclared_filter": (
        "FILTER q10 (declared) ; lowqual (not), twice: said once per name",
        hdr(), [rec(filt="q10;lowqual"), rec(pos=200, filt="lowqual")],
        [("r1", "FILTER", "undeclared-filter", "FILTER lowqual has no ##FILTER line")]),

    "gt_not_first": (
        "GT second in FORMAT",
        hdr(), [rec("1", 100, ".", "A", "C", "50", "PASS", "DP=10", "AD:GT", "5,5:0/1")],
        [("r1", "FORMAT", "gt-not-first", "GT is field 2 of FORMAT")]),

    "gt_allele_range": (
        "GT 0/2 with one ALT; GT 0/1 with ALT '.'; then legal ./. and 0|1",
        hdr(), [rec("1", 100, ".", "A", "C", "50", "PASS", "DP=10", "GT", "0/2"),
                rec("1", 200, ".", "A", ".", "50", "PASS", "DP=10", "GT", "0/1"),
                rec("1", 300, ".", "A", "C", "50", "PASS", "DP=10", "GT", "./."),
                rec("1", 400, ".", "A", "C", "50", "PASS", "DP=10", "GT", "0|1")],
        [("r1", "sample:S1", "gt-allele-range", "GT names an allele above the 1 ALT allele(s)"),
         ("r2", "sample:S1", "gt-allele-range", "GT names an allele above the 0 ALT allele(s)")]),

    "bad_qual": (
        "QUAL -1, QUAL 'high'; then '.' and 12.5 (legal)",
        hdr(), [rec(pos=100, qual="-1"), rec(pos=200, qual="high"),
                rec(pos=300, qual="."), rec(pos=400, qual="12.5")],
        [("r1", "QUAL", "bad-qual", "QUAL is not . or a number >= 0"),
         ("r2", "QUAL", "bad-qual", "QUAL is not . or a number >= 0")]),

    "bad_alt_set": (
        "ALT equal to REF; a repeated ALT; '.' alongside another ALT",
        hdr(), [rec("1", 100, ".", "A", "A", "50", "PASS", "DP=10", "GT", "0/1"),
                rec("1", 200, ".", "A", "C,C", "50", "PASS", "DP=10", "GT", "1/2"),
                rec("1", 300, ".", "A", ".,C", "50", "PASS", "DP=10", "GT", "0/1")],
        [("r1", "ALT", "bad-alt-set", "ALT allele 1 equals REF"),
         ("r2", "ALT", "bad-alt-set", "ALT allele 2 repeats allele 1"),
         ("r3", "ALT", "bad-alt-set", ". alongside other ALT alleles")]),

    "trailing_cr": (
        "the whole file has Windows line endings: said once, at line 1",
        hdr(), [rec(), rec(pos=200)],
        [(1, "-", "trailing-cr", "line ends in \\r (Windows line ending); not repeated for later lines")]),

    "combo": (
        "one record, three problems: comes out in column order CHROM, QUAL, INFO",
        hdr(), [rec("3", 100, ".", "A", "C", "-1", "PASS", "DP=10;XX=1", "GT", "0/1")],
        [("r1", "CHROM", "undeclared-contig", "CHROM has no ##contig line"),
         ("r1", "QUAL", "bad-qual", "QUAL is not . or a number >= 0"),
         ("r1", "INFO", "undeclared", "INFO/XX has no ##INFO line")]),
}

CRLF_CASES = {"trailing_cr"}


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out = os.path.join(here, "check")
    os.makedirs(out, exist_ok=True)
    for name, (why, header, data, problems) in CASES.items():
        lines = list(header) + list(data)
        eol = "\r\n" if name in CRLF_CASES else "\n"
        body = "".join(l + eol for l in lines)
        with open(os.path.join(out, name + ".vcf"), "wb") as f:
            f.write(body.encode("utf-8", "surrogateescape"))
        n_hdr = len(header)
        report = []
        for line, col, kind, detail in problems:
            if isinstance(line, str) and line.startswith("r"):
                line = n_hdr + int(line[1:])
            report.append(f"{line}\t{col}\t{kind}\t{detail}")
        report.append(f"checked\t{len(data)}\t{len(problems)}")
        with open(os.path.join(out, name + ".expected"), "w", newline="\n") as f:
            f.write("\n".join(report) + "\n")
        print(f"{name:20s} {len(data)} records, {len(problems)} problems  ({why})")


if __name__ == "__main__":
    main()
