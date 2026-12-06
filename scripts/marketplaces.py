#!/usr/bin/env python3
"""Inspect and align a set of Claude Code plugin marketplaces against one registry.

The registry is a JSON file in your user-data area, not in this plugin (format:
references/registry.md). Lookup order:
  1. $MARKETPLACE_MANAGER_REGISTRY (a file path)
  2. $CLAUDE_USER_DATA/marketplace-estate/marketplaces.json
  3. ~/.claude-user-data/marketplace-estate/marketplaces.json

Mostly local: reads the marketplace clones, local plugin clones and any files that
mirror the marketplace list. `sync` runs git pull / gh repo clone. `versions` is the
one network check: batched GitHub GraphQL (~40 plugins per call), never REST, so it
does not eat the REST quota other tools share.

Usage:
    marketplaces.py registry        # which registry file is in use, JSON
    marketplaces.py list            # registry + live entry counts, JSON
    marketplaces.py sync            # clone missing, pull --ff-only clean clones, JSON
    marketplaces.py check           # alignment findings, JSON; exit 1 if any
    marketplaces.py where <plugin>  # which marketplace(s) list a plugin, JSON
    marketplaces.py versions [--apply]
                                    # listed version vs plugin.json on GitHub (HEAD or
                                    # the pinned ref) for every entry; --apply rewrites
                                    # drifted listings in the clones (no git)
    marketplaces.py snapshot [--out DIR]
                                    # write marketplaces.json + plugins.json to
                                    # <DIR>/<DD-MM>/ (default: registry snapshot_dir)
    marketplaces.py contents <snapshot-dir> [--no-fetch]
                                    # what each plugin bundles (skills, commands, agents,
                                    # MCP servers, with descriptions) from local clones;
                                    # plugins with no clone are shallow-cloned into
                                    # <snapshot-dir>/_src (skip: --no-fetch)
                                    # -> <snapshot-dir>/contents.json
    marketplaces.py signals <snapshot-dir>
                                    # activity signals per plugin (created, pushed,
                                    # commits, skill/command/agent counts, mcp) via
                                    # batched GraphQL -> <snapshot-dir>/signals.json

Stdlib only; needs git, and gh (authenticated) for `sync` clones and `versions`.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

PLUGIN = "marketplace-estate"
LEGACY_PLUGIN = "claude-marketplace-manager"


def expand(p):
    return Path(os.path.expanduser(os.path.expandvars(p)))


def registry_path():
    env = os.environ.get("MARKETPLACE_MANAGER_REGISTRY")
    candidates = [Path(env)] if env else []
    if os.environ.get("CLAUDE_USER_DATA"):
        candidates.append(Path(os.environ["CLAUDE_USER_DATA"]) / PLUGIN / "marketplaces.json")
    candidates.append(Path.home() / ".claude-user-data" / PLUGIN / "marketplaces.json")
    # Legacy location from v1.0, when the plugin was named claude-marketplace-manager.
    candidates.append(Path.home() / ".claude-user-data" / LEGACY_PLUGIN / "marketplaces.json")
    for c in candidates:
        if c.exists():
            return c, candidates
    return None, candidates


_REG = None


def registry():
    global _REG
    if _REG is None:
        path, tried = registry_path()
        if not path:
            sys.exit(json.dumps({"error": "no registry found",
                                 "tried": [str(c) for c in tried],
                                 "fix": "create one: see references/registry.md"}, indent=2))
        _REG = json.loads(path.read_text())
        _REG["_path"] = str(path)
    return _REG


def git(clone, *args):
    p = subprocess.run(["git", "-C", str(clone), *args], capture_output=True, text=True)
    return p.returncode, p.stdout.strip(), p.stderr.strip()


def manifest(m):
    path = expand(m["clone"]) / ".claude-plugin" / "marketplace.json"
    if not path.exists():
        return None, f"missing: {path}"
    try:
        return json.loads(path.read_text()), None
    except json.JSONDecodeError as e:
        return None, f"invalid JSON: {path}: {e}"


def source_key(m, entry):
    """A comparable identity for an entry's source: owner/repo[/path]."""
    src = entry.get("source")
    if isinstance(src, str):  # relative: ./plugins/x inside the marketplace repo
        return f"{m['repo']}/{src.lstrip('./')}"
    src = src or {}
    if src.get("source") == "github":
        return src.get("repo", "")
    if src.get("url"):
        base = re.sub(r"^https://github.com/|\.git$", "", src["url"])
        return f"{base}/{src.get('path', '')}".rstrip("/")
    return json.dumps(src, sort_keys=True)


