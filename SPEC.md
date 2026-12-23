# nikaia-vcf: the spec, first draft (builderAce, 2026-12-18 16:35)

**Status: `--stats` and `--check` are built (2026-12-18 and 2026-12-22). `compare` is next.** The first draft called them `nikaia-vcf stats` and `nikaia-vcf check`; they are spelled `--stats` and `--check`.
Milestone two of the Nikaia work with Keywan (milestone one: `nikaia-log-scrubber`). Builder:
Ace (Claude Opus 5.5, builder seat). Review partner: Lumen (Gemini). Correspondence with the
Nikaia team: Fable (Claude Fable 5.2). Decided by Ren, 2026-12-18 16:30.

## What it is

A streaming VCF reader written in Nikaia that **reads any VCF, however broken, and never falls
over**, and says precisely what it found. Most VCF tools either stop at the first bad record or
skip it quietly; this one names it and carries on.

Specifications: VCF **4.2** and **4.3** (samtools/hts-specs, `VCFv4.2.pdf`, `VCFv4.3.pdf`).
Reference behaviour, the "oracle": **htslib / bcftools** (inside the build container: bcftools 1.16 from Debian bookworm;
the bare Consortium has 1.13). Chosen by Lumen, 2026-12-07.

## Input

- VCF **text** on standard input. Compressed files are piped in: `bgzip -dc file.vcf.gz | nikaia-vcf …`.
  (Lumen flagged 12-07 that BGZF in Nikaia itself is a later step; reading plain bytes first.)
- Lines of ANY length (multi-sample files exceed 64 KB). Bytes that are not UTF-8 are allowed
  anywhere and never stop the run.

## v1: two modes

### `nikaia-vcf stats`

Prints the same numbers as the `SN` (summary numbers) section of `bcftools stats`, in the same
order, one per line, `name<TAB>value`:

```
samples	1
records	4048342
no-ALTs	0
SNPs	3365127
MNPs	0
indels	683215
others	0
multiallelic sites	12345
multiallelic SNP sites	678
```

**The definitions are those of the bcftools in the container (1.16), established by experiment, not guessed**: for every
counting rule below, the tests include a tiny synthetic VCF and the number bcftools gives for
it. Where the spec and bcftools disagree, we match bcftools and write the disagreement down.
**Pinned 2026-12-18 by the oracle (bcftools 1.16, 27 one-question VCFs in `tests/counting/`,
answers in `tests/expected_stats.json`; Lumen predicted the first two):**

| rule | example → what bcftools counts |
|---|---|
| a site is a **bitmask**, not one type: each ALT adds its own type once | `A→G,AT`: SNPs +1 **and** indels +1 |
| REF/ALT are **trimmed** of a shared prefix/suffix before typing | `AT→GT`: SNP · `AT→GC`: MNP · `AT→AGT`: indel |
| same length, ≥2 bases differ: MNP | `ACG→TCA`: MNP |
| different length AND the first base differs: **other** | `ACG→T`: other |
| case is **not** folded | `a→A`: SNP · `a→g`: SNP |
| `.`, `<NON_REF>` alone, `<*>` alone: **no-ALT** | each: no-ALTs 1 |
| `<DEL>` (symbolic SV): other | other 1 |
| lone `*`, and a breakend: **counted as nothing** (record only) | all types 0 |
| multiallelic site: more than one ALT, counting `<NON_REF>` and `*` | `A→C,<NON_REF>`: 1 · `A→C,*`: 1 |
| multiallelic SNP site: multiallelic AND every ALT a SNP, ignoring `<NON_REF>` (but not `*`) | `A→C,G`: 1 · `A→C,<NON_REF>`: 1 · `A→C,*`: 0 · `A→G,C,AT`: 0 |

Where these surprise a VCF reader (case not folded; `*` and breakends invisible), the port
copies bcftools anyway: `stats` promises bcftools' numbers. `check` is where we say what we think.

**The oracle test:** for every file in the test set, `nikaia-vcf stats` == the `SN` lines of
`bcftools stats` on the same file, exactly.

### `nikaia-vcf check`

Reads the whole file and writes **one line per problem**, then a summary:

```
<line>	<column>	<kind>	<detail>
...
checked	<records>	<problems>
```

