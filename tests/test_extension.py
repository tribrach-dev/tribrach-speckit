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

    def wrap_fr004(self, tail):
        proj = copy_example()
        spec = proj / "specs" / "001-catalog-trust" / "spec.md"
        spec.write_text(spec.read_text().replace(
            "whose checksum did not match.", "whose checksum did not match.\n  " + tail))
        return proj

    def test_first_line_stamp_asks_for_a_one_time_restamp(self):
        # A rule stamped before 0.2.0 holds the stamp of a wrapped
        # requirement's first line: TRK0101 says so instead of "changed".
        found = ts.drift(self.wrap_fr004("Refusals are logged."))
        self.assertEqual([(f["code"], f["id"], f.get("restamp")) for f in found], [("TRK0101", "FR-004", True)])
        self.assertIn("one-time re-stamp", found[0]["fix"])

    def test_an_edited_wrapped_requirement_is_ordinary_drift(self):
        proj = self.wrap_fr004("Refusals are logged.")
        spec = proj / "specs" / "001-catalog-trust" / "spec.md"
        spec.write_text(spec.read_text().replace("MUST NOT install", "MUST NOT unpack"))
        found = ts.drift(proj)
        self.assertEqual([(f["code"], f["id"], f.get("restamp")) for f in found], [("TRK0101", "FR-004", None)])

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
        self.assertIn("eol=lf", (feat / "tribrach" / ".gitattributes").read_text())
        for f in (feat / "tribrach").iterdir():
            if f.is_file():
                self.assertNotIn(b"\r", f.read_bytes(), f.name)
        self.assertIn(ts.CORE_REV, (feat / "tribrach" / "lakefile.toml").read_text())
        self.assertEqual(ts.recorded_refs(feat / "tribrach"), [])
        self.assertEqual(ts.drift(proj), [])


class WrappedRequirements(unittest.TestCase):
    """Spec Kit wraps long requirements: an edit to a continuation line is
    drift (core tests/conformance/spec.json, case wrapped)."""

    SPEC = ("- **FR-001**: System MUST refuse an archive whose checksum\n"
            "  does not match the catalogue's.\n"
            "- **FR-002**: System MUST log each refusal.\n")

    def test_continuation_is_part_of_the_text(self):
        reqs = ts.read_spec(self.SPEC)
        self.assertEqual([r["text"] for r in reqs],
                         ["System MUST refuse an archive whose checksum does not match the catalogue's.",
                          "System MUST log each refusal."])

    def test_editing_a_continuation_line_changes_the_stamp(self):
        before = ts.read_spec(self.SPEC)[0]["stamp"]
        after = ts.read_spec(self.SPEC.replace("does not match", "matches"))[0]["stamp"]
        self.assertNotEqual(before, after)

    def test_rewrapping_keeps_the_stamp(self):
        one_line = self.SPEC.replace("checksum\n  does", "checksum does")
        self.assertEqual(ts.read_spec(one_line)[0]["stamp"], ts.read_spec(self.SPEC)[0]["stamp"])

    def test_crlf_spec_reads_the_same(self):
        self.assertEqual(ts.read_spec(self.SPEC.replace("\n", "\r\n")), ts.read_spec(self.SPEC))


