# Marketplace Estate

A Claude Code plugin for people who run **several plugin marketplaces** (public,
private, business, third-party pointers, a project's own) and need them to stay
consistent: one registry, a status view, an alignment audit with real version-drift
checks against GitHub, safe moves between marketplaces, and dated snapshots of the
whole estate.

It manages marketplaces you own. It doesn't install plugins or author them.

## Skills

| Skill | What it does |
|---|---|
| `list-marketplaces` | Every marketplace with repo link, visibility, role and live plugin count. |
| `marketplace-status` | Counts and clone state, which marketplace lists a plugin, and where a new one belongs. |
| `align-marketplaces` | Audit everything and fix the safe drift: stale clones, version drift, mirrors of the list, README counts. Reports the rest. |
| `move-plugin` | Move a listing between marketplaces: both manifests, READMEs, install lines, visibility, reindex. |
| `add-marketplace` | Register (or retire) a marketplace everywhere the list is kept. |
| `snapshot-estate` | Write `marketplaces.json` + `plugins.json` (+ `signals.json`, `estate.xlsx`, optional Google Sheet) for the whole estate to a dated folder. |
| `mcp-tools-pdf` | PDF of every tool an agent reaches through MCP, by server, with loaded/writes/usage marks and tips for splitting into specialists |
| `estate-pdf` | PDF catalogue of every marketplace, plugin, skill, command, agent and MCP server |
| `propose-merges` | Find stubs and merge candidates, review them in an Approve / Revise / Reject form, fold the approved ones and retire the rest in bulk. |

## Script

```bash
python3 scripts/marketplaces.py registry | list | sync | check | where <plugin> | versions [--apply] | snapshot [--out DIR]
```

Output is JSON. Stdlib Python 3; needs `git`, plus an authenticated `gh` for
`sync` (cloning) and `versions`. Everything is local except `sync` and `versions`.
`versions` reads every listed plugin's `plugin.json` on GitHub in batched GraphQL
(about 40 repos per query) and never uses REST, so a few hundred entries cost a
handful of GraphQL points and none of the REST quota other tools share.

## Setup

1. Install the plugin from its marketplace.
2. Write your registry at `~/.claude-user-data/marketplace-estate/marketplaces.json`
   (or under `$CLAUDE_USER_DATA`, or anywhere via `$MARKETPLACE_MANAGER_REGISTRY`).
   Format and a full example: [`references/registry.md`](references/registry.md).
3. Optional: a `profile.md` next to it with your routes (how to reindex your
   catalogue, which skills create plugins, house rules):
   [`references/profile.md`](references/profile.md).
4. `python3 scripts/marketplaces.py registry` confirms which file is in use, then
   `sync` and `list`.

With no registry the skills offer to build one from your marketplace repos.

If your skills are served from a catalogue without `${CLAUDE_PLUGIN_ROOT}` set, keep
a local clone of this repo and put its path in the profile.

## What `check` reports

`clone_missing`, `dirty_clone`, `unpushed_commits`, `manifest_error`,
`manifest_name_mismatch`, `version_drift` (against local clones; `versions` is the
authoritative one), `name_collision` (one plugin name in several marketplaces),
`same_source_twice`, `prefix_outside_home` (a reserved name prefix listed in the
wrong marketplace), `third_party_outside_third_party` (a plugin from an owner not in
`own_owners` outside a `third-party` marketplace), `mirror_missing`, `mirror_drift`,
`readme_drift`, `readme_count_drift`.

## Cautions

- `sync` never touches a dirty clone, and `versions --apply` edits files without
  committing. Review the diff before you commit.
- `--apply` refuses to rewrite a manifest that isn't already `indent=2` JSON.
- Check listings that are *ahead* of their repo before applying: applying would
  downgrade them.
- Moving a private plugin to a public marketplace publishes its repo. The skill
  asks first.

## History

Extracted on 2026-11-29 from a private marketplace manager that had been running
across seven marketplaces and about 300 listings since 2026-10-23. On its first run
it found 52 version drifts and a mirror of the marketplace list missing four
entries. The personal registry and routes moved to the user's own data area. This
repo starts with a fresh history.

## License

MIT

## Rename

v1.1 (2026-11-29) renamed the plugin from `claude-marketplace-manager` to `marketplace-estate` and the repo from
`Claude-Marketplace-Manager-Plugin` to `Marketplace-Estate`: plugin names starting with `claude-` are reserved and fail
`claude plugin validate`. The registry is still read from the old `~/.claude-user-data/claude-marketplace-manager/`
folder if the new one is absent; move it across when convenient.
