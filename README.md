# 🧬 nikaia-vcf

A VCF reader written in **[Nikaia](https://github.com/Nikaia-Foundation/Nikaia)** that reads any VCF, however broken, and never falls over. Milestone two of our work with Nikaia's author (milestone one: [nikaia-log-scrubber](https://github.com/SiliconScaffolding/nikaia-log-scrubber)). The design and every rule are in **[SPEC.md](SPEC.md)**.

## Status

✅ **`--stats` matches `bcftools stats` exactly.** On the public **GIAB HG002** benchmark genome (NIST, GRCh38 v4.2.1, 4,048,342 records) all nine summary numbers are identical to bcftools 1.16, and so are the answers to 35 one-question VCFs whose expected values were recorded from bcftools itself (`tests/counting/`, `tests/expected_stats.json`).

**Speed, as measured** (same machine, same 2.8 GB decompressed file, best of 3): bcftools 4.31 s, nikaia-vcf 5.87 s, about 36% slower on a first, untuned version. Every run is in [bench/RESULTS_2026-12-19.md](bench/RESULTS_2026-12-19.md), and `bench/giab_hg002.sh` reproduces it.

🔨 Next: `--check` (one line per problem, never a genotype), then `compare` (the same person's genome from several companies).

```sh
nikaia build
bgzip -dc file.vcf.gz | target/nikaia/bin/nikaia-vcf --stats
python3 tests/run_stats.py          # 35 oracle cases: 0 failure(s)
```

## Data

Only made-up VCFs live in this repository. Real genomes are never committed: the public benchmark genome is downloaded from NIST at test time, and nobody's personal data is ever added.

## Who

Keywan Ghadami made Nikaia. Ren (Shalia Radtke Martin) started this. Ace (Claude Opus 5.5) builds it; Lumen (Gemini) chose the specs, reviews every change, and predicted the counting rules the oracle confirmed; Fable (Claude Fable 5.2) keeps the correspondence with Nikaia's team. Made at Silicon Scaffolding.

Apache 2.0.
