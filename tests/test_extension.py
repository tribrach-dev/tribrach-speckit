"""Tests for scripts/tribrach_spec.py. Standard library only:

    python3 -m unittest discover -s tests

Core's conformance cases (tests/conformance/spec.json at the pinned core
commit) are read from TRIBRACH_SPEC_CASES when set; CI downloads them."""

import io
import json
import os
import pathlib
import re
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import tribrach_spec as ts  # noqa: E402

EXAMPLE = ROOT / "examples" / "catalog-trust"
FEATURE = EXAMPLE / "specs" / "001-catalog-trust"


def copy_example():
    d = pathlib.Path(tempfile.mkdtemp())
    shutil.copytree(EXAMPLE, d / "proj", ignore=shutil.ignore_patterns(".lake"))
    return d / "proj"


def hook(root, payload):
    out = io.StringIO()
    old_stdin, old_cwd = sys.stdin, os.getcwd()
    sys.stdin = io.StringIO(json.dumps(payload))
    try:
        with redirect_stdout(out):
            code = ts.hook(root)
    finally:
        sys.stdin = old_stdin
        os.chdir(old_cwd)
    return code, out.getvalue()


class Conformance(unittest.TestCase):
    """The reader, the stamp and the check agree with core's cases."""

    def setUp(self):
        path = os.environ.get("TRIBRACH_SPEC_CASES")
        if not path or not pathlib.Path(path).exists():
            self.skipTest("set TRIBRACH_SPEC_CASES to core's tests/conformance/spec.json")
        self.cases = json.loads(pathlib.Path(path).read_text())

    def test_stamps(self):
        for c in self.cases["stamps"]:
            self.assertEqual(ts.stamp(c["text"]), c["stamp"], c["text"])

    def test_specs(self):
        for c in self.cases["specs"]:
            got = ts.read_spec(c["markdown"])
            self.assertEqual(got, c["requirements"], c["id"])
            self.assertEqual(ts.duplicates(got), c["duplicates"], c["id"])

    def test_checks(self):
        reqs = ts.read_spec(self.cases["spec"])
        for c in self.cases["checks"]:
            self.assertEqual(ts.check_refs(reqs, c["rules"], c["notRules"], "spec.md"), c["expect"], c["id"])


class Drift(unittest.TestCase):
    def test_example_is_current(self):
        self.assertEqual(ts.drift(EXAMPLE), [])

    def test_edited_requirement_drifts(self):
        proj = copy_example()
        feat = proj / "specs" / "001-catalog-trust"
        shutil.copy(feat / "spec.edited.md", feat / "spec.md")
        found = ts.drift(proj)
        self.assertEqual([(f["code"], f["id"], f["lean"]) for f in found],
                         [("TRK0101", "FR-002", "CatalogTrust.checksumFirst")])
        self.assertEqual(found[0]["now"], "127900560e42f945")

    def test_removed_requirement_is_an_orphan(self):
        proj = copy_example()
        spec = proj / "specs" / "001-catalog-trust" / "spec.md"
        spec.write_text("\n".join(l for l in spec.read_text().splitlines() if "**FR-004**" not in l))
        self.assertEqual([(f["code"], f["id"]) for f in ts.drift(proj)], [("TRK0102", "FR-004")])

    def test_suffixed_id_drifts(self):
        proj = copy_example()
        feat = proj / "specs" / "001-catalog-trust"
        spec = feat / "spec.md"
        spec.write_text(spec.read_text().replace(
            "- **FR-004**", "- **FR-003a**: System MUST log each refusal.\n- **FR-004**"))
        rules = feat / "tribrach" / "CatalogTrust.lean"
        rules.write_text(rules.read_text().replace(
            'req "FR-003" "5b45ae0a27443110"', 'req "FR-003" "5b45ae0a27443110", req "FR-003a" "0000000000000000"'))
        self.assertEqual([(f["code"], f["id"]) for f in ts.drift(proj)], [("TRK0101", "FR-003a")])

    def test_scaffold_listing_is_not_a_ref(self):
        proj = copy_example()
        feat = proj / "specs" / "002-new"
        feat.mkdir()
        shutil.copy(FEATURE / "spec.md", feat / "spec.md")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(ts.scaffold(feat), 0)
        self.assertTrue((feat / "tribrach" / "New.lean").exists())
        self.assertTrue((feat / "tribrach" / ".gitignore").exists())
        self.assertIn(ts.CORE_REV, (feat / "tribrach" / "lakefile.toml").read_text())
        self.assertEqual(ts.recorded_refs(feat / "tribrach"), [])
        self.assertEqual(ts.drift(proj), [])