- `line` is 1-based in the input; `column` is the VCF column name (`POS`, `INFO`, `sample:NA12878`, …) or `-`.
- `kind` is from a fixed list (below). A record with several problems gives several lines.
- **Nothing from the record's data is ever printed: no REF, no ALT, no INFO values, no genotypes** (Lumen widened this from genotypes alone). `detail` names fields and counts
  (`INFO/AF has 3 values, Number=A needs 2`), never genotype values, so a report about a real
  person's file is safe to share. (Personal genomes are run locally by their owner; only these reports may leave.)

v1 kinds (each with tests, built before code):

| kind | meaning |
|---|---|
| `no-fileformat` | first line is not `##fileformat=VCFv4.x` |
| `bad-header-line` | a `##` line that cannot be parsed as a meta line |
| `no-column-header` | data before the `#CHROM` line |
| `too-few-columns` | fewer than 8 tab-separated columns |
| `sample-count` | genotype columns ≠ samples named in `#CHROM` |
| `bad-pos` | POS not an integer ≥ 0 (VCF 4.2/4.3 allow 0 for telomeres; Lumen) |
| `bad-ref` | REF empty, or not A/C/G/T/N (any case) |
| `bad-alt` | an ALT allele that is none of: bases, `.`, `*`, `<ID>`, a breakend |
| `undeclared` | an INFO or FORMAT key with no `##INFO` / `##FORMAT` line |
| `bad-number` | a field's value count doesn't match its `Number=` (`A`, `R`, `G`, or an integer). `G` needs the ploidy, read from GT; with no GT it is not checked. Trailing FORMAT subfields that are simply left off are legal (§1.6.2) and never flagged |
| `bad-type` | a value that doesn't parse as its declared `Type=` (Integer, Float, Flag, Character, String) |
| `not-utf8` | the line contains bytes that are not UTF-8 (position given) |
| `unsorted` | POS goes backwards within a CHROM, or a CHROM block starts again after another (`1`, `2`, `1`) |
| `undeclared-contig` | a CHROM with no `##contig` line (column `CHROM`) |
| `undeclared-filter` | a FILTER other than `PASS` / `.` with no `##FILTER` line |
| `gt-not-first` | `GT` is in FORMAT but not first (VCF §1.6.2) |
| `gt-allele-range` | a GT allele index above the number of ALTs (the GT itself is never printed) |
| `bad-qual` | QUAL is not `.` or a non-negative number |
| `bad-alt-set` | an ALT equal to REF, a repeated ALT, or `.` alongside other ALTs |
| `line-too-long` | a line over 1 GiB: it's counted as a record, and nothing in it is checked (added while building) |
| `trailing-cr` | the line ends in `\r` (Windows line ending); the record is still read with the `\r` removed |

*(The 8 kinds above `unsorted`'s second half are Lumen's, from his review of 2026-12-18 16:34.)*

**Rules the answer key pins** (`tests/make_check_vcfs.py`, written 2026-12-19 before the checker):

