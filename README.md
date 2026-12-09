# Tribrach for Spec Kit

A [Spec Kit](https://github.com/github/spec-kit) extension that turns a
feature spec's acceptance criteria into rules in Lean, proves them, and
keeps them honest as the spec and the code change.

> Status: pre-alpha (0.1.0). Formats come from
> [Tribrach](https://github.com/tribrach-dev/tribrach) core and may change.

## What it does

- **Rules from the spec.** `/speckit.tribrach.rules` writes a small model
  of the feature and one rule per requirement (`FR-001`, `FR-010c`) or acceptance
  scenario (`US1-AS2`), proves the model keeps its invariant, and checks
  every rule over every situation reachable in a few steps.
- **Questions, not guesses.** Two requirements that no outcome can satisfy
  together come back as a question: which wins? So do the situations no
  requirement covers ("what the spec doesn't say") and any
  `[NEEDS CLARIFICATION]` left in the text.
- **Drift, always on.** Each rule records the id of each requirement it
  states and a stamp of its text. After every tool use of the coding agent,
  a hook compares the stamps with the spec (no build, any language) and
  tells the agent once when a requirement changed since its rule was
  written. A model check that runs only when someone remembers to ask
  misses drift made during an unrelated edit; this one doesn't wait to be
  asked.
- **Linked code.** Where the feature has Go or Swift code annotated with
  `//tribrach:link` ([tribrach-go](https://github.com/tribrach-dev/tribrach-go),
  [tribrach-swift](https://github.com/tribrach-dev/tribrach-swift)), the
  hook and the check compare its stamps with the Lean side too.
- **A card per requirement on pull requests.** The GitHub Action keeps one
  comment per feature up to date: each requirement, the rules that state
  it, their examples and review status. It fails the check when a
  requirement was edited without its rule (naming the stamp to record) or
  a rule lost evidence, and annotates the stale line.

## Install

```bash
specify extension add tribrach --from https://github.com/tribrach-dev/tribrach-speckit/archive/refs/tags/v0.2.0.zip
```

or, from a clone, `specify extension add --dev path/to/tribrach-speckit`.
It needs Python 3 (as Spec Kit does) and, to build rules,
[elan](https://github.com/leanprover/elan): the first build downloads Lean
and Tribrach.

Installing only copies files into `.specify/`; nothing runs on GitHub yet.
The extension takes effect through a pull request: commit `.specify/` and
the workflow `/speckit.tribrach.ci` writes, and that first pull request is
where the cards and the every-path check run for the first time. Nothing
opens that pull request for you.

## Daily drift watch

Pull requests are checked as they come, at no model cost, so drift that
arrives through a pull request is caught there. The second workflow,
`tribrach-watch.yml`, covers the rest: a push straight to `main`, a core or
Lean toolchain bump, a spec edited in the browser. It runs on every push to
`main` and once a day (06:xx UTC, the minute taken from the repository's
name so projects don't all run at once), plus on demand.

For each feature with a committed baseline it runs core's
[`actions/regression-watch`](https://github.com/tribrach-dev/tribrach/tree/main/actions/regression-watch):
the evidence on `main` is compared with `tribrach/EVIDENCE.json`, one issue
(label `tribrach-drift`) is kept per rule that got weaker or refuted, with
the shortest failing case and the fix, and it is closed once the rule is
back. It also runs the every-path check. No step calls a model; a person or
an agent picks up an issue only when one opens.

```bash
python3 .specify/extensions/tribrach/scripts/tribrach_spec.py baseline   # every feature
git add specs/*/tribrach/EVIDENCE.json
```

Record a new baseline when a release or a reviewed change makes the current
evidence the one to keep. GitHub may delay scheduled runs, and turns them
off in a public repository after 60 days without activity.

## Commands and hooks

| Command | When | What |
| --- | --- | --- |
| `speckit.tribrach.rules` | after `plan` (optional hook), or any time | Model, rules with requirement stamps, proof, conflict check, questions for the user |
| `speckit.tribrach.check` | after `implement` (mandatory hook) | Drift, proofs, `cards --spec --require-current`, conflicts, linked Go/Swift code, the every-path check |
| `speckit.tribrach.drift` | after every agent tool use (`post_tool_use` event) | Requirements edited since their rule; stale code links. Silent when nothing is wrong or nothing changed |
| `speckit.tribrach.ci` | once | Writes `.github/workflows/tribrach-spec.yml` (pull requests) and `tribrach-watch.yml` (main, daily) |

Each feature's rules live next to its spec:

```
specs/001-feature/
  spec.md
  tribrach/            Lean project (lakefile pins a Tribrach commit)
    Feature.lean       model, proof, rules with `req "FR-001" "<stamp>"`
    Main.lean          `lake exe cards …`, `lake exe cards conflicts`
    Report.lean        evidence report the pull request check compares
    RULES.md           the rule cards
    SPEC-CHECK.md      a card per requirement
```

The script behind the commands runs on its own too:

```bash
python3 .specify/extensions/tribrach/scripts/tribrach_spec.py requirements specs/001-feature/spec.md
python3 .specify/extensions/tribrach/scripts/tribrach_spec.py drift
python3 .specify/extensions/tribrach/scripts/tribrach_spec.py check
python3 .specify/extensions/tribrach/scripts/tribrach_spec.py languages
python3 .specify/extensions/tribrach/scripts/tribrach_spec.py paths
python3 .specify/extensions/tribrach/scripts/tribrach_spec.py guards calls.json
```

| Code | Meaning |
| --- | --- |
| TRK0101 | A requirement changed since the rule recording it was written (or, once after 0.2.0, a wrapped requirement's rule holds its first-line stamp: re-stamp it) |
| TRK0102 | A rule records a requirement the spec no longer has |
| TRK0103 | Two requirements share an id |
| TRK0104 | No feature branch or feature.json, and more than one feature: name the folder |
| TRK0105 | A requirement declared not a rule changed since its entry was written |
| TRK0201 | A linked Go/Swift function has no readable manifest above it |
| TRK0202 | A linked function names a Lean definition the manifest doesn't link |
| TRK0203 | The Lean definition changed since the function was checked against it |
| TRK0301 | No spec.md to scaffold from |
| TRK0401 | `lake` isn't installed |
| TRK0402 | The ticket gate can't run because the feature's rules don't build |
| TRK0403 | The feature's `cards` has no ticket gate (core before e087f33): update the core pin |
| TRK0501 | The action's feature has no spec.md or tribrach/ project |
| TRK0601 | git has no base commit to read spec.md from (check out with `fetch-depth: 0`) |
| TRK0602 | With `spec-changes: fail`, a spec change needs a look |
| TRK0701 | A path reads guarded data without reaching the function linked to its rule |
| TRK0702 | A guard names a rule no function links |
| TRK0703 | An exemption on a function that reads nothing guarded (warning) |
| TRK0704 | An unguarded path has calls the extractor couldn't follow (shown, not blocking) |
| TRK0705 | A call graph has a malformed annotation or a repeated function id |
| TRK0706 | Annotated code whose checker (`tribrach-vet`, `tribrach-rust`) isn't installed (CI); a note locally |
| TRK0707 | A public function next to a linked one is neither linked nor exempt |
| TRK0801 | A feature has no evidence baseline, so the daily watch skips it (`tribrach_spec.py baseline`) |
| TRK0802 | A feature's rules don't build, so `baseline` has nothing to record |
| TRK0901 | `choices` can't read the pull request's comments (pass `--pr N` with gh signed in, or `--comments FILE`) |
| TRK0902 | A "Which wins?" card is open on the pull request |

Core's diagnostics (`TR0720`-`TR0723` for the spec check) come from
`lake exe cards`.

## Pull requests

`/speckit.tribrach.ci` writes a workflow that finds every feature with a
`tribrach/` project and runs this repository's action for each:

```yaml
- uses: actions/checkout@v4
  with:
    fetch-depth: 0
- uses: tribrach-dev/tribrach-speckit@v0.2.0
  with:
    feature: specs/001-feature
```

The action runs core's [`actions/pr-check`](https://github.com/tribrach-dev/tribrach/tree/main/actions/pr-check)
on the feature's project (evidence report on the pull request and on its
base, compared), adds the cards page to its comment, and annotates drift.
The repository needs nothing else: the job installs Lean, and only needs
`pull-requests: write` for the comment.

When a pull request changes `spec.md`, a second comment lists each
requirement it added, changed or removed, with the before and after text
and what its rules record now:

| Listed as | Meaning |
| --- | --- |
| Changed; its rule was written from the old text | the rule may still be right: if the meaning is the same, record the new stamp (the comment gives it); if not, change the rule and its proof |
| Removed; a rule still states it | the rule should go, or the requirement come back |
| New; no rule states it yet | `/speckit.tribrach.rules` writes one, or declare it not a rule |
| Changed; no rule states it | the same, for an edited requirement |
| Changed; its rule was read again | fine: the rule records the new text |
| New, with a rule / Added or changed; declared not a rule / Removed, with its rule | fine |

Nothing blocks by default: `fail-on` defaults to `refuted` (a rule the
evidence now refutes), and the spec changes comment only informs. Set
`spec-changes: fail` to fail when one of the first four needs a look, and
add `weaker` to `fail-on` to fail when evidence gets weaker, such as a
requirement edited without its rule being read again.

### Which wins?

Some findings only a person can settle: two rules that can't both hold in
some situation (the conflict check), or a requirement declared not a rule
whose text changed (a scope limit such as "no preset is part of this
feature" flipped to "a preset is"). The comment then carries a card with
lettered options, derived from the finding alone (no model writes them):

| Finding | Options |
| --- | --- |
| This pull request edited one side of a conflict | A keep the other (revert the edit), B the edited requirement wins (change the other, its rule and the code), C narrow the edited one, D discuss first |
| A conflict between requirements this pull request didn't edit | either one wins, or discuss |
| A not-a-rule requirement changed | intended (record the new text), not intended (revert), it's behaviour now (write a rule) |

Someone with write access replies `/tribrach choose A` (add the card's
number when there are several), and the conversation workflow
(`tribrach-converse.yml`, written by `/speckit.tribrach.ci`) acknowledges it
with a choice record. `tribrach_spec.py choices specs/<feature> --pr <N>`
writes it into the spec's `## Clarifications`, the place Spec Kit keeps
decisions, with who chose, when, the comment and the stamps, and restamps
an "intended" not-a-rule entry itself. The check stays red (TRK0902) until
the follow-up the choice names is pushed and the finding is gone.

### Spec changes need a ticket

Spec changes enter through a work item: a triaged issue or a new feature.
So whether an edit to a requirement was meant is a lookup, not a guess. The
rule that states the requirement records the ticket and the text it
replaced, in the repository, so every run gives the same answer offline:

```lean
req "FR-002" "<new stamp>" (was := "<old stamp>") (ticket := "gh:#42")
```

A ticket is `scheme:id` for any tracker (`gh:#42`, `jira:PAY-8`,
`linear:ENG-4`, a link). The action runs core's ticket gate on every
requirement the pull request changed: an edit no ticket asked for is
`TR0724`, a ticketed edit with no `was` is `TR0725`, one made against text
the base no longer has is `TR0726`, and a ticket that changed one side of a
rule conflict without covering the other is `TR0727` (the "Which wins?" card
stays open). It warns by default; set `tickets: require` to block. Locally:
`tribrach_spec.py tickets specs/<feature> --base main --require-ticket`.

The retry example shows the same edit both ways: FR-002 widened to 527 with
no ticket fails (`TR0724`); recorded for `gh:#42` it passes the gate, and
the conflict with FR-003 still asks which wins. Same edit; whether it's
right depends on the ticket.

Not-a-rule entries record the stamp of their text, `notRule "FR-009"
"<stamp>" "why"`, so editing one is drift too (TRK0105). Entries written as
`("FR-009", "why")` still work, unstamped.

Reviews of rule cards without Lean
go in `tribrach/rules.reviews.json` (`tribrach.rule-reviews.v1`); the cards
then show who approved each rule and which approvals went stale.

## How drift is detected

Spec Kit specs number their requirements (`- **FR-001**: System MUST …`)
and acceptance scenarios (`1. **Given** …` under `### User Story 1`). The
stamp of a requirement is FNV-1a 64 over its text with whitespace runs
made one space, so re-wrapping keeps it and changing a word doesn't. The
reader and the stamp are core's (`Tribrach.Spec`); this extension's Python
follows core's conformance cases exactly, so the hook, `lake exe cards
--spec` and the pull request check always agree.

## One rule, every path, in any language

A rule is often applied by one shared check, and the bug is a path that
reads the data without it: a second endpoint, a search route, a stream.
Mark the function that returns the governed data, the check, and any path
that may skip it on purpose:

```go
//tribrach:guard CatalogTrust.trusted
func (c *Catalog) Entries() []Entry { ... }

//tribrach:link CatalogTrust.trusted
func Trusted(e Entry) bool { ... }

//tribrach:exempt CatalogTrust.trusted
func (c *Catalog) Count() int { ... }
```

Every function that calls a guarded one must reach the linked check
through its static calls, be a guarded wrapper itself, or be exempt.
`paths` runs the check for each language in the project. Languages come
from the files their projects keep at the root (`go.mod`, `package.json`
with TypeScript or `tsconfig.json`, `pyproject.toml`, `Cargo.toml`,
`Package.swift`), or from `.specify/extensions/tribrach/tribrach-config.yml`:

```yaml
languages: auto        # or [go, typescript]
guards: on             # off skips the check
skip: [legacy/]
```

| Language | Checked by | Status |
| --- | --- | --- |
| Go | `tribrach-vet` (TRG1201-1203), whole program | Available |
| Rust | `tribrach-rust calls` writes core's `tribrach.calls.v1` call graph, then `guards` (TRK0701-0705) | Available |
| TypeScript, Python, Swift | an extractor writing `tribrach.calls.v1`, then `guards` | Coming; until then `paths` notes annotated code it can't check yet |

Python writes the same annotations after `#`. An exemption that excuses
nothing is a warning in every language, never a failure.

In CI, the `every-path` job `/speckit.tribrach.ci` writes is one step:

```yaml
- uses: actions/checkout@v4
- uses: tribrach-dev/tribrach-speckit/paths@v0.2.0
```

The [paths action](paths/action.yml) finds the languages, installs only the
checkers they need at the commits this release pins (`tribrach_spec.py
pins`), caches them by that commit, and runs `paths`. It carries its own
copy of the script, so it works whether or not `.specify/` is committed.
A language with annotations whose checker is missing fails in CI
(TRK0706) and is a note locally.

## Example: an extension catalogue's trust rules

[examples/catalog-trust](examples/catalog-trust) models installing an
extension from a catalogue: a download must be pinned to a release tag,
an archive is trusted only after its checksum matched, and an entry whose
provenance can't be read is refused (fail closed). The model is proved;
nine requirements and scenarios are rules, one speed target is declared not
a rule. Negative cases: a loosened requirement (drift), a requirement that
contradicts checksum-first (conflict), four seeded bugs, a Go function
whose stamp went stale, and in both Go and Rust a path that reads the
catalogue without the trust check. The search also answers a question the spec leaves
open. See its README.

[examples/retry-policy](examples/retry-policy) is the "Which wins?" demo: an
HTTP client's retry policy where widening FR-002 to "520 to 527" makes its
rule retry an invalid certificate (526), which FR-003 forbids and FR-004
reports, and where flipping FR-009, a scope limit declared not a rule,
asks whether the change is meant. Its `check.sh` builds the cards, records
an answer in the spec's Clarifications, and checks the spec is current
after.

## License

Apache-2.0. Contributions are signed off under the DCO (see
[CONTRIBUTING.md](CONTRIBUTING.md)).
