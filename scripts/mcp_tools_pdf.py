#!/usr/bin/env python3
"""Render what an agent can reach through MCP as a readable PDF: the tools of one or more
MCP endpoints (or saved tools/list results), grouped by server, with which are always loaded,
which look like writes, how often each was used, and a tips page for dividing them up.

Usage:
    mcp_tools_pdf.py <config.json> <out-dir>

config.json:
{
  "title": "...", "subtitle": "...",
  "notes": ["free-text tips shown on the tips page", ...],
  "groups": [
    {"label": "alex",
     "url": "http://host:port/mcp",          # MCP streamable HTTP endpoint (tools/list), or
     "tools_file": "tools.json",              # a saved tools/list response or a list of tools
     "headers": {"Authorization": "Bearer ..."},   # optional, for url
     "loaded": ["server__*", "server__tool"], # optional: tools sent on every turn (fnmatch)
     "usage": {"server__tool": 3},            # optional: calls per tool from a usage log
     "about": "one paragraph on this group"}
  ]
}
Tool names are split into server and tool at the first "__" (MCP gateway convention); names
without it go under "(no prefix)". Writes out-dir/mcp-tools.html and mcp-tools.pdf (headless
Chrome/Chromium, else WeasyPrint). Stdlib only.
"""

import fnmatch
import json
import re
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from estate_pdf import CSS, e, short, to_pdf  # noqa: E402

WRITE = re.compile(r"^(add|apply|archive|assign|call|cancel|complete|create|delegate|delete|deregister|disable|"
                   r"edit|enable|import|manage|mark|move|page|post|print|put|register|remove|reply|restart|run|"
                   r"say|send|set|share|skip|start|stop|toggle|turn|update|upload|upsert|write)", re.I)

# Read-style names win over annotations: some servers (Home Assistant) mark every tool destructive.
READ = re.compile(r"(^|_)(get|list|search|read|find|query|status|lookup|fetch|show|describe|check|headlines|"
                  r"recall|count|forecast|render|context|datetime|history|traces?)(_|$)", re.I)

EXTRA_CSS = """
.pill { display: inline-block; font-size: 7pt; padding: 0 1.4mm; border-radius: 2mm; margin-right: 0.8mm; }
.ld { background: #d7f0e9; } .wr { background: #f6e0d6; } .us { background: #dde6fb; }
ul.tips li { margin-bottom: 1.2mm; }
.server { page-break-inside: auto; }
"""


def rpc(url, headers, body, sid=None):
    h = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream", **(headers or {})}
    if sid:
        h["Mcp-Session-Id"] = sid
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=h)
    with urllib.request.urlopen(req, timeout=120) as r:
        raw, sid = r.read().decode(), r.headers.get("Mcp-Session-Id") or sid
    if raw.lstrip().startswith(("event:", "data:")):  # SSE framing: take the last data line
        raw = [ln[5:].strip() for ln in raw.splitlines() if ln.startswith("data:")][-1]
    return (json.loads(raw) if raw.strip() else {}), sid