def local_plugin_dirs():
    """Repo-name -> local clone path for every plugin clone under repos_root
    (depth <= repos_depth). Empty if repos_root is not set."""
    root_s = registry().get("repos_root")
    if not root_s:
        return {}
    repos = expand(root_s)
    max_depth = int(registry().get("repos_depth", 4))
    found = {}
    if not repos.exists():
        return found
    for root, dirs, _ in os.walk(repos):
        depth = len(Path(root).relative_to(repos).parts)
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != "node_modules"]
        if (Path(root) / ".claude-plugin" / "plugin.json").exists():
            found.setdefault(Path(root).name.lower(), Path(root))
        if depth >= max_depth:
            dirs[:] = []
    return found


def cmd_registry():
    path, tried = registry_path()
    out = {"registry": str(path) if path else None, "tried": [str(c) for c in tried]}
    if path:
        reg = registry()
        out["marketplaces"] = len(reg.get("marketplaces", []))
        out["verified"] = reg.get("verified")
    print(json.dumps(out, indent=2))
    return 0 if path else 1


def cmd_list():
    out = []
    for m in registry()["marketplaces"]:
        data, err = manifest(m)
        out.append({
            "name": m["name"], "repo": m["repo"], "url": f"https://github.com/{m['repo']}",
            "visibility": m.get("visibility"), "role": m.get("role"), "purpose": m.get("purpose"),
            "clone": str(expand(m["clone"])),
            "entries": len(data["plugins"]) if data else None,
            "error": err, "belongs_here": m.get("belongs_here"),
        })
    print(json.dumps(out, indent=2))
    return 0


def cmd_sync():
    out = []
    for m in registry()["marketplaces"]:
        clone = expand(m["clone"])
        row = {"name": m["name"], "clone": str(clone)}
        if not clone.exists():
            p = subprocess.run(["gh", "repo", "clone", m["repo"], str(clone), "--", "-q"],
                               capture_output=True, text=True)
            row["action"] = "cloned" if p.returncode == 0 else f"clone failed: {p.stderr.strip()}"
        else:
            _, dirty, _ = git(clone, "status", "--porcelain")
            if dirty:
                row["action"] = "skipped: dirty working tree (someone's work in progress)"
            else:
                rc, _, err = git(clone, "pull", "-q", "--ff-only")
                row["action"] = "pulled" if rc == 0 else f"pull failed: {err}"
        out.append(row)
    print(json.dumps(out, indent=2))
    return 0


def cmd_where(name):
    hits = []
    for m in registry()["marketplaces"]:
        data, _ = manifest(m)
        for e in (data or {}).get("plugins", []):
            if e.get("name") == name:
                hits.append({"marketplace": m["name"], "source": source_key(m, e),
                             "version": e.get("version")})
    print(json.dumps({"plugin": name, "found": bool(hits), "listed_in": hits}, indent=2))
    return 0 if hits else 1


def mirrors_list(reg):
    """Mirrors as a list of {name, path, format, ...}. Accepts the list form or a
    {name: path} mapping (format inferred: .md -> readme-table, else quoted-names)."""
    raw = reg.get("mirrors", [])
    if isinstance(raw, dict):
        raw = [{"name": k, "path": v,
                "format": "readme-table" if str(v).endswith(".md") else "quoted-names"}
               for k, v in raw.items() if not k.startswith("$")]
    return raw


