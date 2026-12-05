#!/usr/bin/env python3
"""Tribrach for Spec Kit: requirements, drift, scaffolding and checks.

Standard library only, so it runs wherever Spec Kit runs. The spec reader
and the stamp follow core's conformance cases (tests/conformance/spec.json
in github.com/tribrach-dev/tribrach), so this script and `lake exe cards
--spec` agree on every requirement and stamp.

    tribrach_spec.py requirements SPEC.md [--json]
    tribrach_spec.py drift [FEATURE_DIR ...] [--root DIR] [--hook] [--json]
    tribrach_spec.py links [--root DIR] [--json]
    tribrach_spec.py scaffold FEATURE_DIR [--force]
    tribrach_spec.py check [FEATURE_DIR ...] [--root DIR]
    tribrach_spec.py workflow [--root DIR] [--force]
    tribrach_spec.py changes FEATURE_DIR --base REF [--root DIR] [--json] [--fail]

Diagnostics use the TRK prefix and name the Lean definition, the reason and
the fix.
"""

import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

# The core commit the scaffolded projects and the workflow pin. Bump it
# with the examples' lakefiles (tests/test_extension.py checks they agree).
CORE_REV = "87aeb822308ade999138df3cfb6e386b508a20f1"
LEAN_TOOLCHAIN = "leanprover/lean4:v4.36.0"
ACTION_REF = "tribrach-dev/tribrach-speckit@v0.1.0"

HERE = pathlib.Path(__file__).resolve().parent
TEMPLATES = HERE.parent / "templates"

# --- reading a spec (Tribrach.Spec) ------------------------------------------

WS = " \t\n\r"


def normalize(s):
    return " ".join(p for p in re.split("[ \t\n\r]", s) if p)