class NotRuleStamps(unittest.TestCase):
    """A requirement declared not a rule records its stamp: editing it is drift."""

    def test_a_changed_not_rule_is_trk0105(self):
        proj = copy_example()
        feat = proj / "specs" / "001-catalog-trust"
        rules = feat / "tribrach" / "CatalogTrust.lean"
        sc = next(r for r in ts.read_spec((feat / "spec.md").read_text()) if r["id"] == "SC-001")
        rules.write_text(rules.read_text().replace('("SC-001", "a speed target, measured on a real install")',
                                                   f'notRule "SC-001" "{sc["stamp"]}" "a speed target"'))
        self.assertEqual(ts.drift(proj), [])
        spec = feat / "spec.md"
        spec.write_text(spec.read_text().replace("**SC-001**:", "**SC-001**: Never mind:"))
        self.assertEqual([(f["code"], f["id"]) for f in ts.drift(proj)], [("TRK0105", "SC-001")])

    def test_check_refs_reports_not_a_rule_changed(self):
        reqs = ts.read_spec("- **FR-009**: A preset is part of this feature.\n")
        out = ts.check_refs(reqs, [], [{"id": "FR-009", "why": "scope", "stamp": ts.stamp("No preset is part of this feature.")}], "spec.md")
        self.assertEqual(out["requirements"][0]["status"], "not-a-rule-changed")
        self.assertFalse(out["ok"])
        unstamped = ts.check_refs(reqs, [], [{"id": "FR-009", "why": "scope"}], "spec.md")
        self.assertEqual(unstamped["requirements"][0]["status"], "not-a-rule")


def choice_comment(decision_id, letter, effect, reqs, by="octocat", at="2026-12-16T01:00:00Z", login="github-actions[bot]"):
    import base64, gzip
    rec = {"format": "tribrach.choice.v1",
           "decision": {"id": decision_id, "kind": "conflict", "question": "FR-002 and FR-003 can't both hold.",
                        "requirements": [{"id": i, "stamp": "0" * 16} for i in reqs]},
           "option": {"letter": letter, "label": f"option {letter}", "effect": effect, "requirements": reqs[:1]},
           "by": by, "at": at, "comment": f"https://github.com/o/r/pull/1#issuecomment-{letter}{at}", "pr": 1}
    return {"user": {"login": login}, "body": "Recorded.\n\n<!-- tribrach-choice:" +
            base64.b64encode(gzip.compress(json.dumps(rec).encode())).decode() + " -->"}


class Choices(unittest.TestCase):
    """A person's answer to a "Which wins?" card, written into Clarifications."""

    SPEC = "# Feature\n\n## User Scenarios\n\n## Requirements\n\n- **FR-002**: a\n- **FR-003**: b\n"

    def project(self, spec=None):
        d = pathlib.Path(tempfile.mkdtemp())
        (d / ".specify").mkdir()
        feat = d / "specs" / "001-x"
        (feat / "tribrach").mkdir(parents=True)
        (feat / "spec.md").write_text(spec or self.SPEC)
        return d, feat

    def run_choices(self, d, feat, comments):
        with redirect_stdout(io.StringIO()) as out:
            ts.choices(d, feat, comments)
        return out.getvalue()

    def test_recorded_before_user_scenarios_and_only_once(self):
        d, feat = self.project()
        c = [choice_comment("conflict:FR-002+FR-003", "A", "revert", ["FR-002", "FR-003"])]
        self.assertIn("recorded", self.run_choices(d, feat, c))
        self.assertIn("already recorded", self.run_choices(d, feat, c))
        md = (feat / "spec.md").read_text()
        self.assertEqual(md.count("- Q: "), 1)
        self.assertLess(md.index("## Clarifications"), md.index("## User Scenarios"))
        self.assertIn("### Session 2026-12-16", md)
        self.assertIn("→ A: A. option A (chosen by @octocat", md)
        # Requirements are untouched, so no stamp changes.
        self.assertEqual(ts.read_spec(md), ts.read_spec(self.SPEC))

    def test_appends_to_an_existing_session_and_starts_a_new_one(self):
        spec = "# F\n\n## Clarifications\n\n### Session 2026-12-16\n\n- Q: old → A: yes\n\n## Requirements\n\n- **FR-002**: a\n- **FR-003**: b\n"
        d, feat = self.project(spec)
        self.run_choices(d, feat, [choice_comment("conflict:FR-002+FR-003", "B", "wins", ["FR-002", "FR-003"])])
        self.run_choices(d, feat, [choice_comment("conflict:FR-002+FR-004", "A", "revert", ["FR-002", "FR-004"], at="2026-12-17T01:00:00Z")])
        md = (feat / "spec.md").read_text()
        session = md[md.index("### Session 2026-12-16"):md.index("### Session 2026-12-17")]
        self.assertEqual(session.count("- Q: "), 2)
        self.assertLess(md.index("### Session 2026-12-17"), md.index("## Requirements"))

    def test_only_the_bot_counts_and_a_later_answer_wins(self):
        d, feat = self.project()
        out = self.run_choices(d, feat, [choice_comment("conflict:FR-002+FR-003", "A", "revert", ["FR-002"], login="mallory")])
        self.assertIn("no answered decision", out)
        out = self.run_choices(d, feat, [choice_comment("conflict:FR-002+FR-003", "A", "revert", ["FR-002"]),
                                         choice_comment("conflict:FR-002+FR-003", "B", "wins", ["FR-002"], at="2026-12-16T02:00:00Z")])
        self.assertIn("-> B.", out)
        self.assertNotIn("-> A.", out)

    def test_a_decision_about_another_feature_is_skipped(self):
        d, feat = self.project()
        out = self.run_choices(d, feat, [choice_comment("conflict:FR-101+FR-102", "A", "revert", ["FR-101", "FR-102"])])
        self.assertIn("no answered decision", out)