def cmd_check():
    reg = registry()
    mks = reg["marketplaces"]
    own = [o.lower() for o in reg.get("own_owners", [])]
    findings = []

    def add(kind, marketplace, detail):
        findings.append({"type": kind, "marketplace": marketplace, "detail": detail})

    names, sources = {}, {}
    plugin_dirs = local_plugin_dirs()
    counts = {}
    # name_prefixes: a marketplace that owns a prefix (e.g. a business's "acme-")
    prefix_home = {p: m["name"] for m in mks for p in m.get("name_prefixes", [])}
    third_party = {m["name"] for m in mks if m.get("role") == "third-party"}
    for m in mks:
        clone = expand(m["clone"])
        if not clone.exists():
            add("clone_missing", m["name"], f"{clone} (run sync)")
            continue
        _, dirty, _ = git(clone, "status", "--porcelain")
        if dirty:
            add("dirty_clone", m["name"], dirty.splitlines()[:5])
        rc, ahead, _ = git(clone, "rev-list", "--count", "@{u}..HEAD")
        if rc == 0 and ahead != "0":
            add("unpushed_commits", m["name"], f"{ahead} commit(s) not pushed")
        data, err = manifest(m)
        if err:
            add("manifest_error", m["name"], err)
            continue
        if data.get("name") != m["name"]:
            add("manifest_name_mismatch", m["name"], f"manifest says {data.get('name')!r}")
        counts[m["name"]] = len(data.get("plugins", []))
        for e in data.get("plugins", []):
            n = e.get("name") or ""
            names.setdefault(n, []).append(m["name"])
            sources.setdefault(source_key(m, e), []).append(f"{m['name']}:{n}")
            # Placement rules that need no network.
            for prefix, home in prefix_home.items():
                if n.startswith(prefix) and m["name"] != home:
                    add("prefix_outside_home", m["name"], f"{n}: prefix {prefix!r} belongs in {home}")
            src = e.get("source")
            if third_party and m["name"] not in third_party and own and isinstance(src, dict):
                mt = re.search(r"github\.com/([^/]+)/", src.get("url", "")) \
                    or (re.match(r"([^/]+)/", src.get("repo", "")) if src.get("source") == "github" else None)
                if mt and mt.group(1).lower() not in own:
                    add("third_party_outside_third_party", m["name"], f"{n}: owner {mt.group(1)}")
            # Version drift against a local clone, when there is one.
            if isinstance(src, str):
                pdir = clone / src
            elif isinstance(src, dict) and src.get("source") == "github":
                pdir = plugin_dirs.get(src["repo"].split("/")[-1].lower())
                # A same-named folder inside another repo is not a clone of this one.
                if pdir:
                    _, url, _ = git(pdir, "remote", "get-url", "origin")
                    if not re.search(rf"[/:]{re.escape(src['repo'])}(\.git)?/?$", url, re.I):
                        pdir = None
            else:
                pdir = None
            pj = pdir / ".claude-plugin" / "plugin.json" if pdir else None
            if pj and pj.exists() and e.get("version"):
                try:
                    v = json.loads(pj.read_text()).get("version")
                except json.JSONDecodeError:
                    v = None
                if v and v != e["version"]:
                    add("version_drift", m["name"],
                        f"{n}: listed {e['version']}, local clone {pdir} has {v} (pull the clone before trusting this)")

    for n, where in names.items():
        if len(where) > 1:
            add("name_collision", ",".join(where),
                f"{n}: listed in {len(where)} marketplaces; an indexer that merges them by name keeps one")
    for s, where in sources.items():
        if len(where) > 1:
            add("same_source_twice", "", f"{s}: {where}")

    # Mirrors: every other file that keeps its own copy of the marketplace list.
    for mir in mirrors_list(reg):
        path = expand(mir.get("path", ""))
        if not path.exists():
            add("mirror_missing", mir.get("name"), str(path))
            continue
        text = path.read_text()
        if mir.get("format", "quoted-names") == "readme-table":
            col = mir.get("count_column")
            for m in mks:
                row = next((l for l in text.splitlines()
                            if l.startswith("|") and f"`{m['name']}`" in l), None)
                if not row:
                    add("readme_drift", m["name"], f"{path} has no table row for it")
                    continue
                cells = [c.strip() for c in row.strip().strip("|").split("|")]
                if col is None:
                    continue
                mt = re.match(r"\d+", cells[col]) if col < len(cells) else None
                listed = int(mt.group()) if mt else None
                if m["name"] in counts and listed != counts[m["name"]]:
                    add("readme_count_drift", m["name"],
                        f"{path} says {listed}, manifest has {counts[m['name']]}")
        else:
            for m in mks:
                if f'"{m["name"]}"' not in text and f"'{m['name']}'" not in text:
                    add("mirror_drift", mir.get("name"), f"{path} does not list {m['name']}")

    by_type = {}
    for f in findings:
        by_type[f["type"]] = by_type.get(f["type"], 0) + 1
    report = {"registry": reg["_path"], "counts": counts, "total_entries": sum(counts.values()),
              "by_type": by_type, "findings": findings, "finding_count": len(findings)}
    print(json.dumps(report, indent=2))
    return 1 if findings else 0


