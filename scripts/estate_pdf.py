#!/usr/bin/env python3
"""Render a snapshot folder as a readable catalogue: every marketplace, its plugins, and
what each plugin bundles (skills, commands, agents, MCP servers), plus the MCP servers
configured outside plugins. Writes <snapshot-dir>/estate.html and estate.pdf.

Needs marketplaces.json + plugins.json (marketplaces.py snapshot) and contents.json
(marketplaces.py contents). Stdlib only; the PDF is printed by headless Chrome/Chromium
or, failing that, WeasyPrint. With neither, only the HTML is written.

Usage:
    estate_pdf.py <snapshot-dir> [--mcp-config FILE ...] [--extra-mcp FILE] [--title TEXT]

--mcp-config: a Claude Code config holding `mcpServers` (default ~/.claude.json and
  ~/.claude/settings.json when present); servers are listed by name, type and host only
  (no paths, query strings or headers).
--extra-mcp: JSON list of {name, description, group?} for servers reached some other way
  (e.g. an MCP gateway's upstreams), from the user's profile.
"""

import html
import json
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

CSS = """
@page { size: A4; margin: 14mm 12mm; }
body { font-family: -apple-system, "Segoe UI", Roboto, "Noto Sans", sans-serif; font-size: 9pt; color: #1b1b1b; }
h1 { font-size: 20pt; margin: 0 0 2mm; }
h2 { font-size: 14pt; margin: 8mm 0 2mm; border-bottom: 2px solid #1f7a6d; padding-bottom: 1mm; page-break-before: always; }
h3 { font-size: 11pt; margin: 5mm 0 1mm; color: #1f7a6d; page-break-after: avoid; }
.meta { color: #666; font-size: 8pt; }
.desc { margin: 0 0 1.5mm; }
table { border-collapse: collapse; width: 100%; margin: 1mm 0 2mm; }
th, td { text-align: left; vertical-align: top; padding: 0.8mm 1.5mm; border-bottom: 0.3pt solid #ddd; }
th { background: #eef6f4; font-weight: 600; }
td.n { white-space: nowrap; font-family: "DejaVu Sans Mono", monospace; font-size: 8pt; width: 32%; }
.plugin { page-break-inside: avoid; }
.kind { display: inline-block; font-size: 7pt; padding: 0 1.5mm; border-radius: 2mm; background: #e5e5e5; margin-left: 1mm; }
.pub { background: #d7f0e9; } .priv { background: #f6e0d6; }
"""


def e(s):
    return html.escape(str(s or ""))


def short(s, n=220):
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def config_mcp(paths):
    found = {}
    for p in paths:
        try:
            data = json.loads(Path(p).expanduser().read_text())
        except (OSError, json.JSONDecodeError):
            continue
        for name, cfg in (data.get("mcpServers") or {}).items():
            if not isinstance(cfg, dict):
                continue
            kind = cfg.get("type") or ("stdio" if "command" in cfg else "http")
            url = cfg.get("url")
            target = urlparse(url).netloc if url else Path(str(cfg.get("command", ""))).name
            found[name] = {"name": name, "type": kind, "target": target, "source": Path(p).name}
    return sorted(found.values(), key=lambda x: x["name"].lower())


def table(rows, head):
    if not rows:
        return ""
    out = ["<table><tr>" + "".join(f"<th>{e(h)}</th>" for h in head) + "</tr>"]
    for r in rows:
        out.append("<tr><td class='n'>" + e(r[0]) + "</td>" + "".join(f"<td>{e(c)}</td>" for c in r[1:]) + "</tr>")
    return "".join(out) + "</table>"