class Feature(unittest.TestCase):
    """Rules step 1 without a feature branch."""

    def project(self, *names):
        d = pathlib.Path(tempfile.mkdtemp())
        (d / ".specify").mkdir()
        for n in names:
            (d / "specs" / n).mkdir(parents=True)
            (d / "specs" / n / "spec.md").write_text("- **FR-001**: x\n")
        return d

    def test_the_only_feature(self):
        d = self.project("001-a")
        self.assertEqual(ts.feature_paths(d)["FEATURE_DIR"], str((d / "specs" / "001-a").resolve()))

    def test_named_feature_json_and_ambiguous(self):
        d = self.project("001-a", "002-b")
        self.assertIsNone(ts.feature_paths(d))
        self.assertTrue(ts.feature_paths(d, "002-b")["FEATURE_SPEC"].endswith("spec.md"))
        (d / ".specify" / "feature.json").write_text('{"feature_directory": "specs/001-a"}')
        self.assertTrue(ts.feature_paths(d)["FEATURE_DIR"].endswith("001-a"))
        err = io.StringIO()
        (d / ".specify" / "feature.json").unlink()
        with redirect_stderr(err), redirect_stdout(io.StringIO()):
            self.assertEqual(ts.main(["feature", "--root", str(d)]), 1)
        self.assertIn("TRK0104", err.getvalue())
        self.assertIn("specs/002-b", err.getvalue())

    def test_root_is_found_from_a_subfolder(self):
        d = self.project("001-a")
        self.assertEqual(ts.find_root(d / "specs" / "001-a"), d.resolve())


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


class GoWarnings(unittest.TestCase):
    """An exemption that excuses nothing is a warning, not a failure."""

    @unittest.skipUnless(shutil.which("tribrach-vet") and shutil.which("go"), "tribrach-vet isn't installed")
    def test_unused_exemption_warns(self):
        proj = copy_example()
        shutil.rmtree(proj / "rust")
        src = proj / "go" / "catalog.go"
        src.write_text(src.read_text() + "\n// Size reads nothing guarded.\n//\n"
                       "//tribrach:exempt CatalogTrust.trusted\nfunc Size() int { return 0 }\n")
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(ts.paths(proj), 0)
        self.assertIn("warning:", out.getvalue())
        self.assertIn("TRG1203 Size", out.getvalue())


@unittest.skipUnless(shutil.which("tribrach-rust"), "tribrach-rust isn't installed (CI installs it)")
class RustPaths(unittest.TestCase):
    """`paths` on the example's Rust code: clean, then one path forgets."""

    def test_positive_then_negative(self):
        proj = copy_example()
        shutil.rmtree(proj / "go")  # GoPaths checks it
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(ts.paths(proj), 0, out.getvalue())
        src = proj / "rust" / "src" / "lib.rs"
        text = src.read_text()
        self.assertIn("filter(|e| trusted(e))", text)
        src.write_text(text.replace("filter(|e| trusted(e))", "filter(|_| true)"))
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(ts.paths(proj), 1)
        self.assertIn("TRK0701", out.getvalue())
        self.assertIn("Catalog::downloadable", out.getvalue())


