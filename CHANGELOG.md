# Changelog

## 0.1.0 (unreleased)

- `/speckit.tribrach.rules`: proved Lean rules from a spec's requirements
  and acceptance scenarios; contradictions, open cases and open questions
  raised to the user.
- Spec-to-rule drift stamps: each rule records its requirements' ids and
  text stamps; a `post_tool_use` hook reports drift after every agent edit,
  in any language, and compares Go and Swift link stamps.
- `/speckit.tribrach.check` (mandatory after implement) and an optional
  `after_plan` hook for the rules command.
- A GitHub Action and `/speckit.tribrach.ci`: a card per requirement as a
  sticky pull request comment, with annotations, through core's
  `actions/pr-check`.
- Requirement ids may carry a lower-case suffix (`FR-010c`), as Spec Kit
  specs use for requirements inserted between numbered ones.
- Example: an extension catalogue's trust rules (pinned downloads, checksum
  before trust, fail closed on unreadable provenance), with drift and
  contradiction as negative cases and a Go link.
