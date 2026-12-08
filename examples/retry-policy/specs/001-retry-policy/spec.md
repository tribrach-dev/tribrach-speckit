# Feature Specification: Retry policy for an HTTP client

**Feature Branch**: `001-retry-policy`
**Status**: Draft

## User Scenarios & Testing *(mandatory)*

### User Story 1 - A request survives a gateway hiccup (Priority: P1)

A caller sends a request through an edge proxy. When the proxy answers
with a transient gateway error, the client retries before giving up.

**Acceptance Scenarios**:

1. **Given** a request that failed with 502, **When** the client handles the answer, **Then** it retries the request.
2. **Given** a request that failed with an invalid origin certificate (526), **When** the client handles the answer, **Then** it reports the failure without retrying.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The client MUST return a 200 answer to the caller as a success.
- **FR-002**: The client MUST retry a request that failed with 502, 503 or
  520 to 524, at most twice.
- **FR-003**: The client MUST NOT retry a request that failed with an invalid
  origin certificate (526): it is not transient.
- **FR-004**: The client MUST report a failure to the caller once it will not
  retry the request.
- **FR-009**: No per-host tuning of the retry count is part of this feature.

### Success Criteria

- **SC-001**: A retried request is sent again within one second.
