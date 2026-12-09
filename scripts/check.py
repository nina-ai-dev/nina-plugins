#!/usr/bin/env python3
"""check.py: a marketplace's listing is sound (this repository's CI, and anyone's for their own marketplace).

  python3 scripts/check.py [MARKETPLACE_DIR] [--fetch]

The listing: .nina-plugin/marketplace.json, its name and each plugin's a lowercase name (letters, digits, -), once
each; each source one Nina knows (a ./path inside the repository, github, git, builtin). With --fetch, each github
or git source is fetched at its ref (and its pinned sha) and its plugin.yaml must carry the listed name, as
nina-plugin install requires; and its web/ cards must talk to Nina only through her panel (/api/do, /api/state,
/api/events): no Home Assistant service call (callService, callWS, callApi, /api/services), since a card in Home
Assistant's frontend is handed its hass object and could act around her rules (the user's actuation policy). A plugin
whose plugin.yaml declares a process (process: exec:) and no module (module: wasm:) fails: Nina runs modules only
since 2026-12-09 (plugin-unification), and refuses such a plugin at install. With --ontology DIR (nina-narratives'
ontology folder) each plugin must also be tied to her ontology (DIR/providers.py --strict: its ontology.yaml names
every tool as a read or a deed on a class, its readings and the skills it provides): Nina hides a tool its adapter
does not name (nina-narratives methodology/ONTOLOGY-FIRST.md). A builtin's data part is reported, not failed, until
the app honours its adapter."""
import json
import os
import re
import subprocess
import sys
import tempfile

NAME = re.compile(r"^[a-z0-9-]{1,64}$")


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
    seen = set()
    for e in m.get("plugins", []):
        n = e.get("name", "")
        if not NAME.match(n) or n in seen:
            fail("plugin name %r (lowercase letters, digits, -; once each)" % n)
        seen.add(n)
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
            cards_ok(n, p)
            runs(n, p)
            tied(n, p)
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
                    cards_ok(n, d)
                    runs(n, d)
                    tied(n, d)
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
                    cards_ok(n, sub)
                    tied(n, sub, must=False)
        else:
            fail("%s: source %r (./path, github, git, builtin)" % (n, kind))
        print("ok  %-20s %-9s %s" % (n, e.get("kind", ""), kind))
    print("%s: %d plugins" % (m["name"], len(seen)))


if __name__ == "__main__":
    main()
