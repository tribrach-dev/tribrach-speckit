---
description: "Write proved Lean rules from the spec's requirements and acceptance scenarios, and raise contradictions and open cases as questions"
scripts:
  py: scripts/tribrach_spec.py feature
---

# Rules from the spec

Turn the feature's acceptance criteria into rules in Lean, prove what can
be proved, check the rest over every reachable situation, and bring back
to the user what the spec doesn't decide. Uses
[Tribrach](https://github.com/tribrach-dev/tribrach): `Tribrach.Cards`,
`Tribrach.Conflicts` and `Tribrach.Spec`.

## User Input

$ARGUMENTS

Consider the user input before proceeding (it may name the feature or the
requirements to start with).

## Steps

1. Run `{SCRIPT}` from the repository root and read `FEATURE_DIR` and
   `FEATURE_SPEC` from its JSON. Every path below is relative to
   `FEATURE_DIR`. It needs no feature branch: it takes a feature folder
   if you add one (for example `specs/001-feature`, when the user named the
   feature), else `SPECIFY_FEATURE_DIRECTORY`, `.specify/feature.json`, the
   branch, or the only feature there is. If it prints TRK0104, ask the user
   which of the listed features to use and run it again with that folder.

Python: the command in step 1 starts with the Python Spec Kit found on this
machine. Use that same interpreter wherever a step below says `PY`
(`python3` on macOS and Linux; on Windows usually `py -3` or `python`,
never the Microsoft Store `python3` alias, which only prints an install
hint).

2. List the requirements and their stamps:

   ```bash
   PY .specify/extensions/tribrach/scripts/tribrach_spec.py requirements "$FEATURE_SPEC"
   ```

   Each line is `req "ID" "STAMP"` and the text. Ids are the spec's own
   (`FR-001`, `SC-002`) and `USn-ASk` for acceptance scenario k of user
   story n. If two requirements share an id, stop and ask the user to fix
   the spec.

3. If `tribrach/` doesn't exist yet, scaffold it (a Lean project pinned to
   a Tribrach release, with the requirements and their stamps listed at the
   top of the rules file):

   ```bash
   PY .specify/extensions/tribrach/scripts/tribrach_spec.py scaffold "$FEATURE_DIR"
   ```

   It needs `lake` (install [elan](https://github.com/leanprover/elan) if
   it's missing; the first build downloads Lean and Tribrach).

4. Write the model in the rules file (`tribrach/<Name>.lean`), replacing
   the placeholder:
   - **State**: only what the requirements talk about, with small finite
     types (`Bool`, small enums, `Option`), so the search and the proof can
     cover every case.
   - **Operations**: the actions the user stories name.
   - **step**: what the feature does for each operation, as the spec
     describes it. Where the spec says something is refused, record that in
     the state (a `refused` flag) rather than doing nothing silently.
   - **safe**: what must always hold, from the MUST / MUST NOT requirements.
   Then prove `preserves` (every operation keeps `safe`) by cases.
   `decide` proves a goal only when nothing in it is a variable (otherwise
   Lean says "Expected type must not contain free variables"), so for each
   operation:
   - `intro o s h`, `obtain` the state's fields, then `cases o with` one
     arm per operation;
   - start the arm with `simp only [step]`, so the goal mentions only the
     fields the new state is built from (an operation that ignores some of
     the state, such as `| .choose p, _ => { preset := p }`, no longer
     mentions it);
   - split what is left (the operation's arguments and the fields still in
     the goal; an `Option` with `cases x with | none => … | some v => …`)
     and finish with `decide`. If the goal needs `h`, `revert h` first and
     split every field it mentions. An operation that leaves the state
     unchanged closes with `exact h`.
   The example's `preserves` (`examples/catalog-trust` in tribrach-speckit)
   follows this pattern. Never use `sorry` or `axiom`.

5. Write one rule per requirement or acceptance scenario that is about
   behaviour:
   - `name` and `plain`: one sentence a product owner can approve.
   - `applies` (state before, operation) and `holds` (before, operation,
     after).
   - `requirements := [req "FR-001" "STAMP"]` with the stamp from step 2.
     One rule may state several requirements (a requirement and the
     acceptance scenario that illustrates it).
   Requirements that can't be rules (speed targets, visuals, wording) go in
   `notRules` with why. Add plausible wrong versions of `step` as `bugs`:
   each shows what the rules catch.

6. Check, and fix the model or the rules until each passes:

   ```bash
   cd "$FEATURE_DIR/tribrach"
   lake build                                          # proofs
   lake exe cards                                      # every rule applies, can say no, and the model keeps it
   lake exe cards conflicts                            # no two rules contradict each other
   lake exe cards --spec ../spec.md --require-current  # every requirement stated or declared not a rule
   ```

   Commit `RULES.md` (`lake exe cards --write RULES.md`) and
   `SPEC-CHECK.md` (`lake exe cards --spec ../spec.md --write SPEC-CHECK.md`)
   so reviewers can read the rules without Lean.

7. Raise what the spec doesn't decide as questions to the user. Do not
   resolve them yourself, and do not edit the spec without their answer:
   - **Contradictions**: `lake exe cards conflicts` names two rules no
     outcome satisfies together and the shortest way to get there. Quote
     both requirements and ask which wins (or how they combine).
   - **Open cases**: the "What the spec doesn't say" section of the spec
     check lists situations no rule covers, with what the model currently
     does. Group them and ask whether a requirement should say what happens.
   - **Open questions**: requirements marked `[NEEDS CLARIFICATION]` are
     reported as unclear; ask them as they are written.
   - **Surprises**: add a `questions` entry (a "Did you know?" search) for
     anything the user might not expect, such as "can X happen after Y?",
     and report its answer.
   When the user answers, the spec changes first (through the clarify or
   specify step); then come back here, record the new stamps and check
   again.

8. If the feature has Go or Swift code that implements a decision in the
   model, link it: export the decision's Lean definition with
   `Tribrach.Export` and annotate the host function with
   `//tribrach:link <LeanName>` (see tribrach-go and tribrach-swift). Their
   checks then catch the code and the proved model parting ways.

   When a rule is about who may see or use some data (scopes, quarantine,
   redaction) and the code applies it through one shared predicate, also
   mark the function that returns the data `//tribrach:guard <LeanName>`.
   tribrach-vet then fails any path that reads the data without reaching
   the linked predicate (TRG1201): a second endpoint, a search route or an
   event stream that forgot it. A path that skips the rule on purpose is
   marked `//tribrach:exempt <LeanName>` with the reason in a comment, and
   `tribrach-go exemptions` lists them for review.

9. Report: how many requirements are rules, how many are declared not
   rules (with why), what was proved and what was checked by search, and
   the questions from step 7. Suggest `__SPECKIT_COMMAND_TRIBRACH_CI__` to
   put a card per requirement on every pull request.
