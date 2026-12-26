"""List the tools in Claude, on this computer and on other machines over SSH, and write them to the Obsidian vault as linked notes.
Only names, versions and descriptions are saved. Never env values, arguments, headers or addresses."""
import argparse, datetime, glob, json, os, re, shutil, subprocess, sys, time

CONFIG = os.path.expanduser("~/.claude/tool-registry.json")
HOST_HOURS = 6
HOST_SCAN = """. /etc/os-release; echo "#System"; echo "$PRETTY_NAME"
echo "#Services"; systemctl --user list-unit-files --type=service --state=enabled --no-legend 2>/dev/null | cut -d' ' -f1
for f in /etc/systemd/system/*.service; do [ -L "$f" ] || basename "$f"; done
echo "#Containers"; docker ps -a --format '{{.Names}}' 2>/dev/null
echo "#Python folders"; ls ~/venvs 2>/dev/null
echo "#Commands"; ls ~/.local/bin 2>/dev/null
echo "#Claude skills"; for d in ~/.claude/skills/*/SKILL.md; do [ -f "$d" ] && basename "$(dirname "$d")"; done
echo "#Packages"; apt-mark showmanual"""
START, END = "<!-- auto start -->", "<!-- auto end -->"
SECRET = re.compile(r"(?:sk|pk|ghp|gho|github_pat|xox[a-z]|AIza|Bearer)[-_ ]?[\w-]{12,}|\w+://\S+|\b(?=\w*\d)(?=\w*[A-Za-z])\w{28,}\b")

BASE = """filters:
  and:
    - 'type == "tool"'
properties:
  file.name:
    displayName: "Tool"
  note.kind:
    displayName: "Kind"
  note.status:
    displayName: "Status"
  note.version:
    displayName: "Version"
  note.projects:
    displayName: "Projects"
  note.source:
    displayName: "From"
views:
  - type: table
    name: "All tools"
    filters:
      and:
        - 'status != "removed"'
    groupBy:
      property: note.kind
      direction: ASC
    order:
      - file.name
      - status
      - version
      - projects
      - source
  - type: table
    name: "Connectors"
    filters:
      and:
        - 'kind == "Connector"'
    order:
      - file.name
      - status
      - projects
      - source
  - type: table
    name: "Removed or off"
    filters:
      or:
        - 'status == "removed"'
        - 'status == "off"'
    order:
      - file.name
      - kind
      - status
"""


