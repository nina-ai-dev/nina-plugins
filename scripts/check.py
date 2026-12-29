#!/usr/bin/env python3
"""check.py: a marketplace's listing is sound (this repository's CI, and anyone's for their own marketplace).

  python3 scripts/check.py [MARKETPLACE_DIR] [--fetch]

The listing: .nina-plugin/marketplace.json, its name and each plugin's a lowercase name (letters, digits, -), once
each; each with its category (its place in her settings' tree) and its targets (the devices it is deployed on: host,
android, ios; the same as its plugin.yaml's), each source one Nina knows (a ./path inside the repository, github, git, builtin). With --fetch, each github
or git source is fetched at its ref (and its pinned sha) and its plugin.yaml must carry the listed name, as
nina-plugin install requires; and its web/ cards must talk to Nina only through her panel (/api/do, /api/state,
/api/events): no Home Assistant service call (callService, callWS, callApi, /api/services), since a card in Home
Assistant's frontend is handed its hass object and could act around her rules (the user's actuation policy). A plugin
whose plugin.yaml declares a process (process: exec:) and no module (module: wasm:) fails: Nina runs modules only
since 2026-12-09 (plugin-unification), and refuses such a plugin at install. With --ontology DIR (nina-narratives'
ontology folder) each plugin must also be tied to her ontology (DIR/providers.py --strict: its ontology.yaml names
every tool as a read or a deed on a class, its readings and the skills it provides): Nina hides a tool its adapter
does not name (nina-narratives methodology/ONTOLOGY-FIRST.md). A builtin's data part is reported, not failed, until
the app honours its adapter. A plugin that brings rules of its own (module: package:) is listed with their pin,
package_sha256 (what a person trusts when installing: Nina loads its rules only when their digest is that), and with
--fetch the pinned commit's package must have that digest (nina-live's ontolink.Digest). What an install brings along
(brings:) must be plugins of the same listing."""
import json
import os
import re
import subprocess
import sys
import tempfile

NAME = re.compile(r"^[a-z0-9-]{1,64}$")


def categories(m):
    """The listing's enumeration: every category a plugin of it may say (branch, or branch/group)."""
    out = set()
    for b in m.get("categories", []):
        names = [b.get("name", "")] + [g.get("name", "") for g in b.get("groups", [])]
        for x in [b] + b.get("groups", []):
            if not NAME.match(x.get("name", "")) or not x.get("title"):
                fail("categories: %r (a lowercase name and a title)" % x)
        new = [names[0]] + ["%s/%s" % (names[0], g) for g in names[1:]]
        if len(set(new)) != len(new) or out & set(new):
            fail("categories: %s listed twice" % names[0])
        out |= set(new)
    return out


def category(name, entry, known, path=None):
    """The plugin's tag is its plugin.yaml's; the listing's copy (it places a plugin not installed yet) is one of the
    enumeration, and the same as the tag."""
    c = entry.get("category", "")
    if c not in known:
        fail("%s: category %r is not in this listing's categories (%s)" % (name, c, ", ".join(sorted(known))))
    if path is None:
        return
    for line in open(os.path.join(path, "plugin.yaml")):
        m = re.match(r"^category:\s*['\"]?([^'\"#\s]+)", line)
        if m and m.group(1) != c:
            fail("%s: listed under %s, its plugin.yaml says %s" % (name, c, m.group(1)))


TARGETS = ("host", "android", "ios")  # nina-live market/targets.go: a computer (Pi, PC), her app on Android, on iOS


def yaml_targets(path):
    """A plugin.yaml's targets (targets: [a, b], or a block list under targets:); None when it says none."""
    lines = open(os.path.join(path, "plugin.yaml")).read().splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"^targets:\s*(.*?)\s*(#.*)?$", line)
        if not m:
            continue
        v = m.group(1)
        if v.startswith("["):
            return [x.strip().strip("'\"") for x in v.strip("[]").split(",") if x.strip()]
        out = []
        for l in lines[i + 1:]:
            mm = re.match(r"^\s+-\s*['\"]?([\w-]+)", l)
            if not mm:
                break
            out.append(mm.group(1))
        return out
    return None


