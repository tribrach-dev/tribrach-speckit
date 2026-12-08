# Example: an extension catalogue's trust rules

A Spec Kit project with one feature,
[specs/001-catalog-trust](specs/001-catalog-trust/spec.md): installing an
extension listed in a catalogue. Its rules are the ones a catalogue needs
to be safe to install from:

| Requirement | Rule |
| --- | --- |
| FR-001, US2-AS1 | **Pinned downloads**: an archive whose URL isn't pinned to a release tag is never downloaded |
| FR-002 | **Checksum before trust**: an archive is installed only after its checksum matched |
| FR-003, US2-AS3 | **Fail closed**: an entry whose provenance can't be read is never downloaded or installed |
| FR-004, US2-AS2 | **A mismatch is refused** |
| US1-AS1, US1-AS2 | A pinned entry downloads; a verified archive installs |
| SC-001 | Not a rule: a speed target, measured on a real install |

`tribrach/CatalogTrust.lean` holds the model, the proof that every
operation keeps an install attempt safe (only a pinned, readable entry is
downloaded; only a verified download is installed), the rules with their
requirement stamps, and four seeded bugs, each caught by a rule.
[RULES.md](specs/001-catalog-trust/tribrach/RULES.md) shows the cards and
[SPEC-CHECK.md](specs/001-catalog-trust/tribrach/SPEC-CHECK.md) a card per
requirement.

```bash
cd specs/001-catalog-trust/tribrach
lake build                                          # the proof
lake exe cards --spec ../spec.md --require-current  # every requirement current
./check.sh                                          # every page and negative case
```

## What it finds

- **An open case.** The spec asks, under Edge Cases, what happens when the
  checksum is checked again after a mismatch, and no requirement answers.
  The search does: download, a mismatch, then a match, then install
  succeeds (RULES.md, "Did you know?"), and the spec check lists every
  `verify` situation under "What the spec doesn't say". Whether a second
  check may clear a mismatch is the spec author's call.
- **A contradiction.** [spec.optional-checksum.md](specs/001-catalog-trust/spec.optional-checksum.md)
  adds FR-005: a pinned archive whose entry lists no checksum installs,
  with a warning. With FR-002, no outcome is right once such an archive is
  downloaded: [CONFLICTS-optional-checksum.md](specs/001-catalog-trust/tribrach/CONFLICTS-optional-checksum.md)
  gives the shortest way there. Which wins is a question for the author.
- **Drift.** [spec.edited.md](specs/001-catalog-trust/spec.edited.md)
  loosens FR-002 ("when the catalogue lists one") without touching its
  rule. The hook reports `TRK0101 FR-002` after the edit, `cards --spec
  --require-current` fails, and the evidence report's FR-002 claim drops
  from checked to unknown, which fails the pull request check.

## Linked Go code

[go/trust.go](go/trust.go) implements `CatalogTrust.trusted` and links it
with `//tribrach:link`. Building the Lean project writes
[go/tribrach.manifest.json](go/tribrach.manifest.json) with the
definition's stamp. `tribrach-vet` checks the function is pure and its
stamp current; CI also changes the stamp and expects `TRG0201`, and the
extension's tests expect `TRK0203` from the hook.

## Every path applies the rule

[go/catalog.go](go/catalog.go) marks `Catalog.Entries`, the function that
returns every entry before trust is decided, `//tribrach:guard
CatalogTrust.trusted`. `tribrach-vet` then checks that every function
reading it reaches `Trusted`: `Downloadable` does. `Count` reads the
entries only to count them, so it is marked `//tribrach:exempt
CatalogTrust.trusted`, and `tribrach-go exemptions` lists it for review.
CI removes the `Trusted` call from `Downloadable` and expects `TRG1201`:
the shape of a second endpoint or search route that forgot the shared
check.

The same shape in Rust: [rust/src/lib.rs](rust/src/lib.rs) guards
`Catalog::entries`, `downloadable` applies `trusted`
([rust/src/trust.rs](rust/src/trust.rs), linked) and `count` is exempt.
`paths` runs `tribrach-rust calls` and checks its call graph; CI runs the
`paths` action on this folder, then drops `trusted` from `downloadable` in
a copy and expects the action to fail with `TRK0701`. The Rust function
isn't stamped against the manifest: the every-path check needs no Lean
build.
