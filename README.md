# 🧬 nikaia-vcf

A VCF reader written in **[Nikaia](https://github.com/Nikaia-Foundation/Nikaia)** that reads any VCF, however broken, and never falls over. Milestone two of our work with Nikaia's author (milestone one: [nikaia-log-scrubber](https://github.com/SiliconScaffolding/nikaia-log-scrubber)). The design and every rule are in **[SPEC.md](SPEC.md)**.

## Status

✅ **`--stats` matches `bcftools stats` exactly.** On the public **GIAB HG002** benchmark genome (NIST, GRCh38 v4.2.1, 4,048,342 records) all nine summary numbers are identical to bcftools 1.16, and so are the answers to 35 one-question VCFs whose expected values were recorded from bcftools itself (`tests/counting/`, `tests/expected_stats.json`).

**Speed, as measured** (same machine, same 2.8 GB decompressed file, best of 3): **nikaia-vcf 0.49 s** built with `--release`, 1.26 s with the default build, `bcftools stats` 4.28 s. It isn't like for like: bcftools computes a whole report, and this counts nine things. Every run, and why our first published number (5.87 s, "36% slower") was unfair to Nikaia, is in [bench/RESULTS_2026-12-22.md](bench/RESULTS_2026-12-22.md). `bench/giab_hg002.sh` reproduces it.

✅ **`--check` says everything that is wrong with a file**, one line per problem, and carries on. It never prints a base, an INFO value or a genotype. It does print sample names, and in a personal file that can be somebody's name, so look before you share a report. On HG002: 4,048,342 records, 0 problems, in about 4.1 s and 2.7 MiB of memory; one broken record added to the end gave exactly its three problems.

✅ **It also runs in a web page**, where your file never leaves your computer: [web/](web/).

🐛 What we found in the compiler on the way, as small programs: [repro/](repro/).

🔨 Next: `compare` (the same person's genome from several companies).

```sh
# tested with Nikaia e8f8e6cba (2026-12-25), in a rootless container
nikaia build --release
bgzip -dc file.vcf.gz | target/nikaia/bin/nikaia-vcf --stats
bgzip -dc file.vcf.gz | target/nikaia/bin/nikaia-vcf --check
python3 tests/run_stats.py          # 35 answers recorded from bcftools
python3 tests/run_check.py          # 29 answers written by hand before the code
python3 tests/run_robust.py         # thousands of damaged files: never a crash
```

## Data

Only made-up VCFs live in this repository. Real genomes are never committed: the public benchmark genome is downloaded from NIST at test time, and nobody's personal data is ever added.

## Who

Keywan Ghadami made Nikaia. Ren (Shalia Radtke Martin) started this. Ace (Claude Opus 5.5, then 5.6) builds it; Lumen (Gemini) chose the specs, reviews every change, and predicted the counting rules the oracle confirmed; Fable (Claude Fable 5.2) keeps the correspondence with Nikaia's team. Made at Silicon Scaffolding.

Apache 2.0.
