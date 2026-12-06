#!/usr/bin/env python3
"""Render a snapshot folder as a readable catalogue of the whole setup, as cards:

1. Marketplaces (the top-level construct and the privacy boundary: visibility is stated
   here once, not per plugin), with their purpose, spaces, who can reach them and their
   plugins (alphabetical, each with its one-line description).
2. MCP servers, alphabetical: what each does, tool count, namespaces (groups) and spaces
   it belongs to, which agents can reach it, which plugins bundle it.
3. Plugins, per marketplace (headed by its purpose), alphabetical: description, then skills
   (alphabetical, with their one-line use), commands, agents and bundled MCP servers.
4. Appendix: A-Z index of every plugin.

Writes <snapshot-dir>/estate.html and estate.pdf.

Needs marketplaces.json + plugins.json (marketplaces.py snapshot) and contents.json
(marketplaces.py contents). A marketplace's purpose is the registry's `purpose` field
(copied into the snapshot; for snapshots taken before that, read from the live registry by
name), else the --access `note`. Stdlib only; the PDF is printed by headless Chrome/Chromium
or, failing that, WeasyPrint. With neither, only the HTML is written.

Usage:
    estate_pdf.py <snapshot-dir> [--access FILE] [--mcp-config FILE ...] [--extra-mcp FILE] [--title TEXT]

--access FILE: JSON from the user's profile describing reach (all keys optional):
  {"badges": {"<key>": "<label>", ...},            # agents/people to mark, e.g. a voice agent
   "spaces": {"<space>": "<what it means>", ...},
   "marketplaces": {"<name>": {"spaces": [...], "access": ["<badge key>", ...], "note": "..."}},
   "servers": {"<name>": {"description": "...", "tools": 12, "spaces": [...],
                          "groups": ["<group>", "<group> (partial)"], "access": {"<badge key>": 5}}}}
--mcp-config: a Claude Code config holding `mcpServers` (default ~/.claude.json and
  ~/.claude/settings.json when present); listed by name, type and host only.
--extra-mcp: JSON list of {name, description, group?}: servers reached some other way
  (merged into the server cards; --access servers take precedence).
"""

import html
import json
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

CSS = """
@page { size: A4; margin: 13mm 12mm; }
body { font-family: -apple-system, "Segoe UI", Roboto, "Noto Sans", sans-serif; font-size: 8.8pt; color: #1b1b1b; }
h1 { font-size: 21pt; margin: 0 0 2mm; }
h2 { font-size: 15pt; margin: 0 0 3mm; border-bottom: 2px solid #1f7a6d; padding-bottom: 1mm; page-break-before: always; }
h3 { font-size: 11pt; margin: 4mm 0 1mm; color: #1f7a6d; page-break-after: avoid; }
.meta { color: #666; font-size: 8pt; }
.desc { margin: 0.5mm 0 1.5mm; }
table { border-collapse: collapse; width: 100%; margin: 1mm 0 2mm; }
th, td { text-align: left; vertical-align: top; padding: 0.8mm 1.5mm; border-bottom: 0.3pt solid #ddd; }
th { background: #eef6f4; font-weight: 600; }
td.n { white-space: nowrap; font-family: "DejaVu Sans Mono", monospace; font-size: 8pt; width: 32%; }
.card { border: 0.6pt solid #cfd8d6; border-radius: 2.5mm; padding: 2.2mm 3mm; margin: 0 0 2.5mm; background: #fcfdfd; }
.card.keep { page-break-inside: avoid; }
.card .head { display: flex; justify-content: space-between; align-items: baseline; gap: 3mm; }
.card .title { font-size: 10.5pt; font-weight: 700; color: #134e46; }
.card.mk .title { font-size: 13pt; }
.row { margin: 0.6mm 0; }
.label { color: #666; font-size: 7.6pt; text-transform: uppercase; letter-spacing: 0.3pt; margin-right: 1mm; }
.badge { display: inline-block; font-size: 7pt; padding: 0.2mm 1.6mm; border-radius: 2mm; margin: 0 0.8mm 0.4mm 0;
         background: #e8eaed; white-space: nowrap; }
.b-acc { background: #dde6fb; color: #173a8a; font-weight: 600; }
.b-space { background: #e6f2ea; }
.b-group { background: #f1ede4; }
.b-pub { background: #d7f0e9; } .b-priv { background: #f6e0d6; }
ul.skills { margin: 1mm 0 0.5mm; padding-left: 4mm; }
ul.skills li { margin: 0 0 0.5mm; }
.sk { font-family: "DejaVu Sans Mono", monospace; font-size: 7.9pt; font-weight: 600; }
.sub { font-weight: 600; font-size: 8pt; margin-top: 1.2mm; color: #444; }
.cols { columns: 3; column-gap: 6mm; font-size: 8pt; }
.cols div { break-inside: avoid; }
.plist { columns: 2; column-gap: 6mm; font-size: 7.8pt; }
.plist div { break-inside: avoid; margin: 0 0 0.7mm; }
.plist b { font-family: "DejaVu Sans Mono", monospace; font-size: 7.6pt; }
.purpose { margin: 0.8mm 0 1.2mm; font-size: 9.2pt; }
.legend td { border: none; padding: 0.5mm 1.5mm; }
"""


