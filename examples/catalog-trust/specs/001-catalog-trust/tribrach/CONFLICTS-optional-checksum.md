# Rule conflicts: optional checksum

Generated from the rules by `Tribrach.Conflicts`. Don't edit by hand: CI fails if it is out of date.

Checked every pair of the 9 rules in 84 situations (every state reachable in up to 4 actions, times every action), against 18 possible outcomes.

**1 conflict.**

## Checksum before trust vs No checksum listed installs

- **Checksum before trust:** An archive is installed only after its checksum matched.
- **No checksum listed installs:** A downloaded archive whose entry lists no checksum is installed, with a warning.

**Where they clash:** nothing picked, then `pick` (pinned, no checksum listed), `download` reaches pinned, no checksum listed, downloaded. Then `install`: both rules apply, and no outcome satisfies both.
