"""Run: python test_registry.py. Plants fake secrets and fails if any reaches the vault."""
import json, os, tempfile
import registry

T = "sk-ant-FAKE1234567890abcdefXYZ"
with tempfile.TemporaryDirectory() as home, tempfile.TemporaryDirectory() as vault:
    s = os.path.join(home, ".claude", "skills", "demo")
    os.makedirs(s)
    open(os.path.join(s, "SKILL.md"), "w").write(f"---\nname: demo\ndescription: Does things. key {T} at https://x.test/?t={T}\n---\nbody {T}")
    srv = {"command": "npx", "args": ["--token", T], "env": {"API_KEY": T}, "headers": {"Authorization": f"Bearer {T}"}, "url": f"https://h/{T}"}
    cfg = os.path.join(home, ".claude.json")
    json.dump({"mcpServers": {"one": srv}, "projects": {"C:/x/gym": {"mcpServers": {"two": srv}}}}, open(cfg, "w"))
    cfg_ = {"vault": vault, "projects": {"gym": "Gym App"}}
    run = lambda c=(): registry.scan(home, cfg_, list(c), [("Prog", "1", "Windows")])
    tools = os.path.join(vault, "Tool Registry", "Tools")
    read = lambda f: open(os.path.join(tools, f), encoding="utf-8").read()
    run(["Gmail"])
    for d, _, files in os.walk(vault):
        for f in files:
            text = open(os.path.join(d, f), encoding="utf-8").read()
            assert "FAKE" not in text and "x.test" not in text, f
    assert "[[Gym App]]" in read("Connector - two.md") and "Does things." in read("Skill - demo.md")
    p = os.path.join(tools, "Connector - one.md")
    mine = read("Connector - one.md").replace("## Notes\n", "## Notes\nI wrote this\n")
    open(p, "w", encoding="utf-8", newline="\n").write(mine)
    run()
    assert read("Connector - one.md") == mine, "hand notes lost"
    assert 'status: "on"' in read("Connector - Gmail.md"), "connector dropped without a new list"
    main = lambda: open(os.path.join(tools, "..", "Tool Registry.md"), encoding="utf-8").read()
    assert "[[Connector - Gmail|Gmail]]" in main(), "connector fell off the main page"
    same = main()
    run()
    assert main() == same, "page changed with nothing new"
    pi = {"kind": "Computer", "name": "pi", "source": "SSH", "status": "on", "lists": {"Packages": ["git"]}}
    registry.scan(home, cfg_, [], [("Prog", "1", "Windows"), ("New", "2", "npm")], [pi])
    assert "added New" in main() and "added Computer - pi" in main()
    run()
    assert "removed New" in main() and "[[Computer - pi|pi]]" in main(), "Pi dropped when it was not scanned"
    json.dump({}, open(cfg, "w"))
    run()
    assert 'status: "removed"' in read("Connector - one.md") and "I wrote this" in read("Connector - one.md")
print("ok")
