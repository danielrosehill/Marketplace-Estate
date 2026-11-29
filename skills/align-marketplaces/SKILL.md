---
name: align-marketplaces
description: Bring every plugin marketplace in your registry into alignment - clones current, manifests valid, no plugin listed twice or in the wrong marketplace, listed versions matching what the plugin repos ship, and every other copy of the marketplace list agreeing with the registry. Fixes the safe drift itself and reports the rest. Use for "align the marketplaces", "are my marketplaces in sync", "marketplace audit", "check version drift".
---

# Align the marketplaces

Runs without check-ins for the safe fixes below; report once at the end. Moving a
plugin between marketplaces or removing an entry on judgement is not a safe fix:
list those for the user (or use `move-plugin` if asked).

## Setup

```bash
MM="${CLAUDE_PLUGIN_ROOT:-<plugin clone from the profile>}"
python3 "$MM/scripts/marketplaces.py" registry   # which registry is in use
```

Read `profile.md` next to the registry if it exists; its routes and rules win over
the defaults here. No registry: create one (`$MM/references/registry.md`) or ask for
the marketplace repos and write it.

## 0. Preconditions

```bash
gh api rate_limit -q .resources.graphql.remaining   # very low: stop and say so
python3 "$MM/scripts/marketplaces.py" sync           # dirty clones are skipped
```

A clone `sync` skipped as dirty holds someone's work in progress. Don't commit it;
exclude that marketplace from the fixes and say so.

## 1. Local check

```bash
python3 "$MM/scripts/marketplaces.py" check > /tmp/mm-check.json; jq .by_type /tmp/mm-check.json
```

| finding | fix |
| --- | --- |
| `clone_missing` | `sync` clones it; rerun |
| `dirty_clone`, `unpushed_commits` | report; never commit or push someone's in-progress work |
| `manifest_error`, `manifest_name_mismatch` | stop for that marketplace and report |
| `mirror_drift`, `mirror_missing` | step 3 |
| `readme_drift`, `readme_count_drift` | update the README table row (and any "verified" date) |
| `version_drift` | step 2 |
| `name_collision` | report: a catalogue that merges marketplaces by name shows only one. Renaming changes what installers get |
| `same_source_twice` | report, or hand to the profile's duplicate-cleanup route |
| `prefix_outside_home`, `third_party_outside_third_party` | report as move candidates (`move-plugin`) |

## 2. Version drift: against GitHub, not the local disk

`check`'s `version_drift` compares with **local** plugin clones, which can be behind
or carry unpushed bumps. The authoritative comparison reads every entry's
`plugin.json` on GitHub (default branch, or the pinned ref/sha) in batched GraphQL:
a few points for a few hundred entries, no REST.

```bash
python3 "$MM/scripts/marketplaces.py" versions            # report; problems = dead repo / no plugin.json
python3 "$MM/scripts/marketplaces.py" versions --apply    # rewrite drifted listings in the clones (no git)
```

Before `--apply`, scan for listings that are *ahead* of the repo: applying would
downgrade them, which usually means the repo lost a commit or the listing points at
the wrong repo. Leave those out and report them. `--apply` bumps each touched
manifest's `metadata.version` (patch) and refuses a manifest that isn't already
`indent=2` JSON, so diffs stay one line per plugin. Commit one marketplace per
commit, listing `plugin: old -> new` in the body.

A local-only drift (in `check`, absent from `versions`) means a local clone has an
unpushed or unpulled bump; report it, don't relist it.

## 3. Mirrors of the marketplace list

Every file under `mirrors` in the registry keeps its own copy of the list. The
registry is the reference; if the registry is the one that is wrong (a marketplace
was added elsewhere first), fix the registry. A mirror with a `note` (or a profile
rule) saying it needs a redeploy: report, don't edit, unless asked.

## 4. Hand-offs

When the local check is clean, or on a full audit, run the specialist audits the
profile names (dead or renamed repos, plugin repos listed in no marketplace, the
catalogue index against the manifests). None named: say which were not run.

## 5. Commit, push, reindex, verify

One commit per touched repo, message listing each fix, push. Reindex the catalogue
by the profile's route, if any. Rerun `check`: the remaining findings should be
exactly the ones you chose to report.

## Report

Lead with what needs the user: name collisions, move candidates, dirty clones,
mirrors left for a redeploy. Then what was fixed, per repo, with commit shas.
