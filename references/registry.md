# Registry format

The registry is the single list of your marketplaces. It lives outside the plugin, in
your user-data area, so the plugin carries no personal details.

## Where it is read from

First that exists wins:

1. `$MARKETPLACE_MANAGER_REGISTRY` (a file path)
2. `$CLAUDE_USER_DATA/marketplace-estate/marketplaces.json`
3. `~/.claude-user-data/marketplace-estate/marketplaces.json`

`python3 scripts/marketplaces.py registry` prints which file is in use.

The same folder may hold `profile.md` (see `profile.md` in this directory) for the
routes and rules that are not data.

## Shape

```json
{
  "verified": "2026-11-29",
  "own_owners": ["alex", "example-org"],
  "repos_root": "~/code",
  "repos_depth": 4,
  "snapshot_dir": "~/code/plugin-planning/imports",
  "marketplaces": [
    {
      "name": "alex-plugins",
      "repo": "alex/claude-plugins",
      "clone": "~/code/marketplaces/claude-plugins",
      "visibility": "public",
      "role": "public",
      "purpose": "Alex's public plugins: generic tools anyone can install.",
      "belongs_here": "Anything that can be open-sourced: generic, no personal infrastructure.",
      "readme_index": "generated: python3 scripts/generate-catalogue.py",
      "indexed_since": null
    },
    {
      "name": "alex-private",
      "repo": "alex/claude-plugins-private",
      "clone": "~/code/marketplaces/claude-plugins-private",
      "visibility": "private",
      "role": "private",
      "belongs_here": "Everything personal that is not covered by a more specific marketplace."
    },
    {
      "name": "acme-plugins",
      "repo": "alex/acme-plugins",
      "clone": "~/code/marketplaces/acme-plugins",
      "visibility": "private",
      "role": "business",
      "name_prefixes": ["acme-"],
      "belongs_here": "Acme business plugins (acme-*)."
    },
    {
      "name": "alex-third-party",
      "repo": "alex/claude-plugins-third-party",
      "clone": "~/code/marketplaces/claude-plugins-third-party",
      "visibility": "private",
      "role": "third-party",
      "belongs_here": "Other people's plugins as pinned pointers to upstream. Never a copy."
    }
  ],
  "placement_order": ["alex-third-party", "acme-plugins", "alex-plugins", "alex-private"],
  "mirrors": [
    {"name": "group_readme", "path": "~/code/marketplaces/README.md",
     "format": "readme-table", "count_column": 4},
    {"name": "indexer", "path": "~/code/catalogue/indexer.py", "format": "quoted-names",
     "note": "changing it needs a redeploy: report, don't edit"}
  ],
  "not_catalogues": {"repos": ["alex/some-single-plugin-repo"]}
}
```

## Fields

Top level:

| Field | Required | Meaning |
|---|---|---|
| `marketplaces` | yes | List, in the order your catalogue indexer reads them. Some indexers keep the **last** entry on a name collision, so append new ones at the end. |
| `own_owners` | no | GitHub owners whose repos are yours. A plugin from any other owner outside a `third-party` marketplace is reported. |
| `repos_root`, `repos_depth` | no | Where to look for local plugin clones (for the local version-drift check). Default depth 4. Unset: that check is skipped. |
| `snapshot_dir` | no | Default output for `snapshot`. |
| `placement_order` | no | Order in which `belongs_here` rules are applied when deciding where a plugin goes. Default: registry order. |
| `mirrors` | no | Other files that keep their own copy of the list. `check` reports where they disagree. |
| `not_catalogues` | no | Repos with a `marketplace.json` that are not catalogue sources (single-plugin bootstrap marketplaces). Free-form; read by the skills, not the script. |
| `verified` | no | Date the registry was last checked by hand. |

Per marketplace: `name` (the `name` in its `.claude-plugin/marketplace.json`, used in
`<plugin>@<name>`), `repo` (`owner/name` on GitHub), `clone` (local path, `~` and
`$VARS` expanded), `visibility` (`public` | `private`), `role` (free text;
`third-party` has meaning to `check`), `purpose` (one sentence for a human reader on what
the marketplace is for, e.g. "my business", "household"; shown by `list`, copied into
snapshots and printed by `estate-pdf`), `belongs_here` (one-sentence placement rule),
`name_prefixes` (plugin-name prefixes that belong only here), `readme_index` (how
that marketplace's README lists plugins: `generated: <command>` or `hand-kept: <style>`),
`indexed_since` (date your catalogue started indexing it).

Mirror formats:

- `quoted-names`: a source file; each marketplace name must appear quoted (`"name"` or `'name'`).
- `readme-table`: a Markdown table with one row per marketplace containing `` `name` ``.
  With `count_column` (0-based cell index), the leading integer in that cell must equal
  the live plugin count.

A `{"name": "path"}` mapping is also accepted for `mirrors`: `.md` files are read as
`readme-table` (no count check), others as `quoted-names`.
