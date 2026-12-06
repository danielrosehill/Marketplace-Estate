---
name: estate-pdf
description: Make a PDF catalogue of the whole plugin estate - every marketplace, every plugin, and what each bundles (skills, commands, agents, MCP servers, with one-line uses), plus the MCP servers configured outside plugins. Use for "PDF of all my plugins", "list every skill and MCP I have", "show me how my setup is bundled", "catalogue the estate".
---

# Estate PDF

Reads the marketplace clones and plugin sources; no catalogue service needed.

```bash
MM="${CLAUDE_PLUGIN_ROOT:-<plugin clone from the profile>}"
python3 "$MM/scripts/marketplaces.py" sync
python3 "$MM/scripts/marketplaces.py" snapshot                 # prints the snapshot dir
python3 "$MM/scripts/marketplaces.py" contents <snapshot-dir>  # -> contents.json
python3 "$MM/scripts/estate_pdf.py" <snapshot-dir> [--access FILE] [--extra-mcp FILE] [--title TEXT]
```

- `contents` resolves each plugin's source: a path inside the marketplace clone, a local clone
  under the registry's `repos_root`, else a shallow `gh repo clone` into `<snapshot-dir>/_src`
  (`--no-fetch` skips that; those plugins then show "contents not available"). It reads
  `skills/*/SKILL.md`, `commands/*.md`, `agents/*.md` frontmatter and `.mcp.json` /
  `plugin.json` `mcpServers`. Fetching ~50 repos took ~100 s in testing.
- `estate_pdf.py` writes `estate.html` and `estate.pdf` (headless Chrome/Chromium, else
  WeasyPrint), as cards, alphabetical within each section:
  1. Marketplaces: the top-level construct and the privacy boundary, so visibility is stated
     there once and never per plugin; purpose, spaces, who reaches it, and its plugins
     alphabetically, each with its one-line description (from the marketplace manifest).
  2. MCP servers: description, tool count, spaces, namespaces (tool groups, "partial" when
     only some tools), which agents reach it and with how many tools, bundling plugins.
  3. Plugins per marketplace, headed by the marketplace's purpose: description, skills with
     one-line uses, commands, agents, MCP.
  4. Appendix: every plugin A-Z.
- Purpose: the registry's per-marketplace `purpose` field (see `references/registry.md`),
  copied into the snapshot's `marketplaces.json`; a snapshot taken before the field existed
  falls back to the live registry by name, then to the `--access` marketplace `note`. Never
  hard-code purposes in the script: they are the user's data. A marketplace with no purpose
  shows none; if any are missing, say so and offer to add them to the registry.
- `--access FILE` (format in the script docstring) supplies reach: badges for agents or people
  (e.g. a voice assistant), spaces, per-marketplace and per-server access. The profile says
  how to build it.
- `--extra-mcp FILE`: JSON list of `{name, group?, description}` for MCP servers reached
  another way (an MCP gateway's upstreams). Where that list comes from is in the profile.

## After it runs

1. Check the PDF itself: render a page or two (`pdftoppm -r 60 -f 1 -l 2 -png estate.pdf p`)
   and look; report page count and the totals line.
2. `missing` in the `contents` output: name those plugins.
3. Deliver it where the profile says (Drive folder, file exchange); otherwise give the path.
   The PDF lists private plugins: don't publish it.
