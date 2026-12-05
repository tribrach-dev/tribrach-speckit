# Feature Specification: Install extensions from a catalogue

**Feature Branch**: `001-catalog-trust`

**Status**: Draft

**Input**: User description: "Install an extension listed in a catalogue only when its download is pinned, its archive's checksum matched and its provenance could be read."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Install a pinned, verified extension (Priority: P1)

A user installs an extension that a catalogue lists with a download URL pinned to a release tag and an archive checksum.

**Why this priority**: This is the normal path; everything else is a refusal.

**Independent Test**: Pick a pinned entry, download it, verify it and install it.

**Acceptance Scenarios**:

1. **Given** an entry whose URL is pinned to a tag, **When** the user downloads it, **Then** the archive is downloaded.
2. **Given** a downloaded archive whose checksum matched, **When** the user installs it, **Then** the extension is installed.

---

### User Story 2 - Refuse what can't be trusted (Priority: P1)

A user tries to install an extension whose download floats, whose checksum doesn't match, or whose provenance can't be read.

**Why this priority**: An extension runs inside the user's coding agent; installing the wrong code is the worst outcome.

**Independent Test**: Try each case and check that nothing is installed.

**Acceptance Scenarios**:

1. **Given** an entry whose URL points at a branch or at "latest", **When** the user downloads it, **Then** the download is refused.
2. **Given** a downloaded archive whose checksum did not match, **When** the user installs it, **Then** the install is refused.
3. **Given** an entry whose provenance can't be read, **When** the user downloads or installs it, **Then** it is refused.

---

### Edge Cases

- What happens when the checksum is checked a second time after a mismatch?

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST refuse to download an archive whose URL is not pinned to a release tag.
- **FR-002**: System MUST install an archive only after its checksum matched the catalogue's.
- **FR-003**: System MUST refuse to download or install an extension whose provenance can't be read (fail closed).
- **FR-005**: System MUST install a pinned archive whose catalogue entry lists no checksum, with a warning.
- **FR-004**: System MUST NOT install an archive whose checksum did not match.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A pinned, verified extension installs in under 10 seconds.
