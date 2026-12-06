---
name: propose-merges
description: Rationalise a plugin estate, one marketplace at a time and periodically - from the latest snapshot, find plugins that were never really started, small early plugins that should be skills in a broader one, families to merge or gather under a new umbrella plugin, private twins a public plugin could absorb as user data, and unmaintained ones to archive; put the proposals in a review form (Approve / Revise / Reject, with notes), then act on the approved ones in bulk. Use for "propose plugin merges", "rationalise the plugins", "reduce the number of plugins", "clean up the offering", "which plugins should be merged".
---

# Propose plugin merges

Goal: the fewest plugins that still give skills discrete, well-named boundaries. Orderly, not
aggressive. Run it periodically: estates drift back towards sprawl.

**One marketplace per run.** Marketplaces are privacy and purpose boundaries (public vs
private, work vs personal), so propose, review and act inside one at a time. Two exceptions
cross the line on purpose: a private twin retired into its public plugin (`twin-reshape`) and a
move to an archive marketplace (`archive`).

## What to look for

- **Early, thin plugins.** The prime candidate: a plugin started for one task with a few
  skills, then a later sibling grew around the same subject. If it isn't different enough to
  need its own plugin, its skills belong in the sibling. Single-skill plugins are suspect.
- **Families.** Several plugins on one subject (Linux, context, sessions, smart home) become one.
- **Too niche for its own plugin.** Becomes skills under a broader, well-named umbrella (a sync
  tool under cloud storage, an obfuscator under privacy, a one-website tool under a regional
  utilities plugin). The umbrella may already exist, may be an existing plugin renamed and
  reframed, or may be new.
- **One use case posing as the whole plugin.** Generalise the name and framing (book recs ->
  recommendations, idea evaluation -> AI as judge) with that use case as the first part.
- **Public/private twins.** Older estates often run parallel public and private plugins. Where
  the public plugin can take the private one's customisation as user data (its own user-data
  storage, a profile or overlay file, see a "go out then in" skill if you have one), propose
  reshaping the public plugin and retiring the private one.
- **Unmaintained or too niche with no home.** Move to an archive marketplace instead of deleting:
  it stays installable and leaves the main list.

## Methods

| kind | Result |
|---|---|
| `supersedes`, `overlap`, `family-consolidation` | Fold the retired plugins into an existing keeper, renamed or not (`keeper_rename`). |
| `umbrella` | Gather the skills under a broader plugin: a new one (`keeper` names it, not yet in `plugins.json`) or an existing one renamed. |
| `twin-reshape` | Public `keeper` gains user-data customisation; the private twin in `retire` goes. Its personal details move to the user-data area, never into the public code. |
| `archive` | `keeper` null, `destination` names the archive marketplace; entry moves unchanged, repo stays. |

> **Naming:** a keeper rename or a move to a public marketplace never gives a manifest name a
> `claude` prefix (`claude plugin validate` rejects names starting with `claude-`), and repo
> names carry no `Claude` branding. Drop an old prefix when you rename or publish.

## Setup

```bash
MM="${CLAUDE_PLUGIN_ROOT:-<plugin clone from the profile>}"
python3 "$MM/scripts/marketplaces.py" registry
```

Read `profile.md` next to the registry: it may name a fold protocol (`fold_protocol`), a
decisions log (`decisions_dir`), a review-form tool and extra keep rules. Those win.

## Steps

1. **Snapshot.** Newest `<snapshot_dir>/<DD-MM>/` with `signals.json`; older than a few days,
   run `snapshot-estate` (with `signals`) first.
2. **Never started.** `skills + commands + agents == 0` and no `mcp` in `signals.json`. Check
   each by hand: a data-only plugin or an upstream pointer is not a stub. Commit counts are not
   evidence.
3. **Candidates.** A subagent (a small model is enough) reads `plugins.json` + `signals.json`,
   the keep rules below and earlier decisions, reads skill lists from local clones where it can,
   and writes `merge-candidates.json`:
   `{candidates: [{id: "merge:<keeper>+<retire>", keeper: "<mkt>/<name>"|null, keeper_rename,
   retire: [...], kind: <see Methods>, destination, confidence: high|medium|low, reason, checked}]}`.
   Scope it to the run's marketplace. Give it the user's own past instructions (voice notes,
   decision logs) as the model to imitate. Every reason must come from descriptions or skill
   lists, not name similarity. Validate: every retired name exists in `plugins.json`, and no
   private content folds into a public plugin (`twin-reshape` moves it to user data instead).
   Spot-check the high-confidence ones yourself.

   Keep rules (defaults): never fold private content into public code; keep public/private twins
   unless the private one is an empty stub or a `twin-reshape` is proposed; keep same-day
   siblings with different scopes; keep companions the keeper's README routes to; don't
   re-propose earlier keeps. Manifest names never start with `claude-`.
4. **Form.**
   ```bash
   python3 "$MM/scripts/merge_form.py" merge-candidates.json <snapshot-dir> <out-dir>
   ```
   writes `items.json` + `suggest.json` for a review-form tool with Approve / Revise / Reject
   choices and a note per item (high -> Approve, medium -> Revise, low -> Reject, as tags only;
   never pre-answer). No form tool: present the table and take answers in chat.
5. **Act.** Notes often redirect an item (reverse the direction, rename the keeper, "get rid of
   X", "make it a companion"): act on the note, not the button.
   - **Archive** moves: move the manifest entry unchanged to the archive marketplace, add a
     row with date and reason to its README, bump both manifests' `metadata.version`.
   - **Twin-reshape:** add the customisation hook to the public plugin (user-data path, profile
     or overlay), move the private details into the user's data area, check the user's own
     install still does what the private plugin did, then retire the private one like a fold.
   - **Fold** each approved item into its keeper: move live skills, commands, agents, hooks and
     the scripts they need (prefix on a name collision, merge when it's the same job); carry the
     rest to `earlier/<RetiredRepo>/` with `earlier/.manifest` (source sha, date); fix
     references; bump the keeper; push. Keepers can run in parallel, one agent per keeper
     group, each told not to touch manifests or delete repos.
   - **Before deleting anything:** compare each retired repo's latest commit with the sha the
     fold copied (a push after the fold means lost work); check deployed services, timers and
     hooks that run from a retired repo's path (`grep -rn <RetiredRepo>` in agent config and on
     servers), and repoint them; check a "delete outright" plugin isn't still being worked on.
   - **Manifests:** de-list every retired plugin in one edit per marketplace, rename keepers,
     then `marketplaces.py versions --apply`; regenerate any generated README; validate.
   - **GitHub side in bulk with the gh CLI:** renames, archive and visibility across the set as
     one dry-run table and one confirmation; deletes as one batch: resolve renames first (a
     renamed repo's old name answers a redirect and a DELETE to it deletes nothing), confirm the
     exact list, DELETE by canonical name, verify each GET returns 404, then remove clean local
     clones.
   - Fix stale references to retired plugin names across other plugins (plugin:skill ids,
     install lines, companion lists), not data-directory names kept on purpose.
6. **Record** every verdict, keeps included, in the decisions log; mark each form item with its
   outcome; reindex any catalogue that lists the marketplaces.
