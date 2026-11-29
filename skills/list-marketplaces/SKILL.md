---
name: list-marketplaces
description: List every Claude Code plugin marketplace in your registry with its GitHub repo and link, catalogue name, visibility, role, local clone and live plugin count. Use for "list my marketplaces", "what marketplace repos do I have", "where is the X marketplace", "how many marketplaces are there".
---

# List the marketplaces

Read-only, no GitHub API calls.

## Setup

```bash
MM="${CLAUDE_PLUGIN_ROOT:-<plugin clone from the profile>}"
python3 "$MM/scripts/marketplaces.py" registry   # which registry is in use
```

Read `profile.md` next to the registry if it exists; its routes and rules win over
the defaults here. No registry: create one (`$MM/references/registry.md`) or ask for
the marketplace repos and write it.

```bash
python3 "$MM/scripts/marketplaces.py" sync   # optional: pull first so counts are current
python3 "$MM/scripts/marketplaces.py" list
```

`list` prints JSON per marketplace: `name` (catalogue name, used in
`<plugin>@<name>`), `repo`, `url`, `visibility`, `role`, `clone`, `entries`,
`belongs_here`, and `error` if the local manifest is missing or broken.

## Output

A table in registry order, then the total:

| Catalogue name | Repo | Visibility | Role | Plugins |
| --- | --- | --- | --- | --- |
| `alex-plugins` | [alex/claude-plugins](https://github.com/alex/claude-plugins) | public | public | n |

Repo cells are links (`url`). Add the clone path only if asked or if a clone is
missing. Below the table, one line per role saying what goes there (from `belongs_here`).

If `error` is set, name the marketplace and suggest `sync`. A count from a clone
`sync` skipped as dirty may be stale; say so.

Repos under `not_catalogues` in the registry (single-plugin bootstrap marketplaces)
are not in this list; mention them only if asked for every repo with a `marketplace.json`.