class MissingChecker(unittest.TestCase):
    """A language with annotations and a known checker that isn't installed:
    TRK0706 in CI (strict), a note locally."""

    def test_strict_and_local(self):
        proj = copy_example()
        shutil.rmtree(proj / "go")
        old = ts.EXTRACTORS["rust"]
        ts.EXTRACTORS["rust"] = ("tribrach-rust-not-installed", old[1], old[2])
        try:
            err, out = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(ts.paths(proj), 2)
                self.assertEqual(ts.paths(proj, strict=False), 0)
            self.assertIn("TRK0706", err.getvalue())
            self.assertIn(ts.TRIBRACH_RUST_REV, err.getvalue())
            self.assertIn("note:", out.getvalue())
        finally:
            ts.EXTRACTORS["rust"] = old


class Pins(unittest.TestCase):
    """The scaffold, the example and the action pin one core commit."""

    def test_one_core_commit(self):
        lake = (FEATURE / "tribrach" / "lakefile.toml").read_text()
        self.assertIn(f'rev = "{ts.CORE_REV}"', lake)
        action = (ROOT / "action.yml").read_text()
        self.assertIn(f"tribrach-dev/tribrach/actions/pr-check@{ts.CORE_REV}", action)
        self.assertEqual((FEATURE / "tribrach" / "lean-toolchain").read_text().strip(), ts.LEAN_TOOLCHAIN)

    def test_one_tribrach_go_and_rust_commit(self):
        ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
        self.assertIn(f"TRIBRACH_GO_REV: {ts.TRIBRACH_GO_REV}", ci)
        self.assertIn(f"TRIBRACH_RUST_REV: {ts.TRIBRACH_RUST_REV}", ci)

    def test_paths_action_reads_the_pins(self):
        # The action takes its pins from the script, so they can't disagree.
        action = (ROOT / "paths" / "action.yml").read_text()
        self.assertIn('"$script" pins', action)
        self.assertIn("steps.find.outputs.go", action)
        self.assertIn("steps.find.outputs.rust", action)
        self.assertEqual(ts.pins()["go"], ts.TRIBRACH_GO_REV)

    def test_workflow_uses_the_paths_action_at_this_tag(self):
        d = pathlib.Path(tempfile.mkdtemp())
        with redirect_stdout(io.StringIO()):
            ts.workflow(d)
        wf = (d / ".github" / "workflows" / "tribrach-spec.yml").read_text()
        self.assertIn(f"uses: {ts.PATHS_ACTION_REF}", wf)
        self.assertNotIn("{{", wf.replace("${{", ""))

    def test_manifest_version_matches_action_tag(self):
        version = re.search(r'^  version: "([0-9.]+)"', (ROOT / "extension.yml").read_text(), re.M).group(1)
        self.assertTrue(ts.ACTION_REF.endswith("@v" + version))