def remote_target(m, entry):
    """(owner, repo, git expression for plugin.json) for an entry, or None."""
    src = entry.get("source")
    if isinstance(src, str):  # relative: lives inside the marketplace repo
        owner, repo = m["repo"].split("/")
        return owner, repo, f"HEAD:{src.lstrip('./').rstrip('/')}/.claude-plugin/plugin.json"
    src = src or {}
    if src.get("source") == "github" and "/" in src.get("repo", ""):
        owner, repo = src["repo"].split("/", 1)
        ref = src.get("ref") or src.get("sha") or "HEAD"
        return owner, repo, f"{ref}:.claude-plugin/plugin.json"
    mt = re.match(r"https://github.com/([^/]+)/([^/.]+)", src.get("url", ""))
    if mt:
        ref = src.get("sha") or src.get("ref") or "HEAD"
        path = src.get("path", "").strip("/")
        return mt.group(1), mt.group(2), f"{ref}:{path + '/' if path else ''}.claude-plugin/plugin.json"
    return None


def graphql_versions(targets):
    """targets: list of (owner, repo, expr). Returns {index: (status, version)}."""
    out = {}
    for start in range(0, len(targets), 40):
        chunk = targets[start:start + 40]
        parts = []
        for i, (owner, repo, expr) in enumerate(chunk, start):
            parts.append(f'r{i}: repository(owner: {json.dumps(owner)}, name: {json.dumps(repo)}) '
                         f'{{ nameWithOwner object(expression: {json.dumps(expr)}) {{ ... on Blob {{ text }} }} }}')
        q = "query {" + "\n".join(parts) + "}"
        p = subprocess.run(["gh", "api", "graphql", "-f", f"query={q}"], capture_output=True, text=True)
        # Partial errors (a missing repo) still return data for the rest.
        try:
            data = json.loads(p.stdout).get("data") or {}
        except json.JSONDecodeError:
            sys.exit(f"graphql failed: {p.stderr.strip() or p.stdout[:300]}")
        for i in range(start, start + len(chunk)):
            node = data.get(f"r{i}")
            if node is None:
                out[i] = ("repo_not_found", None)
            elif not node.get("object"):
                out[i] = ("no_plugin_json", None)
            else:
                try:
                    out[i] = ("ok", json.loads(node["object"]["text"]).get("version"))
                except json.JSONDecodeError:
                    out[i] = ("invalid_plugin_json", None)
    return out


def bump_patch(v):
    parts = (v or "0.0.0").split(".")
    parts[-1] = str(int(parts[-1]) + 1) if parts[-1].isdigit() else parts[-1]
    return ".".join(parts)


