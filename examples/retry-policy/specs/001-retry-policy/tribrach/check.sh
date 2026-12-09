#!/usr/bin/env sh
# Run after `lake build`. Positive and negative cases for the "Which wins?"
# card (core's converse.py builds the decisions; this checks what it is fed):
#  - the committed pages match the rules and the spec, and nothing conflicts;
#  - ../spec.edited.md widens FR-002 to "520 to 527". Read again, its rule
#    (`widened`) conflicts with FR-003 and FR-004 on a 526: the conflict
#    check must find both, and the card must offer to revert the edit;
#  - ../spec.scope.md flips FR-009, a requirement declared not a rule: the
#    spec check must report it changed, the card must ask whether that is
#    meant, and recording "intended" must make the spec current again;
#  - the ticket gate on the same FR-002 edit: with no ticket it is
#    unauthorised (TR0724); for ticket gh:#42 (`ticketed`) the edit is let
#    through, but with the conflicts passed in, FR-003 and FR-004 are still
#    open for that ticket (TR0727).
set -eu
here=$(pwd)
cv="$here/.lake/packages/tribrach/actions/converse/converse.py"
script="$here/../../../../../scripts/tribrach_spec.py"
lake exe cards --check RULES.md
lake exe cards --spec ../spec.md --check SPEC-CHECK.md
lake exe cards --spec ../spec.md --require-current > /dev/null
lake exe cards conflicts --check CONFLICTS.md
lake exe cards conflicts widened --check CONFLICTS-widened.md --expect-conflict
if lake exe cards conflicts widened > /dev/null 2>&1; then
  echo "the widened FR-002 contradicts FR-003, so the conflict check must fail"; exit 1
fi
tmp=$(mktemp -d)
lake exe cards --spec ../spec.md --json > "$tmp/base.json"
lake exe cards conflicts widened --json > "$tmp/conflicts.json" || true
lake exe cards --widened --spec ../spec.edited.md --json > "$tmp/head.json" 2> /dev/null || true
python3 "$cv" decide "$tmp/conflicts.json" "$tmp/head.json" "$tmp/base.json" > "$tmp/decisions.json"
python3 - "$tmp/decisions.json" <<'PY'
import json, sys
ds = json.load(open(sys.argv[1]))["decisions"]
assert [d["id"] for d in ds] == ["conflict:FR-002+FR-003+US1-AS1+US1-AS2", "conflict:FR-002+FR-004+US1-AS1"], [d["id"] for d in ds]
a = ds[0]["options"][0]
assert (a["letter"], a["effect"], a["label"]) == ("A", "revert", "Keep FR-003: revert the edit to FR-002"), a
PY
# A requirement declared not a rule changes: a card, then "intended" records it.
if lake exe cards --spec ../spec.scope.md --require-current > /dev/null 2>&1; then
  echo "spec.scope.md changes FR-009, which is declared not a rule, so --require-current must fail"; exit 1
fi
lake exe cards --spec ../spec.scope.md --json > "$tmp/scope.json" || true
python3 "$cv" decide "" "$tmp/scope.json" "$tmp/base.json" > "$tmp/scope-decisions.json"
python3 - "$tmp/scope-decisions.json" "$tmp/comments.json" <<'PY'
import base64, gzip, json, sys
d = json.load(open(sys.argv[1]))["decisions"]
assert [x["id"] for x in d] == ["not-a-rule:FR-009"] and d[0]["requirements"][0]["was"].startswith("No per-host"), d
rec = {"format": "tribrach.choice.v1", "decision": {k: d[0][k] for k in ("id", "kind", "question", "requirements")},
       "option": d[0]["options"][0], "by": "octocat", "at": "2026-12-16T01:00:00Z",
       "comment": "https://github.com/example/retry/pull/1#issuecomment-1", "pr": 1}
block = "<!-- tribrach-choice:" + base64.b64encode(gzip.compress(json.dumps(rec).encode())).decode() + " -->"
json.dump([{"user": {"login": "github-actions[bot]"}, "body": "Recorded **A**.\n\n" + block}], open(sys.argv[2], "w"))
PY
mkdir -p "$tmp/p/.specify" "$tmp/p/specs/001-retry-policy/tribrach"
cp ../spec.scope.md "$tmp/p/specs/001-retry-policy/spec.md"
cp RetryPolicy.lean "$tmp/p/specs/001-retry-policy/tribrach/"
python3 "$script" choices "$tmp/p/specs/001-retry-policy" --root "$tmp/p" --comments "$tmp/comments.json"
grep -q "^## Clarifications" "$tmp/p/specs/001-retry-policy/spec.md" || { echo "the choice must be in the spec's Clarifications"; exit 1; }
grep -q 'notRule "FR-009" "6ecd149d92a0d2ea"' "$tmp/p/specs/001-retry-policy/tribrach/RetryPolicy.lean" || { echo "intended must restamp FR-009"; exit 1; }
python3 "$script" drift --root "$tmp/p" > /dev/null || { echo "after the choice, nothing drifts"; exit 1; }
# Same edit; whether it's right depends on the ticket. (The model doesn't
# retry 527 yet, so each run also reports that violation; only the gate's
# codes are checked here.)
lake exe cards --widened --spec ../spec.edited.md --base ../spec.md --require-ticket > /dev/null 2> "$tmp/gate.err" || true
grep -q '^TR0724 FR-002 unauthorised' "$tmp/gate.err" || { echo "an edit no ticket asked for must be unauthorised (TR0724)"; cat "$tmp/gate.err"; exit 1; }
lake exe cards --ticketed --spec ../spec.edited.md --base ../spec.md --require-ticket > /dev/null 2> "$tmp/gate.err" || true
if grep -q '^TR072' "$tmp/gate.err"; then echo "the edit for gh:#42 must pass the ticket gate"; cat "$tmp/gate.err"; exit 1; fi
lake exe cards --ticketed --spec ../spec.edited.md --base ../spec.md --require-ticket --conflicts "$tmp/conflicts.json" > /dev/null 2> "$tmp/gate.err" || true
for r in FR-003 FR-004; do
  grep -q "^TR0727 $r incomplete" "$tmp/gate.err" || { echo "gh:#42 leaves $r's conflict open, so the gate must say TR0727"; cat "$tmp/gate.err"; exit 1; }
done
echo "retry-policy: all checks passed"
