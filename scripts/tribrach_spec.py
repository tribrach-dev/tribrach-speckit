#!/usr/bin/env python3
"""Tribrach for Spec Kit: requirements, drift, scaffolding and checks.

Standard library only, so it runs wherever Spec Kit runs. The spec reader
and the stamp follow core's conformance cases (tests/conformance/spec.json
in github.com/tribrach-dev/tribrach), so this script and `lake exe cards
--spec` agree on every requirement and stamp.

    tribrach_spec.py feature [FEATURE_DIR] [--root DIR]
    tribrach_spec.py requirements SPEC.md [--json]
    tribrach_spec.py drift [FEATURE_DIR ...] [--root DIR] [--hook] [--json]
    tribrach_spec.py links [--root DIR] [--json]
    tribrach_spec.py scaffold FEATURE_DIR [--force]
    tribrach_spec.py check [FEATURE_DIR ...] [--root DIR] [--base REF [--require-ticket]]
    tribrach_spec.py tickets FEATURE_DIR --base REF [--root DIR] [--require-ticket]
    tribrach_spec.py workflow [--root DIR] [--force]
    tribrach_spec.py baseline [FEATURE_DIR ...] [--root DIR]
    tribrach_spec.py languages [--root DIR] [--json]
    tribrach_spec.py paths [--root DIR] [--json]
    tribrach_spec.py pins
    tribrach_spec.py guards CALLS.json ... [--json]
    tribrach_spec.py changes FEATURE_DIR --base REF [--root DIR] [--json] [--fail]
    tribrach_spec.py choices FEATURE_DIR (--pr N [--repo OWNER/NAME] | --comments FILE) [--bot LOGINS]

Diagnostics use the TRK prefix and name the Lean definition, the reason and
the fix.
"""

import base64
import gzip
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

# The core commit the scaffolded projects and the workflow pin. Bump it
# with the examples' lakefiles (tests/test_extension.py checks they agree).
CORE_REV = "e087f335bf081221a92642912a05c7c8913146b5"
LEAN_TOOLCHAIN = "leanprover/lean4:v4.36.0"
ACTION_REF = "tribrach-dev/tribrach-speckit@v0.2.0"
# The every-path check in CI (paths/action.yml at the same tag).
PATHS_ACTION_REF = ACTION_REF.replace("@", "/paths@")
# The tribrach-go commit whose tribrach-vet checks Go (every-path, links).
TRIBRACH_GO_REV = "bdf15a66eaa134868ad02b7302a68a4f7e776c92"
# The tribrach-rust commit whose `tribrach-rust calls` extracts Rust.
TRIBRACH_RUST_REV = "d989d55d5ea6a6c161cc34928c8e12b40e31e2d8"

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


def _list_start(t):
    return bool(re.match(r"[-*+] |[0-9]+[.)] ", t))


def read_spec(md, wrap=True):
    """Every requirement in a spec, in order: id, text, stamp, unclear. A
    requirement runs on over wrapped lines (Tribrach.Spec.read). wrap=False
    reads first lines only, as readers before 0.2.0 did: drift uses it to
    tell a stamp the old reader wrote from an edited requirement."""
    story, fence, comment, cont, found = None, False, False, False, []
    for line in md.split("\n"):
        t = line.strip(WS)
        if comment:
            comment, cont = "-->" not in t, False
        elif t.startswith("```") or t.startswith("~~~"):
            fence, cont = not fence, False
        elif fence:
            pass
        elif t.startswith("<!--"):
            comment, cont = "-->" not in t, False
        elif t.startswith("#"):
            story, cont = _story(t), False
        elif not t:
            cont = False
        else:
            r = _requirement_line(t)
            sc = _scenario_line(t) if not r and story is not None else None
            if r:
                found.append({"id": r[0], "text": r[1]})
                cont = True
            elif sc:
                found.append({"id": f"US{story}-AS{sc[0]}", "text": sc[1]})
                cont = True
            elif wrap and cont and (line[:1] in (" ", "\t") or not _list_start(t)):
                found[-1]["text"] += " " + t
            else:
                cont = False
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
        if nr and nr.get("stamp") and nr["stamp"] != r["stamp"]:
            line["status"], line["why"], line["was"] = "not-a-rule-changed", nr["why"], [nr["stamp"]]
        elif nr:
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
# A requirement declared not a rule, with the stamp of the text it was declared from.
NOT_REF = re.compile(r'notRule\s+"([A-Z][A-Z0-9-]*[a-z]*)"\s+"([0-9a-f]{16})"')
DEF = re.compile(r"^\s*(?:private\s+|protected\s+)?(?:def|abbrev|theorem)\s+([A-Za-z_][A-Za-z0-9_.']*)")
NAMESPACE = re.compile(r"^\s*namespace\s+(\S+)")


def write_lf(path, text):
    """Write text with LF line endings on every platform, so generated files
    don't flip to CRLF on Windows (git warns on every one)."""
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def find_root(start=None):
    """The Spec Kit project: the nearest folder at or above `start` (default
    the working directory) holding .specify/, else the project this script
    is installed in (.specify/extensions/tribrach/scripts), else `start`."""
    start = (start or pathlib.Path.cwd()).resolve()
    for d in (start, *start.parents):
        if (d / ".specify").is_dir():
            return d
    if HERE.parent.parent.name == "extensions" and HERE.parent.parent.parent.name == ".specify":
        return HERE.parents[3]
    return start


