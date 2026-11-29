---
name: add-marketplace
description: Register a new plugin marketplace (or retire one) everywhere the marketplace list is kept - the registry, every mirror file, the README tables and your catalogue indexer - so its plugins are indexed, audited and resolvable instead of silently invisible. Use for "add the X marketplace", "register a new marketplace", "retire the X marketplace", right after creating a marketplace repo.
---

# Add (or retire) a marketplace

> **Naming:** when a move publishes a plugin or renames it, the manifest name must not start with `claude` (`claude plugin validate` rejects `claude-*` as reserved) and the repo name should carry no `Claude` branding; drop an old prefix as part of the move (`gh repo rename`, then fix the remote and the listing's `source`). Run `claude plugin validate <marketplace clone>` before pushing.

Creating the marketplace repo itself is out of scope (the profile may name a skill
for it). This is everything after. A marketplace missing from any one of these
places fails quietly: unindexed plugins look like plugins that don't exist.

## Setup

```bash
MM="${CLAUDE_PLUGIN_ROOT:-<plugin clone from the profile>}"
python3 "$MM/scripts/marketplaces.py" registry   # which registry is in use
```

Read `profile.md` next to the registry if it exists; its routes and rules win over
the defaults here. No registry: create one (`$MM/references/registry.md`) or ask for
the marketplace repos and write it.

## Steps

1. **Clone** it to where your other marketplace clones live.
2. **Registry.** Append an object to `marketplaces`, at the **end** (keep the
   indexer's order; some keep the last entry on a name collision): `name` (exactly
   the manifest's `name`), `repo`, `clone`, `visibility`, `role`, `belongs_here`,
   and `name_prefixes`, `readme_index`, `indexed_since` where they apply. Add it to
   `placement_order` if you use one. Update `verified`.
3. **Mirrors.** Add it to every file under `mirrors`, in that file's own format.
   A mirror needing a redeploy: make the change only if asked, else report it.
4. **Catalogue.** Register it in your catalogue indexer by the profile's route. A
   newly added marketplace usually needs a full sync, not an incremental one; a
   private repo under another owner needs the indexer's token granted there.
5. **Docs.** Any other place your setup lists marketplaces (instruction files,
   READMEs) that is not a registered mirror: update it, and consider registering it
   as a mirror so `check` watches it.
6. **Push** each touched repo, run the sync, and confirm the catalogue shows the new
   marketplace with the right plugin count.
7. **Check:** `python3 "$MM/scripts/marketplaces.py" check` reports no
   `mirror_drift` or `readme_drift` for it.

Retiring is the same list in reverse. Move its plugins out first (`move-plugin`):
removing a marketplace from the indexer drops every plugin it listed.