def load(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def clean(text, limit=300):
    return SECRET.sub("[hidden]", re.sub(r"\s+", " ", str(text or "")))[:limit].strip()


def skill(folder):
    with open(os.path.join(folder, "SKILL.md"), encoding="utf-8", errors="replace") as f:
        head = f.read().split("\n---", 1)[0]
    m = re.search(r"^description:[ \t]*[>|]?-?[ \t]*(.*(?:\n[ \t]+.*)*)", head, re.M)
    return os.path.basename(folder), clean(m[1]).strip("\"'") if m else ""


def skills_in(folder):
    return [skill(os.path.dirname(f)) for f in sorted(glob.glob(os.path.join(glob.escape(folder), "*", "SKILL.md")))]


def servers(folder):
    d = load(os.path.join(folder, ".mcp.json"))
    return sorted(d.get("mcpServers", d))


def plugin(folder, source, on):
    p = load(os.path.join(folder, ".claude-plugin", "plugin.json"))
    return {"kind": "Plugin", "name": p.get("name", os.path.basename(folder)), "version": p.get("version", ""), "source": source,
            "status": "on" if on else "off", "about": p.get("description"),
            "lists": {"Skills inside": [n for n, _ in skills_in(os.path.join(folder, "skills"))], "Connectors inside": servers(folder)}}


def claude_tools(home):
    base = os.path.join(home, ".claude")
    out = [{"kind": "Skill", "name": n, "source": "own skill folder", "status": "on", "about": d}
           for n, d in skills_in(os.path.join(base, "skills"))]
    on = load(os.path.join(base, "settings.json")).get("enabledPlugins", {})
    for key, places in load(os.path.join(base, "plugins", "installed_plugins.json")).get("plugins", {}).items():
        out.append(plugin(places[0]["installPath"], "GitHub", on.get(key, False)))
    for f in glob.glob(os.path.join(glob.escape(home), "AppData/Local/Claude-Data/*/rpm/*/*/plugin_*")):
        out.append(plugin(f, "Claude app", True))
    for f in glob.glob(os.path.join(glob.escape(home), "AppData/Local/Claude-Data/*/Claude Extensions/*/manifest.json")):
        d = load(f)
        out.append({"kind": "Extension", "name": d["name"], "version": d.get("version", ""), "source": "Claude app", "status": "on", "about": d.get("description")})
    cfg = load(os.path.join(home, ".claude.json"))
    found = {n: [] for n in cfg.get("mcpServers", {})}
    for path, p in cfg.get("projects", {}).items():
        for n in p.get("mcpServers", {}):
            found.setdefault(n, []).append(os.path.basename(path.rstrip("/\\")))
    for n, where in found.items():
        out.append({"kind": "Connector", "name": n, "source": "added by hand", "status": "on", "projects": where})
    return out


def windows_programs():
    import winreg
    rows = set()
    path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
    for root, view in ((winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_64KEY), (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_32KEY),
                       (winreg.HKEY_CURRENT_USER, 0)):
        with winreg.OpenKey(root, path, 0, winreg.KEY_READ | view) as k:
            for i in range(winreg.QueryInfoKey(k)[0]):
                with winreg.OpenKey(k, winreg.EnumKey(k, i)) as s:
                    def val(n):
                        try:
                            return winreg.QueryValueEx(s, n)[0]
                        except FileNotFoundError:
                            return ""
                    if val("DisplayName") and not val("SystemComponent"):
                        rows.add((clean(val("DisplayName")), clean(val("DisplayVersion"), 40), "Windows"))
    store = r"Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\Repository\Packages"
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, store) as k:
        for i in range(winreg.QueryInfoKey(k)[0]):
            name, version = winreg.EnumKey(k, i).split("_")[:2]
            if not re.match(r"microsoft|windows|[\da-f]{8}-", name, re.I):
                rows.add((name, version, "Microsoft Store"))
    return rows


def programs(folders):
    if sys.platform == "win32":
        rows = windows_programs()
    else:
        rows = {(os.path.basename(f)[:-4], "", "Applications") for f in glob.glob("/Applications/*.app")}
    for folder in folders:
        for f in glob.glob(os.path.join(glob.escape(os.path.expanduser(folder)), "*", "")):
            rows.add((os.path.basename(f.rstrip("/\\")), "", os.path.basename(folder) + " folder"))
    # An unreadable answer stops the run, so a failed command never looks like everything was removed.
    if shutil.which("npm"):
        npm = subprocess.run("npm ls -g --depth=0 --json", shell=True, capture_output=True, text=True).stdout
        rows |= {(n, d.get("version", ""), "npm") for n, d in json.loads(npm).get("dependencies", {}).items()}
    if shutil.which("uv"):
        uv = subprocess.run("uv tool list", shell=True, capture_output=True, text=True, check=True).stdout
        rows |= {(*m, "uv") for m in re.findall(r"^(\S+) v(\S+)", uv, re.M)}
    return sorted(rows, key=lambda r: r[0].lower())


def host_tools(hosts):
    out = []
    for host in hosts:
        r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=6", host, HOST_SCAN], stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=40)
        if "#Packages\n" not in r.stdout:
            print(f"{host} did not answer; its last list stays")
            continue
        lists = {}
        for line in r.stdout.splitlines():
            if line.startswith("#"):
                items = lists.setdefault(line[1:], [])
            elif line.strip():
                items.append(clean(line, 80))
        out.append({"kind": "Computer", "name": host, "source": "SSH", "status": "on", "about": lists.pop("System")[0], "lists": lists})
    return out


def push_to_hosts(page, hosts):
    """Other machines cannot see the vault, so Claude there reads a copy of the main page."""
    for host in hosts:
        subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=6", host, "cat > ~/.claude/tool-registry.md"],
                       input=page.encode(), timeout=40, check=True)