def stamp(text):
    """FNV-1a 64 over the UTF-8 of the normalized text, as 16 hex digits."""
    h = 0xCBF29CE484222325
    for b in normalize(text).encode("utf-8"):
        h = ((h ^ b) * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return f"{h:016x}"


def _upper(c):
    return "A" <= c <= "Z"


def _digit(c):
    return "0" <= c <= "9"


def is_id(s):
    parts = s.split("-")
    return (len(parts) >= 2 and all(p and all(_upper(c) or _digit(c) for c in p) for p in parts[:-1])
            and _upper(s[0]) and re.fullmatch(r"[0-9]+[a-z]*", parts[-1]) is not None)


def _requirement_line(t):
    if not (t.startswith("- ") or t.startswith("* ")):
        return None
    rest = t[2:].strip(WS)
    if not rest.startswith("**"):
        return None
    rest = rest[2:]
    end = rest.find("**")
    if end < 0:
        return None
    inner, after = rest[:end], rest[end + 2:]
    if inner.endswith(":"):
        ident, text = inner[:-1], after
    else:
        a = after.strip(WS)
        if not a.startswith(":"):
            return None
        ident, text = inner, a[1:]
    text = text.strip(WS)
    if not is_id(ident) or not text:
        return None
    return ident, text


def _scenario_line(t):
    m = re.match(r"([0-9]+)\. (.*)$", t, re.S)
    if not m:
        return None
    text = m.group(2).strip(WS)
    return (int(m.group(1)), text) if "**Given**" in text else None


def _story(t):
    rest = t.lstrip("#")
    if len(rest) == len(t):
        return None
    m = re.match(r"User Story ([0-9]+)", rest.strip(WS))
    return int(m.group(1)) if m else None


def read_spec(md):
    """Every requirement in a spec, in order: id, text, stamp, unclear."""
    story, fence, comment, found = None, False, False, []
    for line in md.split("\n"):
        t = line.strip(WS)
        if comment:
            comment = "-->" not in t
        elif t.startswith("```") or t.startswith("~~~"):
            fence = not fence
        elif fence:
            pass
        elif t.startswith("<!--"):
            comment = "-->" not in t
        elif t.startswith("#"):
            story = _story(t)
        else:
            r = _requirement_line(t)
            if r:
                found.append({"id": r[0], "text": r[1]})
            elif story is not None:
                sc = _scenario_line(t)
                if sc:
                    found.append({"id": f"US{story}-AS{sc[0]}", "text": sc[1]})
    for r in found:
        r["stamp"] = stamp(r["text"])
        r["unclear"] = "[NEEDS CLARIFICATION" in r["text"]
    return found


def duplicates(reqs):
    ids = [r["id"] for r in reqs]
    out = []
    for i in ids:
        if ids.count(i) > 1 and i not in out:
            out.append(i)
    return out


def check_refs(reqs, rules, not_rules, path):
    """Tribrach.Spec.check as tribrach.spec-check.v1, from each rule's refs."""
    lines = []
    for r in reqs:
        stating = [x for x in rules if any(ref["id"] == r["id"] for ref in x["requirements"])]
        stale = []
        for x in stating:
            for ref in x["requirements"]:
                if ref["id"] == r["id"] and ref["stamp"] != r["stamp"] and ref["stamp"] not in stale:
                    stale.append(ref["stamp"])
        line = {"id": r["id"], "text": r["text"], "stamp": r["stamp"], "rules": [x["rule"] for x in stating]}
        nr = next((n for n in not_rules if n["id"] == r["id"]), None)
        if nr:
            line["status"], line["why"] = "not-a-rule", nr["why"]
        elif r["unclear"]:
            line["status"] = "unclear"
        elif stale:
            line["status"], line["was"] = "drifted", stale
        else:
            line["status"] = "current" if stating else "uncovered"
        lines.append(line)
    orphans = [{"rule": x["rule"], "id": ref["id"]} for x in rules for ref in x["requirements"]
               if not any(r["id"] == ref["id"] for r in reqs)]
    dups = duplicates(reqs)
    ok = all(l["status"] in ("current", "not-a-rule") for l in lines) and not orphans and not dups
    return {"format": "tribrach.spec-check.v1", "spec": path, "ok": ok, "requirements": lines,
            "orphans": orphans, "duplicates": dups}


# --- finding features and the stamps their rules record ----------------------

REF = re.compile(r'req\s+"([A-Z][A-Z0-9-]*[a-z]*)"\s+"([0-9a-f]{16})"')
DEF = re.compile(r"^\s*(?:private\s+|protected\s+)?(?:def|abbrev|theorem)\s+([A-Za-z_][A-Za-z0-9_.']*)")
NAMESPACE = re.compile(r"^\s*namespace\s+(\S+)")


def features(root):
    """Feature folders with a spec.md and a tribrach/ Lean project."""
    out = []
    for spec in sorted(root.glob("specs/*/spec.md")):
        proj = spec.parent / "tribrach"
        if (proj / "lakefile.toml").exists() or (proj / "lakefile.lean").exists():
            out.append(spec.parent)
    return out


def lean_files(proj):
    return [p for p in sorted(proj.rglob("*.lean")) if ".lake" not in p.parts]


def recorded_refs(proj):
    """Every `req "ID" "stamp"` in the project's Lean files, by file.

    The hook reads refs without building: it doesn't know which rule a ref
    belongs to, so it names the file and line instead. CI's `cards --spec`
    is the full check."""
    refs = []
    for f in lean_files(proj):
        ns, name = "", None
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if line.lstrip().startswith("--"):
                continue
            m = NAMESPACE.match(line)
            if m:
                ns = m.group(1) + "."
            m = DEF.match(line)
            if m:
                name = ns + m.group(1)
            for m in REF.finditer(line):
                refs.append({"id": m.group(1), "stamp": m.group(2), "file": str(f), "line": n, "lean": name})
    return refs


def drift(root, only=None):
    """Requirements edited since a rule recorded them, and refs to missing ids."""
    findings = []
    only = [p.resolve() for p in only] if only else None
    for feat in features(root):
        if only is not None and feat.resolve() not in only:
            continue
        spec = feat / "spec.md"
        reqs = {r["id"]: r for r in read_spec(spec.read_text(encoding="utf-8"))}
        for ref in recorded_refs(feat / "tribrach"):
            r = reqs.get(ref["id"])
            rel = os.path.relpath(ref["file"], root)
            if r is None:
                findings.append({"code": "TRK0102", "feature": feat.name, "id": ref["id"], "file": rel, "line": ref["line"], "lean": ref["lean"],
                                 "reason": f"{rel}:{ref['line']} records {ref['id']}, which {os.path.relpath(spec, root)} no longer has",
                                 "fix": "remove the ref (or the rule), or put the requirement back"})
            elif r["stamp"] != ref["stamp"]:
                findings.append({"code": "TRK0101", "feature": feat.name, "id": ref["id"], "file": rel, "line": ref["line"], "lean": ref["lean"],
                                 "was": ref["stamp"], "now": r["stamp"], "text": r["text"],
                                 "reason": f"{ref['id']} changed since the rule at {rel}:{ref['line']} was written from it",
                                 "fix": f"read the rule against the new text, change it (and its proofs) if needed, then record req \"{ref['id']}\" \"{r['stamp']}\""})
    return findings


# --- host code links (tribrach-go, tribrach-swift annotations) ----------------

LINK = re.compile(r"^\s*//\s*tribrach:link\s+(\S+)")
HSTAMP = re.compile(r"^\s*//\s*tribrach:stamp\s+([0-9a-f]{16})")
HOST_EXT = {".go": "tribrach.go", ".swift": "tribrach.swift"}


def host_links(path):
    """`//tribrach:link` annotations in one Go or Swift file, with their stamps."""
    links, cur = [], None
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return []
    for n, line in enumerate(lines, 1):
        m = LINK.match(line)
        if m:
            cur = {"lean": m.group(1), "file": str(path), "line": n, "stamp": None}
            links.append(cur)
            continue
        m = HSTAMP.match(line)
        if m and cur is not None:
            cur["stamp"] = m.group(1)
            continue
        if not line.strip().startswith("//"):
            cur = None
    return links


def nearest_manifest(path, root):
    d = path.parent
    while True:
        m = d / "tribrach.manifest.json"
        if m.exists():
            return m
        if d == root or d.parent == d:
            return None
        d = d.parent


def link_findings(root, files=None):
    """Host links whose stamp differs from the manifest the Lean side exported."""
    if files is None:
        files = [p for ext in HOST_EXT for p in root.rglob(f"*{ext}")
                 if ".lake" not in p.parts and ".build" not in p.parts and "vendor" not in p.parts]
    out = []
    for f in files:
        owner = HOST_EXT.get(f.suffix)
        if owner is None or not f.exists():
            continue
        links = host_links(f)
        if not links:
            continue
        mpath = nearest_manifest(f.resolve(), root.resolve())
        manifest = {}
        if mpath:
            try:
                for l in json.loads(mpath.read_text())["links"]:
                    if l.get("owner") == owner:
                        manifest[l["lean"]] = l["stamp"]
            except (OSError, ValueError, KeyError):
                mpath = None
        for l in links:
            rel = os.path.relpath(l["file"], root)
            want = manifest.get(l["lean"])
            if mpath is None:
                out.append({"code": "TRK0201", "lean": l["lean"], "file": rel, "line": l["line"],
                            "reason": f"{rel}:{l['line']} links {l['lean']}, but no tribrach.manifest.json above it can be read",
                            "fix": "build the Lean project (lake build) so its export writes the manifest"})
            elif want is None:
                out.append({"code": "TRK0202", "lean": l["lean"], "file": rel, "line": l["line"],
                            "reason": f"{rel}:{l['line']} links {l['lean']}, which the manifest doesn't link for {owner}",
                            "fix": "add the link to the project's export, or remove the annotation"})
            elif l["stamp"] != want:
                out.append({"code": "TRK0203", "lean": l["lean"], "file": rel, "line": l["line"], "was": l["stamp"], "now": want,
                            "reason": f"{l['lean']} changed in Lean since {rel}:{l['line']} was checked against it",
                            "fix": "check the host code against the new definition, run its vectors, then re-stamp (tribrach-go stamp, or the Swift plugin)"})
    return out


# --- the agent hook ------------------------------------------------------------

def payload_paths(payload):
    """File paths named in a coding agent's tool-use event, whatever its shape."""
    out = []

    def walk(v, key=""):
        if isinstance(v, dict):
            for k, x in v.items():
                walk(x, k)
        elif isinstance(v, list):
            for x in v:
                walk(x, key)
        elif isinstance(v, str) and key.lower().replace("_", "") in ("filepath", "path", "file", "targetfile", "notebookpath"):
            out.append(v)
    walk(payload)
    return out


def hook(root):
    """Run on post_tool_use: say something only when drift appears or changes.

    Stdout goes to the coding agent as context (Spec Kit wraps it for each
    agent), so this always exits 0 and stays quiet when nothing is wrong or
    nothing changed since the last time it spoke."""
    raw = sys.stdin.read() if not sys.stdin.isatty() else ""
    try:
        payload = json.loads(raw) if raw.strip() else {}
    except ValueError:
        payload = {}
    paths = [pathlib.Path(p) if os.path.isabs(p) else root / p for p in payload_paths(payload)]
    found = drift(root)
    hosts = [p for p in paths if p.suffix in HOST_EXT]
    found += link_findings(root, hosts) if hosts else []
    msg = render_text(found, hook=True)
    state = root / ".specify" / "extensions" / "tribrach" / ".drift-last"
    digest = hashlib.sha256(msg.encode()).hexdigest()
    last = state.read_text().strip() if state.exists() else ""
    if digest != last:
        try:
            state.parent.mkdir(parents=True, exist_ok=True)
            state.write_text(digest + "\n")
        except OSError:
            pass
        if msg:
            sys.stdout.write(msg)
    return 0


def render_text(found, hook=False):
    if not found:
        return ""
    lines = []
    if hook:
        lines.append("Tribrach: the spec and its proved rules have parted ways. Each rule records the text it was written from:")
    for f in found:
        lines.append(f"{f['code']} {f['reason']}; Lean: {f.get('lean') or f['file']}; fix: {f['fix']}")
    if hook:
        lines.append("Mention this to the user before relying on these rules; the full check is the extension's check command.")
    return "\n".join(lines) + "\n"


# --- scaffolding, checks and the workflow --------------------------------------

def lean_name(feature):
    parts = re.split(r"[^A-Za-z0-9]+", re.sub(r"^[0-9]+-", "", feature))
    name = "".join(p[:1].upper() + p[1:] for p in parts if p)
    return name if name and name[0].isalpha() else "Feature" + name


def scaffold(feat, force=False):
    spec = feat / "spec.md"
    if not spec.exists():
        print(f"TRK0301 {spec} doesn't exist; Lean: none; fix: run the specify step first", file=sys.stderr)
        return 2
    proj = feat / "tribrach"
    if proj.exists() and not force:
        print(f"{proj} exists; leaving it (pass --force to rewrite the scaffold files)")
        return 0
    proj.mkdir(parents=True, exist_ok=True)
    name = lean_name(feat.name)
    reqs = read_spec(spec.read_text(encoding="utf-8"))
    listing = "\n".join(f"  {r['id']:<10} {r['stamp']}  {normalize(r['text'])[:90]}" for r in reqs)
    subs = {"NAME": name, "FEATURE": feat.name, "CORE_REV": CORE_REV, "REQUIREMENTS": listing or "  (none found)"}
    for src in sorted((TEMPLATES / "project").iterdir()):
        base = src.name.replace("Rules", name).removesuffix(".tmpl")
        dst = proj / ("." + base if base == "gitignore" else base)
        text = src.read_text(encoding="utf-8")
        for k, v in subs.items():
            text = text.replace("{{" + k + "}}", v)
        if dst.exists() and not force:
            continue
        dst.write_text(text, encoding="utf-8")
    (proj / "lean-toolchain").write_text(LEAN_TOOLCHAIN + "\n")
    print(f"wrote {proj}: {name}.lean lists {len(reqs)} requirements with their stamps")
    return 0


def run(cmd, cwd):
    print("$ " + " ".join(cmd), flush=True)
    return subprocess.run(cmd, cwd=cwd).returncode


def check(root, feats):
    lake = shutil.which("lake")
    status = 0
    found = drift(root) + link_findings(root)
    if found:
        sys.stdout.write(render_text(found))
        status = 1
    for feat in feats:
        proj = feat / "tribrach"
        print(f"== {os.path.relpath(feat, root)}")
        if lake is None:
            print("TRK0401 lake isn't on PATH; Lean: none; fix: install elan (https://github.com/leanprover/elan)", file=sys.stderr)
            return 2
        for cmd in (["lake", "build"], ["lake", "exe", "cards", "--spec", "../spec.md", "--require-current"],
                    ["lake", "exe", "cards", "conflicts"]):
            if run(cmd, proj) != 0:
                status = 1
                if cmd[:2] == ["lake", "build"]:
                    break
    for mod in sorted(root.rglob("go.mod")):
        if ".lake" in mod.parts or "vendor" in mod.parts:
            continue
        if not any(host_links(p) for p in mod.parent.rglob("*.go")):
            continue
        vet = shutil.which("tribrach-vet")
        if vet:
            status |= 1 if run(["go", "vet", f"-vettool={vet}", "./..."], mod.parent) else 0
        else:
            print(f"note: {os.path.relpath(mod.parent, root)} has Tribrach links; install tribrach-vet "
                  "(go install github.com/tribrach-dev/tribrach-go/cmd/tribrach-vet@latest) for its purity and drift checks")
    return status


def workflow(root, force=False):
    dst = root / ".github" / "workflows" / "tribrach-spec.yml"
    if dst.exists() and not force:
        print(f"{dst} exists; leaving it (pass --force to rewrite it)")
        return 0
    dst.parent.mkdir(parents=True, exist_ok=True)
    text = (TEMPLATES / "workflow.yml").read_text(encoding="utf-8").replace("{{ACTION_REF}}", ACTION_REF)
    dst.write_text(text, encoding="utf-8")
    print(f"wrote {os.path.relpath(dst, root)}: a card per spec requirement on every pull request")
    return 0


# --- what a pull request changed in a spec ------------------------------------

NOTRULES = re.compile(r"notRules\s*:?=\s*\[(.*?)\]", re.S)
NOTRULE_ID = re.compile(r'\(\s*"([A-Z][A-Z0-9-]*[a-z]*)"\s*,')


def declared_not_rules(proj):
    ids = set()
    for f in lean_files(proj):
        for block in NOTRULES.findall(f.read_text(encoding="utf-8")):
            ids |= set(NOTRULE_ID.findall(block))
    return ids


def git_show(root, ref, path):
    """A file's text at a git ref, or None when it didn't exist there."""
    rel = os.path.relpath(path, root)
    try:
        # "./" makes the path relative to root, not to the repository's top,
        # so a Spec Kit project inside a larger repository reads the right file.
        out = subprocess.run(["git", "show", f"{ref}:./{pathlib.Path(rel).as_posix()}"], cwd=root,
                             capture_output=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None
    return out.stdout.decode("utf-8")


# Classes, in the order the comment lists them. "attention" marks the ones a
# person should look at; --fail (the action's opt-in blocking) fails on them.
CHANGE_CLASSES = [
    ("changed-not-reread", True, "Changed; its rule was written from the old text"),
    ("removed-rule-left", True, "Removed; a rule still states it"),
    ("added-no-rule", True, "New; no rule states it yet"),
    ("changed-no-rule", True, "Changed; no rule states it"),
    ("changed-reread", False, "Changed; its rule was read again (it records the new text)"),
    ("added-ruled", False, "New, with a rule"),
    ("not-a-rule", False, "Added or changed; declared not a rule"),
    ("removed", False, "Removed, with its rule"),
]


class BaseUnreadable(Exception):
    pass


def changes(root, feat, base):
    """Requirements a change added, edited or removed since `base`, each with
    what its rules record now. Raises BaseUnreadable when git doesn't have
    `base`, so a shallow checkout isn't read as a brand-new spec."""
    try:
        subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"{base}^{{tree}}"], cwd=root,
                       capture_output=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        raise BaseUnreadable(base)
    spec = feat / "spec.md"
    head = read_spec(spec.read_text(encoding="utf-8"))
    before_text = git_show(root, base, spec)
    before = read_spec(before_text) if before_text is not None else []
    b, h = {r["id"]: r for r in before}, {r["id"]: r for r in head}
    refs = recorded_refs(feat / "tribrach")
    by_id = {}
    for ref in refs:
        by_id.setdefault(ref["id"], []).append(ref)
    nots = declared_not_rules(feat / "tribrach")
    out = []
    for rid in [r["id"] for r in head] + [r["id"] for r in before if r["id"] not in h]:
        old, new = b.get(rid), h.get(rid)
        if old and new and old["stamp"] == new["stamp"]:
            continue
        rules = by_id.get(rid, [])
        lean = sorted({r["lean"] or os.path.relpath(r["file"], root) for r in rules})
        if new is None:
            cls = "removed-rule-left" if rules else "removed"
        elif rid in nots and not rules:
            cls = "not-a-rule"
        elif old is None:
            cls = "added-ruled" if any(r["stamp"] == new["stamp"] for r in rules) else "added-no-rule"
        elif not rules:
            cls = "changed-no-rule"
        elif all(r["stamp"] == new["stamp"] for r in rules):
            cls = "changed-reread"
        else:
            cls = "changed-not-reread"
        out.append({"id": rid, "class": cls, "stamp": new["stamp"] if new else None,
                    "before": old["text"] if old else None,
                    "after": new["text"] if new else None, "rules": lean,
                    "attention": dict((c, a) for c, a, _ in CHANGE_CLASSES)[cls]})
    return {"format": "tribrach-speckit.spec-changes.v0", "feature": feat.name, "base": base,
            "new_spec": before_text is None, "changes": out}


def render_changes(ch, discuss_url=""):
    """The pull request comment: one line per requirement, grouped by class."""
    if not ch["changes"]:
        return ""
    lines = [f"<!-- tribrach-spec-changes:{ch['feature']} -->",
             f"## Spec changes: {ch['feature']}", ""]
    n = sum(1 for c in ch["changes"] if c["attention"])
    total = len(ch["changes"])
    lines.append(f"{total} requirement{'s' if total != 1 else ''} added, changed or removed"
                 + (f"; {n} to look at." if n else "; every one is covered by a rule that was read against it."))
    lines.append("")
    for cls, _, title in CHANGE_CLASSES:
        group = [c for c in ch["changes"] if c["class"] == cls]
        if not group:
            continue
        lines.append(f"**{title}**")
        lines.append("")
        for c in group:
            rules = f" (rule: {', '.join(f'`{r}`' for r in c['rules'])})" if c["rules"] else ""
            lines.append(f"- **{c['id']}**{rules}")
            if c["before"] is not None and c["after"] is not None:
                lines.append(f"  - before: {normalize(c['before'])}")
                lines.append(f"  - after: {normalize(c['after'])}")
                if cls == "changed-not-reread":
                    lines.append(f"  - if the meaning is the same, record `req \"{c['id']}\" \"{c['stamp']}\"` on the rule")
            elif c["after"] is not None:
                lines.append(f"  - {normalize(c['after'])}")
            else:
                lines.append(f"  - was: {normalize(c['before'])}")
        lines.append("")
    if n:
        lines.append("A rule written from old text may still be right. If the meaning didn't change, record the new "
                     "stamp on the rule; if it did, change the rule and its proof (`/speckit.tribrach.rules` does both). "
                     "If a change needs a decision, discuss it in an issue and link it here.")
        lines.append("")
    lines.append("<sub>Tribrach for Spec Kit · not blocking unless the workflow sets `spec-changes: fail`</sub>")
    return "\n".join(lines) + "\n"


def main(argv):
    args = list(argv)
    flag = lambda f: f in args and (args.remove(f) or True)
    as_json, force, is_hook, fail = flag("--json"), flag("--force"), flag("--hook"), flag("--fail")
    root = pathlib.Path.cwd()
    if "--root" in args:
        i = args.index("--root")
        root = pathlib.Path(args[i + 1])
        del args[i:i + 2]
    root = root.resolve()
    base = None
    if "--base" in args:
        i = args.index("--base")
        base = args[i + 1]
        del args[i:i + 2]
    if not args:
        print(__doc__)
        return 2
    cmd, rest = args[0], args[1:]
    if cmd == "requirements" and len(rest) == 1:
        reqs = read_spec(pathlib.Path(rest[0]).read_text(encoding="utf-8"))
        if as_json:
            print(json.dumps({"requirements": reqs, "duplicates": duplicates(reqs)}, indent=2, ensure_ascii=False))
        else:
            for r in reqs:
                flagged = "  [open question]" if r["unclear"] else ""
                print(f"req \"{r['id']}\" \"{r['stamp']}\"  {normalize(r['text'])}{flagged}")
            for d in duplicates(reqs):
                print(f"TRK0103 {d} is used twice; fix: give each requirement its own id", file=sys.stderr)
        return 0
    if cmd == "drift":
        if is_hook:
            return hook(root)
        found = drift(root, [pathlib.Path(p) for p in rest] or None)
        print(json.dumps(found, indent=2)) if as_json else sys.stdout.write(render_text(found) or "no drift\n")
        return 1 if found else 0
    if cmd == "links":
        found = link_findings(root)
        print(json.dumps(found, indent=2)) if as_json else sys.stdout.write(render_text(found) or "host links match the manifests\n")
        return 1 if found else 0
    if cmd == "scaffold" and len(rest) == 1:
        return scaffold(pathlib.Path(rest[0]).resolve(), force)
    if cmd == "check":
        feats = [pathlib.Path(p).resolve() for p in rest] or features(root)
        return check(root, feats)
    if cmd == "workflow":
        return workflow(root, force)
    if cmd == "changes" and len(rest) == 1 and base:
        try:
            ch = changes(root, pathlib.Path(rest[0]).resolve(), base)
        except BaseUnreadable:
            print(f"TRK0601 git has no commit or tree {base} (Tribrach.Spec.stamp is compared with the base's spec.md); "
                  "fix: fetch the base, e.g. actions/checkout with fetch-depth: 0", file=sys.stderr)
            return 3
        print(json.dumps(ch, indent=2, ensure_ascii=False)) if as_json else sys.stdout.write(render_changes(ch))
        return 1 if fail and any(c["attention"] for c in ch["changes"]) else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
