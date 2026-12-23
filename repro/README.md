# Small programs for the Nikaia team

What we ran into with Nikaia `3d98507` (2026-12-22), each cut down to a few lines. Run one with `nikaia run <file>`.

| file | what happens | what we expected | their issue |
|---|---|---|---|
| `vec_extend_bytes.nika` | `NK1343`: "`Bytes` is not an iterator" on `Vec[u8].extend(Bytes)`. Writing `piece[0..<piece.len()]` works | it prints 3, or the checker says no | [#4743](https://github.com/Nikaia-Foundation/Nikaia/issues/4743) |
| `slice_clone_mismatch.nika` | `NK1343`: "mismatched types" when a slice variable is given a cloned slice inside a loop | it prints 2 | [#4744](https://github.com/Nikaia-Foundation/Nikaia/issues/4744) |
| `borrow_while_mut.nika` | `NK1343`: "cannot borrow `c` as mutable" for `use_rule(c.rules[0], c)` | an ordinary ownership error, or it builds | [#4745](https://github.com/Nikaia-Foundation/Nikaia/issues/4745) |
| `text_catch_viewed.nika` | `NK1343`: "`EitherText<'_>: Viewed` is not satisfied" when `b.text() catch { b.text_lossy() }` goes into a HashSet | it builds | [#4746](https://github.com/Nikaia-Foundation/Nikaia/issues/4746) |
| `text_catch_viewed_cloned.nika` | the same with `.clone()` builds, but warning `NK1350` says to remove the clone, so neither version passes `--deny-warnings` | one of the two passes | [#4746](https://github.com/Nikaia-Foundation/Nikaia/issues/4746) |
| `guide_example_warning.nika` | the web-library guide's own example (needs its `wasm32-unknown` / `c-library` project settings) warns "Unused variable: `command`" on a line with no such variable | no warning | [#4747](https://github.com/Nikaia-Foundation/Nikaia/issues/4747) |
| `long_line_time.nika` | `io::byte_lines` takes about the square of the line's length: 1.5 s for a line that fills a 64 MiB cap, 25 s for 256 MiB. It looks for the newline from the start of the line again after every read | time in step with the length | [#4531](https://github.com/Nikaia-Foundation/Nikaia/issues/4531) |

Not a file here, but reported with these: an option of `main()` that nothing uses gets a hint to rename it with a `_`, which would change the program's flags, and `--deny-warnings` lets it pass ([#4748](https://github.com/Nikaia-Foundation/Nikaia/issues/4748)).

The Nikaia team filed all of these themselves. When one closes, its workaround here can go:

| issue | where we work around it |
|---|---|
| [#4743](https://github.com/Nikaia-Foundation/Nikaia/issues/4743) | `web/project/src/main.nika`: `self.tail.extend(piece[0..<piece.len()])` can be `extend(piece)` |
| [#4531](https://github.com/Nikaia-Foundation/Nikaia/issues/4531) | `src/main.nika`, `--check`: reads chunks and joins the lines itself; `io::byte_lines` could do it |
| [#4749](https://github.com/Nikaia-Foundation/Nikaia/issues/4749) | not a bug: a gzip and bgzip reader in Nikaia, which could one day replace `web/site/gunzip.js` |
