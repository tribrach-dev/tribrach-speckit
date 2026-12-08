---
description: "Check that every requirement's rule was written from its current text, the rules hold and don't conflict, and linked code matches"
scripts:
  py: scripts/tribrach_spec.py check
---

# Tribrach check

Run after implementation. Confirms that the spec, its proved rules and the
code that implements them still agree.

## User Input

$ARGUMENTS

## Steps

1. Run `{SCRIPT}` from the repository root (add a feature folder, such as
   `specs/001-feature`, to check one feature). For each feature with a
   `tribrach/` project it:
   - reports requirements edited since their rule was written (`TRK0101`),
     requirements declared not a rule whose text changed (`TRK0105`), and
     rules naming requirements the spec no longer has (`TRK0102`);
   - builds the Lean project, so every proof is checked again;
   - runs `lake exe cards --spec ../spec.md --require-current`: every
     requirement must be stated by a rule written from its current text, or
     declared not a rule with why; a rule broken by the model, one that
     never applies or one that never says no fails the build;
   - runs `lake exe cards conflicts`: no two rules may contradict each other;
   - checks the committed `RULES.md` and `SPEC-CHECK.md`, when present, are
     what the rules and the spec give today (`lake exe cards --check`), so
     reviewers never read a stale page;
   - compares Go and Swift stamps with the exported manifest;
   - runs the every-path check for each language in the project (`paths`):
     every function that reads data marked `tribrach:guard X` must reach the
     function linked to `X`. Go uses `tribrach-vet` and Rust
     `tribrach-rust` when installed; other languages use their extractor
     once one is available.
2. If it passes, say so in one line.
3. If it fails, do not edit stamps to make it pass. For each failure:
   - a drifted requirement: read the requirement's new text and its rule.
     If the rule no longer says what the requirement says, change the rule
     (and its proofs, and the code if needed). Then record the new stamp the
     message names. If the change looks unintended, ask the user.
   - an uncovered requirement: write its rule as `__SPECKIT_COMMAND_TRIBRACH_RULES__`
     describes, or declare it not a rule with why.
   - an unguarded path (TRG1201 or TRK0701): apply the shared check on that
     path. Mark it `tribrach:exempt X` only if the user confirms the path may
     skip the rule, and say why in a comment above it.
   - a conflict, a changed not-a-rule requirement (TRK0105) or an unclear
     requirement: don't pick yourself. On a pull request, the check posts a
     "Which wins?" card and someone with write access answers it with
     `/tribrach choose X`; run `PY .specify/extensions/tribrach/scripts/tribrach_spec.py
     choices specs/<feature> --pr <N>` to record the answer in the spec's
     Clarifications (it restamps an "intended" not-a-rule entry itself),
     then do the follow-up it prints (revert the edit, change the losing
     requirement, its rule and the code, or narrow the edited one). With no
     pull request, ask the user which wins, quoting both requirements.
   - a stale `RULES.md` or `SPEC-CHECK.md`: write it again with the command
     the message names (`lake exe cards --write RULES.md`, or `--spec
     ../spec.md --write SPEC-CHECK.md`) and commit it.
   - linked code drift: check the code against the changed Lean definition,
     run its tests and vectors, then re-stamp with the instrument
     (`tribrach-go stamp`, or the Swift plugin).
4. Report what you changed and what is waiting on the user.