def feature_paths(root, named=None):
    """FEATURE_DIR and FEATURE_SPEC without needing a feature branch: a named
    folder, SPECIFY_FEATURE_DIRECTORY, .specify/feature.json, the git branch
    (specs/<branch>), or the only feature. None when it can't tell."""
    def ok(d):
        d = pathlib.Path(d)
        d = d if d.is_absolute() else root / d
        return d.resolve() if (d / "spec.md").is_file() else None

    tried = []
    if named:
        tried.append(ok(named) or ok(pathlib.Path("specs") / named))
    if os.environ.get("SPECIFY_FEATURE_DIRECTORY"):
        tried.append(ok(os.environ["SPECIFY_FEATURE_DIRECTORY"]))
    try:
        fd = json.loads((root / ".specify" / "feature.json").read_text(encoding="utf-8")).get("feature_directory")
        if fd:
            tried.append(ok(fd))
    except (OSError, ValueError, AttributeError):
        pass
    branch = os.environ.get("SPECIFY_FEATURE")
    if not branch:
        try:
            branch = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=root, capture_output=True,
                                    text=True, check=True).stdout.strip()
        except (subprocess.CalledProcessError, FileNotFoundError):
            branch = None
    if branch and branch != "HEAD":
        tried.append(ok(pathlib.Path("specs") / branch))
    specs = sorted(root.glob("specs/*/spec.md"))
    if len(specs) == 1:
        tried.append(specs[0].parent.resolve())
    for d in tried:
        if d:
            return {"FEATURE_DIR": str(d), "FEATURE_SPEC": str(d / "spec.md")}
    return None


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
            for m in NOT_REF.finditer(line):
                refs.append({"id": m.group(1), "stamp": m.group(2), "file": str(f), "line": n, "lean": name, "notRule": True})
    return refs


def drift(root, only=None):
    """Requirements edited since a rule recorded them, and refs to missing ids."""
    findings = []
    only = [p.resolve() for p in only] if only else None
    for feat in features(root):
        if only is not None and feat.resolve() not in only:
            continue
        spec = feat / "spec.md"
        md = spec.read_text(encoding="utf-8")
        reqs = {r["id"]: r for r in read_spec(md)}
        first_line = {r["id"]: r["stamp"] for r in read_spec(md, wrap=False)}
        for ref in recorded_refs(feat / "tribrach"):
            r = reqs.get(ref["id"])
            rel = os.path.relpath(ref["file"], root)
            if r is None:
                findings.append({"code": "TRK0102", "feature": feat.name, "id": ref["id"], "file": rel, "line": ref["line"], "lean": ref["lean"],
                                 "reason": f"{rel}:{ref['line']} records {ref['id']}, which {os.path.relpath(spec, root)} no longer has",
                                 "fix": "remove the ref (or the rule), or put the requirement back"})
            elif r["stamp"] != ref["stamp"] and ref.get("notRule"):
                findings.append({"code": "TRK0105", "feature": feat.name, "id": ref["id"], "file": rel, "line": ref["line"], "lean": ref["lean"],
                                 "was": ref["stamp"], "now": r["stamp"], "text": r["text"],
                                 "reason": f"{ref['id']} is declared not a rule at {rel}:{ref['line']}, and its text changed since, so no rule notices what the edit means",
                                 "fix": f"say whether it still isn't a rule (answer the pull request's \"Which wins?\" card, or decide here): if so record notRule \"{ref['id']}\" \"{r['stamp']}\" …; if it now describes behaviour, write a rule for it; if the edit was a mistake, revert it"})
            elif r["stamp"] != ref["stamp"] and ref["stamp"] == first_line.get(ref["id"]):
                findings.append({"code": "TRK0101", "feature": feat.name, "id": ref["id"], "file": rel, "line": ref["line"], "lean": ref["lean"],
                                 "was": ref["stamp"], "now": r["stamp"], "text": r["text"], "restamp": True,
                                 "reason": f"{ref['id']} wraps over several lines and the rule at {rel}:{ref['line']} holds the stamp of its first line only, "
                                           "written before 0.2.0 read whole requirements",
                                 "fix": f"check the rule also covers the requirement's later lines, then record req \"{ref['id']}\" \"{r['stamp']}\" (a one-time re-stamp)"})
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
            write_lf(state, digest + "\n")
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
        dst = proj / ("." + base if base in ("gitignore", "gitattributes") else base)
        text = src.read_text(encoding="utf-8")
        for k, v in subs.items():
            text = text.replace("{{" + k + "}}", v)
        if dst.exists() and not force:
            continue
        write_lf(dst, text)
    write_lf(proj / "lean-toolchain", LEAN_TOOLCHAIN + "\n")
    print(f"wrote {proj}: {name}.lean lists {len(reqs)} requirements with their stamps")
    return 0


def run(cmd, cwd):
    print("$ " + " ".join(cmd), flush=True)
    return subprocess.run(cmd, cwd=cwd).returncode


