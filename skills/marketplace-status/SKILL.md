---
name: marketplace-status
description: Overview of every plugin marketplace in your registry with entry counts and clone state, which marketplace lists a given plugin, and which one a new plugin belongs in. Use for "how many plugins in each marketplace", "which marketplace is X in", "where should this plugin go", "marketplace overview".
---

# Marketplace status

Read-only. Everything comes from the registry and the local clones; no GitHub API calls.

## Setup

```bash
MM="${CLAUDE_PLUGIN_ROOT:-<plugin clone from the profile>}"
python3 "$MM/scripts/marketplaces.py" registry   # which registry is in use
```

Read `profile.md` next to the registry if it exists; its routes and rules win over
the defaults here. No registry: create one (`$MM/references/registry.md`) or ask for
the marketplace repos and write it.

```bash
python3 "$MM/scripts/marketplaces.py" sync      # pull clean clones first, or counts describe yesterday
python3 "$MM/scripts/marketplaces.py" list      # registry + live entry counts
python3 "$MM/scripts/marketplaces.py" where <plugin>
```

Report as a table (name, repo, visibility, entries) with the total.

## Which marketplace a plugin belongs in

Apply each marketplace's `belongs_here` rule in `placement_order` (registry order if
unset); the first that fits wins. A plugin whose name starts with one of a
marketplace's `name_prefixes` goes there. Someone else's plugin goes to a
`third-party` marketplace as a pinned pointer, never a copy. A public marketplace
takes only what can be open-sourced: no personal infrastructure, accounts or business detail.

Give the verdict in one line with the rule that decided it.

## Signals that lie

- `where` returning nothing means "not in any registered manifest", not "doesn't
  exist". `not_catalogues` repos are not covered, and an unpublished plugin repo is
  invisible here.
- Counts are from local clones. A clone `sync` skipped (dirty tree) may be stale; say so.
