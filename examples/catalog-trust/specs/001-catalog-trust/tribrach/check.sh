#!/usr/bin/env sh
# Run after `lake build`. Positive and negative cases:
#  - the committed pages match the rules and the spec;
#  - every requirement in ../spec.md is current or declared not a rule;
#  - ../spec.edited.md loosens FR-002 without its rule: the spec check and
#    the evidence diff must fail, naming the stamp to record;
#  - the rules for ../spec.md don't conflict; ../spec.optional-checksum.md
#    adds FR-005, which contradicts FR-002: the conflict check must find it.
set -eu
lake exe cards --check RULES.md
lake exe cards --spec ../spec.md --check SPEC-CHECK.md
lake exe cards --spec ../spec.md --require-current > /dev/null
if lake exe cards --spec ../spec.edited.md --require-current > /dev/null 2>&1; then
  echo "spec.edited.md changes FR-002 after its rule was written, so --require-current must fail"; exit 1
fi
lake exe cards conflicts --check CONFLICTS.md
lake exe cards conflicts optional-checksum --check CONFLICTS-optional-checksum.md --expect-conflict
if lake exe cards conflicts optional-checksum > /dev/null 2>&1; then
  echo "FR-005 contradicts FR-002, so the conflict check must fail"; exit 1
fi
tmp=$(mktemp -d)
lake exe report --json > "$tmp/base.json"
TRIBRACH_SPEC=../spec.edited.md lake exe report --json > "$tmp/head.json"
if lake exe report diff "$tmp/base.json" "$tmp/head.json" --comment --fail-on weaker > "$tmp/diff.md" 2>&1; then
  echo "editing FR-002 without its rule must weaken the FR-002 claim"; exit 1
fi
grep -q 'record `req "FR-002" "127900560e42f945"`' "$tmp/diff.md" || { echo "the diff must name the stamp to record"; cat "$tmp/diff.md"; exit 1; }
echo "catalog-trust: all checks passed"
