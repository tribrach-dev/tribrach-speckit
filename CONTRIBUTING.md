# Contributing

Thanks for helping. Issues and pull requests are welcome.

- Sign off each commit (`git commit -s`): the Developer Certificate of
  Origin, no CLA.
- Run `python3 -m unittest discover -s tests` and, for changes to the
  example, `lake build && ./check.sh` in
  `examples/catalog-trust/specs/001-catalog-trust/tribrach`.
- Changes to how specs are read or stamped start in core
  (github.com/tribrach-dev/tribrach, `Tribrach.Spec` and its conformance
  cases); this extension follows them.
