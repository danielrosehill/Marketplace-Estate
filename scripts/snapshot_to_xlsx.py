# /// script
# requires-python = ">=3.10"
# dependencies = ["openpyxl"]
# ///
"""Turn an imports/<DD-MM>/ snapshot into estate.xlsx (tabs: Marketplaces, Plugins).

Usage: uv run scripts/snapshot_to_xlsx.py <snapshot-dir>
Upload it as a native Google Sheet if you like (see skills/snapshot-estate/SKILL.md).
"""
import json, sys
from pathlib import Path
from openpyxl import Workbook

d = Path(sys.argv[1])
m = json.loads((d / "marketplaces.json").read_text())
p = json.loads((d / "plugins.json").read_text())
wb = Workbook()
ws = wb.active
ws.title = "Marketplaces"
mcols = ["name", "repo", "url", "visibility", "role", "plugin_count", "commit", "dirty", "error"]
ws.append(mcols)
for r in m["marketplaces"]:
    ws.append([r.get(c) if not isinstance(r.get(c), bool) else str(r[c]) for c in mcols])
ws2 = wb.create_sheet("Plugins")
pcols = ["name", "marketplace", "visibility", "role", "version", "category", "description", "tags", "source"]
sig = json.loads((d / "signals.json").read_text()) if (d / "signals.json").exists() else {}
scols = ["skills", "commands", "agents", "mcp", "created", "pushed", "commits", "monorepo"] if sig else []
ws2.append(pcols + scols)
for r in p["plugins"]:
    s = sig.get(f'{r["marketplace"]}/{r["name"]}', {})
    ws2.append([", ".join(r["tags"] or []) if c == "tags" else r.get(c) for c in pcols]
               + [str(s.get(c)) if isinstance(s.get(c), bool) else s.get(c) for c in scols])
for s in (ws, ws2):
    s.freeze_panes = "A2"
    s.auto_filter.ref = s.dimensions
ws3 = wb.create_sheet("About")
ws3.append(["taken", m["taken"]])
ws3.append(["source", m["source"]])
ws3.append(["Written by Claude."])
out = d / "estate.xlsx"
wb.save(out)
print(json.dumps({"xlsx": str(out), "marketplaces": len(m["marketplaces"]), "plugins": len(p["plugins"])}))