def targets(name, entry, path=None, strict=True):
    """The devices it is deployed on (the user, 2026-12-19: "we need the tag in plugin, which is reflected in
    marketplace, and installation on device should match this tag"): the listing's copy is required, known and once
    each, and the same as its plugin.yaml's. A pinned release from before the tag (strict=False) is reported until its
    next release, as Nina reads the listing's copy then."""
    t = entry.get("targets")
    if not t or not isinstance(t, list):
        fail("%s: no targets (the devices it is deployed on: %s)" % (name, ", ".join(TARGETS)))
    if len(set(t)) != len(t) or any(x not in TARGETS for x in t):
        fail("%s: targets %r (each once, of %s)" % (name, t, ", ".join(TARGETS)))
    if path is None:
        return
    own = yaml_targets(path)
    if own is None:
        if strict:
            fail("%s: its plugin.yaml says no targets (the listing says %s)" % (name, ", ".join(t)))
        print("note %s: its pinned plugin.yaml says no targets yet; the listing's %s count until its next release" % (name, ", ".join(t)))
    elif sorted(own) != sorted(t):
        fail("%s: listed for %s, its plugin.yaml says %s" % (name, ", ".join(t), ", ".join(own)))


def brings(m):
    """Each plugin a listing says an install brings along (brings: nina-live market.Entry.Brings, e.g. a device plugin's
    household) is another plugin of the same listing: her store installs it from there."""
    names = {e.get("name") for e in m.get("plugins", [])}
    for e in m.get("plugins", []):
        b = e.get("brings")
        if b is None:
            continue
        if not isinstance(b, list) or not all(isinstance(x, str) for x in b) or len(set(b)) != len(b):
            fail("%s: brings %r (a list of plugin names, each once)" % (e.get("name"), b))
        for x in b:
            if x == e.get("name") or x not in names:
                fail("%s: brings %s, which is %s" % (e.get("name"), x, "itself" if x == e.get("name") else "not in this listing"))


def replaced_by(m):
    """A listing's replaced_by (nina-live market.Entry.ReplacedBy): the plugins a Nina that knows it installs in this
    one's place, and replaces it with where it is installed. Each another plugin of the same listing."""
    names = {e.get("name") for e in m.get("plugins", [])}
    for e in m.get("plugins", []):
        r = e.get("replaced_by")
        if r is None:
            continue
        if not isinstance(r, list) or not r or not all(isinstance(x, str) for x in r) or len(set(r)) != len(r):
            fail("%s: replaced_by %r (a list of plugin names, each once)" % (e.get("name"), r))
        for x in r:
            if x == e.get("name") or x not in names:
                fail("%s: replaced_by %s, which is %s" % (e.get("name"), x, "itself" if x == e.get("name") else "not in this listing"))


ONTOLOGY_DIGEST = re.compile(r"^[0-9a-f]{12}$")


def semver(v):
    return tuple(int(x) for x in v.split(".")) if re.match(r"^\d+\.\d+\.\d+$", v or "") else None