def render(snap, mcp_configs, extra_mcp, title):
    mks = json.loads((snap / "marketplaces.json").read_text())
    pls = json.loads((snap / "plugins.json").read_text())
    contents = json.loads((snap / "contents.json").read_text())
    pc = contents["plugins"]
    by_mk = {}
    for p in pls["plugins"]:
        by_mk.setdefault(p["marketplace"], []).append(p)
    t = contents["totals"]
    body = [f"<h1>{e(title)}</h1><p class='meta'>Snapshot {e(pls['taken'])} · {len(mks['marketplaces'])} marketplaces · "
            f"{pls['count']} plugins · {t['skills']} skills · {t['commands']} commands · {t['agents']} agents · "
            f"{t['mcp']} plugin-bundled MCP servers</p>"]

    # Summary
    rows = []
    for m in mks["marketplaces"]:
        ps = by_mk.get(m["name"], [])
        cnt = lambda k: sum(len(pc.get(f"{m['name']}/{p['name']}", {}).get(k, [])) for p in ps)
        rows.append((m["name"], m.get("visibility") or "", m.get("role") or "", len(ps), cnt("skills"), cnt("commands"),
                     cnt("agents"), cnt("mcp")))
    body.append("<h3>Marketplaces</h3>" + table(rows, ["Marketplace", "Visibility", "Role", "Plugins", "Skills",
                                                       "Commands", "Agents", "MCP"]))

    # Index of every plugin, for dividing the estate up at a glance
    idx = []
    for p in sorted(pls["plugins"], key=lambda p: p["name"].lower()):
        c = pc.get(f"{p['marketplace']}/{p['name']}", {})
        idx.append((p["name"], p["marketplace"], len(c.get("skills", [])), short(p.get("description"), 110)))
    body.append("<h2>All plugins</h2>" + table(idx, ["Plugin", "Marketplace", "Skills", "What it is"]))

    # MCP servers: bundled in plugins, configured in Claude, and reached some other way
    bundled = [(s["name"], k, s.get("type", ""), urlparse(s["target"]).netloc or s["target"])
               for k, v in pc.items() for s in v.get("mcp", [])]
    body.append("<h2>MCP servers</h2>")
    body.append("<h3>Bundled in plugins</h3>" + (table(sorted(bundled), ["Server", "Plugin", "Type", "Target"]) or "<p>None.</p>"))
    if mcp_configs:
        body.append("<h3>Configured in Claude Code</h3>" +
                    table([(s["name"], s["type"], s["target"], s["source"]) for s in mcp_configs],
                          ["Server", "Type", "Target", "From"]))
    if extra_mcp:
        body.append("<h3>Other MCP servers</h3>" +
                    table([(x.get("name"), x.get("group", ""), short(x.get("description"), 300)) for x in extra_mcp],
                          ["Server", "Group", "What it does"]))

    # Per marketplace
    for m in mks["marketplaces"]:
        ps = sorted(by_mk.get(m["name"], []), key=lambda p: p["name"].lower())
        vis = (m.get("visibility") or "").lower()
        badge = f"<span class='kind {'pub' if vis == 'public' else 'priv'}'>{e(vis)}</span>" if vis else ""
        body.append(f"<h2>{e(m['name'])} {badge}</h2><p class='meta'>{e(m.get('role'))} · {len(ps)} plugins · {e(m['url'])}</p>")
        for p in ps:
            c = pc.get(f"{m['name']}/{p['name']}", {})
            counts = ", ".join(f"{len(c.get(k, []))} {k}" for k in ("skills", "commands", "agents", "mcp") if c.get(k))
            block = [f"<div class='plugin'><h3>{e(p['name'])} <span class='meta'>{e(p.get('version') or '')}"
                     f"{' · ' + counts if counts else ''}</span></h3><p class='desc'>{e(short(p.get('description'), 400))}</p>"]
            if c.get("resolved") is None:
                block.append("<p class='meta'>Contents not available (no clone).</p>")
            block.append(table([(s["name"], short(s["description"])) for s in c.get("skills", [])], ["Skill", "Use"]))
            block.append(table([("/" + s["name"], short(s["description"])) for s in c.get("commands", [])], ["Command", "Use"]))
            block.append(table([(s["name"], short(s["description"])) for s in c.get("agents", [])], ["Agent", "Use"]))
            block.append(table([(s["name"], s.get("type", ""), urlparse(s["target"]).netloc or s["target"])
                                for s in c.get("mcp", [])], ["MCP server", "Type", "Target"]))
            body.append("".join(block) + "</div>")
    html_doc = (f"<!doctype html><html><head><meta charset='utf-8'><title>{e(title)}</title><style>{CSS}</style></head>"
                f"<body>{''.join(body)}</body></html>")
    return html_doc


def to_pdf(src, dst):
    for exe in ("google-chrome", "chromium", "chromium-browser", "google-chrome-stable"):
        if shutil.which(exe):
            r = subprocess.run([exe, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                                f"--print-to-pdf={dst}", src.as_uri()], capture_output=True, text=True, timeout=300)
            if r.returncode == 0 and dst.exists():
                return exe
    if shutil.which("weasyprint"):
        r = subprocess.run(["weasyprint", str(src), str(dst)], capture_output=True, text=True, timeout=600)
        if r.returncode == 0:
            return "weasyprint"
    return None


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__, file=sys.stderr)
        return 2
    snap = Path(a[0]).expanduser()
    configs = [a[i + 1] for i, x in enumerate(a) if x == "--mcp-config"] or [
        p for p in ("~/.claude.json", "~/.claude/settings.json") if Path(p).expanduser().exists()]
    extra = json.loads(Path(a[a.index("--extra-mcp") + 1]).expanduser().read_text()) if "--extra-mcp" in a else []
    title = a[a.index("--title") + 1] if "--title" in a else "Plugin estate"
    if not (snap / "contents.json").exists():
        sys.exit(f"no contents.json in {snap}: run marketplaces.py contents {snap} first")
    out_html, out_pdf = snap / "estate.html", snap / "estate.pdf"
    out_html.write_text(render(snap, config_mcp(configs), extra, title))
    engine = to_pdf(out_html, out_pdf)
    print(json.dumps({"html": str(out_html), "pdf": str(out_pdf) if engine else None, "engine": engine,
                      "pages_hint": "open the PDF to check"}, indent=2))
    return 0 if engine else 1


if __name__ == "__main__":
    sys.exit(main())
