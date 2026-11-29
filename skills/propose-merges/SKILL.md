---
name: propose-merges
description: Streamline a plugin estate - from the latest snapshot, find plugins that were never really started and plugins that should be merged (one supersedes another, or a family covers one job), put the proposals in a review form (Approve / Revise / Reject, with notes), then fold the approved ones and retire the rest in bulk. Use for "propose plugin merges", "rationalise the plugins", "reduce the number of plugins", "clean up the offering", "which plugins should be merged".
---

# Propose plugin merges

Goal: fewer plugins where there is a compelling reason. Orderly, not aggressive.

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
   `{candidates: [{id: "merge:<keeper>+<retire>", keeper: "<mkt>/<name>", retire: [...],
   kind: supersedes|overlap|family-consolidation, confidence: high|medium|low, reason, checked}]}`.
   Validate it: every name exists in `plugins.json`, and no private plugin folds into a public one.
   Spot-check the high-confidence ones yourself.

   Keep rules (defaults): never fold private into public; keep public/private twins unless the
   private one is an empty stub; keep same-day siblings with different scopes; keep companions
   the keeper's README routes to; don't re-propose earlier keeps.
4. **Form.**
   ```bash
   python3 "$MM/scripts/merge_form.py" merge-candidates.json <snapshot-dir> <out-dir>
   ```
   writes `items.json` + `suggest.json` for a review-form tool with Approve / Revise / Reject
   choices and a note per item (high -> Approve, medium -> Revise, low -> Reject, as tags only;
   never pre-answer). No form tool: present the table and take answers in chat.
5. **Act.** Notes often redirect an item (reverse the direction, rename the keeper, "get rid of
   X", "make it a companion"): act on the note, not the button.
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