def versions(name, entry):
    """A listing's versions (nina-live market.Entry.Versions), newest first: what a Nina that knows them installs, the
    first whose ontologies name hers; the top level stays what an older Nina installs. Each {version, source (github,
    a full commit), ontologies (her ontology's digests, 12 hex digits: `nina-plugin ontology DIR`), package_sha256?,
    certificate?}. Returns them, to be fetched."""
    vs = entry.get("versions")
    if vs is None:
        return []
    if not isinstance(vs, list) or not vs:
        fail("%s: versions %r (a list, newest first)" % (name, vs))
    last = None
    for v in vs:
        if not isinstance(v, dict) or set(v) - {"version", "source", "ontologies", "package_sha256", "certificate"}:
            fail("%s: versions item %r (version, source, ontologies, package_sha256, certificate)" % (name, v))
        sv = semver(v.get("version"))
        if sv is None:
            fail("%s: versions item's version %r (MAJOR.MINOR.PATCH)" % (name, v.get("version")))
        if last is not None and not sv < last:
            fail("%s: versions out of order at %s (newest first, each once)" % (name, v["version"]))
        last = sv
        s = v.get("source") or {}
        if s.get("source") != "github" or not re.match(r"^[\w.-]+/[\w.-]+$", s.get("repo", "")) \
                or not re.match(r"^[0-9a-f]{40}$", s.get("sha", "")):
            fail("%s %s: source %r (github, owner/repo, a full commit)" % (name, v["version"], s))
        o = v.get("ontologies")
        if not isinstance(o, list) or not o or not all(isinstance(x, str) and ONTOLOGY_DIGEST.match(x) for x in o):
            fail("%s %s: ontologies %r (her ontology's digests, 12 hex digits each)" % (name, v["version"], o))
        pin = v.get("package_sha256")
        if pin is not None and not SHA256.match(pin):
            fail("%s %s: package_sha256 %r (64 lowercase hex digits)" % (name, v["version"], pin))
    return vs


def plugin_version(path):
    try:
        import yaml
        return str((yaml.safe_load(open(os.path.join(path, "plugin.yaml"))) or {}).get("version", ""))
    except (OSError, ImportError):
        return None


def fail(msg):
    print("check:", msg, file=sys.stderr)
    sys.exit(1)


def plugin_name(path):
    try:
        for line in open(os.path.join(path, "plugin.yaml")):
            m = re.match(r"^name:\s*['\"]?([^'\"#\s]+)", line)
            if m:
                return m.group(1)
    except OSError as e:
        return "(no plugin.yaml: %s)" % e
    return "(no name)"


def code_form(path):
    """Its plugin.yaml's code: (a process's exec, a module's wasm), each "" when it declares none."""
    top, form = "", {"process": "", "module": ""}
    try:
        for line in open(os.path.join(path, "plugin.yaml")):
            m = re.match(r"^([A-Za-z_]+):", line)
            if m:
                top = m.group(1)
                inline = re.search(r"\b(exec|wasm):\s*['\"]?([^'\",}\s#]+)", line)
                if top in form and inline:
                    form[top] = inline.group(2)
                continue
            m = re.match(r"^\s+(exec|wasm):\s*['\"]?([^'\"#\s]+)", line)
            if m and top in form:
                form[top] = m.group(2)
    except OSError:
        pass
    return form["process"], form["module"]


def runs(name, path):
    """Its code runs on today's Nina: a module, or none (knowledge, a persona)."""
    proc, mod = code_form(path)
    if proc and not mod:
        fail("%s: a plugin process (process: exec: %s) and no module: Nina runs modules only (module: wasm:)" % (name, proc))


ONTOLOGY = None  # --ontology DIR


def tied(name, path, must=True):
    """Its ontology.yaml ties it to her ontology (providers.py --strict)."""
    if not ONTOLOGY:
        return
    r = subprocess.run([sys.executable, os.path.join(ONTOLOGY, "providers.py"), "--strict", path],
                       capture_output=True, text=True)
    if r.returncode != 0:
        detail = " ".join(l.strip() for l in r.stdout.splitlines()[1:-1]) or r.stderr.strip()[-200:]
        if must:
            fail("%s: not tied to her ontology: %s" % (name, detail))
        print("open %-20s not tied to her ontology (reported): %s" % (name, detail))


SHA256 = re.compile(r"^[0-9a-f]{64}$")


def package_of(path):
    """Its plugin.yaml's module.package ({name, dir, image}), or None."""
    try:
        import yaml
        man = yaml.safe_load(open(os.path.join(path, "plugin.yaml"))) or {}
    except (OSError, ImportError):
        return None
    pkg = (man.get("module") or {}).get("package")
    return pkg if isinstance(pkg, dict) else None


