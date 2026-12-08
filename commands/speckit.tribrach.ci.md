---
description: "Write GitHub workflows: a card per requirement on each pull request, and a daily drift watch on main"
scripts:
  py: scripts/tribrach_spec.py workflow
---

# Rule cards on pull requests

Write `.github/workflows/tribrach-spec.yml`, which runs the Tribrach spec
check for every feature that has a `tribrach/` project on each pull request,
`.github/workflows/tribrach-watch.yml`, which watches `main` on every push
and once a day, and `.github/workflows/tribrach-converse.yml`, which answers
`/tribrach` commands in pull request comments.

## User Input

$ARGUMENTS

## Steps

1. Run `{SCRIPT}` from the repository root. Pass `--force` only if the user
   asked to rewrite an existing workflow.

   Python: the command in step 1 starts with the Python Spec Kit found on
   this machine. Use that same interpreter wherever a step below says `PY`
   (`python3` on macOS and Linux; on Windows usually `py -3` or `python`,
   never the Microsoft Store `python3` alias, which only prints an install
   hint).

2. Tell the user what the workflow does on each pull request:
   - one comment per feature, kept up to date: a card per requirement with
     the rules that state it, their examples and review status, and the
     situations no rule covers ("what the spec doesn't say");
   - a failing check when a requirement was edited without reading its rule
     again, or a rule lost evidence (the comment names the stamp to record);
   - annotations on the line of each stale stamp, in Lean, Go or Swift;
   - a "Which wins?" card when two rules can't both hold or a requirement
     declared not a rule changed: lettered options, answered by someone with
     write access with `/tribrach choose X` (the conversation workflow
     records it); the check stays red until the follow-up is pushed;
   - an `every-path` job: for the languages found in the project (or listed
     in `.specify/extensions/tribrach/tribrach-config.yml`), every function
     that reads data marked `tribrach:guard X` must reach the check linked
     to `X`. Go is checked by `tribrach-vet` and Rust by `tribrach-rust`,
     which the job installs at pinned versions.
3. Tell the user what the watch does: on every push to `main` and daily,
   each feature's evidence is compared with its committed baseline
   (`tribrach/EVIDENCE.json`), and one issue is kept per rule that got
   weaker or refuted, closed when it recovers; the every-path check runs
   too. It never calls a model. If the script printed TRK0801 for a
   feature, offer to run `PY .specify/extensions/tribrach/scripts/tribrach_spec.py baseline` (it needs
   `lake`) and commit the `EVIDENCE.json` files it writes.
4. Tell the user what they need to do: commit both workflows, and make sure
   they may run with `pull-requests: write` and `issues: write` (the
   workflows ask for them; organizations that restrict the token need to
   allow them). Nothing
   else is needed: the workflow installs Lean itself.