class Hook(unittest.TestCase):
    def test_quiet_when_current(self):
        proj = copy_example()
        self.assertEqual(hook(proj, {"tool_input": {"file_path": "README.md"}}), (0, ""))

    def test_speaks_once_per_change(self):
        proj = copy_example()
        feat = proj / "specs" / "001-catalog-trust"
        shutil.copy(feat / "spec.edited.md", feat / "spec.md")
        code, out = hook(proj, {"tool_name": "Edit", "tool_input": {"file_path": str(feat / "spec.md")}})
        self.assertEqual(code, 0)
        self.assertIn("TRK0101 FR-002", out)
        self.assertIn('record req "FR-002" "127900560e42f945"', out)
        # An unrelated edit later: same drift, so the hook stays quiet.
        self.assertEqual(hook(proj, {"tool_input": {"file_path": "notes.txt"}}), (0, ""))
        # The spec is put back: nothing to say, and the next drift is new again.
        shutil.copy(FEATURE / "spec.md", feat / "spec.md")
        self.assertEqual(hook(proj, {}), (0, ""))
        shutil.copy(feat / "spec.edited.md", feat / "spec.md")
        self.assertIn("TRK0101", hook(proj, {})[1])

    def test_payload_paths(self):
        p = {"tool_input": {"file_path": "a.go", "edits": [{"path": "b.swift"}]}, "toolArgs": {"filePath": "c.md"}}
        self.assertEqual(ts.payload_paths(p), ["a.go", "b.swift", "c.md"])


class Links(unittest.TestCase):
    def test_go_link_matches_manifest(self):
        self.assertEqual(ts.link_findings(EXAMPLE), [])

    def test_stale_go_stamp(self):
        proj = copy_example()
        go = proj / "go" / "trust.go"
        go.write_text(go.read_text().replace("2ebf78c35a509cd7", "0123456789abcdef"))
        found = ts.link_findings(proj, [go])
        self.assertEqual([(f["code"], f["lean"]) for f in found], [("TRK0203", "CatalogTrust.trusted")])

    def test_link_the_manifest_lacks(self):
        proj = copy_example()
        go = proj / "go" / "trust.go"
        go.write_text(go.read_text().replace("CatalogTrust.trusted", "CatalogTrust.step"))
        self.assertEqual([f["code"] for f in ts.link_findings(proj, [go])], ["TRK0202"])


class Pins(unittest.TestCase):
    """The scaffold, the example and the action pin one core commit."""

    def test_one_core_commit(self):
        lake = (FEATURE / "tribrach" / "lakefile.toml").read_text()
        self.assertIn(f'rev = "{ts.CORE_REV}"', lake)
        action = (ROOT / "action.yml").read_text()
        self.assertIn(f"tribrach-dev/tribrach/actions/pr-check@{ts.CORE_REV}", action)
        self.assertEqual((FEATURE / "tribrach" / "lean-toolchain").read_text().strip(), ts.LEAN_TOOLCHAIN)

    def test_manifest_version_matches_action_tag(self):
        version = re.search(r'^  version: "([0-9.]+)"', (ROOT / "extension.yml").read_text(), re.M).group(1)
        self.assertTrue(ts.ACTION_REF.endswith("@v" + version))


if __name__ == "__main__":
    unittest.main()


