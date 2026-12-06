# Releasing

A release is a tag, a zip of the tag and its sha256. Spec Kit installs the
extension from the tag's zip, and the community catalogue lists that URL and
checksum.

1. Bump `version` in `extension.yml` and `ACTION_REF` in
   `scripts/tribrach_spec.py` together (a test checks they agree; the
   generated workflow uses that tag for both actions), point the README's
   install and `uses:` lines at the new tag, and move the changelog's
   "Unreleased" heading to the release date. The tag must exist before a
   project installs from main, or its workflow names a missing tag.
2. Check that the core pin agrees everywhere: `python -m unittest
   tests/test_extension.py`.
3. Tag `vX.Y.Z` on main (signed-off commit, green CI) and push the tag.
4. Download `https://github.com/tribrach-dev/tribrach-speckit/archive/refs/tags/vX.Y.Z.zip`
   and record `sha256sum` of it in the release notes.
5. Install from the zip into a fresh `specify init` project and run
   `/speckit.tribrach.rules` on the example spec once.
6. A catalogue entry, if any, is proposed by a maintainer after review; it
   names the tag zip and its sha256.