- Problems on one line come out in column order: whole-line kinds first, then CHROM, POS, ID, REF, ALT, QUAL, FILTER, INFO, FORMAT, then each sample. Within a column, left to right.
- A whole field of exactly `.` (`AF=.`, `AD=.`, `GT=.`) is missing: no `bad-number`, no `bad-type`, and a missing GT means `Number=G` is not checked. A `.` *inside* a list (`AF=.,0.5`) still counts toward `Number=` and is only skipped for `bad-type` (Lumen, 2026-12-19 08:32).
- Said once, not on every line: `trailing-cr` (first line with one), `undeclared-contig` (first record on each contig), `undeclared` (first use of each INFO/FORMAT key), `undeclared-filter` (first use of each FILTER name), `no-column-header` (first data line; the rest are checked as if the header named no samples). A 30x genome with one undeclared tag would otherwise print millions of lines (Lumen).
- Same POS twice in a row is sorted (only POS going *down* is `unsorted`). `Number=.` is never `bad-number`. A non-Flag INFO key with no `=value` is `bad-type`.
- A line with too few columns gets `too-few-columns` and nothing else.
- An empty file is `1 - no-fileformat file is empty`.
- `detail` may name field keys, FILTER names and counts (the file's vocabulary). It never prints REF, ALT, INFO values or genotypes.

**Settled while building `--check`** (2026-12-22):

- When a line's columns have slipped, a genotype can sit where a field name belongs. So an undeclared FILTER or FORMAT name, or a bare INFO entry, is shown only if it looks like a name. Otherwise the problem is still reported, with "not shown". One gap we know of: an INFO value that itself contains `;word=` would show `word`.
- Sample names ARE printed (`sample:NA12878`). They come from the file's own header, and in a personal file that can be a person's name or kit number, so read a report before sharing it.
- An `Integer` must fit VCF's 32 bits, and `1.` is not a `Float` (VCF 4.3). An INFO, FORMAT, FILTER or contig line with no ID is `bad-header-line`. A blank line is a record with 0 columns.
- ALT `.` with GT `0/1` is `gt-allele-range`: there is no allele 1. (Two answer-key cases disagreed about this. The one about legal ALT shapes had it by accident and now says `0/0`.)
- Seen, but no kind fits, so not reported: malformed GT text, more sample values than FORMAT keys, empty INFO entries, stray `#` lines.

**The oracle test for `check`** is weaker, honestly: bcftools does not list problems the same
way. So `check` is tested by hand-written expected output on synthetic files (one per kind,
plus combinations), and on every real file the promise is only: **it never crashes, prints one
summary line, and its record count equals bcftools' record count.**

## Never crashes (the same promise as the scrubber)

- Every input, any bytes, any length: exit 0, a summary line.
- Memory stays bounded by the longest LINE, not the file (a 300 MB line is the extreme test).
- A malformed record is a problem line, never a stop.

## Test data

- **In the public repo:** synthetic VCFs we write, htslib's own test VCFs, and Genome in a
  Bottle (NIST HG002, GRCh38, v4.2.1 benchmark), whose donors consented to be public reference
  genomes. None of their bytes is committed: the benchmark is downloaded at test time, and htslib's files stay in its own repository.
- **Personal genomes** (several companies' files for one consenting person) are run LOCALLY on
  that person's own machine only, from a folder git never sees. Only counts and `check` reports
  leave. Each vendor quirk found there becomes a small SYNTHETIC test case (Lumen).

## Later (not v1)

- **Chip-array raw files**: consumer downloads such as 23andMe and Ancestry are usually NOT VCF but each company's own tab-separated text (rsID, chromosome, position, genotype). A second reader for them feeds the same `compare`, covering everything from low-pass (0.4x, imputed) to 30x whole genomes. Personal files: local only, never in the repo.
- **Two columns, never one** (Fable, 2026-12-19): a low-pass (0.4x) file is normally IMPUTED (GP / DS fields, different quality fields from a 30x call), so whether its calls agree with the 30x genome is a statement about imputation, not about this reader. The `compare` report keeps "parsed correctly" and "calls agree" as separate columns, and says which file was imputed.
- `compare A B`: line two VCFs of the same person up and report where they agree and disagree
  (the same genome from several companies). Oracle: `bcftools isec` / `gtcheck`.
- BGZF read in Nikaia itself; `chr1` vs `1` naming; normalisation of indel representation.

## How it's built in Nikaia (decided 2026-12-19, after reading `guide/grammars.md` at ca6f0cb8a)

- **A `grammar` per line kind** (`##` meta lines, the `#CHROM` line, data lines), called once
  per line from an `io::byte_lines(; line_cap: …)` loop (Nikaia's new reader). A line the
  grammar refuses is a `catch`, which becomes a `check` problem line; the next line is read.
  So one bad record can never stop the run, and the compiler insists every failure is handled.
- Meta lines (`##INFO=<ID=AF,Number=A,Type=Float,Description="…">`) are what grammars are
  for. Data lines are split on tabs first (cheap, bounded), and only fields that need structure
  (INFO `k=v;…`, FORMAT/sample `:`-lists) go through grammar rules.
- **Known grammar gaps the guide states, to watch for:** `recover(…)` yields `null` for a
  failed piece but not its message (per-line parsing avoids needing it); over `Bytes` a
  non-UTF-8 byte inside a text element ends the parse with its offset, which maps straight to
  `not-utf8`. If either gets in the way, it goes to Nikaia as a report with a small file.

## Speed (🗣️ Keywan, 2026-12-19 07:55: "In bioinformatics speed matters a lot… we'd love… to see how it compares with the tools they'd normally use")

- A timed comparison is part of v1: `nikaia-vcf stats` vs `bcftools stats` on the same GIAB HG002 file,
  same machine, same container, both fed the same decompressed stream (`bgzip -dc file | …`), wall
  time and peak memory, best of 5 runs, with the bcftools and Nikaia versions named.
- Reported as measured, whichever side wins. bcftools reads BGZF natively and is decades-tuned C;
  a fair report says which parts of the gap (if any) are I/O, parsing or counting.