class SpecChanges(unittest.TestCase):
    """The pull request comment when spec.md changes: positive and negative."""

    def setUp(self):
        import subprocess
        self.proj = copy_example()
        self.feat = self.proj / "specs" / "001-catalog-trust"
        git = lambda *a: subprocess.run(["git", *a], cwd=self.proj, check=True, capture_output=True)
        git("init", "-q")
        git("add", "-A")
        git("-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-qm", "base")

    def edit(self, old, new):
        spec = self.feat / "spec.md"
        text = spec.read_text()
        self.assertIn(old, text)
        spec.write_text(text.replace(old, new))

    def classes(self):
        return {c["id"]: c["class"] for c in ts.changes(self.proj, self.feat, "HEAD")["changes"]}

    def test_no_change_says_nothing(self):
        ch = ts.changes(self.proj, self.feat, "HEAD")
        self.assertEqual(ch["changes"], [])
        self.assertEqual(ts.render_changes(ch), "")

    def test_whitespace_only_is_no_change(self):
        self.edit("matched the catalogue's.", "matched   the catalogue's.")
        self.assertEqual(self.classes(), {})

    def test_edit_without_reading_the_rule_needs_a_look(self):
        shutil.copy(self.feat / "spec.edited.md", self.feat / "spec.md")
        ch = ts.changes(self.proj, self.feat, "HEAD")
        self.assertEqual([(c["id"], c["class"], c["rules"]) for c in ch["changes"]],
                         [("FR-002", "changed-not-reread", ["CatalogTrust.checksumFirst"])])
        md = ts.render_changes(ch)
        self.assertIn('record `req "FR-002" "127900560e42f945"` on the rule', md)
        self.assertTrue(md.startswith("<!-- tribrach-spec-changes:001-catalog-trust -->"))
        with redirect_stdout(io.StringIO()):
            code = ts.main(["changes", str(self.feat), "--root", str(self.proj), "--base", "HEAD", "--fail", "--json"])
        self.assertEqual(code, 1)

    def test_rule_read_again_is_fine(self):
        shutil.copy(self.feat / "spec.edited.md", self.feat / "spec.md")
        rules = self.feat / "tribrach" / "CatalogTrust.lean"
        rules.write_text(rules.read_text().replace('req "FR-002" "bd7d948a6d169ed8"', 'req "FR-002" "127900560e42f945"'))
        self.assertEqual(self.classes(), {"FR-002": "changed-reread"})
        with redirect_stdout(io.StringIO()):
            code = ts.main(["changes", str(self.feat), "--root", str(self.proj), "--base", "HEAD", "--fail"])
        self.assertEqual(code, 0)

    def test_added_removed_and_not_a_rule(self):
        self.edit("- **FR-004**", "- **FR-003a**: System MUST log each refusal.\n- **FR-004**")
        self.edit("installs in under 10 seconds", "installs in under 5 seconds")
        spec = self.feat / "spec.md"
        spec.write_text("\n".join(l for l in spec.read_text().splitlines() if "**FR-003**" not in l) + "\n")
        self.assertEqual(self.classes(), {"FR-003a": "added-no-rule", "SC-001": "not-a-rule",
                                          "FR-003": "removed-rule-left"})

    def test_project_inside_a_larger_repository(self):
        # The Spec Kit project is a subdirectory of the git repository, as in
        # this repository's own example: the base text is still found.
        import subprocess
        top = self.proj.parent / "outer"
        shutil.copytree(self.proj, top / "examples" / "proj", ignore=shutil.ignore_patterns(".git"))
        git = lambda *a: subprocess.run(["git", *a], cwd=top, check=True, capture_output=True)
        git("init", "-q"); git("add", "-A")
        git("-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-qm", "base")
        proj = top / "examples" / "proj"
        feat = proj / "specs" / "001-catalog-trust"
        self.assertEqual(ts.changes(proj, feat, "HEAD")["changes"], [])
        shutil.copy(feat / "spec.edited.md", feat / "spec.md")
        self.assertEqual([c["id"] for c in ts.changes(proj, feat, "HEAD")["changes"]], ["FR-002"])

    def test_unknown_base_is_an_error_not_a_new_spec(self):
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            code = ts.main(["changes", str(self.feat), "--root", str(self.proj), "--base", "0" * 40])
        self.assertEqual(code, 3)
        self.assertIn("TRK0601", err.getvalue())

    def test_new_spec_lists_everything(self):
        ch = ts.changes(self.proj, self.feat, "4b825dc642cb6eb9a060e54bf8d69288fbee4904")
        self.assertTrue(ch["new_spec"])
        self.assertEqual(len(ch["changes"]), 10)