class Watch(unittest.TestCase):
    """The daily watch: both workflows, pinned, and baselines: positive and negative."""

    def test_workflow_writes_both(self):
        proj = copy_example()
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(ts.workflow(proj), 0)
        watch = (proj / ".github" / "workflows" / "tribrach-watch.yml").read_text()
        self.assertTrue((proj / ".github" / "workflows" / "tribrach-spec.yml").exists())
        self.assertIn(f"tribrach-dev/tribrach/actions/regression-watch@{ts.CORE_REV}", watch)
        self.assertIn(f"uses: {ts.PATHS_ACTION_REF}", watch)
        self.assertIsNone(re.search(r"\{\{[A-Z_]+\}\}", watch))
        cron = re.search(r'cron: "([^"]+)"', watch).group(1)
        self.assertEqual(cron, ts.watch_cron(proj))
        minute, hour = cron.split()[:2]
        self.assertTrue(1 <= int(minute) <= 59 and hour == "6")
        # The example commits no baseline, so the watch would skip it: say so.
        self.assertIn("TRK0801 specs/001-catalog-trust", out.getvalue())

    def test_baseline_present_is_quiet(self):
        proj = copy_example()
        (proj / "specs" / "001-catalog-trust" / "tribrach" / "EVIDENCE.json").write_text("{}")
        out = io.StringIO()
        with redirect_stdout(out):
            ts.workflow(proj)
        self.assertNotIn("TRK0801", out.getvalue())

    def test_existing_workflows_kept(self):
        proj = copy_example()
        wf = proj / ".github" / "workflows"
        wf.mkdir(parents=True)
        (wf / "tribrach-watch.yml").write_text("mine\n")
        with redirect_stdout(io.StringIO()):
            ts.workflow(proj)
        self.assertEqual((wf / "tribrach-watch.yml").read_text(), "mine\n")
        self.assertTrue((wf / "tribrach-spec.yml").exists())

    def test_baseline_needs_lake(self):
        proj = copy_example()
        old = os.environ.get("PATH", "")
        os.environ["PATH"] = ""
        err = io.StringIO()
        try:
            with redirect_stderr(err), redirect_stdout(io.StringIO()):
                code = ts.baseline(proj, ts.features(proj))
        finally:
            os.environ["PATH"] = old
        self.assertEqual(code, 2)
        self.assertIn("TRK0401", err.getvalue())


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


def call_graph(extra=(), unresolved=()):
    """A TypeScript-shaped call graph of the example's catalogue: entries are
    guarded, trusted is linked, downloadable applies it, count is exempt."""
    G, L, E = ("tribrach:guard CatalogTrust.trusted", "tribrach:link CatalogTrust.trusted",
               "tribrach:exempt CatalogTrust.trusted")
    fn = lambda i, line, ann=(), calls=(): {"id": i, "file": i.split("#")[0], "line": line,
                                            "annotations": [{"line": line - 1, "text": t} for t in ann],
                                            "calls": list(calls)}
    return {"format": "tribrach.calls.v1", "language": "typescript", "tool": {"name": "test", "version": "0"},
            "precision": "static-calls",
            "functions": [fn("src/catalog.ts#Catalog.entries", 12, [G]), fn("src/trust.ts#trusted", 4, [L]),
                          fn("src/catalog.ts#Catalog.downloadable", 20, [],
                             ["src/catalog.ts#Catalog.entries", "src/trust.ts#trusted"]),
                          fn("src/catalog.ts#Catalog.count", 30, [E], ["src/catalog.ts#Catalog.entries"]),
                          *[fn(*x) for x in extra]],
            "unresolved": list(unresolved)}


class EveryPathConformance(unittest.TestCase):
    """The checker agrees with core's call-graph and annotation cases."""

    def load(self, var):
        path = os.environ.get(var)
        if not path or not pathlib.Path(path).exists():
            self.skipTest(f"set {var} to the core case file")
        return json.loads(pathlib.Path(path).read_text())

    def test_calls(self):
        for c in self.load("TRIBRACH_CALLS_CASES")["cases"]:
            self.assertEqual(ts.calls_findings(c["calls"]), c["expect"], c["id"])

    def test_annotations(self):
        for c in self.load("TRIBRACH_ANNOTATION_CASES")["cases"]:
            text = c["line"][2:] if c["line"].startswith("//") else None
            got = ts.parse_annotation(text) if text is not None else None
            self.assertEqual(got, c["expect"], c["line"])