def digest(path, pkg):
    """The package's digest as Nina computes it: the image's four files, then what it says of itself, each
    "part/name length\n" and its bytes (metis-runtime's ontolink.Digest): port.rows, intent.yaml and its host.yaml when
    it has one. A package released before ports (2026-12-15) has a bridge.yaml in their place; a Nina from then on
    refuses it."""
    import hashlib
    h, name = hashlib.sha256(), pkg.get("name", "")
    has = lambda base, f: os.path.exists(os.path.join(path, pkg.get(base, ""), f))
    wire = "members/%s/%s.wire" % (name, "rules" if has("image", "members/%s/rules.wire" % name) else "ground")
    parts = [("image", pkg.get("image", ""), f) for f in ("image.json", "tools.json", wire, "members/%s/sidecar.json" % name)]
    parts += [("dir", pkg.get("dir", ""), f) for f in
              (["port.rows", "intent.yaml"] + ["host.yaml"] * has("dir", "host.yaml") if has("dir", "port.rows")
               else ["bridge.yaml", "intent.yaml"])]
    for part, base, f in parts:
        full = os.path.normpath(os.path.join(path, base, f))
        if not full.startswith(os.path.abspath(path) + os.sep):
            return "(its package leaves its install)"
        try:
            b = open(full, "rb").read()
        except OSError as e:
            return "(%s)" % e
        h.update(("%s/%s %d\n" % (part, f, len(b))).encode())
        h.update(b)
    return h.hexdigest()


def pinned(name, entry, path):
    """Its rules' pin is the listing's, and (fetched) the package's digest."""
    pin = entry.get("package_sha256")
    if pin is not None and not SHA256.match(pin):
        fail("%s: package_sha256 %r (64 lowercase hex digits)" % (name, pin))
    if path is None:
        return
    pkg = package_of(path)
    if pkg and not pin:
        fail("%s: it brings rules of its own (module: package:) and the listing pins none (package_sha256)" % name)
    if pin and not pkg:
        fail("%s: package_sha256 listed, and its plugin.yaml brings no package" % name)
    if pin and digest(path, pkg) != pin:
        fail("%s: its package's digest is %s, the listing pins %s" % (name, digest(path, pkg), pin))


# a card's way around her rules: Home Assistant's frontend API, its REST services, its websocket
FORBIDDEN = re.compile(r"\b(callService|callWS|callApi|sendMessagePromise|subscribeMessage)\s*\(|/api/services/|hass\.connection")


def cards_ok(name, path):
    """Its web/ talks to Nina only through her panel."""
    web = os.path.join(path, "web")
    for d, _, files in os.walk(web):
        for f in files:
            if not f.endswith((".js", ".mjs", ".html", ".json")):
                continue
            fp = os.path.join(d, f)
            for i, line in enumerate(open(fp, encoding="utf-8", errors="replace"), 1):
                if FORBIDDEN.search(line):
                    fail("%s: %s:%d calls Home Assistant directly (cards talk to Nina only through her panel: /api/do)"
                         % (name, os.path.relpath(fp, path), i))