def write(path, front, body):
    """Replace the auto part, keep whatever was written by hand above it. Returns True when the file changed."""
    old = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
    notes = old.split("---\n", 2)[2].split(START)[0] if START in old else "\n## Notes\n\n"
    front = "".join(f"{k}: {json.dumps(v, ensure_ascii=False)}\n" for k, v in front.items())
    new = f"---\n{front}---\n{notes}{START}\n{body.strip()}\n{END}\n"
    if new == old:
        return False
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(new)
    return True


def note(t, projects):
    body = f"# {t['name']}\n{clean(t.get('about')) or 'No description in its files.'}\n\nPart of [[Tool Registry]].\n"
    if t.get("projects"):
        body += "\n## Works in\n" + "".join(f"- [[{projects[p]}]]\n" if p in projects else f"- {p}\n" for p in t["projects"])
    elif t["kind"] != "Computer" and t["source"] != "claude.ai account":
        body += "\nWorks in every project on this computer.\n"
    for title, items in t.get("lists", {}).items():
        if items:
            body += f"\n## {title}\n" + (", ".join(items) + "\n" if title == "Packages" else "".join(f"- {clean(x)}\n" for x in items))
    front = {"type": "tool", "kind": t["kind"], "tool": t["name"], "version": t.get("version", ""), "status": t["status"],
             "source": t["source"], "projects": [f"[[{projects.get(p, p)}]]" for p in t.get("projects", [])]}
    return front, body


def read(path):
    return open(path, encoding="utf-8").read() if os.path.exists(path) else ""


def scan(home, cfg, connectors, programs, computers=()):
    hub = os.path.join(cfg["vault"], cfg.get("folder", "Tool Registry"))
    folder = os.path.join(hub, "Tools")
    os.makedirs(folder, exist_ok=True)
    tools = claude_tools(home) + [{"kind": "Connector", "name": c, "source": "claude.ai account", "status": "on"} for c in connectors] + list(computers)
    base = os.path.join(folder, "Tools.base")
    if not os.path.exists(base):
        with open(base, "w", encoding="utf-8", newline="\n") as f:
            f.write(BASE)
    live, log = {}, []
    for t in tools:
        file = re.sub(r'[\\/:*?"<>|#^\[\]]', "-", f"{t['kind']} - {t['name']}") + ".md"
        if file.lower() in {f.lower() for f in live}:
            file = file[:-3] + f" ({t['source']}).md"
        live[file] = t["status"]
        old = read(os.path.join(folder, file))
        if write(os.path.join(folder, file), *note(t, cfg.get("projects", {}))):
            log.append(("added" if not old or 'status: "removed"' in old else "changed", file[:-3]))
    for path in glob.glob(os.path.join(glob.escape(folder), "* - *.md")):
        file, text = os.path.basename(path), read(path)
        if file in live or 'status: "removed"' in text:
            continue
        # Account connectors and other computers are only seen on some runs; without a new list their notes stay as they are.
        if (not connectors and 'source: "claude.ai account"' in text) or 'kind: "Computer"' in text:
            live[file] = "on"
            continue
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(re.sub(r'^status: ".*"$', 'status: "removed"', text, count=1, flags=re.M))
        log.append(("removed", file[:-3]))
    table = "# PC Programs\nPart of [[Tool Registry]].\n\n| Program | Version | From |\n|---|---|---|\n"
    table += "".join("| " + " | ".join(c.replace("|", "/") for c in r) + " |\n" for r in programs)
    path = os.path.join(folder, "PC Programs.md")
    names = lambda text: set(re.findall(r"^\| (.+?) \|.*\| (?!From)[^|]+ \|$", text, re.M))
    before, after = names(read(path)), names(table)
    if write(path, {"type": "tool-list"}, table) and before:
        log += [("added", n) for n in sorted(after - before)] + [("removed", n) for n in sorted(before - after)]
    groups = "".join(f"\n## {k}s\n" + "".join(f"- [[{f[:-3]}|{f[len(k) + 3:-3]}]]" + (" (off)" if s == "off" else "") + "\n"
                     for f, s in sorted(live.items()) if f.startswith(k + " - ")) for k in ("Skill", "Plugin", "Connector", "Extension", "Computer"))
    path = os.path.join(hub, "Tool Registry.md")
    recent = re.findall(r"^- \d{4}-\d\d-\d\d \d\d:\d\d .*$", read(path).split(START)[-1], re.M)
    recent = ([f"- {datetime.datetime.now():%Y-%m-%d %H:%M} {what} {name}" for what, name in log] + recent)[:30]
    parent = f" Part of [[{cfg['parent']}]]." if cfg.get("parent") else ""
    page = f"# Tool Registry\nWhat is installed in Claude, on this computer and on the others it can reach.{parent} Programs: [[PC Programs]].\n"
    page += "\n## Recent changes\n" + "\n".join(recent) + f"\n\n![[Tools.base]]\n{groups}"
    write(path, {"type": "tool-list"} | ({"project": f"[[{cfg['parent']}]]"} if cfg.get("parent") else {}), page)
    print(f"{datetime.datetime.now():%Y-%m-%d %H:%M} {len(live)} Claude tools and computers, {len(programs)} PC programs, {len(log)} changes")
    for what, name in log[:10]:
        print(f"  {what} {name}")
    return page


