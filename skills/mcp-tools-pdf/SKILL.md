---
name: mcp-tools-pdf
description: Make a PDF of every tool an agent can reach through MCP - one or more MCP endpoints or tool groups, grouped by server, marking tools loaded on every turn, tools that write, and how often each was used, with a tips page for cutting the list down or splitting it into specialist sub-agents. Use for "list what my assistant can reach", "PDF of the tools in this MCP group", "which tools does the voice agent have", "help me divide the tools up".
---

# MCP tools PDF

```bash
MM="${CLAUDE_PLUGIN_ROOT:-<plugin clone from the profile>}"
python3 "$MM/scripts/mcp_tools_pdf.py" <config.json> <out-dir>   # -> mcp-tools.html, mcp-tools.pdf
```

The config (format in the script's docstring) lists groups, each with an MCP streamable
HTTP `url` (the script runs initialize + tools/list, following `nextCursor`) or a saved
`tools_file`, plus optional `loaded` patterns (fnmatch on full tool names), `usage`
counts and an `about` line. `notes` adds the user's own tips. A profile can name a script
that builds the config for a known agent.

What the PDF holds:
- At a glance: tools, servers, loaded every turn, writes, tools used, calls logged.
- Tips: per group the largest servers and their share, most used tools, servers never
  called, servers one group has and another doesn't; then fixed advice on reading the
  tables and dividing into specialists (10-30 tools each, small router, cut before split).
- Per group: a server table, then each server's tools with pills (loaded / writes / used n)
  and a one-line description.

Servers are the prefix before the first `__` (MCP gateway naming). "Writes" is a guess:
read-style names (get, list, search, status...) are reads, then MCP annotations, then a
write-verb prefix. Say so if the user relies on it.

## After it runs

1. Look at page 1 and one server page (`pdftoppm -r 70 -f 1 -l 3 -png mcp-tools.pdf p`).
2. Deliver where the profile says; otherwise give the path. Tool lists name internal hosts
   and accounts: keep the PDF private.
3. If the user marks it up or narrates feedback, turn it into the agent's config change
   (loaded list, groups, specialist split) rather than editing the PDF.