class Guards(unittest.TestCase):
    """`guards`: positive and negative call graphs."""

    def run_guards(self, doc, *flags):
        p = pathlib.Path(tempfile.mkdtemp()) / "calls.json"
        p.write_text(json.dumps(doc))
        out = io.StringIO()
        with redirect_stdout(out):
            code = ts.main(["guards", str(p), *flags])
        return code, out.getvalue()

    def test_every_path_applies_the_rule(self):
        self.assertEqual(self.run_guards(call_graph()), (0, ""))

    def test_a_path_that_forgets_fails(self):
        code, out = self.run_guards(call_graph([("src/search.ts#search", 8, [], ["src/catalog.ts#Catalog.entries"])]))
        self.assertEqual(code, 1)
        self.assertIn("TRK0701 src/search.ts#search (src/search.ts:8) reads src/catalog.ts#Catalog.entries", out)
        self.assertIn("tribrach:exempt CatalogTrust.trusted", out)

    def test_unfollowed_calls_are_named_but_not_blocking_alone(self):
        doc = call_graph([("src/search.ts#search", 8, [], ["src/catalog.ts#Catalog.entries"])],
                         [{"from": "src/search.ts#search", "line": 9, "reason": "callback"}])
        code, out = self.run_guards(doc, "--json")
        self.assertEqual(code, 1)
        self.assertEqual([r["trk"] for r in json.loads(out)], ["TRK0704", "TRK0701"])

    def test_unused_exemption_warns(self):
        code, out = self.run_guards(call_graph([("src/health.ts#ping", 3, ["tribrach:exempt CatalogTrust.trusted"])]))
        self.assertEqual(code, 0)
        self.assertIn("TRK0703", out)


class Languages(unittest.TestCase):
    def project(self, files, config=None):
        d = pathlib.Path(tempfile.mkdtemp())
        for name, text in files.items():
            (d / name).parent.mkdir(parents=True, exist_ok=True)
            (d / name).write_text(text)
        if config is not None:
            c = d / ".specify" / "extensions" / "tribrach" / "tribrach-config.yml"
            c.parent.mkdir(parents=True)
            c.write_text(config)
        return d

    def test_detects_each_language_by_its_project_file(self):
        d = self.project({"go.mod": "module x\n", "web/package.json": '{"devDependencies": {"typescript": "5"}}',
                          "tool/pyproject.toml": "", "core/Cargo.toml": "", "app/Package.swift": "",
                          "node_modules/x/tsconfig.json": "{}", "plain/package.json": "{}"})
        self.assertEqual(ts.languages(d), {"go": ["."], "typescript": ["web"], "python": ["tool"],
                                           "rust": ["core"], "swift": ["app"]})

    def test_config_picks_languages_and_skips_folders(self):
        d = self.project({"go.mod": "", "web/tsconfig.json": "{}", "tool/pyproject.toml": "", "old/tsconfig.json": "{}"},
                         "languages: [typescript]   # only the web app\nguards: on\nextractors:\n  typescript: 0.1.0\nskip: [old/]\n")
        self.assertEqual(ts.languages(d), {"typescript": ["web"]})
        self.assertEqual(ts.read_config(d)["extractors"], {"typescript": "0.1.0"})

    def test_guards_off(self):
        d = self.project({"go.mod": "", "a.go": "//tribrach:guard X.y\nfunc a() {}\n"}, "guards: off\n")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(ts.paths(d), 0)

    def test_annotated_language_without_extractor_is_a_note(self):
        d = self.project({"web/tsconfig.json": "{}", "web/a.ts": "// tribrach is a word\n//tribrach:guard X.y\n"})
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(ts.paths(d), 0)
        self.assertIn("web (typescript) has Tribrach annotations", out.getvalue())


@unittest.skipUnless(shutil.which("tribrach-vet") and shutil.which("go"), "needs go and tribrach-vet")
class GoPaths(unittest.TestCase):
    """`paths` on the example's Go code: clean, then one path forgets."""

    def test_positive_then_negative(self):
        proj = copy_example()
        shutil.rmtree(proj / "rust")  # RustPaths checks it
        with redirect_stdout(io.StringIO()):
            self.assertEqual(ts.paths(proj), 0)
        src = proj / "go" / "catalog.go"
        text = src.read_text()
        self.assertIn("if Trusted(e)", text)
        src.write_text(text.replace("if Trusted(e) {", "if true {"))
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(ts.paths(proj), 1)