def setup(vault, folder):
    """Save the vault path and add the background refresh to Claude's settings, keeping what is already there."""
    vault = os.path.abspath(os.path.expanduser(vault))
    if not os.path.isdir(os.path.join(vault, ".obsidian")):
        raise SystemExit(f"Not an Obsidian vault (no .obsidian folder): {vault}")
    cfg = load(CONFIG) | {"vault": vault} | ({"folder": folder} if folder else {})
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
    path = os.path.expanduser("~/.claude/settings.json")
    settings = load(path)
    if "tool-registry/registry.py" not in json.dumps(settings.get("hooks", {})):
        if os.path.exists(path):
            shutil.copy(path, path + ".before-tool-registry")
        command = f'"{sys.executable}" "{os.path.abspath(__file__)}" --auto'.replace("\\", "/")
        for event in ("SessionStart", "Stop", "ConfigChange"):
            settings.setdefault("hooks", {}).setdefault(event, []).append({"hooks": [{"type": "command", "command": command, "async": True}]})
        with open(path, "w", encoding="utf-8") as f:
            json.dump(settings, f, indent=2)
    print(f"Set up. The list goes in {os.path.join(vault, cfg.get('folder', 'Tool Registry'))}")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--setup", metavar="VAULT", help="path of your Obsidian vault; run once")
    a.add_argument("--folder", help="with --setup: folder in the vault for the list")
    a.add_argument("--connectors", default="", help="comma list of claude.ai connectors Claude sees in its session")
    a.add_argument("--hosts", action="store_true", help="scan the SSH hosts now instead of every few hours")
    a.add_argument("--auto", action="store_true", help="run from a Claude hook")
    a = a.parse_args()
    if a.setup:
        setup(a.setup, a.folder)
    cfg = load(CONFIG)
    # Outside the Windows desktop app, tools it installed are hidden and would look removed.
    if a.auto and cfg.get("auto_only_in", "") not in ("", os.environ.get("CLAUDE_CODE_ENTRYPOINT")):
        return
    if not os.path.isdir(cfg.get("vault", "")):
        raise SystemExit("No vault yet. Run: python registry.py --setup <path of your Obsidian vault>")
    state = os.path.expanduser("~/.claude/.tool-registry")
    lock, stamp = state + ".lock", state + ".hosts"
    age = lambda f: time.time() - os.path.getmtime(f) if os.path.exists(f) else float("inf")
    if 180 < age(lock) < float("inf"):
        os.remove(lock)
    try:
        os.close(os.open(lock, os.O_CREAT | os.O_EXCL))
    except FileExistsError:
        return print("another chat is refreshing the list right now")
    try:
        computers = []
        if cfg.get("ssh_hosts") and (a.hosts or age(stamp) > HOST_HOURS * 3600):
            open(stamp, "w").close()
            computers = host_tools(cfg["ssh_hosts"])
        connectors = [c.strip() for c in a.connectors.split(",") if c.strip()]
        page = scan(os.path.expanduser("~"), cfg, connectors, programs(cfg.get("program_folders", [])), computers)
        push_to_hosts(page, [c["name"] for c in computers])
    finally:
        os.remove(lock)


if __name__ == "__main__":
    main()
