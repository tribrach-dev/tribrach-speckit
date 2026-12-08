# Example: which wins? A retry policy

A Spec Kit project with one feature,
[specs/001-retry-policy](specs/001-retry-policy/spec.md): when an HTTP
client retries a request that failed at an edge proxy.

| Requirement | Rule |
| --- | --- |
| FR-001 | **A 200 is a success** |
| FR-002, US1-AS1 | **Transient errors are retried**: 502, 503 or 520 to 524, at most twice |
| FR-003, US1-AS2 | **A bad certificate is final**: 526 is never retried |
| FR-004 | **A failure is reported** once the client won't retry |
| FR-009 | Not a rule: a scope limit (no per-host tuning of the retry count) |
| SC-001 | Not a rule: a speed target |

`tribrach/RetryPolicy.lean` holds the model (one request), the proof that a
retry is only scheduled after a transient error and never past the second,
the rules with their requirement stamps, and two seeded bugs.

## The two edits that need a person

- [spec.edited.md](specs/001-retry-policy/spec.edited.md) widens FR-002 to
  "520 to 527". Read again and stamped, its rule (`widened`) retries 526,
  which FR-003 forbids and FR-004 says to report: two conflicts, both first
  seen on a 526 ([CONFLICTS-widened.md](specs/001-retry-policy/tribrach/CONFLICTS-widened.md)).
  On a pull request the comment asks which wins: A keep FR-003 (revert the
  edit), B FR-002 wins (change FR-003, its rule and the code), C narrow
  FR-002 so 526 stays final, D discuss.
- [spec.scope.md](specs/001-retry-policy/spec.scope.md) flips FR-009 from
  "No per-host tuning … is part of this feature" to "A per-host tuning …
  is". No rule states FR-009, but its not-a-rule entry records the stamp of
  its text, so the spec check reports it changed and the card asks whether
  that is meant: intended, not intended (revert), or it's behaviour now
  (write a rule).

Someone with write access answers with `/tribrach choose A` (or `A 2` for
the second card), and `tribrach_spec.py choices specs/001-retry-policy
--pr N` writes the answer into the spec's Clarifications.

```bash
cd specs/001-retry-policy/tribrach
lake build && ./check.sh
```