def main():
    global ONTOLOGY
    argv = sys.argv[1:]
    if "--ontology" in argv:
        i = argv.index("--ontology")
        ONTOLOGY = os.path.abspath(argv[i + 1])
        del argv[i:i + 2]
    args = [a for a in argv if not a.startswith("--")]
    fetch = "--fetch" in argv
    root = os.path.abspath(args[0] if args else ".")
    listing = os.path.join(root, ".nina-plugin", "marketplace.json")
    m = json.load(open(listing))
    if not NAME.match(m.get("name", "")):
        fail("the marketplace's name %r" % m.get("name"))
    if not m.get("owner", {}).get("name"):
        fail("no owner name")
    seen, known = set(), categories(m)
    brings(m)
    replaced_by(m)
    for e in m.get("plugins", []):
        n = e.get("name", "")
        if not NAME.match(n) or n in seen:
            fail("plugin name %r (lowercase letters, digits, -; once each)" % n)
        seen.add(n)
        category(n, e, known)
        targets(n, e)
        s = e.get("source")
        if isinstance(s, str):
            s = {"source": "path", "path": s}
        kind = (s or {}).get("source")
        if kind == "path":
            p = os.path.normpath(os.path.join(root, s["path"]))
            if not p.startswith(root + os.sep):
                fail("%s: its path leaves the marketplace" % n)
            if plugin_name(p) != n:
                fail("%s: %s's plugin.yaml names %s" % (n, s["path"], plugin_name(p)))
            category(n, e, known, p)
            targets(n, e, p)
            cards_ok(n, p)
            runs(n, p)
            tied(n, p)
            pinned(n, e, p)
        elif kind in ("github", "git"):
            url = s.get("url") or ("https://github.com/%s.git" % s.get("repo", ""))
            if kind == "github" and not re.match(r"^[\w.-]+/[\w.-]+$", s.get("repo", "")):
                fail("%s: github repo %r (owner/repo)" % (n, s.get("repo")))
            if s.get("sha") and not re.match(r"^[0-9a-f]{40}$", s["sha"]):
                fail("%s: sha %r (a full commit)" % (n, s["sha"]))
            if fetch:
                with tempfile.TemporaryDirectory() as d:
                    cmd = ["git", "clone", "-q"] + (["--branch", s["ref"]] if s.get("ref") else []) + [url, d]
                    subprocess.run(cmd, check=True)
                    if s.get("sha"):
                        subprocess.run(["git", "-C", d, "checkout", "-q", s["sha"]], check=True)
                    if plugin_name(d) != n:
                        fail("%s: %s's plugin.yaml names %s" % (n, url, plugin_name(d)))
                    if s.get("sha") and e.get("version") and plugin_version(d) not in (None, e["version"]):
                        fail("%s %s: its plugin.yaml at the pinned sha says version %s" % (n, e["version"], plugin_version(d)))
                    category(n, e, known, d)
                    targets(n, e, d, strict=False)
                    cards_ok(n, d)
                    runs(n, d)
                    tied(n, d)
                    pinned(n, e, d)
            else:
                pinned(n, e, None)
        elif kind == "builtin":
            if not s.get("app"):
                fail("%s: a builtin names its app" % n)
            if fetch and s.get("repo"): # its data part: the folder installed from here
                with tempfile.TemporaryDirectory() as d:
                    subprocess.run(["git", "clone", "-q"] + (["--branch", s["ref"]] if s.get("ref") else [])
                                   + ["https://github.com/%s.git" % s["repo"], d], check=True)
                    if s.get("sha"):
                        subprocess.run(["git", "-C", d, "checkout", "-q", s["sha"]], check=True)
                    sub = os.path.normpath(os.path.join(d, s.get("path", "")))
                    if plugin_name(sub) != n:
                        fail("%s: its data part's plugin.yaml names %s" % (n, plugin_name(sub)))
                    category(n, e, known, sub)
                    targets(n, e, sub, strict=False)
                    cards_ok(n, sub)
                    tied(n, sub, must=False)
        else:
            fail("%s: source %r (./path, github, git, builtin)" % (n, kind))
        for v in versions(n, e):
            if not fetch:
                continue
            with tempfile.TemporaryDirectory() as d:
                subprocess.run(["git", "clone", "-q", "https://github.com/%s.git" % v["source"]["repo"], d], check=True)
                subprocess.run(["git", "-C", d, "checkout", "-q", v["source"]["sha"]], check=True)
                if plugin_name(d) != n:
                    fail("%s %s: its plugin.yaml names %s" % (n, v["version"], plugin_name(d)))
                if plugin_version(d) not in (None, v["version"]):
                    fail("%s %s: its plugin.yaml says version %s" % (n, v["version"], plugin_version(d)))
                category(n, e, known, d)
                targets(n, e, d, strict=False)
                cards_ok(n, d)
                runs(n, d)
                tied(n, d)
                pinned("%s %s" % (n, v["version"]), v, d)
        print("ok  %-20s %-9s %-22s %-13s %s" % (n, e.get("kind", ""), e["category"], "+".join(e["targets"]), kind))
    print("%s: %d plugins" % (m["name"], len(seen)))


if __name__ == "__main__":
    main()
