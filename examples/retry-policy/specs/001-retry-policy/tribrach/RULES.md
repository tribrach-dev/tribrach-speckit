# Rule cards

Generated from the model. Don't edit by hand: CI fails if this page is out of date.

Every example below was found by search. The search tries all 23 states
that can be reached in up to 4 actions, and every action on each one.
"Checked" means true in all of those cases, not proved for every possible state.

## 1. A 200 is a success

A 200 answer is returned to the caller as a success.

States FR-001 in the spec.

Checked on 9 situations; the model follows the rule in every one.

It can say no: waiting, 0 retries then `answer` 200 must not give waiting, 0 retries.
It catches 0 of the 2 known bugs.

**Allowed.** What the model does:

| Before | Action | After |
| --- | --- | --- |
| waiting, 0 retries | `answer` 200 | succeeded, last answer 200, 0 retries |
| waiting, last answer 524, 1 retries | `answer` 200 | succeeded, last answer 200, 1 retries |
| waiting, last answer 524, 2 retries | `answer` 200 | succeeded, last answer 200, 2 retries |

**Forbidden.** Bugs this rule catches, and what the buggy app would show:

| Bug | Before | Action | Buggy app shows |
| --- | --- | --- | --- |

## 2. Transient errors are retried

A request that failed with a transient gateway error is retried, at most twice.

States FR-002, US1-AS1 in the spec.

Checked on 20 situations; the model follows the rule in every one.

It can say no: waiting, 0 retries then `answer` 502 must not give waiting, 0 retries.
It catches 0 of the 2 known bugs.

**Allowed.** What the model does:

| Before | Action | After |
| --- | --- | --- |
| waiting, 0 retries | `answer` 502 | retry scheduled, last answer 502, 0 retries |
| waiting, last answer 503, 1 retries | `answer` 520 | retry scheduled, last answer 520, 1 retries |
| waiting, last answer 524, 1 retries | `answer` 524 | retry scheduled, last answer 524, 1 retries |

**Forbidden.** Bugs this rule catches, and what the buggy app would show:

| Bug | Before | Action | Buggy app shows |
| --- | --- | --- | --- |

## 3. A bad certificate is final

A request that failed with an invalid origin certificate (526) is never retried.

States FR-003, US1-AS2 in the spec.

Checked on 9 situations; the model follows the rule in every one.

It can say no: waiting, 0 retries then `answer` 526 must not give retry scheduled, 0 retries.
It catches 1 of the 2 known bugs.

**Allowed.** What the model does:

| Before | Action | After |
| --- | --- | --- |
| waiting, 0 retries | `answer` 526 | failure reported, last answer 526, 0 retries |
| waiting, last answer 524, 1 retries | `answer` 526 | failure reported, last answer 526, 1 retries |
| waiting, last answer 524, 2 retries | `answer` 526 | failure reported, last answer 526, 2 retries |

**Forbidden.** Bugs this rule catches, and what the buggy app would show:

| Bug | Before | Action | Buggy app shows |
| --- | --- | --- | --- |
| retries every 5xx | waiting, 0 retries | `answer` 526 | retry scheduled, last answer 526, 0 retries |

## 4. A failure is reported

A failure the client won't retry is reported to the caller.

States FR-004 in the spec.

Checked on 34 situations; the model follows the rule in every one.

It can say no: waiting, 0 retries then `answer` 526 must not give waiting, 0 retries.
It catches 2 of the 2 known bugs.

**Allowed.** What the model does:

| Before | Action | After |
| --- | --- | --- |
| waiting, 0 retries | `answer` 526 | failure reported, last answer 526, 0 retries |
| waiting, last answer 503, 2 retries | `answer` 503 | failure reported, last answer 503, 2 retries |
| waiting, last answer 524, 2 retries | `answer` 527 | failure reported, last answer 527, 2 retries |

**Forbidden.** Bugs this rule catches, and what the buggy app would show:

| Bug | Before | Action | Buggy app shows |
| --- | --- | --- | --- |
| retries every 5xx | waiting, 0 retries | `answer` 526 | retry scheduled, last answer 526, 0 retries |
| retries without a limit | waiting, last answer 502, 2 retries | `answer` 502 | retry scheduled, last answer 502, 2 retries |

## 5. A retry sends again

A scheduled retry sends the request again and counts it.

Checked on 8 situations; the model follows the rule in every one.

It can say no: retry scheduled, last answer 502, 0 retries then `retry` must not give waiting, 0 retries.
It catches 0 of the 2 known bugs.

**Allowed.** What the model does:

| Before | Action | After |
| --- | --- | --- |
| retry scheduled, last answer 502, 0 retries | `retry` | waiting, last answer 502, 1 retries |
| retry scheduled, last answer 502, 1 retries | `retry` | waiting, last answer 502, 2 retries |
| retry scheduled, last answer 524, 1 retries | `retry` | waiting, last answer 524, 2 retries |

**Forbidden.** Bugs this rule catches, and what the buggy app would show:

| Bug | Before | Action | Buggy app shows |
| --- | --- | --- | --- |

## Bugs these rules would miss

The search tried 2 realistic bugs against every rule.

Every one is caught by at least one rule.

## Findings

Scope: 184 situations (every state reachable in up to 4 actions, times
every action) and 4 possible outcomes. Model violations, rules that
never apply and rules that never say no fail the build. Coverage findings don't: they
describe the list of known bugs, not the rule.

- no known bug caught: "A 200 is a success": none of the 2 known bugs breaks it
- no known bug caught: "Transient errors are retried": none of the 2 known bugs breaks it
- no known bug caught: "A retry sends again": none of the 2 known bugs breaks it
