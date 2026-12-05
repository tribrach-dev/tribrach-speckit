# Spec check

Each requirement in `../spec.md` with the rules that state it. A rule records the stamp of the
text it was written from, so editing a requirement shows here until its rule is read again.

10 requirements: 9 current, 0 changed since their rule, 0 with no rule, 0 with an open question, 1 declared not a rule.

## US1-AS1

> **Given** an entry whose URL is pinned to a tag, **When** the user downloads it, **Then** the archive is downloaded.

Status: a rule states it, written from this text. Stamp `a3023466eea4d03b`.

Rule **A pinned entry downloads**: A pinned entry whose provenance can be read is downloaded.

| Before | Action | After |
| --- | --- | --- |
| pinned | `download` | pinned, downloaded |
| pinned, downloaded, checksum mismatch | `download` | pinned, downloaded, checksum mismatch |
| pinned, downloaded, checksum matched, refused | `download` | pinned, downloaded, checksum matched, refused |

## US1-AS2

> **Given** a downloaded archive whose checksum matched, **When** the user installs it, **Then** the extension is installed.

Status: a rule states it, written from this text. Stamp `b83204661f9712e3`.

Rule **A verified archive installs**: A downloaded archive whose checksum matched is installed.

| Before | Action | After |
| --- | --- | --- |
| pinned, downloaded, checksum matched | `install` | pinned, downloaded, checksum matched, installed |
| pinned, downloaded, checksum matched, installed | `install` | pinned, downloaded, checksum matched, installed |
| pinned, downloaded, checksum matched, refused | `install` | pinned, downloaded, checksum matched, installed, refused |

## US2-AS1

> **Given** an entry whose URL points at a branch or at "latest", **When** the user downloads it, **Then** the download is refused.

Status: a rule states it, written from this text. Stamp `5af834220140f5d6`.

Rule **Pinned downloads**: An archive whose URL isn't pinned to a release tag is never downloaded.

| Before | Action | After |
| --- | --- | --- |
| floating | `download` | floating, refused |
| floating, refused | `download` | floating, refused |

## US2-AS2

> **Given** a downloaded archive whose checksum did not match, **When** the user installs it, **Then** the install is refused.

Status: a rule states it, written from this text. Stamp `a244ab8c3966e060`.

Rule **A mismatch is refused**: An archive whose checksum didn't match is never installed.

| Before | Action | After |
| --- | --- | --- |
| pinned, downloaded, checksum mismatch | `install` | pinned, downloaded, checksum mismatch, refused |
| pinned, downloaded, checksum mismatch, refused | `install` | pinned, downloaded, checksum mismatch, refused |

## US2-AS3

> **Given** an entry whose provenance can't be read, **When** the user downloads or installs it, **Then** it is refused.

Status: a rule states it, written from this text. Stamp `b41e07b0fafa0fe3`.

Rule **Fail closed**: An entry whose provenance can't be read is never downloaded or installed.

| Before | Action | After |
| --- | --- | --- |
| pinned, provenance unreadable | `download` | pinned, provenance unreadable, refused |
| pinned, provenance unreadable, refused | `download` | pinned, provenance unreadable, refused |
| pinned, provenance unreadable, refused | `install` | pinned, provenance unreadable, refused |

## FR-001

> System MUST refuse to download an archive whose URL is not pinned to a release tag.

Status: a rule states it, written from this text. Stamp `e69d3f99423eea16`.

Rule **Pinned downloads**: An archive whose URL isn't pinned to a release tag is never downloaded.

| Before | Action | After |
| --- | --- | --- |
| floating | `download` | floating, refused |
| floating, refused | `download` | floating, refused |

## FR-002

> System MUST install an archive only after its checksum matched the catalogue's.

Status: a rule states it, written from this text. Stamp `bd7d948a6d169ed8`.

Rule **Checksum before trust**: An archive is installed only after its checksum matched.

| Before | Action | After |
| --- | --- | --- |
| nothing picked | `install` | nothing picked |
| pinned, provenance unreadable, refused | `install` | pinned, provenance unreadable, refused |
| pinned, downloaded, checksum matched, refused | `install` | pinned, downloaded, checksum matched, installed, refused |

## FR-003

> System MUST refuse to download or install an extension whose provenance can't be read (fail closed).

Status: a rule states it, written from this text. Stamp `5b45ae0a27443110`.

Rule **Fail closed**: An entry whose provenance can't be read is never downloaded or installed.

| Before | Action | After |
| --- | --- | --- |
| pinned, provenance unreadable | `download` | pinned, provenance unreadable, refused |
| pinned, provenance unreadable, refused | `download` | pinned, provenance unreadable, refused |
| pinned, provenance unreadable, refused | `install` | pinned, provenance unreadable, refused |

## FR-004

> System MUST NOT install an archive whose checksum did not match.

Status: a rule states it, written from this text. Stamp `9c34e93baf4485ec`.

Rule **A mismatch is refused**: An archive whose checksum didn't match is never installed.

| Before | Action | After |
| --- | --- | --- |
| pinned, downloaded, checksum mismatch | `install` | pinned, downloaded, checksum mismatch, refused |
| pinned, downloaded, checksum mismatch, refused | `install` | pinned, downloaded, checksum mismatch, refused |

## SC-001

> A pinned, verified extension installs in under 10 seconds.

Status: not a rule: a speed target, measured on a real install. Stamp `f5a3d3aa45936950`.

## What the spec doesn't say

26 of the 98 situations the search reached fall under no rule. For each, either a
requirement should say what happens, or the model's choice is fine and can stay unstated.

| Before | Action | The model does |
| --- | --- | --- |
| pinned | `verify` (matches) | pinned |
| pinned | `verify` (mismatch) | pinned |
| floating | `verify` (matches) | floating |
| floating | `verify` (mismatch) | floating |
| pinned, provenance unreadable | `verify` (matches) | pinned, provenance unreadable |
| pinned, provenance unreadable | `verify` (mismatch) | pinned, provenance unreadable |
| pinned, downloaded | `verify` (matches) | pinned, downloaded, checksum matched |
| pinned, downloaded | `verify` (mismatch) | pinned, downloaded, checksum mismatch |
| pinned, refused | `verify` (matches) | pinned, refused |
| pinned, refused | `verify` (mismatch) | pinned, refused |

and 16 more (`--json` lists them all).
