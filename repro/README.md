# Small programs for the Nikaia team

What we ran into with Nikaia, each cut down to a few lines, and what each one does now. Both columns are our own runs, in a rootless container: `3d98507` (2026-12-22) and `e8f8e6cba` (2026-12-25), each program built as a package of its own, once plain and once with `--deny-warnings`.

| file | at `3d98507` | at `e8f8e6cba` | their issue |
|---|---|---|---|
| `vec_extend_bytes.nika` | `NK1343`: "`Bytes` is not an iterator" on `Vec[u8].extend(Bytes)` | builds, prints 3 | [#4743](https://github.com/Nikaia-Foundation/Nikaia/issues/4743) |
| `slice_clone_mismatch.nika` | `NK1343`: "mismatched types" when a slice variable is given a cloned slice inside a loop | builds, prints 2 | [#4744](https://github.com/Nikaia-Foundation/Nikaia/issues/4744) |
| `borrow_while_mut.nika` | `NK1343`: "cannot borrow `c` as mutable" for `use_rule(c.rules[0], c)` | builds, prints 3. If `Rule` holds text, it is the ordinary ownership error `NK2305` | [#4745](https://github.com/Nikaia-Foundation/Nikaia/issues/4745) |
| `text_catch_viewed.nika` | `NK1343`: "`EitherText<'_>: Viewed` is not satisfied" when `b.text() catch { b.text_lossy() }` goes into a HashSet | builds, prints 3 | [#4746](https://github.com/Nikaia-Foundation/Nikaia/issues/4746) |
| `text_catch_viewed_cloned.nika` | the same with `.clone()` builds, and warning `NK1350` says to remove the clone | the same, and now the warning is right: without the clone it builds | [#4746](https://github.com/Nikaia-Foundation/Nikaia/issues/4746) |
| `guide_example_warning.nika` | the web-library guide's own example (needs its `wasm32-unknown` / `c-library` project settings) warns "Unused variable: `command`" on a line with no such variable | no warning | [#4747](https://github.com/Nikaia-Foundation/Nikaia/issues/4747) |
| `main_unused_option.nika` | a hint to rename the option with a `_`, and `--deny-warnings` lets it pass | warning `NK1430`, and `--deny-warnings` fails on it | [#4748](https://github.com/Nikaia-Foundation/Nikaia/issues/4748) |
| `main_unused_option_ignored.nika` | `let _ = stats` is an error, `NK1144` | builds, no warning | [#4748](https://github.com/Nikaia-Foundation/Nikaia/issues/4748) |
| `long_line_time.nika` | one line of 256 MiB: 25.5 to 26.6 s (5 runs) | 0.12 to 0.16 s (5 runs) | [#4531](https://github.com/Nikaia-Foundation/Nikaia/issues/4531) |

## New at `e8f8e6cba`, reported 2026-12-25

- `extend_keeps_bytes.nika`: `NK2105`, because a function that does `into.extend(piece)` is said to keep `piece`. Their changelog says the bytes are copied, and with `into.extend(piece[0..<piece.len()])` in its place `piece` is only lent and the program builds. We expected both to lend.
- Taking our `[0..<piece.len()]` out made an exported function keep its argument, which is warning `NK1208` against the committed `nikaia.contracts`. `nikaia build --deny-warnings` prints that warning and still exits 0. Their specification (Part III, "Warnings denied") says every warning of the checker becomes an error.
- `deny_warnings_contract/`: that second finding as a package of its own, with the exact commands, what we see, and the specification's lines.

## What we worked around

| issue | what changed here on 2026-12-25 |
|---|---|
| [#4743](https://github.com/Nikaia-Foundation/Nikaia/issues/4743) | `web/project/src/main.nika`: `self.tail.extend(piece)` |
| [#4744](https://github.com/Nikaia-Foundation/Nikaia/issues/4744) | `src/main.nika`, `check_meta`: keeps slices, not the places where they start and end |
| [#4745](https://github.com/Nikaia-Foundation/Nikaia/issues/4745) | `src/main.nika`: `check_value` is given `c.info[at].rule` itself, not a copy made before |
| [#4746](https://github.com/Nikaia-Foundation/Nikaia/issues/4746) | `src/main.nika`, `Remembered.is_new`: the name is made once and kept |
| [#4531](https://github.com/Nikaia-Foundation/Nikaia/issues/4531) | `src/main.nika`, `--check`: `io::byte_lines` reads the lines |
| [#4747](https://github.com/Nikaia-Foundation/Nikaia/issues/4747), [#4748](https://github.com/Nikaia-Foundation/Nikaia/issues/4748) | nothing of ours to take out |
