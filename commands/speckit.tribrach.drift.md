---
description: "Report requirements edited since their rule was written (runs after each agent tool use)"
scripts:
  py: scripts/tribrach_spec.py drift --hook
---

# Spec drift

Runs after every tool use of the coding agent (the `post_tool_use` event),
without building anything. It reads each feature's `spec.md`, stamps every
requirement's text, and compares the stamps the feature's rules recorded
(`req "FR-001" "…"` in `tribrach/*.lean`). When a requirement changed since
its rule was written, or a rule names a requirement the spec no longer
has, it tells the agent once; it stays quiet while nothing changes. When
the tool use edited a Go or Swift file with `//tribrach:link`
annotations, it also compares their stamps with the exported manifest.

Run by hand, from the repository root, with the project's Python 3
(`python3` on macOS and Linux; `py -3` or `python` on Windows, never the
Microsoft Store `python3` alias):

```bash
python3 .specify/extensions/tribrach/scripts/tribrach_spec.py drift
```
