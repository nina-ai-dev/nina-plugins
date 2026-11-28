#!/usr/bin/env python3
"""check.py: a marketplace's listing is sound (this repository's CI, and anyone's for their own marketplace).

  python3 scripts/check.py [MARKETPLACE_DIR] [--fetch]

The listing: .nina-plugin/marketplace.json, its name and each plugin's a lowercase name (letters, digits, -), once
each; each source one Nina knows (a ./path inside the repository, github, git, builtin). With --fetch, each github
or git source is fetched at its ref (and its pinned sha) and its plugin.yaml must carry the listed name, as
nina-plugin install requires."""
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


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    fetch = "--fetch" in sys.argv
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
        elif kind == "builtin":
            if not s.get("app"):
                fail("%s: a builtin names its app" % n)
        else:
            fail("%s: source %r (./path, github, git, builtin)" % (n, kind))
        print("ok  %-20s %-9s %s" % (n, e.get("kind", ""), kind))
    print("%s: %d plugins" % (m["name"], len(seen)))


if __name__ == "__main__":
    main()
