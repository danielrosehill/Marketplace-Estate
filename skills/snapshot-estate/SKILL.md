---
name: snapshot-estate
description: Pull the marketplace clones and save a dated snapshot of the whole plugin estate - marketplaces.json (every marketplace with visibility, role, count, commit) and plugins.json (every listed plugin) - into a DD-MM folder. Use for "snapshot the marketplaces", "take a census of my plugins", "export the plugin list", "refresh the imports".
---

# Snapshot the estate

Local only after the pull: reads each clone's `.claude-plugin/marketplace.json`.

## Setup

```bash
MM="${CLAUDE_PLUGIN_ROOT:-<plugin clone from the profile>}"
python3 "$MM/scripts/marketplaces.py" registry   # which registry is in use
```

Read `profile.md` next to the registry if it exists; its routes and rules win over
the defaults here. No registry: create one (`$MM/references/registry.md`) or ask for
the marketplace repos and write it.

```bash
python3 "$MM/scripts/marketplaces.py" sync
python3 "$MM/scripts/marketplaces.py" snapshot            # to <snapshot_dir>/<DD-MM>/
python3 "$MM/scripts/marketplaces.py" snapshot --out DIR  # elsewhere
```

A second run the same day overwrites that day's folder. Folders carry no year, so the
same date next year overwrites too; the `taken` field inside each file has the full timestamp.

## Files

- `marketplaces.json`: `{taken, source, count, marketplaces}`. Each: `name`, `repo`,
  `url`, `visibility`, `role`, `plugin_count`, `commit` (clone HEAD), `dirty`, `error`.
- `plugins.json`: `{taken, source, count, plugins}`. Each: `name`, `marketplace`,
  `visibility` and `role` (from its marketplace), `version`, `description`,
  `category`, `tags`, `source` (normalised `owner/repo[/path]`), `source_raw`.

## After it runs

1. A clone skipped or failed in `sync`, or `dirty: true`: say its counts may be stale.
2. Exit 1: a manifest was missing or invalid; name it.
3. If the snapshot folder is in a git repo, commit it per the profile (default message
   `Estate snapshot <YYYY-MM-DD>: <n> marketplaces, <m> plugins`) and push.
4. Report one line: folder, marketplace count, plugin count, public/private split, and the
   change in plugin count against the previous snapshot folder if there is one.