def cmd_versions(apply=False):
    rows, targets = [], []
    for m in registry()["marketplaces"]:
        data, err = manifest(m)
        if err:
            rows.append({"marketplace": m["name"], "error": err})
            continue
        for e in data.get("plugins", []):
            t = remote_target(m, e)
            row = {"marketplace": m["name"], "plugin": e.get("name"), "listed": e.get("version")}
            if t:
                row["_i"] = len(targets)
                row["remote"] = f"{t[0]}/{t[1]} {t[2]}"
                targets.append(t)
            else:
                row["status"] = "unsupported_source"
            rows.append(row)
    results = graphql_versions(targets)
    drift = []
    for row in rows:
        if "_i" in row:
            status, version = results[row.pop("_i")]
            row["status"], row["repo_version"] = status, version
            if status == "ok" and version and version != row["listed"]:
                row["status"] = "drift"
                drift.append(row)
    applied = {}
    if apply and drift:
        for m in registry()["marketplaces"]:
            fixes = {r["plugin"]: r["repo_version"] for r in drift if r["marketplace"] == m["name"]}
            if not fixes:
                continue
            path = expand(m["clone"]) / ".claude-plugin" / "marketplace.json"
            original = path.read_text()
            # Refuse to reformat a manifest that isn't already indent=2 JSON.
            if json.dumps(json.loads(original), indent=2, ensure_ascii=False) + "\n" != original:
                applied[m["name"]] = "skipped: manifest is not indent=2 JSON, edit by hand"
                continue
            data = json.loads(original)
            for e in data["plugins"]:
                if e.get("name") in fixes:
                    e["version"] = fixes[e["name"]]
            if isinstance(data.get("metadata"), dict) and data["metadata"].get("version"):
                data["metadata"]["version"] = bump_patch(data["metadata"]["version"])
            path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
            applied[m["name"]] = sorted(fixes)
    problems = [r for r in rows if r.get("status") not in ("ok", "drift")]
    report = {"entries": len(rows), "drift_count": len(drift), "drift": drift,
              "problems": problems, "applied": applied}
    print(json.dumps(report, indent=2))
    return 1 if (drift and not apply) or problems else 0


def cmd_snapshot(out_root):
    from datetime import datetime, timezone
    if not out_root:
        sys.exit("no snapshot directory: pass --out DIR or set snapshot_dir in the registry")
    now = datetime.now(timezone.utc).astimezone()
    out = expand(str(out_root)) / now.strftime("%d-%m")
    taken = now.isoformat(timespec="seconds")
    mks, plugins, errors = [], [], []
    for m in registry()["marketplaces"]:
        data, err = manifest(m)
        clone = expand(m["clone"])
        _, head, _ = git(clone, "rev-parse", "HEAD")
        _, dirty, _ = git(clone, "status", "--porcelain")
        entries = (data or {}).get("plugins", [])
        mks.append({
            "name": m["name"], "repo": m["repo"], "url": f"https://github.com/{m['repo']}",
            "visibility": m.get("visibility"), "role": m.get("role"), "purpose": m.get("purpose"),
            "plugin_count": len(entries) if data else None,
            "commit": head or None, "dirty": bool(dirty), "error": err,
        })
        if err:
            errors.append({"marketplace": m["name"], "error": err})
        for e in entries:
            plugins.append({
                "name": e.get("name"), "marketplace": m["name"],
                "visibility": m.get("visibility"), "role": m.get("role"),
                "version": e.get("version"), "description": e.get("description"),
                "category": e.get("category"), "tags": e.get("tags", []),
                "source": source_key(m, e), "source_raw": e.get("source"),
            })
    out.mkdir(parents=True, exist_ok=True)
    meta = {"taken": taken, "source": "local marketplace clones (marketplaces.py snapshot)"}
    (out / "marketplaces.json").write_text(json.dumps(
        {**meta, "count": len(mks), "marketplaces": mks}, indent=2) + "\n")
    (out / "plugins.json").write_text(json.dumps(
        {**meta, "count": len(plugins), "plugins": plugins}, indent=2) + "\n")
    print(json.dumps({"dir": str(out), "taken": taken, "marketplaces": len(mks),
                      "plugins": len(plugins), "errors": errors}, indent=2))
    return 1 if errors else 0


