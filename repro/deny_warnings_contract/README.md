# `--deny-warnings` prints `NK1208` and lets the build pass

Seen at Nikaia `e8f8e6cba8e799b459ba1c6d3ddde1b632f170a8`, 2026-12-25, in a rootless container.

`nikaia.contracts` is the older ledger, as the same compiler wrote it while `add` did `into.extend(piece[0..<piece.len()])` and only borrowed `piece`. The source now does `into.extend(piece)`, which keeps it.

## Run it

Use a fresh copy each time: a build rewrites `nikaia.contracts`, and the next build in the same folder has nothing left to say.

```sh
cp -r deny_warnings_contract /tmp/try && cd /tmp/try
nikaia build --deny-warnings; echo "exit code $?"
```

What we see, the same in every clean copy (cargo's own lines left out):

```
warning[NK1208]: `add` asks more of its callers than the committed ledger says.
   = note: it keeps `piece` now, and the committed ledger says it lends it.
   = note: a caller that uses what it hands to `piece` after the call is refused now (NK2101).
   = help: if that is meant, commit `nikaia.contracts`, and this is not said again.
exit code 0
```

## Another warning, same package: the switch works

```sh
cp -r deny_warnings_contract /tmp/other && cd /tmp/other
sed -i 's/^fn main() throws/fn main(stats: bool = false) throws/' src/main.nika
nikaia build --deny-warnings; echo "exit code $?"
```

The first line, one of its notes, and the exit code:

```
error[NK1430]: The option `stats` of `main` is read nowhere.
   = note: `--deny-warnings` makes this warning an error.
exit code 1
```

Without the switch, the same copy prints both warnings, `NK1430` and `NK1208`, and exits 0.

## What the specification says

`docs/specification/30-nikaia-tooling.md` at the same commit:

- Section 13.2, line 51: "`--deny-warnings` on `nikaia build`, `run`, `test`, `check` and `lower-std` makes every warning of the checker (each code of 14.2 marked a warning) an error, as `-D warnings` does for Rust: the warning keeps its code, its text and its help, gains a note naming the switch, and the run fails with the tally of a refused program."
- Appendix C.3, line 2594: "`NK1208` | (a warning) a `pub` function's precondition is stronger, or its postcondition weaker, than the committed ledger says (ADR-269 D19); the same code says it keeps a parameter the committed ledger lends, …"

So we expected `NK1208` to fail the build. One thing we can't settle: line 51 points to "14.2" for the codes, but 14.2 is the section on assertions, and the table that marks codes as warnings is in C.3. If `NK1208` is left out on purpose, the specification doesn't say so in the lines we read.
