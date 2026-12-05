# Notes for Claude

- tribrach-speckit is the Spec Kit extension for Tribrach
  (github.com/tribrach-dev/tribrach). It is an independent open-source
  project and must never depend on, name, or contain code, data or models
  from any application (including the maintainers' own apps), and it names
  no company. Requirements from apps arrive in words only.
- It reads only core's formats and follows core's conformance cases
  (tests/conformance/spec.json for the spec reader and stamp). It never
  defines formats or rules of its own; format changes go to core first.
- One core commit is pinned in scripts/tribrach_spec.py (CORE_REV), the
  example's lakefile and action.yml; tests/test_extension.py checks they
  agree. Bump them together.
- scripts/tribrach_spec.py is standard library only and must run anywhere
  Spec Kit runs (Linux, macOS, Windows).
- Diagnostics use the TRK prefix and name the Lean definition, the reason
  and the fix command.
- Examples show positive and negative (expected-failure) cases.
- Sign off every commit (DCO, no CLA). Agents never sign off as themselves;
  they add Co-Authored-By, and the person who asked for the change signs off.
- CI may only use GitHub-made or verified-creator actions (org policy).
- Nothing is posted to Spec Kit's repository, Discussions or catalogue
  without the maintainers' review.
