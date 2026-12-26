# tool-registry

A skill for [Claude Code](https://code.claude.com/docs) that keeps a list of everything installed in Claude and on your computer, inside your [Obsidian](https://obsidian.md) vault. The list updates itself, and any chat can use it to find the right tool.

It lists skills, plugins, connectors (MCP servers) and programs, with one linked note per Claude tool, a sortable table and a "Recent changes" log.

## What you need
- Claude Code (terminal or the Code tab in the Claude desktop app)
- Obsidian with a vault
- Python 3.9 or newer
- Git
- Optional: Node.js, only for running connectors from chats that do not have them

## Set it up
```
git clone https://github.com/wessold/tool-registry ~/.claude/skills/tool-registry
python ~/.claude/skills/tool-registry/registry.py --setup "PATH OF YOUR VAULT"
```
On a Mac or Linux, type `python3` instead of `python`. On Windows, use PowerShell or Git Bash.

Or paste this into Claude Code and let it do the work:

> Install the skill from https://github.com/wessold/tool-registry. Read its code first, then run its setup with my Obsidian vault.

Then open **Tool Registry** in your vault. In any chat you can ask "what tools do I have for this?"

## What setup changes
- Writes `~/.claude/tool-registry.json` (your settings).
- Adds three background hooks to `~/.claude/settings.json`, so the scan runs when a chat starts, when a reply ends and when settings change. Your old file is saved next to it as `settings.json.before-tool-registry`.
- Creates a `Tool Registry` folder in your vault.

To remove it, delete those three hooks, the skill folder and the settings file.

## Privacy
Nothing is sent anywhere, except to machines you list in `ssh_hosts`. The script saves names, versions and descriptions. It never saves environment values, arguments, headers or addresses, and hides text that looks like a key. `python test_registry.py` plants fake keys and fails if one reaches the vault. If you sync or share your vault, the list of your tools goes with it.

## Optional settings
In `~/.claude/tool-registry.json`:

| Setting | Meaning |
|---|---|
| `folder` | Folder in the vault for the list |
| `parent` | Note the list links back to |
| `projects` | Project folder name to note name, such as `{"my-app": "My App"}` |
| `ssh_hosts` | Linux machines to list too. Needs SSH keys. Each gets a copy at `~/.claude/tool-registry.md` |
| `program_folders` | Folders whose subfolders count as programs |
| `auto_only_in` | Set to `claude-desktop` if you use both the Windows desktop app and the terminal, and tools flip between added and removed |

## Limits
- Tested on Windows 11. On a Mac it lists the Applications folder and on Linux only npm and uv tools; the Mac part is untested.
- Plugins and extensions that come with the Claude desktop app are found on Windows only.
- claude.ai connectors are not stored on disk, so Claude adds those when you ask it to refresh the list.

MIT license. Not affiliated with Anthropic or Obsidian.