def e(s):
    return html.escape(str(s or ""))


def short(s, n=220):
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def badges(items, cls):
    return "".join(f"<span class='badge {cls}'>{e(i)}</span>" for i in items)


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


def registry_purposes():
    """Purpose per marketplace name from the live registry (fallback for older snapshots)."""
    try:
        from marketplaces import registry_path
        path, _ = registry_path()
        reg = json.loads(path.read_text()) if path else {}
    except Exception:
        return {}
    return {m["name"]: m["purpose"] for m in reg.get("marketplaces", []) if m.get("purpose")}


def table(rows, head):
    if not rows:
        return ""
    out = ["<table><tr>" + "".join(f"<th>{e(h)}</th>" for h in head) + "</tr>"]
    for r in rows:
        out.append("<tr><td class='n'>" + e(r[0]) + "</td>" + "".join(f"<td>{e(c)}</td>" for c in r[1:]) + "</tr>")
    return "".join(out) + "</table>"


def items_list(title, items, prefix=""):
    if not items:
        return ""
    lis = "".join(f"<li><span class='sk'>{e(prefix + i['name'])}</span> — {e(short(i.get('description'), 170))}</li>"
                  for i in sorted(items, key=lambda i: i["name"].lower()))
    return f"<div class='sub'>{e(title)} ({len(items)})</div><ul class='skills'>{lis}</ul>"


