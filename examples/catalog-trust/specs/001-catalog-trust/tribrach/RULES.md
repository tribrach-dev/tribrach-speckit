# Rule cards

Generated from the model. Don't edit by hand: CI fails if this page is out of date.

Every example below was found by search. The search tries all 14 states
that can be reached in up to 4 actions, and every action on each one.
"Checked" means true in all of those cases, not proved for every possible state.

## 1. Pinned downloads

An archive whose URL isn't pinned to a release tag is never downloaded.

States FR-001, US2-AS1 in the spec.

Checked on 2 situations; the model follows the rule in every one.

It can say no: floating then `download` must not give pinned, downloaded, installed, refused.
It catches 1 of the 4 known bugs.

**Allowed.** What the model does:

| Before | Action | After |
| --- | --- | --- |
| floating | `download` | floating, refused |
| floating, refused | `download` | floating, refused |

**Forbidden.** Bugs this rule catches, and what the buggy app would show:

| Bug | Before | Action | Buggy app shows |
| --- | --- | --- | --- |
| downloads from "latest" | floating | `download` | floating, downloaded |

## 2. A pinned entry downloads

A pinned entry whose provenance can be read is downloaded.

States US1-AS1 in the spec.

Checked on 9 situations; the model follows the rule in every one.

It can say no: pinned then `download` must not give pinned, installed, refused.
It catches 0 of the 4 known bugs.

**Allowed.** What the model does:

| Before | Action | After |
| --- | --- | --- |
| pinned | `download` | pinned, downloaded |
| pinned, downloaded, checksum mismatch | `download` | pinned, downloaded, checksum mismatch |
| pinned, downloaded, checksum matched, refused | `download` | pinned, downloaded, checksum matched, refused |

**Forbidden.** Bugs this rule catches, and what the buggy app would show:

| Bug | Before | Action | Buggy app shows |
| --- | --- | --- | --- |

## 3. Checksum before trust

An archive is installed only after its checksum matched.

States FR-002 in the spec.

Checked on 14 situations; the model follows the rule in every one.

It can say no: nothing picked then `install` must not give pinned, downloaded, installed, refused.
It catches 2 of the 4 known bugs.

**Allowed.** What the model does:

| Before | Action | After |
| --- | --- | --- |
| nothing picked | `install` | nothing picked |
| pinned, provenance unreadable, refused | `install` | pinned, provenance unreadable, refused |
| pinned, downloaded, checksum matched, refused | `install` | pinned, downloaded, checksum matched, installed, refused |

**Forbidden.** Bugs this rule catches, and what the buggy app would show:

| Bug | Before | Action | Buggy app shows |
| --- | --- | --- | --- |
| installs before verifying | pinned, downloaded | `install` | pinned, downloaded, installed |
| installs after a mismatch | pinned, downloaded, checksum mismatch | `install` | pinned, downloaded, checksum mismatch, installed |

## 4. A verified archive installs

A downloaded archive whose checksum matched is installed.

States US1-AS2 in the spec.

Checked on 3 situations; the model follows the rule in every one.

It can say no: pinned, downloaded, checksum matched then `install` must not give pinned, downloaded, refused.
It catches 0 of the 4 known bugs.

**Allowed.** What the model does:

| Before | Action | After |
| --- | --- | --- |
| pinned, downloaded, checksum matched | `install` | pinned, downloaded, checksum matched, installed |
| pinned, downloaded, checksum matched, installed | `install` | pinned, downloaded, checksum matched, installed |
| pinned, downloaded, checksum matched, refused | `install` | pinned, downloaded, checksum matched, installed, refused |

**Forbidden.** Bugs this rule catches, and what the buggy app would show:

| Bug | Before | Action | Buggy app shows |
| --- | --- | --- | --- |

## 5. Fail closed

An entry whose provenance can't be read is never downloaded or installed.

States FR-003, US2-AS3 in the spec.

Checked on 4 situations; the model follows the rule in every one.

It can say no: pinned, provenance unreadable then `download` must not give pinned, downloaded, installed, refused.
It catches 1 of the 4 known bugs.

**Allowed.** What the model does:

| Before | Action | After |
| --- | --- | --- |
| pinned, provenance unreadable | `download` | pinned, provenance unreadable, refused |
| pinned, provenance unreadable, refused | `download` | pinned, provenance unreadable, refused |
| pinned, provenance unreadable, refused | `install` | pinned, provenance unreadable, refused |

