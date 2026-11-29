# Profile (optional)

`profile.md` sits next to the registry
(`<user-data>/marketplace-estate/profile.md`). It holds what is not data:
the routes to your other tools and the house rules the skills should follow. Every
skill reads it, if present, before acting, and its instructions win over the
skill's defaults.

Plain Markdown. Suggested sections, all optional:

```markdown
# marketplace-estate profile

## Script
Plugin clone (when skills arrive without ${CLAUDE_PLUGIN_ROOT}):
~/code/plugins/Marketplace-Estate

## Reindex the catalogue
After a manifest change: `<command or skill>`. A newly added marketplace needs: `<full sync>`.
Confirm with: `<health check>`.

## Creating things
New marketplace repo: skill `<name>`. New plugin: skill `<name>`.

## Specialist audits (handed off by align-marketplaces)
- Dead/renamed repos, duplicates: `<skill>`
- Plugin repos listed nowhere: `<skill>` (also check org `<org>`)
- Catalogue index vs manifests: `<skill>`

## Rules
- Mirror `<name>` needs a redeploy when changed: report, don't edit.
- Who to address in reports, approval defaults, commit trailer.
- Where to commit snapshots, and the commit message.
```

No profile: the skills use the defaults written in them and ask only when a step
needs a route they don't have (for example, how to reindex a catalogue).

Keys the snapshot and merge skills read, all optional:

- `sheet_remote`, `sheet_folder_id`: rclone remote and Drive folder for the estate Sheet.
- `fold_protocol`: path to your own fold/retire procedure, if you keep one.
- `decisions_dir`: where merge candidates and the decisions log are written.
- `review_form`: the form tool and template to use for merge proposals.
