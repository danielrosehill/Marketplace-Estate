#!/usr/bin/env python3
"""Build a review form (items.json for the `feedback` plugin's feedback-panel, or any tool reading the same shape) (template approve-reject-revise) from merge-candidates.json.

Usage: merge_form.py <merge-candidates.json> <snapshot-dir> <out-dir>
Writes <out-dir>/items.json and <out-dir>/suggest.json. Then:
  feedback-panel new <out-dir>/items.json --template approve-reject-revise \
      --suggest <out-dir>/suggest.json --name plugin-merges-<date>
"""
import json, sys
from pathlib import Path

cands = json.loads(Path(sys.argv[1]).read_text())["candidates"]
snap = Path(sys.argv[2])
out = Path(sys.argv[3]); out.mkdir(parents=True, exist_ok=True)
plugins = {f'{p["marketplace"]}/{p["name"]}': p for p in json.loads((snap / "plugins.json").read_text())["plugins"]}
sig = json.loads((snap / "signals.json").read_text()) if (snap / "signals.json").exists() else {}

def line(k):
    p, s = plugins.get(k, {}), sig.get(k, {})
    counts = f'{s.get("skills", "?")} skills, {s.get("commands", "?")} cmds' if s else ""
    return f'{k} ({p.get("visibility", "?")}, v{p.get("version", "?")}, {counts}): {(p.get("description") or "")[:140]}'

order = {"high": 0, "medium": 1, "low": 2}
groups = {}
for c in sorted(cands, key=lambda c: order.get(c["confidence"], 3)):
    g = groups.setdefault(c["confidence"], {"name": f'{c["confidence"].title()} confidence',
                                            "collapsed": c["confidence"] == "low", "items": []})
    src = plugins.get(c["keeper"], {}).get("source", "")
    g["items"].append({
        "id": c["id"],
        "label": f'Fold {", ".join(r.split("/", 1)[1] for r in c["retire"])} into {c["keeper"].split("/", 1)[1]}',
        "detail": c["reason"],
        "link": f"https://github.com/{src.split('/')[0]}/{src.split('/')[1]}" if src.count("/") >= 1 else None,
        "meta": {"kind": c["kind"], "keeper": line(c["keeper"]),
                 **{f"retire {i+1}": line(r) for i, r in enumerate(c["retire"])},
                 "checked": c.get("checked", ""),
                 "_keeper": c["keeper"], "_retire": c["retire"]},
        "tags": [c["kind"]],
    })
items = {
    "title": "Plugin merges proposed {date}",
    "instructions": "Each row folds one or more plugins into a keeper. "
                    "Approve = fold as proposed. Revise = fold differently (say how in the note: other keeper, "
                    "other members). Reject = keep them separate. Nothing is changed until you Submit and Claude acts.",
    "groups": [groups[k] for k in ("high", "medium", "low") if k in groups],
}
sugg = {c["id"]: {"choice": "approve" if c["confidence"] == "high" else "revise" if c["confidence"] == "medium" else "reject",
                  "reason": f'{c["confidence"]} confidence'} for c in cands}
(out / "items.json").write_text(json.dumps(items, indent=2, ensure_ascii=False))
(out / "suggest.json").write_text(json.dumps(sugg, indent=2))
print(json.dumps({"items": len(cands), "dir": str(out)}))
