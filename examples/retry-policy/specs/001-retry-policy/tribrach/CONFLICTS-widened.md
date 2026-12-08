# Rule conflicts: FR-002 widened to 527

Generated from the rules by `Tribrach.Conflicts`. Don't edit by hand: CI fails if it is out of date.

Checked every pair of the 5 rules in 184 situations (every state reachable in up to 4 actions, times every action), against 26 possible outcomes.

**2 conflicts.**

## Transient errors are retried vs A bad certificate is final

- **Transient errors are retried:** A request that failed with a transient gateway error is retried, at most twice.
- **A bad certificate is final:** A request that failed with an invalid origin certificate (526) is never retried.

**Where they clash:** a new request reaches waiting, 0 retries. Then `answer` 526: both rules apply, and no outcome satisfies both.

## Transient errors are retried vs A failure is reported

- **Transient errors are retried:** A request that failed with a transient gateway error is retried, at most twice.
- **A failure is reported:** A failure the client won't retry is reported to the caller.

**Where they clash:** a new request reaches waiting, 0 retries. Then `answer` 526: both rules apply, and no outcome satisfies both.