def tickets(root, feat, base, require=False):
    """Core's ticket gate (Tribrach.Tickets) on one feature: every requirement
    spec.md changed since `base` must be recorded for a ticket, with the text
    it replaced, and a ticket that changes one side of a rule conflict must
    cover the other side. Prints the gate's findings; returns 1 when there
    are any and `require` is set, 2 when it can't run, else 0. Needs the
    feature's project built (lake build)."""
    try:
        subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"{base}^{{tree}}"], cwd=root,
                       capture_output=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        print(f"TRK0601 can't read {base} to compare spec.md with; Lean: Tribrach.Tickets; "
              "fix: fetch the base, e.g. actions/checkout with fetch-depth: 0", file=sys.stderr)
        return 2
    before = git_show(root, base, feat / "spec.md")
    if before is None:
        print(f"{os.path.relpath(feat, root)}: new spec, nothing to compare with {base}")
        return 0
    proj = feat / "tribrach"
    name = os.path.relpath(feat, root)
    if subprocess.run(["lake", "build"], cwd=proj, capture_output=True).returncode != 0:
        print(f"TRK0402 {name}/tribrach doesn't build, so the ticket gate can't run; Lean: the feature's rules; "
              f"fix: lake build in {name}/tribrach", file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory() as tmp:
        base_md = pathlib.Path(tmp) / "spec.base.md"
        base_md.write_text(before, encoding="utf-8")
        cmd = ["lake", "exe", "cards", "--spec", "../spec.md", "--base", str(base_md)]
        out = subprocess.run(["lake", "exe", "cards", "conflicts", "--json"], cwd=proj, capture_output=True, text=True)
        try:
            if json.loads(out.stdout).get("format") == "tribrach.conflicts.v1":
                conflicts = pathlib.Path(tmp) / "conflicts.json"
                conflicts.write_text(out.stdout, encoding="utf-8")
                cmd += ["--conflicts", str(conflicts)]
        except (ValueError, AttributeError):
            pass
        res = subprocess.run(cmd + ["--json"], cwd=proj, capture_output=True, text=True)
    try:
        gate = json.loads(res.stdout)["tickets"]
        assert gate["format"] == "tribrach.tickets.v1" and gate["checked"]
    except (ValueError, KeyError, TypeError, AssertionError):
        print(f"TRK0403 {name}: the feature's `cards` gave no ticket gate (core before #132?); Lean: Tribrach.Tickets; "
              f"fix: pin core {CORE_REV[:7]} or later in {name}/tribrach/lakefile.toml and run lake update", file=sys.stderr)
        return 2
    if not gate["findings"]:
        n = len(gate["changes"])
        print(f"{name}: {n} requirement{'s' if n != 1 else ''} changed since {base}, each recorded for a ticket"
              if n else f"{name}: no requirement changed since {base}")
        return 0
    for f in gate["findings"]:
        print(f"{f['code']} {f['id']} {f['kind']}; Lean: Tribrach.Tickets; fix: {f['fix']}", file=sys.stderr)
    return 1 if require else 0


def check(root, feats, base=None, require_ticket=False):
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
        cmds = [["lake", "build"], ["lake", "exe", "cards", "--spec", "../spec.md", "--require-current"],
                ["lake", "exe", "cards", "conflicts"]]
        # The committed pages reviewers read without Lean must be current.
        if (proj / "RULES.md").exists():
            cmds.append(["lake", "exe", "cards", "--check", "RULES.md"])
        if (proj / "SPEC-CHECK.md").exists():
            cmds.append(["lake", "exe", "cards", "--spec", "../spec.md", "--check", "SPEC-CHECK.md"])
        built = True
        for cmd in cmds:
            if run(cmd, proj) != 0:
                status = 1
                if cmd[:2] == ["lake", "build"]:
                    built = False
                    break
        if base and built:
            status |= 1 if tickets(root, feat, base, require_ticket) != 0 else 0
    status |= 1 if paths(root, strict=False) == 1 else 0
    return status


def watch_cron(root):
    """A daily time (UTC, 06:xx) whose minute comes from the repository's name,
    so projects using the extension don't all run on the hour."""
    minute = int(stamp(root.resolve().name), 16) % 59 + 1
    return f"{minute} 6 * * *"


WORKFLOWS = (
    ("workflow.yml", "tribrach-spec.yml",
     "a card per spec requirement and the every-path check on every pull request"),
    ("watch.yml", "tribrach-watch.yml",
     "on every push to main and daily, one issue per rule weaker than its baseline, and the every-path check"),
    ("converse.yml", "tribrach-converse.yml",
     "answers /tribrach commands in pull requests, including /tribrach choose on a \"Which wins?\" card"),
)


def workflow(root, force=False):
    subs = {"ACTION_REF": ACTION_REF, "TRIBRACH_GO_REV": TRIBRACH_GO_REV,
            "CORE_REV": CORE_REV, "PATHS_ACTION_REF": PATHS_ACTION_REF, "CRON": watch_cron(root)}
    for template, name, what in WORKFLOWS:
        dst = root / ".github" / "workflows" / name
        if dst.exists() and not force:
            print(f"{dst} exists; leaving it (pass --force to rewrite it)")
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        text = (TEMPLATES / template).read_text(encoding="utf-8")
        for k, v in subs.items():
            text = text.replace("{{" + k + "}}", v)
        write_lf(dst, text)
        print(f"wrote {os.path.relpath(dst, root)}: {what}")
    missing = [f for f in features(root) if not (f / "tribrach" / "EVIDENCE.json").exists()]
    for f in missing:
        print(f"TRK0801 {os.path.relpath(f, root)} has no evidence baseline, so the watch skips it; "
              f"Lean: the feature's rules; fix: tribrach_spec.py baseline {os.path.relpath(f, root)} "
              "and commit tribrach/EVIDENCE.json")
    return 0


def baseline(root, feats):
    """Write each feature's evidence report as the baseline the watch compares with."""
    if shutil.which("lake") is None:
        print("TRK0401 lake isn't on PATH; Lean: none; fix: install elan (https://github.com/leanprover/elan)", file=sys.stderr)
        return 2
    status = 0
    for feat in feats:
        proj = feat / "tribrach"
        if run(["lake", "build", "report"], proj) != 0:
            print(f"TRK0802 {os.path.relpath(feat, root)}: the rules don't build, so there is no evidence to record; "
                  "Lean: the feature's rules; fix: lake build in its tribrach/ folder", file=sys.stderr)
            status = 1
            continue
        out = subprocess.run(["lake", "exe", "report", "--json"], cwd=proj, capture_output=True, text=True)
        if out.returncode != 0:
            sys.stderr.write(out.stderr)
            status = 1
            continue
        write_lf(proj / "EVIDENCE.json", out.stdout)
        print(f"wrote {os.path.relpath(proj / 'EVIDENCE.json', root)}: commit it; the watch compares main with it")
    return status


# --- one rule, every path (core tests/conformance/calls.json) ----------------

PREFIX = "tribrach:"
ARITY = {"link": 1, "stamp": 1, "pure": 0, "step": 1, "guard": 1, "exempt": 1}


def split_args(text):
    """Split on runs of spaces/tabs, keeping «...» groups whole."""
    args, cur, quoted = [], "", False
    for ch in text:
        if ch == "«":
            quoted = True
        elif ch == "»":
            quoted = False
        if ch in " \t" and not quoted:
            if cur:
                args.append(cur)
            cur = ""
        else:
            cur += ch
    if cur:
        args.append(cur)
    return args


def parse_annotation(text):
    """Comment text after its // or # marker -> directive dict, error dict or
    None (core tests/conformance/annotations.json)."""
    if not text.startswith(PREFIX):
        return None
    rest = text[len(PREFIX):]
    words = split_args(rest.rstrip())
    name, args = (words[0], words[1:]) if words and not rest.startswith((" ", "\t")) else ("", words)
    if name not in ARITY:
        return {"error": "unknown-directive"}
    if len(args) < ARITY[name]:
        return {"error": "missing-argument"}
    if len(args) > ARITY[name]:
        return {"error": "extra-argument"}
    if name in ("link", "guard", "exempt"):
        return {"directive": name, "lean": args[0]}
    if name == "stamp":
        return {"directive": "stamp", "stamp": args[0]} if re.fullmatch(r"[0-9a-f]{16}", args[0]) else {"error": "bad-stamp"}
    if name == "step":
        return {"directive": "step", "step": args[0]} if args[0] in ("lock", "read", "write", "unlock") else {"error": "bad-step"}
    return {"directive": "pure"}


def _reaches(by, calls):
    seen, todo, out = set(), list(calls), set()
    while todo:
        n = todo.pop()
        if n in seen or n not in by:
            continue
        seen.add(n)
        out |= set(by[n].get("links", []))
        todo += by[n].get("calls", [])
    return out


def guard_findings(functions):
    """Callers of a guarded source must reach a function linked to its rule
    (core tests/conformance/guards.json)."""
    by = {f["name"]: f for f in functions}
    linked = {x for f in functions for x in f.get("links", [])}
    out = [{"code": "no-predicate", "lean": x}
           for x in sorted({x for f in functions for x in f.get("guards", [])} - linked)]
    for c in functions:
        calls = c.get("calls", [])
        ok = set(c.get("links", [])) | set(c.get("guards", [])) | set(c.get("exempt", [])) | _reaches(by, calls)
        for n in calls:
            for x in by.get(n, {}).get("guards", []):
                if x not in ok:
                    out.append({"code": "unguarded", "caller": c["name"], "source": n, "lean": x})
        guarded_called = {x for n in calls for x in by.get(n, {}).get("guards", [])}
        for x in c.get("exempt", []):
            if x not in guarded_called:
                out.append({"code": "exempt-unused", "caller": c["name"], "lean": x})
    key = lambda f: (f["code"], f.get("caller", ""), f.get("source", ""), f["lean"])
    return sorted({tuple(sorted(f.items())): f for f in out}.values(), key=key)


def calls_findings(doc):
    """The every-path findings for one tribrach.calls.v1 call graph (core
    tests/conformance/calls.json)."""
    out, functions, seen = [], [], set()
    for f in doc["functions"]:
        if f["id"] in seen:
            out.append({"code": "duplicate-id", "function": f["id"]})
            continue
        seen.add(f["id"])
        g = {"name": f["id"], "calls": f.get("calls", [])}
        for a in f.get("annotations", []):
            d = parse_annotation(a["text"])
            if d is None:
                continue
            if "error" in d:
                out.append({"code": "bad-annotation", "function": f["id"], "text": a["text"], "error": d["error"]})
            elif d["directive"] in ("link", "guard", "exempt"):
                g.setdefault({"link": "links", "guard": "guards", "exempt": "exempt"}[d["directive"]], []).append(d["lean"])
        functions.append(g)
    found = guard_findings(functions)
    # Public surface: in a file holding a linked function, every public
    # function is linked itself or exempt from a rule linked in that file
    # (replay only runs linked functions). Such an exemption counts as used.
    by_id = {g["name"]: g for g in functions}
    linked_in = {}
    for f in doc["functions"]:
        if f["id"] in by_id:
            linked_in.setdefault(f["file"], set()).update(by_id[f["id"]].get("links", []))
    surface = set()
    for f in doc["functions"]:
        g = by_id.get(f["id"])
        rules = linked_in.get(f["file"], set())
        if g is None or not f.get("public") or not rules or g.get("links"):
            continue
        used = set(g.get("exempt", [])) & rules
        if used:
            surface |= {(f["id"], x) for x in used}
        else:
            out.append({"code": "unbound-public", "function": f["id"], "file": f["file"]})
    found = [x for x in found if not (x["code"] == "exempt-unused" and (x["caller"], x["lean"]) in surface)]
    unresolved = {}
    for u in doc.get("unresolved", []):
        unresolved[u["from"]] = unresolved.get(u["from"], 0) + 1
    for c in sorted({f["caller"] for f in found if f["code"] == "unguarded" and f["caller"] in unresolved}):
        out.append({"code": "not-followed", "caller": c, "count": unresolved[c]})
    key = lambda f: (f["code"], f.get("caller", f.get("function", "")), f.get("source", ""), f.get("lean", ""), f.get("text", ""))
    return sorted(out + found, key=key)


# code, blocks the check, message
GUARD_CODES = {
    "unguarded": ("TRK0701", True, lambda f, w: f"TRK0701 {w(f['caller'])} reads {w(f['source'])} (guard {f['lean']}) "
                  f"without reaching a function linked to {f['lean']}; fix: apply the shared check on this path, "
                  f"or mark it tribrach:exempt {f['lean']} and say why"),
    "no-predicate": ("TRK0702", True, lambda f, w: f"TRK0702 a guard names {f['lean']} but no function links it; "
                     f"fix: mark the function that applies the rule tribrach:link {f['lean']}"),
    "exempt-unused": ("TRK0703", False, lambda f, w: f"TRK0703 {w(f['caller'])} is exempt from {f['lean']} but reads "
                      f"nothing it guards; fix: remove the tribrach:exempt line"),
    "not-followed": ("TRK0704", False, lambda f, w: f"TRK0704 {w(f['caller'])} has {f['count']} call(s) the extractor "
                     f"couldn't follow; one may apply the check (Tribrach.calls: static calls only)"),
    "bad-annotation": ("TRK0705", True, lambda f, w: f"TRK0705 {w(f['function'])}: '{f['text']}' is not a Tribrach "
                       f"annotation ({f['error']}); fix: write tribrach:guard, link or exempt with one Lean name"),
    "unbound-public": ("TRK0707", True, lambda f, w: f"TRK0707 {w(f['function'])} is public in a file with a linked "
                       f"function but is neither linked nor exempt (Tribrach replays only linked functions); fix: link it "
                       f"to the Lean definition it computes, or mark it tribrach:exempt with the rule and say why"),
    "duplicate-id": ("TRK0705", True, lambda f, w: f"TRK0705 two functions have the id {f['function']}; "
                     f"fix: report the extractor's bug (ids must be unique)"),
}


def guards(paths, as_json=False):
    """Check every call graph; exit 1 when a path skips its rule."""
    status, report = 0, []
    for p in paths:
        doc = json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
        where = {f["id"]: f"{f['file']}:{f['line']}" for f in doc.get("functions", [])}
        w = lambda i: f"{i} ({where[i]})" if i in where else i
        for f in calls_findings(doc):
            code, blocks, msg = GUARD_CODES[f["code"]]
            status |= 1 if blocks else 0
            report.append({**f, "trk": code, "language": doc.get("language"), "precision": doc.get("precision"),
                           "message": msg(f, w)})
    if as_json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        for r in report:
            print(r["message"])
    return status


# --- languages and config -----------------------------------------------------

LANG_MARKERS = [
    ("go", lambda d: (d / "go.mod").exists()),
    ("typescript", lambda d: (d / "tsconfig.json").exists() or _package_has_typescript(d / "package.json")),
    ("python", lambda d: any((d / n).exists() for n in ("pyproject.toml", "setup.py", "requirements.txt"))),
    ("rust", lambda d: (d / "Cargo.toml").exists()),
    ("swift", lambda d: (d / "Package.swift").exists()),
]
ALWAYS_SKIP = {".git", ".specify", ".lake", "node_modules", "vendor", ".build", "target", "dist", ".venv", "venv"}
# Extractors writing tribrach.calls.v1, by language: the command, its
# arguments for an output file (run in the project's folder) and how to
# install the pinned version. Go is checked by tribrach-vet itself.
EXTRACTORS = {
    "rust": ("tribrach-rust", lambda out: ["calls", "--crate", ".", "--out", out],
             f"cargo install --locked --git https://github.com/tribrach-dev/tribrach-rust "
             f"--rev {TRIBRACH_RUST_REV} tribrach-rust"),
}
GO_INSTALL = f"go install github.com/tribrach-dev/tribrach-go/cmd/tribrach-vet@{TRIBRACH_GO_REV}"


def pins():
    """The pinned checkers, as `name=value` lines for a workflow's outputs."""
    return {"core": CORE_REV, "go": TRIBRACH_GO_REV, "rust": TRIBRACH_RUST_REV}


def _package_has_typescript(p):
    try:
        pkg = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return any("typescript" in (pkg.get(k) or {}) for k in ("dependencies", "devDependencies"))


def _yaml_value(v):
    v = v.split(" #")[0].strip()
    if v.startswith("[") and v.endswith("]"):
        return [x.strip().strip("'\"") for x in v[1:-1].split(",") if x.strip()]
    return v.strip("'\"")


def read_config(root):
    """tribrach-config.yml then local-config.yml under .specify/extensions/tribrach.
    The small YAML subset the template uses: `key: value`, `key: [a, b]` and
    one level of `key:` with indented `name: value` lines."""
    cfg = {"languages": "auto", "guards": "on", "extractors": {}, "skip": []}
    folder = root / ".specify" / "extensions" / "tribrach"
    for name in ("tribrach-config.yml", "local-config.yml"):
        try:
            lines = (folder / name).read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        parent = None
        for line in lines:
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            key, _, val = line.strip().partition(":")
            if line[0] in " \t" and parent is not None:
                cfg.setdefault(parent, {})[key.strip()] = _yaml_value(val)
            elif val.split(" #")[0].strip():
                cfg[key.strip()], parent = _yaml_value(val), None
            else:
                parent = key.strip()
                cfg[parent] = {}
    return cfg


def _walk_dirs(root, skip):
    for d, subdirs, _ in os.walk(root):
        subdirs[:] = [s for s in subdirs if s not in ALWAYS_SKIP and
                      os.path.relpath(os.path.join(d, s), root).replace(os.sep, "/") + "/" not in skip]
        yield pathlib.Path(d)


def languages(root, cfg=None):
    """{language: [project folders]} from the files each language's projects
    keep at their root, or the config's list."""
    cfg = cfg or read_config(root)
    skip = {s.rstrip("/") + "/" for s in cfg.get("skip", [])}
    found = {}
    for d in _walk_dirs(root, skip):
        for lang, test in LANG_MARKERS:
            if test(d):
                found.setdefault(lang, []).append(os.path.relpath(d, root).replace(os.sep, "/"))
    chosen = cfg.get("languages", "auto")
    if isinstance(chosen, list):
        found = {k: v for k, v in found.items() if k in chosen}
    return found


ANNOTATED = re.compile(r"^\s*(?://|#)tribrach:(?:guard|exempt|link)\b", re.M)


def _annotated(folder, exts):
    for d in _walk_dirs(folder, set()):
        for p in d.iterdir():
            if p.suffix in exts and p.is_file():
                try:
                    if ANNOTATED.search(p.read_text(encoding="utf-8")):
                        return True
                except (OSError, UnicodeDecodeError):
                    pass
    return False


EXTS = {"go": {".go"}, "typescript": {".ts", ".tsx"}, "python": {".py"}, "rust": {".rs"}, "swift": {".swift"}}


def paths(root, as_json=False, strict=True):
    """The every-path check for each language in the project: tribrach-vet for
    Go, an extractor plus `guards` for the rest. Exit 1 when a path skips its
    rule; 2 when a language with annotations has no checker here."""
    cfg = read_config(root)
    if str(cfg.get("guards", "on")).lower() in ("off", "false", "no"):
        print("every-path check off (tribrach-config.yml guards: off)")
        return 0
    status = 0
    for lang, folders in sorted(languages(root, cfg).items()):
        for rel in folders:
            folder = root / rel
            if not _annotated(folder, EXTS[lang]):
                continue
            if lang == "go":
                vet = shutil.which("tribrach-vet")
                if vet is None:
                    status = max(status, _missing(rel, "Go", "tribrach-vet", GO_INSTALL, strict))
                    continue
                if run(["go", "vet", f"-vettool={vet}", "./..."], folder):
                    status = max(status, 1)
                    continue
                _go_warnings(vet, folder)
                continue
            ex = EXTRACTORS.get(lang)
            if ex is None:
                print(f"note: {rel} ({lang}) has Tribrach annotations; its extractor isn't available yet, so the "
                      f"every-path check doesn't run there")
                continue
            if shutil.which(ex[0]) is None:
                status = max(status, _missing(rel, lang, ex[0], ex[2], strict))
                continue
            out = pathlib.Path(tempfile.mkdtemp(prefix="tribrach-")) / f"calls-{lang}.json"
            if run([ex[0], *ex[1](str(out))], folder) != 0:
                status = max(status, 2)
                continue
            status = max(status, guards([out], as_json))
    return status


def _missing(rel, lang, tool, install, strict):
    msg = f"{rel} ({lang}) has Tribrach annotations and {tool} isn't on PATH; fix: {install}"
    if strict:
        print("TRK0706 " + msg, file=sys.stderr)
        return 2
    print("note: " + msg)
    return 0


def _go_warnings(vet, folder):
    """An exemption that excuses nothing is a warning (TRK0703 elsewhere);
    vet has no warnings, so tribrach-vet reports it only when asked."""
    out = subprocess.run(["go", "vet", f"-vettool={vet}", "-unused-exemptions", "./..."], cwd=folder,
                         capture_output=True, text=True)
    for line in out.stderr.splitlines():
        if "TRG1203" in line:
            print("warning: " + line.strip())

# --- "Which wins?": a person's choice, recorded in the spec --------------------

CHOICE_MARK = "<!-- tribrach-choice:"
DEFAULT_BOTS = "github-actions[bot],tribrach-verification[bot]"
NEXT_STEP = {
    "revert": "revert the edit to {ids}, so the requirements are as they were",
    "wins": "change {ids} to agree, then the rules (and their stamps) and the code",
    "narrow": "reword {ids} so it leaves the case alone, then its rule and stamp",
    "discuss": "nothing yet: settle it, then answer the card again",
    "restamp": "nothing more: the not-a-rule entry of {ids} now records the new text",
    "write-rule": "write a rule for {ids} (`req` with its stamp) and drop its not-a-rule entry",
}


def choice_records(comments, bots=DEFAULT_BOTS):
    """tribrach.choice.v1 records from the bot's own replies, oldest first;
    a later answer to the same decision replaces an earlier one."""
    allowed = {b.strip() for b in bots.split(",") if b.strip()}
    found = {}
    for c in comments:
        if (c.get("user") or {}).get("login") not in allowed:
            continue
        m = re.search(re.escape(CHOICE_MARK) + r"([A-Za-z0-9+/=]+) -->", c.get("body") or "")
        if not m:
            continue
        try:
            rec = json.loads(gzip.decompress(base64.b64decode(m.group(1))))
        except (ValueError, OSError):
            continue
        if rec.get("format") == "tribrach.choice.v1":
            found[rec["decision"]["id"]] = rec
    return list(found.values())


def clarification(rec):
    """One Spec Kit clarification bullet (`- Q: … → A: …`) for a choice."""
    o, d = rec["option"], rec["decision"]
    who = f"@{rec['by']}" if rec.get("by") else "a maintainer"
    where = rec.get("comment") or (f"pull request #{rec['pr']}" if rec.get("pr") else "the pull request")
    stamps = ", ".join(f"{r['id']} `{r['stamp']}`" for r in d.get("requirements", []))
    return (f"- Q: {d['question']} → A: {o['letter']}. {o['label']} "
            f"(chosen by {who} on {(rec.get('at') or '')[:10] or 'the pull request'}, {where}; "
            f"decision `{d['id']}`; stamps {stamps})")


def add_clarification(md, rec):
    """The spec with the choice under ## Clarifications / ### Session DATE,
    as Spec Kit's clarify step writes them. Requirements are untouched, so
    no stamp changes. Returns (text, added)."""
    line = clarification(rec)
    key = rec.get("comment") or f"decision `{rec['decision']['id']}`"
    if key in md and f"A: {rec['option']['letter']}. " in md:
        return md, False
    lines = md.split("\n")
    session = f"### Session {(rec.get('at') or '')[:10] or 'undated'}"
    heads = [i for i, l in enumerate(lines) if l.startswith("## ")]
    clar = next((i for i in heads if lines[i].strip().lower() == "## clarifications"), None)
    if clar is None:
        at = next((i for i in heads if lines[i].lower().startswith("## user scenarios")), heads[0] if heads else len(lines))
        lines[at:at] = ["## Clarifications", "", session, "", line, ""]
        return "\n".join(lines), True
    end = next((i for i in heads if i > clar), len(lines))
    sess = next((i for i in range(clar, end) if lines[i].strip() == session), None)
    if sess is None:
        while end > clar + 1 and not lines[end - 1].strip():
            end -= 1
        lines[end:end] = ["", session, "", line]
        return "\n".join(lines), True
    last = sess + 1
    for i in range(sess + 1, end):
        if lines[i].startswith("### "):
            break
        if lines[i].strip():
            last = i
    lines[last + 1:last + 1] = [line] if last > sess + 1 else ["", line]
    return "\n".join(lines), True


def restamp_not_rules(proj, reqs, ids):
    """Record the current stamp on the not-a-rule entries of `ids`."""
    now = {r["id"]: r["stamp"] for r in reqs}
    changed = []
    for f in lean_files(proj):
        text = f.read_text(encoding="utf-8")
        new = NOT_REF.sub(lambda m: f'notRule "{m.group(1)}" "{now[m.group(1)]}"' if m.group(1) in ids and m.group(1) in now else m.group(0), text)
        if new != text:
            write_lf(f, new)
            changed.append(f)
    return changed


def pr_comments(pr, repo):
    repo = repo or os.environ.get("GITHUB_REPOSITORY")
    if not repo:
        url = subprocess.run(["git", "remote", "get-url", "origin"], capture_output=True, text=True).stdout.strip()
        m = re.search(r"github\.com[:/]([^/]+/[^/.]+)", url)
        repo = m.group(1) if m else None
    if not repo:
        return None
    out, page = [], 1
    while True:
        r = subprocess.run(["gh", "api", f"repos/{repo}/issues/{pr}/comments?per_page=100&page={page}"],
                           capture_output=True, text=True)
        if r.returncode != 0:
            return None
        batch = json.loads(r.stdout or "[]")
        out += batch
        if len(batch) < 100:
            return out
        page += 1


def choices(root, feat, comments, bots=DEFAULT_BOTS):
    """Write each answered "Which wins?" card that names this feature's
    requirements into its spec's Clarifications, and do what needs no
    judgement (a restamp). Prints the follow-up each choice names."""
    spec = feat / "spec.md"
    md = spec.read_text(encoding="utf-8")
    reqs = read_spec(md)
    have = {r["id"] for r in reqs}
    recs = [r for r in choice_records(comments, bots)
            if any(x["id"] in have for x in r["decision"].get("requirements", []))]
    if not recs:
        print(f"no answered decision for {os.path.relpath(feat, root)}")
        return 0
    for rec in recs:
        md, added = add_clarification(md, rec)
        o = rec["option"]
        ids = ", ".join(o.get("requirements") or []) or "the requirements"
        if o["effect"] == "restamp":
            for f in restamp_not_rules(feat / "tribrach", reqs, set(o.get("requirements") or [])):
                print(f"restamped {os.path.relpath(f, root)}")
        state = "recorded" if added else "already recorded"
        print(f"{state}: {rec['decision']['id']} -> {o['letter']}. {o['label']}; next: {NEXT_STEP.get(o['effect'], 'the change it names').format(ids=ids)}")
    write_lf(spec, md if md.endswith("\n") else md + "\n")
    return 0


# --- what a pull request changed in a spec ------------------------------------

NOTRULES = re.compile(r"notRules\s*:?=\s*\[(.*?)\]", re.S)
NOTRULE_ID = re.compile(r'(?:\(|notRule)\s*"([A-Z][A-Z0-9-]*[a-z]*)"\s*[,"]')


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
    ("not-a-rule-changed", True, "Changed; declared not a rule from the old text (is the change meant?)"),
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
        rules = [r for r in by_id.get(rid, []) if not r.get("notRule")]
        stamped_not = [r for r in by_id.get(rid, []) if r.get("notRule")]
        lean = sorted({r["lean"] or os.path.relpath(r["file"], root) for r in rules})
        if new is None:
            cls = "removed-rule-left" if rules else "removed"
        elif rid in nots and not rules and any(r["stamp"] != new["stamp"] for r in stamped_not):
            cls = "not-a-rule-changed"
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
    require_ticket = flag("--require-ticket")
    root = None
    if "--root" in args:
        i = args.index("--root")
        root = pathlib.Path(args[i + 1]).resolve()
        del args[i:i + 2]
    root = root or find_root()
    def opt(name):
        if name in args:
            i = args.index(name)
            v = args[i + 1]
            del args[i:i + 2]
            return v
        return None
    base, pr, repo, comments_file, bot = opt("--base"), opt("--pr"), opt("--repo"), opt("--comments"), opt("--bot")
    if not args:
        print(__doc__)
        return 2
    cmd, rest = args[0], args[1:]
    if cmd == "feature" and len(rest) <= 1:
        found = feature_paths(root, rest[0] if rest else None)
        if found is None:
            names = [p.parent.relative_to(root).as_posix() for p in sorted(root.glob("specs/*/spec.md"))]
            print("TRK0104 can't tell which feature to use (no feature branch, SPECIFY_FEATURE_DIRECTORY or "
                  ".specify/feature.json; Tribrach.Spec reads one spec.md); fix: name the feature folder, one of: "
                  + (", ".join(names) or "none yet, so run the specify step first"), file=sys.stderr)
            return 1
        print(json.dumps(found))
        return 0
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
        return check(root, feats, base, require_ticket)
    if cmd == "tickets" and len(rest) == 1 and base:
        return tickets(root, pathlib.Path(rest[0]).resolve(), base, require_ticket)
    if cmd == "languages" and not rest:
        langs = languages(root)
        print(json.dumps(langs, indent=2) if as_json else "\n".join(f"{k}: {', '.join(v)}" for k, v in sorted(langs.items())))
        return 0
    if cmd == "paths" and not rest:
        return paths(root, as_json)
    if cmd == "pins" and not rest:
        print("\n".join(f"{k}={v}" for k, v in pins().items()))
        return 0
    if cmd == "guards" and rest:
        return guards(rest, as_json)
    if cmd == "workflow":
        return workflow(root, force)
    if cmd == "baseline":
        feats = [pathlib.Path(p).resolve() for p in rest] or features(root)
        return baseline(root, feats)
    if cmd == "choices" and len(rest) == 1:
        feat = pathlib.Path(rest[0]).resolve()
        bots = DEFAULT_BOTS
        comments = None
        if comments_file:
            comments = json.loads(pathlib.Path(comments_file).read_text(encoding="utf-8"))
        elif pr:
            comments = pr_comments(pr, repo)
        if comments is None:
            print("TRK0901 can't read the pull request's comments (Tribrach.Cards conflicts and the spec check decide what is asked; "
                  "the bot's reply records the answer); fix: pass --pr N with gh signed in, or --comments FILE", file=sys.stderr)
            return 2
        return choices(root, feat, comments, bot or bots)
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
