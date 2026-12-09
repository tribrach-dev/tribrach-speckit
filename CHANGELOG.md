# Changelog

## 0.2.0 (2026-12-09)

- Spec changes need a ticket: core's ticket gate (`Tribrach.Tickets`) runs
  on every requirement a pull request changes. A rule records the work item
  that asked for its new text, `req "FR-002" "<stamp>" (was := "<old stamp>")
  (ticket := "gh:#42")`, with any tracker's id as `scheme:id`. An edit no
  ticket asked for is TR0724; a ticketed edit that leaves the other side of
  a rule conflict uncovered is TR0727. `tickets FEATURE --base REF` and
  `check --base REF [--require-ticket]` run it locally; the action's new
  `tickets` input reports it (default), requires it, or turns it off. The
  retry example shows the same 527 edit unticketed (red) and for gh:#42.
  Core pin e087f33.

- "Which wins?" cards: when two rules can't both hold, or a requirement
  declared not a rule changed, the pull request comment asks a person
  which wins, with lettered options derived from the finding (core
  `tribrach.decisions.v1`). `/tribrach choose X` answers it (people with
  write access; `tribrach-converse.yml`, written by `/speckit.tribrach.ci`),
  `choices` records the answer in the spec's Clarifications, and the check
  fails (TRK0902) until the follow-up is pushed. New example:
  `examples/retry-policy`.
- Not-a-rule entries carry a stamp (`notRule "FR-009" "<stamp>" "why"`), so
  editing a scope limit is drift (TRK0105) instead of passing silently.
- Generated pages (`RULES.md`, `SPEC-CHECK.md`) compare equal on a Windows
  checkout that turned their line endings into CRLF.
- The pull request comment's "Rule cards" fold shows the cards, and the
  problems found, even when the model breaks a rule (core #130); it used to
  be empty then.
- A rule the model breaks gets a card that says so, with examples of the
  break, instead of listing the break as allowed (core #131).
- Core pin 6204e30.

- A daily drift watch: `/speckit.tribrach.ci` also writes
  `tribrach-watch.yml`, which runs on every push to `main` and once a day
  (minute from the repository's name). Core's `actions/regression-watch`
  keeps one issue per rule weaker than the committed baseline and closes it
  when the rule recovers; the every-path check runs too. No model runs.
  `baseline` writes each feature's `tribrach/EVIDENCE.json` (TRK0801-0802).
- The every-path check for any language: `guards` reads core's
  `tribrach.calls.v1` call graphs (TRK0701-0705, core's conformance cases);
  `paths` runs it per detected language (Go through `tribrach-vet`);
  `languages` lists what was detected. The generated workflow gains an
  `every-path` job, so Go projects get `tribrach-vet` in CI.
- `tribrach-config.yml` (scaffolded on install) picks languages, turns the
  check off and skips folders.
- Installs also leave out `docs/` and the community files.
- Rust: `paths` runs `tribrach-rust calls` (pinned) and checks its call
  graph; the example gains a Rust crate with a CI negative.
- The `every-path` job is now one step, `tribrach-dev/tribrach-speckit/paths`:
  a composite action that installs the pinned Go and Rust checkers for the
  detected languages, caches them, and doesn't need `.specify/` committed.
  `tribrach_spec.py pins` prints the pins.
- An exemption that excuses nothing is a warning in every language (Go
  through `tribrach-vet -unused-exemptions`), never a failure.
- A missing checker for an annotated language fails in CI (TRK0706) and is a
  note locally; generated call graphs go to a temporary folder.
- README: installing only copies files; the extension takes effect in the
  pull request that commits them.

- Wrapped requirements: a requirement runs on over its continuation lines
  (core `Tribrach.Spec`, conformance case `wrapped`), so editing the second
  line of a wrapped requirement is drift. Stamps of one-line requirements
  don't change.
  **One-time re-stamp:** a rule written before this release holds the stamp
  of a wrapped requirement's first line only, so `check` reports it once as
  TRK0101 with a re-stamp hint (`restamp: true` in JSON). Check the rule
  also covers the later lines, then record the new stamp.
- Windows: commands run the script with the Python Spec Kit found for the
  machine instead of a hard-coded `python3` (the Microsoft Store alias).
- `feature` finds the feature without a feature branch (a named folder,
  `SPECIFY_FEATURE_DIRECTORY`, `.specify/feature.json`, the branch, or the
  only feature; TRK0104 asks which); the rules command uses it. The script
  finds the project from any subfolder.
- The rules command's proof recipe works for operations that ignore part of
  the state (`simp only [step]` before the split).
- Core pin cea57f7: `guards` also reports `unbound-public` (TRK0707): in a
  file holding a linked function, a public function must be linked or
  exempt, since only linked functions are replayed.
- Generated files are written with LF, and scaffolded projects get a
  `.gitattributes`; `check` also fails on a stale `RULES.md` or
  `SPEC-CHECK.md`.

## 0.1.0 (2026-12-06)

- `/speckit.tribrach.rules`: proved Lean rules from a spec's requirements
  and acceptance scenarios; contradictions, open cases and open questions
  raised to the user.
- Spec-to-rule drift stamps: each rule records its requirements' ids and
  text stamps; a `post_tool_use` hook reports drift after every agent edit,
  in any language, and compares Go and Swift link stamps.
- `/speckit.tribrach.check` (mandatory after implement) and an optional
  `after_plan` hook for the rules command.
- A GitHub Action and `/speckit.tribrach.ci`: a card per requirement as a
  sticky pull request comment, with annotations, through core's
  `actions/pr-check`.
- A second pull request comment when `spec.md` changes: each requirement
  added, changed or removed, with before and after text and what its rules
  record; not blocking unless `spec-changes: fail`. `fail-on` now defaults
  to `refuted` only, so a spec edit doesn't block a pull request by default.
- Requirement ids may carry a lower-case suffix (`FR-010c`), as Spec Kit
  specs use for requirements inserted between numbered ones.
- Every path applies the rule: the example guards the function that
  reads every catalogue entry (`//tribrach:guard`), so a new path that
  forgets the trust check fails `tribrach-vet` with `TRG1201`; exempt
  paths are listed by `tribrach-go exemptions`.
- Example: an extension catalogue's trust rules (pinned downloads, checksum
  before trust, fail closed on unreadable provenance), with drift and
  contradiction as negative cases and a Go link.
