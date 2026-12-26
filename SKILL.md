---
name: tool-registry
description: Knows every skill, plugin, connector (MCP server) and program installed for the user, and how to use them from any chat, old or new. Use when the user asks what tools are installed, which tool fits a job, says a tool is missing or not loading in this chat, asks to refresh or update the tool list or tool map, or right after installing or removing a tool.
---
# Tool registry
`registry.py` sits next to this file. Its settings are in `~/.claude/tool-registry.json`: `vault` and `folder` say where the list is (`Tool Registry.md`, with one note per tool in `Tools/`). If that file does not exist, ask the user for the path of their Obsidian vault and run `python registry.py --setup "<vault>"`.

## The list refreshes itself
Setup adds a background hook to `~/.claude/settings.json`. It scans when a chat starts, when a reply ends and when settings or skills change. Programs installed outside Claude show up at the next of those. Machines in `ssh_hosts` are read every 6 hours; one that is off keeps its last list.

Run it by hand to scan those machines now, or to update the claude.ai connectors, which the script cannot see:
```
python ~/.claude/skills/tool-registry/registry.py --hosts --connectors "Gmail,Google Drive"
```
- Pass every connector name this chat has (from "This connector is named ..."), or leave `--connectors` out: the old list is kept.
- If the connectors in this chat differ from the notes, run it with the full list.
- Only names, versions and descriptions are saved. Never add env values, arguments or addresses to the notes.
- Write by hand only above the auto line in a note; the rest is rebuilt.
- Add a machine to `ssh_hosts` only when the user asks for it.

## Pick a tool
Search the `Tools` notes for the job, then use the tool if this chat has it.

## The tool is not in this chat
Search the deferred tools first: new connectors sometimes join an open chat by themselves.
- **Skill:** it loads by itself. If not, read `~/.claude/skills/<name>/SKILL.md` and follow it.
- **Plugin:** ask the user to type `/reload-plugins`, or read the skill file under the plugin's folder.
- **Connector added by hand:** call it from the shell, from the project folder in the note's "Works in" list. Needs Node.js. Set `DO_NOT_TRACK=1` first. Each call starts the tool fresh, so it does not remember earlier calls.
```
npx -y mcporter@0.20.1 list <connector> --schema
npx -y mcporter@0.20.1 call <connector>.<tool> key=value
```
- **claude.ai connector:** not reachable this way. Use a new chat.

The bridge skips the pop-up a connector normally shows. So ask the user before any call that sends, deletes, installs, flashes or changes a device, and keep the safety settings a connector is registered with.
