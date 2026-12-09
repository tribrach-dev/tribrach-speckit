#!/usr/bin/env bash
# The extension's ticket gate on the retry example, in a scratch git repository:
# the 527 edit with no ticket fails (TR0724); the same edit recorded for
# gh:#42 passes.
set -euo pipefail
src=$(pwd)
script="$src/scripts/tribrach_spec.py"
p="${RUNNER_TEMP:-$(mktemp -d)}/tickets-case"
rm -rf "$p"; mkdir -p "$p"
(cd examples/retry-policy && tar cf - --exclude=.lake .) | tar xf - -C "$p"
cd "$p"
feat=specs/001-retry-policy
git init -q && git add -A && git -c user.name=ci -c user.email=ci@example.invalid commit -qm base
cp "$feat/spec.edited.md" "$feat/spec.md"
if python3 "$script" tickets "$feat" --base HEAD --require-ticket 2> gate.err; then
  echo "the 527 edit with no ticket must fail the ticket gate"; exit 1
fi
grep -q '^TR0724 FR-002 unauthorised' gate.err || { echo "expected TR0724 for FR-002, got:"; cat gate.err; exit 1; }
sed -i 's/| args => RetryPolicy.setup.main args/| args => RetryPolicy.ticketed.main args/' "$feat/tribrach/Main.lean"
python3 "$script" tickets "$feat" --base HEAD --require-ticket
echo "ticket gate: unticketed edit fails, ticketed edit passes"