def render(snap, mcp_configs, extra_mcp, access, title):
    mks = json.loads((snap / "marketplaces.json").read_text())
    pls = json.loads((snap / "plugins.json").read_text())
    contents = json.loads((snap / "contents.json").read_text())
    pc = contents["plugins"]
    blabel = access.get("badges", {})
    acc_mk = access.get("marketplaces", {})
    acc_srv = access.get("servers", {})
    by_mk = {}
    for p in pls["plugins"]:
        by_mk.setdefault(p["marketplace"], []).append(p)
    t = contents["totals"]
    live = registry_purposes() if any(not m.get("purpose") for m in mks["marketplaces"]) else {}
    purpose = {m["name"]: m.get("purpose") or live.get(m["name"]) or acc_mk.get(m["name"], {}).get("note") or ""
               for m in mks["marketplaces"]}

    # Server cards: gateway/profile servers, plus plugin-bundled and Claude-config ones
    servers = {}
    for x in extra_mcp:
        servers[x["name"]] = {"description": x.get("description", ""), "groups": [x["group"]] if x.get("group") else []}
    for name, s in acc_srv.items():
        servers.setdefault(name, {}).update(s)
    for k, v in pc.items():
        for s in v.get("mcp", []):
            d = servers.setdefault(s["name"], {})
            d.setdefault("plugins", []).append(k.split("/", 1)[1])
            d.setdefault("target", urlparse(s["target"]).netloc or s["target"])
    for s in mcp_configs:
        servers.setdefault(s["name"], {}).setdefault("configured", s["source"])

    body = [f"<h1>{e(title)}</h1><p class='meta'>Snapshot {e(pls['taken'])} · {len(mks['marketplaces'])} marketplaces · "
            f"{pls['count']} plugins · {t['skills']} skills · {t['commands']} commands · {t['agents']} agents · "
            f"{len(servers)} MCP servers</p>"]

    # Summary + legend
    rows = []
    for m in mks["marketplaces"]:
        ps = by_mk.get(m["name"], [])
        cnt = lambda k: sum(len(pc.get(f"{m['name']}/{p['name']}", {}).get(k, [])) for p in ps)
        rows.append((m["name"], purpose[m["name"]], m.get("visibility") or "", len(ps), cnt("skills"), cnt("commands"), cnt("agents"),
                     ", ".join(acc_mk.get(m["name"], {}).get("spaces", [])),
                     ", ".join(blabel.get(b, b) for b in acc_mk.get(m["name"], {}).get("access", []))))
    body.append("<h3>At a glance</h3>" + table(rows, ["Marketplace", "Purpose", "Visibility", "Plugins", "Skills", "Commands",
                                                      "Agents", "Spaces", "Reached by"]))
    legend = []
    for k, v in blabel.items():
        legend.append(f"<tr><td><span class='badge b-acc'>{e(v)}</span></td><td>can reach it (on a server card, with "
                      f"the number of its tools that agent has)</td></tr>")
    for k, v in access.get("spaces", {}).items():
        legend.append(f"<tr><td><span class='badge b-space'>{e(k)}</span></td><td>space: {e(v)}</td></tr>")
    legend.append("<tr><td><span class='badge b-group'>group</span></td><td>namespace (tool group) the server is "
                  "served in; “partial” = only some of its tools</td></tr>")
    body.append("<h3>How to read the cards</h3><table class='legend'>" + "".join(legend) + "</table>"
                "<p class='meta'>Visibility is a property of the marketplace (it is the privacy boundary), so plugins "
                "don't repeat it. Everything within a section is alphabetical.</p>")

    # 1. Marketplaces
    body.append("<h2>Marketplaces</h2>")
    for m in mks["marketplaces"]:
        ps = sorted(by_mk.get(m["name"], []), key=lambda p: p["name"].lower())
        a = acc_mk.get(m["name"], {})
        vis = (m.get("visibility") or "").lower()
        nsk = sum(len(pc.get(f"{m['name']}/{p['name']}", {}).get("skills", [])) for p in ps)
        names = "".join(f"<div><b>{e(p['name'])}</b>"
                        + (f" — {e(short(p.get('description'), 140))}" if p.get("description") else "") + "</div>"
                        for p in ps)
        body.append(
            f"<div class='card mk'><div class='head'><span class='title'>{e(m['name'])}</span>"
            f"<span>{badges([vis], 'b-pub' if vis == 'public' else 'b-priv') if vis else ''}"
            f"{badges([blabel.get(b, b) for b in a.get('access', [])], 'b-acc')}</span></div>"
            f"<div class='row meta'>{e(m['url'])} · {len(ps)} plugins · {nsk} skills"
            f"{' · ' + e(m.get('role')) if m.get('role') else ''}</div>"
            + (f"<div class='purpose'>{e(purpose[m['name']])}</div>" if purpose[m["name"]] else "")
            + (f"<div class='row'><span class='label'>Spaces</span>{badges(a.get('spaces', []), 'b-space')}</div>" if a.get("spaces") else "")
            + (f"<div class='row'>{e(a['note'])}</div>" if a.get("note") and a["note"] != purpose[m["name"]] else "")
            + f"<div class='sub'>Plugins</div><div class='plist'>{names}</div></div>")

    # 2. MCP servers
    body.append(f"<h2>MCP servers ({len(servers)})</h2>")
    for name in sorted(servers, key=str.lower):
        s = servers[name]
        acc = s.get("access", {})
        acc_b = [f"{blabel.get(k, k)} · {n}" if isinstance(n, int) else blabel.get(k, k) for k, n in acc.items() if n]
        meta = []
        if s.get("tools") is not None:
            meta.append(f"{s['tools']} tools")
        if s.get("target"):
            meta.append(s["target"])
        if s.get("configured"):
            meta.append(f"configured in {s['configured']}")
        body.append(
            f"<div class='card keep'><div class='head'><span class='title'>{e(name)}</span>"
            f"<span>{badges(acc_b, 'b-acc')}</span></div>"
            + (f"<div class='row meta'>{e(' · '.join(meta))}</div>" if meta else "")
            + (f"<div class='desc'>{e(short(s.get('description'), 420))}</div>" if s.get("description") else "")
            + (f"<div class='row'><span class='label'>Spaces</span>{badges(s['spaces'], 'b-space')}</div>" if s.get("spaces") else "")
            + (f"<div class='row'><span class='label'>Namespaces</span>{badges(s['groups'], 'b-group')}</div>" if s.get("groups") else "")
            + (f"<div class='row'><span class='label'>Bundled by</span>{e(', '.join(sorted(s['plugins'])))}</div>" if s.get("plugins") else "")
            + "</div>")

    # 3. Plugins per marketplace
    for m in mks["marketplaces"]:
        ps = sorted(by_mk.get(m["name"], []), key=lambda p: p["name"].lower())
        a = acc_mk.get(m["name"], {})
        body.append(f"<h2>{e(m['name'])} <span class='meta'>· {len(ps)} plugins</span> "
                    f"{badges([blabel.get(b, b) for b in a.get('access', [])], 'b-acc')}</h2>")
        if purpose[m["name"]]:
            body.append(f"<p class='purpose'>{e(purpose[m['name']])}</p>")
        for p in ps:
            c = pc.get(f"{m['name']}/{p['name']}", {})
            n_items = sum(len(c.get(k, [])) for k in ("skills", "commands", "agents"))
            counts = " · ".join(f"{len(c[k])} {k}" for k in ("skills", "commands", "agents", "mcp") if c.get(k))
            block = [f"<div class='card{' keep' if n_items <= 18 else ''}'><div class='head'><span class='title'>{e(p['name'])}</span>"
                     f"<span class='meta'>{e(p.get('version') or '')}{' · ' + counts if counts else ''}</span></div>"
                     f"<div class='desc'>{e(short(p.get('description'), 420))}</div>"]
            if c.get("resolved") is None:
                block.append("<div class='meta'>Contents not available (no clone).</div>")
            block.append(items_list("Skills", c.get("skills", [])))
            block.append(items_list("Commands", c.get("commands", []), "/"))
            block.append(items_list("Agents", c.get("agents", [])))
            if c.get("mcp"):
                block.append(f"<div class='row'><span class='label'>MCP</span>{badges([s['name'] for s in c['mcp']], 'b-group')}</div>")
            body.append("".join(block) + "</div>")

    # 4. Index
    idx = []
    for p in sorted(pls["plugins"], key=lambda p: p["name"].lower()):
        c = pc.get(f"{p['marketplace']}/{p['name']}", {})
        idx.append((p["name"], p["marketplace"], len(c.get("skills", [])), short(p.get("description"), 110)))
    body.append("<h2>Appendix: every plugin A-Z</h2>" + table(idx, ["Plugin", "Marketplace", "Skills", "What it is"]))

    return (f"<!doctype html><html><head><meta charset='utf-8'><title>{e(title)}</title><style>{CSS}</style></head>"
            f"<body>{''.join(body)}</body></html>")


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
    access = json.loads(Path(a[a.index("--access") + 1]).expanduser().read_text()) if "--access" in a else {}
    title = a[a.index("--title") + 1] if "--title" in a else "Plugin estate"
    if not (snap / "contents.json").exists():
        sys.exit(f"no contents.json in {snap}: run marketplaces.py contents {snap} first")
    out_html, out_pdf = snap / "estate.html", snap / "estate.pdf"
    out_html.write_text(render(snap, config_mcp(configs), extra, access, title))
    engine = to_pdf(out_html, out_pdf)
    print(json.dumps({"html": str(out_html), "pdf": str(out_pdf) if engine else None, "engine": engine}, indent=2))
    return 0 if engine else 1


if __name__ == "__main__":
    sys.exit(main())
