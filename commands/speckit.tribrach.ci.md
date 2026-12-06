---
description: "Write a GitHub workflow that puts a card per requirement on each pull request"
scripts:
  py: scripts/tribrach_spec.py workflow
---

# Rule cards on pull requests

Write `.github/workflows/tribrach-spec.yml`, which runs the Tribrach spec
check for every feature that has a `tribrach/` project.

## User Input

$ARGUMENTS

## Steps

1. Run `{SCRIPT}` from the repository root. Pass `--force` only if the user
   asked to rewrite an existing workflow.
2. Tell the user what the workflow does on each pull request:
   - one comment per feature, kept up to date: a card per requirement with
     the rules that state it, their examples and review status, and the
     situations no rule covers ("what the spec doesn't say");
   - a failing check when a requirement was edited without reading its rule
     again, or a rule lost evidence (the comment names the stamp to record);
   - annotations on the line of each stale stamp, in Lean, Go or Swift;
   - an `every-path` job: for the languages found in the project (or listed
     in `.specify/extensions/tribrach/tribrach-config.yml`), every function
     that reads data marked `tribrach:guard X` must reach the check linked
     to `X`. Go is checked by `tribrach-vet`, which the job installs.
3. Tell the user what they need to do: commit the workflow, and make sure
   pull requests may run it with `pull-requests: write` (the workflow asks
   for it; organizations that restrict the token need to allow it). Nothing
   else is needed: the workflow installs Lean itself.
