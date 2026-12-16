"""The names people's projects depend on stay as docs/adr/0003-fixed-names.md lists them.

FENCE: once Soul is in Anthropic's plugin directory, a renamed command or record file breaks
projects nobody here can fix. The lists are written out below on purpose, not read from the
page: a rename has to change this test too, which is the moment to keep the old name working.

Run: python3 tools/test_names.py  (exit 0 = PASS)
"""

import importlib.util
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COMMANDS = {"soul-" + n for n in (
    "capture debrief discuss distill explain grill handoff help init move next prompt restate "
    "resume stage").split()}
UNDECIDED = {"soul-workflow"}  # SOUL-277: joins COMMANDS or goes before the directory listing (owner, 2026-12-15)
FILES = {"witness.md", "ideas.md", "handoff.md", "plan.md", "mind.md", "settings.md",
         "upstream.md", "private-names.txt"}


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"),
                                                  os.path.join(ROOT, "tools", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    spec.loader.exec_module(mod)
    return mod


def main():
    bad = []

    def check(name, wrong):
        print("{} {}{}".format("FAIL" if wrong else "PASS", name,
                               ": " + ", ".join(sorted(wrong)) if wrong else ""))
        bad.extend(wrong)

    folder = os.path.join(ROOT, "skills")
    real = {d for d in os.listdir(folder) if os.path.isfile(os.path.join(folder, d, "SKILL.md"))}
    check("every fixed command exists", COMMANDS - real)
    check("every command is on one of the two lists", real - COMMANDS - UNDECIDED)
    check("the undecided ones still exist", UNDECIDED - real)
    check("each command's own name matches its folder", {
        d for d in real if "\nname: {}\n".format(d) not in read("skills", d, "SKILL.md")})

    page = read("docs", "adr", "0003-fixed-names.md").split("\n## Decision\n", 1)[1]
    fixed = page.split("\n**Not fixed:**", 1)[0]
    check("the page lists the same commands", COMMANDS ^ set(re.findall(r"`/(soul-[a-z]+)`", fixed)))
    check("the page lists the same files",
          FILES ^ (set(re.findall(r"`([a-z-]+\.(?:md|txt))`", fixed))))

    # what the code calls them: the tool that knows every record file, and the settings helper
    stores = load("layout-cleanup").is_store
    check("the code knows every file by that name",
          {f for f in FILES if not stores(".soul/" + f, ".soul")})
    vault = load("vault")
    check("the settings file has that name",
          set() if vault.settings_file(os.path.join(ROOT, "no-such-project")).replace(
              os.sep, "/") == ".soul/settings.md" else {"settings.md"})
    print("FAIL" if bad else "ALL PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
