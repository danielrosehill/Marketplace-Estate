---
name: move-plugin
description: Move a plugin's listing from one marketplace in your registry to another (private to business, public to private, into a shared or project marketplace), updating both manifests, both READMEs, list counts, install lines and the catalogue index, and changing repo visibility when the target requires it. Use for "move X to the Y marketplace", "X belongs in Y", "make X private", "relist X in Y".
---

# Move a plugin between marketplaces

> **Naming:** when a move publishes a plugin or renames it, the manifest name must not start with `claude` (`claude plugin validate` rejects `claude-*` as reserved) and the repo name should carry no `Claude` branding; drop an old prefix as part of the move (`gh repo rename`, then fix the remote and the listing's `source`). Run `claude plugin validate <marketplace clone>` before pushing.

The instruction approves the manifest move. **Changing a repo's visibility is
separate**: private to public publishes it, so confirm that explicitly unless the
user said it in the same request.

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
python3 "$MM/scripts/marketplaces.py" where <plugin>     # must be listed exactly once
```

Stop if it is listed in more than one marketplace (sort that out first) or in none.

## Steps

1. **Visibility.** A `public` target needs a public repo; a `private` one takes
   either. Public to private: `gh repo edit <repo> --visibility private
   --accept-visibility-change-consequences` is fine on the instruction. Private to
   public: confirm, and first check the repo, including its history, for personal
   infrastructure and data.
2. **Manifests.** Remove the entry object from the source manifest and append it to
   the target's `plugins`, unchanged apart from `version` (set it to the repo's
   current one). Keep `indent=2`. Bump `metadata.version` (patch) in both, where present.
   An entry with a relative source (`./plugins/x`) only works inside its own
   marketplace repo: moving it out means giving it a `github` source first.
3. **READMEs.** Source: delete its section or row. Target: add one in that README's
   style (`readme_index` in the registry; if it says `generated: <cmd>`, run the
   command). Update count rows in any `readme-table` mirror.
4. **References.** Search your repos for `<plugin>@<old-marketplace>` and update
   install lines that name the old marketplace.
5. **Commit and push** both marketplace repos, one commit each.
6. **Reindex** by the profile's route. A plugin whose own repo didn't change may be
   skipped by an incremental index; force that plugin if the indexer allows it.
7. **Verify** in the catalogue that the plugin now resolves to the target
   marketplace. Rerun `check`: no `name_collision` or `same_source_twice` for it.

## Report

One line per step that changed something, the visibility change if any, and any
install lines elsewhere that still name the old marketplace.