def fetch_tools(url, headers):
    _, sid = rpc(url, headers, {"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {
        "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "mcp-tools-pdf", "version": "1"}}})
    rpc(url, headers, {"jsonrpc": "2.0", "method": "notifications/initialized"}, sid)
    tools, cursor = [], None
    while True:
        params = {"cursor": cursor} if cursor else {}
        res, sid = rpc(url, headers, {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": params}, sid)
        tools += res["result"]["tools"]
        cursor = res["result"].get("nextCursor")
        if not cursor:
            return tools


def load_tools(g, base):
    if g.get("url"):
        return fetch_tools(g["url"], g.get("headers"))
    data = json.loads((base / g["tools_file"]).read_text())
    if isinstance(data, dict):
        data = data.get("result", data).get("tools", [])
    return data


def split(name):
    return name.split("__", 1) if "__" in name else ("(no prefix)", name)


def is_write(t):
    if READ.search(split(t["name"])[1]):
        return False
    ann = t.get("annotations") or {}
    if ann.get("readOnlyHint") is True:
        return False
    if ann.get("destructiveHint") is True:
        return True
    return bool(WRITE.match(split(t["name"])[1]))


def table(rows, head, cls=""):
    out = [f"<table class='{cls}'><tr>" + "".join(f"<th>{h}</th>" for h in head) + "</tr>"]
    for r in rows:
        out.append("<tr><td class='n'>" + r[0] + "</td>" + "".join(f"<td>{c}</td>" for c in r[1:]) + "</tr>")
    return "".join(out) + "</table>"


def analyse(g, tools):
    loaded = g.get("loaded", [])
    usage = g.get("usage", {})
    servers = {}
    for t in tools:
        s, n = split(t["name"])
        servers.setdefault(s, []).append({
            "name": t["name"], "tool": n, "desc": (t.get("description") or "").strip(),
            "loaded": any(fnmatch.fnmatch(t["name"], p) for p in loaded),
            "write": is_write(t), "used": usage.get(t["name"], 0)})
    return servers


def tips_for(label, servers, others):
    total = sum(len(v) for v in servers.values())
    loaded = sum(t["loaded"] for v in servers.values() for t in v)
    used = {t["name"]: t["used"] for v in servers.values() for t in v if t["used"]}
    big = sorted(servers.items(), key=lambda kv: -len(kv[1]))[:6]
    idle = [s for s, v in servers.items() if not any(t["used"] for t in v)]
    out = [f"<b>{e(label)}</b>: {total} tools on {len(servers)} servers; {loaded} are sent on every turn, "
           f"the rest are found by search. {len(used)} distinct tools were called in the usage log."]
    out.append("Largest servers: " + ", ".join(f"{e(s)} ({len(v)})" for s, v in big) +
               f". Together they are {sum(len(v) for _, v in big) * 100 // max(total, 1)}% of the list; "
               "a specialist that never needs them can drop them outright.")
    if used:
        top = sorted(used.items(), key=lambda kv: -kv[1])[:10]
        out.append("Most used: " + ", ".join(f"{e(n)} ({c})" for n, c in top) + ".")
    out.append(f"Never called in the log: {len(idle)} of {len(servers)} servers"
               + (f" (e.g. {', '.join(e(s) for s in sorted(idle)[:12])})." if idle else "."))
    for olabel, oserv in others:
        only = sorted(set(servers) - set(oserv))
        if only:
            out.append(f"Servers {e(label)} has that {e(olabel)} doesn't: {', '.join(e(s) for s in only[:30])}"
                       + (" …" if len(only) > 30 else "") + ".")
    return out


STATIC_TIPS = [
    "<b>How to read a server table.</b> <span class='pill ld'>loaded</span> = sent to the model on every turn, so it "
    "costs tokens and attention every time. <span class='pill wr'>writes</span> = changes something (guessed from "
    "the name and MCP annotations), so it is a candidate for a confirmation. <span class='pill us'>used n</span> = "
    "times called in the usage log.",
    "<b>Dividing into specialists.</b> Group servers by the request that needs them, not by vendor: one specialist "
    "per kind of ask (find or move a thing, control the house, schedule, message someone, look something up). Aim "
    "for 10 to 30 tools each; past about 40 a small model starts choosing badly.",
    "<b>Keep the router small.</b> The router only needs the specialists' one-line descriptions plus the handful of "
    "tools used on most turns (time, a quick lookup). Everything else lives behind a specialist or behind search.",
    "<b>Cut before you split.</b> Servers that are never called and admin tools (host control, config editing, "
    "deploys) usually belong to a desktop agent, not a voice assistant. Dropping them is cheaper than routing them.",
    "<b>Mark it up.</b> Strike a tool to drop it, write a specialist name next to a server to assign it, circle "
    "writes that should need a spoken yes.",
]


def render(cfg, base):
    groups = []
    for g in cfg["groups"]:
        groups.append((g, analyse(g, load_tools(g, base))))
    title = cfg.get("title", "MCP tools")
    body = [f"<h1>{e(title)}</h1><p class='meta'>{e(cfg.get('subtitle', ''))} · generated "
            f"{datetime.now().strftime('%Y-%m-%d %H:%M')}</p>"]
    rows = []
    for g, servers in groups:
        tl = [t for v in servers.values() for t in v]
        rows.append((e(g["label"]), len(tl), len(servers), sum(t["loaded"] for t in tl), sum(t["write"] for t in tl),
                     len([t for t in tl if t["used"]]), sum(t["used"] for t in tl)))
    body.append("<h3>At a glance</h3>" + table(rows, ["Who", "Tools", "Servers", "Loaded every turn", "Writes",
                                                      "Tools used", "Calls logged"]))
    for g, _ in groups:
        if g.get("about"):
            body.append(f"<p><b>{e(g['label'])}.</b> {e(g['about'])}</p>")

    body.append("<h3>Tips</h3><ul class='tips'>")
    for g, servers in groups:
        others = [(o["label"], s) for o, s in groups if o is not g]
        body += [f"<li>{t}</li>" for t in tips_for(g["label"], servers, others)]
    body += [f"<li>{t}</li>" for t in STATIC_TIPS]
    body += [f"<li>{e(t)}</li>" for t in cfg.get("notes", [])]
    body.append("</ul>")

    for g, servers in groups:
        order = sorted(servers.items(), key=lambda kv: (-sum(t["used"] for t in kv[1]), -len(kv[1]), kv[0]))
        srows = [(e(s), len(v), sum(t["loaded"] for t in v), sum(t["write"] for t in v), sum(t["used"] for t in v))
                 for s, v in order]
        body.append(f"<h2>{e(g['label'])}: servers</h2>" +
                    table(srows, ["Server", "Tools", "Loaded", "Writes", "Calls"]))
        for s, v in order:
            trs = []
            for t in sorted(v, key=lambda t: (-t["used"], not t["loaded"], t["tool"])):
                pills = ("<span class='pill ld'>loaded</span>" if t["loaded"] else "") + \
                        ("<span class='pill wr'>writes</span>" if t["write"] else "") + \
                        (f"<span class='pill us'>used {t['used']}</span>" if t["used"] else "")
                trs.append((e(t["tool"]), pills, e(short(t["desc"].split("\n\n")[0], 200))))
            body.append(f"<div class='server'><h3>{e(s)} <span class='meta'>{e(g['label'])} · {len(v)} tools</span></h3>"
                        + table(trs, ["Tool", "", "What it does"]) + "</div>")
    return (f"<!doctype html><html><head><meta charset='utf-8'><title>{e(title)}</title>"
            f"<style>{CSS}{EXTRA_CSS}</style></head><body>{''.join(body)}</body></html>")


def main():
    if len(sys.argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    cfg_path, out = Path(sys.argv[1]).expanduser(), Path(sys.argv[2]).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    html_path, pdf_path = out / "mcp-tools.html", out / "mcp-tools.pdf"
    html_path.write_text(render(json.loads(cfg_path.read_text()), cfg_path.parent))
    engine = to_pdf(html_path, pdf_path)
    print(json.dumps({"html": str(html_path), "pdf": str(pdf_path) if engine else None, "engine": engine}, indent=2))
    return 0 if engine else 1


if __name__ == "__main__":
    sys.exit(main())