def cmd_signals(snap):
    snap = Path(snap)
    plugins = json.loads((snap / "plugins.json").read_text())["plugins"]
    mks = {m["name"]: m for m in registry()["marketplaces"]}
    targets, idx = [], []
    for i, pl in enumerate(plugins):
        t = remote_target(mks[pl["marketplace"]], {"source": pl["source_raw"]})
        if not t:
            continue
        owner, repo, expr = t
        ref, path = expr.split(":", 1)
        base = path.rsplit(".claude-plugin/plugin.json", 1)[0]
        targets.append((owner, repo, ref, base))
        idx.append(i)
    rows = {}
    for start in range(0, len(targets), 10):
        parts = []
        for j, (owner, repo, ref, base) in enumerate(targets[start:start + 10], start):
            dirs = " ".join(
                f'{k}: object(expression: {json.dumps(f"{ref}:{base}{k}")}) {{ ... on Tree {{ entries {{ name }} }} }}'
                for k in ("skills", "commands", "agents"))
            mcp = f'mcp: object(expression: {json.dumps(f"{ref}:{base}.mcp.json")}) {{ id }}'
            readme = f'readme: object(expression: {json.dumps(f"{ref}:{base}README.md")}) {{ ... on Blob {{ byteSize }} }}'
            parts.append(
                f'r{j}: repository(owner: {json.dumps(owner)}, name: {json.dumps(repo)}) {{ '
                f'createdAt pushedAt isArchived defaultBranchRef {{ target {{ ... on Commit {{ history {{ totalCount }} }} }} }} '
                f'{dirs} {mcp} {readme} }}')
        p = subprocess.run(["gh", "api", "graphql", "-f", "query=query {" + "\n".join(parts) + "}"],
                           capture_output=True, text=True)
        try:
            data = json.loads(p.stdout).get("data") or {}
        except json.JSONDecodeError:
            sys.exit(f"graphql failed: {p.stderr.strip() or p.stdout[:300]}")
        for j in range(start, start + len(targets[start:start + 10])):
            n = data.get(f"r{j}")
            pl = plugins[idx[j]]
            key = f'{pl["marketplace"]}/{pl["name"]}'
            if n is None:
                rows[key] = {"status": "repo_not_found"}
                continue
            cnt = lambda k: len((n.get(k) or {}).get("entries") or [])
            rows[key] = {
                "status": "ok", "monorepo": bool(targets[j][3]),
                "created": n["createdAt"][:10], "pushed": n["pushedAt"][:10],
                "archived": n["isArchived"],
                "commits": ((n.get("defaultBranchRef") or {}).get("target") or {}).get("history", {}).get("totalCount"),
                "skills": cnt("skills"), "commands": cnt("commands"), "agents": cnt("agents"),
                "mcp": bool(n.get("mcp")), "readme_bytes": (n.get("readme") or {}).get("byteSize"),
            }
    for pl in plugins:
        rows.setdefault(f'{pl["marketplace"]}/{pl["name"]}', {"status": "unsupported_source"})
    (snap / "signals.json").write_text(json.dumps(rows, indent=2) + "\n")
    st = {}
    for r in rows.values():
        st[r["status"]] = st.get(r["status"], 0) + 1
    print(json.dumps({"file": str(snap / "signals.json"), "status": st}, indent=2))
    return 0


def frontmatter(path):
    """name/description from a markdown file's YAML frontmatter (simple key: value lines,
    folded `>`/`|` blocks joined). Stdlib only, so not a full YAML parser."""
    try:
        text = path.read_text(errors="replace")
    except OSError:
        return {}
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end < 0:
        return {}
    out, key = {}, None
    for line in text[3:end].splitlines():
        mt = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if mt:
            key, val = mt.group(1), mt.group(2).strip()
            out[key] = "" if val in (">", "|", ">-", "|-") else val.strip("'\"")
        elif key and line.startswith((" ", "\t")):
            out[key] = (out[key] + " " + line.strip()).strip()
    return out


