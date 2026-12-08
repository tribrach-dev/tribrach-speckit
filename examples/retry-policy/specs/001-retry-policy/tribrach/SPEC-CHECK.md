# Spec check

Each requirement in `../spec.md` with the rules that state it. A rule records the stamp of the
text it was written from, so editing a requirement shows here until its rule is read again.

8 requirements: 6 current, 0 changed since their rule, 0 with no rule, 0 with an open question, 2 declared not a rule.

## US1-AS1

> **Given** a request that failed with 502, **When** the client handles the answer, **Then** it retries the request.

Status: a rule states it, written from this text. Stamp `c9248f1854af2b2d`.

Rule **Transient errors are retried**: A request that failed with a transient gateway error is retried, at most twice.

| Before | Action | After |
| --- | --- | --- |
| waiting, 0 retries | `answer` 502 | retry scheduled, last answer 502, 0 retries |
| waiting, last answer 503, 1 retries | `answer` 520 | retry scheduled, last answer 520, 1 retries |
| waiting, last answer 524, 1 retries | `answer` 524 | retry scheduled, last answer 524, 1 retries |

## US1-AS2

> **Given** a request that failed with an invalid origin certificate (526), **When** the client handles the answer, **Then** it reports the failure without retrying.

Status: a rule states it, written from this text. Stamp `39c4b22ea4bd6d65`.

Rule **A bad certificate is final**: A request that failed with an invalid origin certificate (526) is never retried.

| Before | Action | After |
| --- | --- | --- |
| waiting, 0 retries | `answer` 526 | failure reported, last answer 526, 0 retries |
| waiting, last answer 524, 1 retries | `answer` 526 | failure reported, last answer 526, 1 retries |
| waiting, last answer 524, 2 retries | `answer` 526 | failure reported, last answer 526, 2 retries |

## FR-001

> The client MUST return a 200 answer to the caller as a success.

Status: a rule states it, written from this text. Stamp `67a8e06eaa28e7fc`.

Rule **A 200 is a success**: A 200 answer is returned to the caller as a success.

| Before | Action | After |
| --- | --- | --- |
| waiting, 0 retries | `answer` 200 | succeeded, last answer 200, 0 retries |
| waiting, last answer 524, 1 retries | `answer` 200 | succeeded, last answer 200, 1 retries |
| waiting, last answer 524, 2 retries | `answer` 200 | succeeded, last answer 200, 2 retries |

## FR-002

> The client MUST retry a request that failed with 502, 503 or 520 to 524, at most twice.

Status: a rule states it, written from this text. Stamp `6b86eba906ea76f9`.

Rule **Transient errors are retried**: A request that failed with a transient gateway error is retried, at most twice.

| Before | Action | After |
| --- | --- | --- |
| waiting, 0 retries | `answer` 502 | retry scheduled, last answer 502, 0 retries |
| waiting, last answer 503, 1 retries | `answer` 520 | retry scheduled, last answer 520, 1 retries |
| waiting, last answer 524, 1 retries | `answer` 524 | retry scheduled, last answer 524, 1 retries |

## FR-003

> The client MUST NOT retry a request that failed with an invalid origin certificate (526): it is not transient.

Status: a rule states it, written from this text. Stamp `1fc77df6980a7262`.

Rule **A bad certificate is final**: A request that failed with an invalid origin certificate (526) is never retried.

| Before | Action | After |
| --- | --- | --- |
| waiting, 0 retries | `answer` 526 | failure reported, last answer 526, 0 retries |
| waiting, last answer 524, 1 retries | `answer` 526 | failure reported, last answer 526, 1 retries |
| waiting, last answer 524, 2 retries | `answer` 526 | failure reported, last answer 526, 2 retries |

## FR-004

> The client MUST report a failure to the caller once it will not retry the request.

Status: a rule states it, written from this text. Stamp `0a481809702a4979`.

Rule **A failure is reported**: A failure the client won't retry is reported to the caller.

| Before | Action | After |
| --- | --- | --- |
| waiting, 0 retries | `answer` 526 | failure reported, last answer 526, 0 retries |
| waiting, last answer 503, 2 retries | `answer` 503 | failure reported, last answer 503, 2 retries |
| waiting, last answer 524, 2 retries | `answer` 527 | failure reported, last answer 527, 2 retries |

## FR-009

> No per-host tuning of the retry count is part of this feature.

Status: not a rule: a scope limit: what the feature leaves out. Stamp `261d2acc841244a4`.

## SC-001

> A retried request is sent again within one second.

Status: not a rule: a speed target, measured on a running client. Stamp `a3e81181112a9519`.

## What the spec doesn't say

113 of the 184 situations the search reached fall under no rule. For each, either a
requirement should say what happens, or the model's choice is fine and can stay unstated.

| Before | Action | The model does |
| --- | --- | --- |
| waiting, 0 retries | `retry` | waiting, 0 retries |
| succeeded, last answer 200, 0 retries | `answer` 200 | succeeded, last answer 200, 0 retries |
| succeeded, last answer 200, 0 retries | `answer` 502 | succeeded, last answer 200, 0 retries |
| succeeded, last answer 200, 0 retries | `answer` 503 | succeeded, last answer 200, 0 retries |
| succeeded, last answer 200, 0 retries | `answer` 520 | succeeded, last answer 200, 0 retries |
| succeeded, last answer 200, 0 retries | `answer` 524 | succeeded, last answer 200, 0 retries |
| succeeded, last answer 200, 0 retries | `answer` 526 | succeeded, last answer 200, 0 retries |
| succeeded, last answer 200, 0 retries | `answer` 527 | succeeded, last answer 200, 0 retries |
| succeeded, last answer 200, 0 retries | `retry` | succeeded, last answer 200, 0 retries |
| retry scheduled, last answer 502, 0 retries | `answer` 200 | retry scheduled, last answer 502, 0 retries |

and 103 more (`--json` lists them all).
