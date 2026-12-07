# Changelog

## Unreleased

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