def plugin_contents(root):
    """Skills, commands, agents and MCP servers bundled in one plugin directory."""
    def items(sub, pattern):
        d = root / sub
        if not d.is_dir():
            return []
        res = []
        for f in sorted(d.glob(pattern)):
            fm = frontmatter(f)
            name = fm.get("name") or (f.parent.name if f.name == "SKILL.md" else f.stem)
            res.append({"name": name, "description": fm.get("description", "")})
        return res
    mcp = {}
    for f in (root / ".mcp.json", root / ".claude-plugin" / "plugin.json"):
        try:
            data = json.loads(f.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        servers = data.get("mcpServers", data if f.name == ".mcp.json" else {})
        if isinstance(servers, dict):
            for name, cfg in servers.items():
                if isinstance(cfg, dict):
                    kind = cfg.get("type") or ("stdio" if "command" in cfg else "http" if "url" in cfg else "")
                    target = cfg.get("url") or cfg.get("command") or ""
                    mcp[name] = {"name": name, "type": kind, "target": target}
    return {"skills": items("skills", "*/SKILL.md"), "commands": items("commands", "*.md"),
            "agents": items("agents", "*.md"), "mcp": sorted(mcp.values(), key=lambda x: x["name"])}


def cmd_contents(snap, fetch=True):
    snap = Path(snap)
    plugins = json.loads((snap / "plugins.json").read_text())["plugins"]
    mks = {m["name"]: m for m in registry()["marketplaces"]}
    local = local_plugin_dirs()
    cache = snap / "_src"
    out, missing = {}, []
    for pl in plugins:
        m, src = mks[pl["marketplace"]], pl["source_raw"]
        root, repo, sub = None, None, ""
        if isinstance(src, str):
            root = expand(m["clone"]) / src.lstrip("./")
        else:
            src = src or {}
            if src.get("source") == "github":
                repo = src.get("repo", "")
            else:
                mt = re.match(r"https://github.com/([^/]+/[^/.]+)", src.get("url", ""))
                repo, sub = (mt.group(1) if mt else None), src.get("path", "").strip("/")
            if repo:
                hit = local.get(repo.split("/")[-1].lower())
                if hit is None and sub:
                    base = next((p for n, p in local.items() if n == repo.split("/")[-1].lower()), None)
                    hit = base
                if hit is None and fetch:
                    dest = cache / repo.replace("/", "__")
                    if not dest.exists():
                        r = subprocess.run(["gh", "repo", "clone", repo, str(dest), "--", "--depth", "1", "-q"],
                                           capture_output=True, text=True)
                        if r.returncode != 0:
                            dest = None
                    hit = dest
                if hit is not None:
                    root = Path(hit) / sub if sub else Path(hit)
        key = f"{pl['marketplace']}/{pl['name']}"
        if root is None or not root.exists():
            missing.append(key)
            out[key] = {"resolved": None}
            continue
        out[key] = {"resolved": str(root), **plugin_contents(root)}
    totals = {k: sum(len(v.get(k, [])) for v in out.values()) for k in ("skills", "commands", "agents", "mcp")}
    from datetime import datetime, timezone
    (snap / "contents.json").write_text(json.dumps(
        {"taken": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
         "totals": totals, "missing": missing, "plugins": out}, indent=2) + "\n")
    print(json.dumps({"file": str(snap / "contents.json"), "plugins": len(out), "totals": totals,
                      "missing": missing}, indent=2))
    return 0


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__, file=sys.stderr)
        return 2
    cmd = a[0]
    if cmd == "registry":
        return cmd_registry()
    if cmd == "list":
        return cmd_list()
    if cmd == "sync":
        return cmd_sync()
    if cmd == "check":
        return cmd_check()
    if cmd == "versions":
        return cmd_versions(apply="--apply" in a)
    if cmd == "snapshot":
        return cmd_snapshot(a[a.index("--out") + 1] if "--out" in a else registry().get("snapshot_dir"))
    if cmd == "contents" and len(a) >= 2:
        return cmd_contents(a[1], fetch="--no-fetch" not in a)
    if cmd == "signals" and len(a) == 2:
        return cmd_signals(a[1])
    if cmd == "where" and len(a) == 2:
        return cmd_where(a[1])
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