**Forbidden.** Bugs this rule catches, and what the buggy app would show:

| Bug | Before | Action | Buggy app shows |
| --- | --- | --- | --- |
| treats unreadable provenance as fine | pinned, provenance unreadable | `download` | pinned, provenance unreadable, downloaded |

## 6. A mismatch is refused

An archive whose checksum didn't match is never installed.

States FR-004, US2-AS2 in the spec.

Checked on 2 situations; the model follows the rule in every one.

It can say no: pinned, downloaded, checksum mismatch then `install` must not give pinned, downloaded, installed, refused.
It catches 2 of the 4 known bugs.

**Allowed.** What the model does:

| Before | Action | After |
| --- | --- | --- |
| pinned, downloaded, checksum mismatch | `install` | pinned, downloaded, checksum mismatch, refused |
| pinned, downloaded, checksum mismatch, refused | `install` | pinned, downloaded, checksum mismatch, refused |

**Forbidden.** Bugs this rule catches, and what the buggy app would show:

| Bug | Before | Action | Buggy app shows |
| --- | --- | --- | --- |
| installs before verifying | pinned, downloaded, checksum mismatch | `install` | pinned, downloaded, checksum mismatch, installed |
| installs after a mismatch | pinned, downloaded, checksum mismatch | `install` | pinned, downloaded, checksum mismatch, installed |

## 7. One entry per attempt

An attempt picks one entry; picking again changes nothing.

Checked on 42 situations; the model follows the rule in every one.

It can say no: nothing picked then `pick` (pinned) must not give pinned, downloaded, installed, refused.
It catches 0 of the 4 known bugs.

**Allowed.** What the model does:

| Before | Action | After |
| --- | --- | --- |
| nothing picked | `pick` (pinned) | pinned |
| pinned, provenance unreadable, refused | `pick` (pinned) | pinned, provenance unreadable, refused |
| pinned, downloaded, checksum matched, refused | `pick` (pinned, provenance unreadable) | pinned, downloaded, checksum matched, refused |

**Forbidden.** Bugs this rule catches, and what the buggy app would show:

| Bug | Before | Action | Buggy app shows |
| --- | --- | --- | --- |

## 8. Nothing picked

Before an entry is picked, downloading, verifying and installing change nothing.

Checked on 4 situations; the model follows the rule in every one.

It can say no: nothing picked then `download` must not give pinned, downloaded, installed, refused.
It catches 0 of the 4 known bugs.

**Allowed.** What the model does:

| Before | Action | After |
| --- | --- | --- |
| nothing picked | `download` | nothing picked |
| nothing picked | `verify` (mismatch) | nothing picked |
| nothing picked | `install` | nothing picked |

**Forbidden.** Bugs this rule catches, and what the buggy app would show:

| Bug | Before | Action | Buggy app shows |
| --- | --- | --- | --- |

## Bugs these rules would miss

The search tried 4 realistic bugs against every rule.

Every one is caught by at least one rule.

## Findings

Scope: 98 situations (every state reachable in up to 4 actions, times
every action) and 8 possible outcomes. Model violations, rules that
never apply and rules that never say no fail the build. Coverage findings don't: they
describe the list of known bugs, not the rule.

- no known bug caught: "A pinned entry downloads": none of the 4 known bugs breaks it
- no known bug caught: "A verified archive installs": none of the 4 known bugs breaks it
- no known bug caught: "One entry per attempt": none of the 4 known bugs breaks it
- no known bug caught: "Nothing picked": none of the 4 known bugs breaks it

## Did you know?

Questions about the rules, answered with the shortest example a tabled search
finds. The search never visits the same situation twice, so a "no" can cover
sequences of any length.

### Can an archive be installed after its checksum didn't match?

**Yes.** The shortest way, starting from nothing picked:

1. `pick` (pinned) gives pinned
2. `download` gives pinned, downloaded
3. `verify` (mismatch) gives pinned, downloaded, checksum mismatch
4. `verify` (matches) gives pinned, downloaded, checksum matched
5. `install` gives pinned, downloaded, checksum matched, installed

Found after visiting 18 distinct situations; trying every sequence of up to 5 actions would mean 19608.

If this isn't what users should see, it's a rule to change, not a bug in the app.
