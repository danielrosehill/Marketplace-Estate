# Profile (optional)

`profile.md` sits next to the registry
(`<user-data>/claude-marketplace-manager/profile.md`). It holds what is not data:
the routes to your other tools and the house rules the skills should follow. Every
skill reads it, if present, before acting, and its instructions win over the
skill's defaults.

Plain Markdown. Suggested sections, all optional:

```markdown
# claude-marketplace-manager profile

## Script
Plugin clone (when skills arrive without ${CLAUDE_PLUGIN_ROOT}):
~/code/plugins/Claude-Marketplace-Manager-Plugin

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
