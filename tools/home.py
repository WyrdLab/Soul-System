#!/usr/bin/env python3
"""One page for the owner: what waits for them, what is kept, where things stand.

    home.py [<project>]      write .ai/soul-home.html and print where it is

Everything on it comes from the project's own files, read at that moment: the handoff file,
promises.md, plan.md, witness.md and ideas.md. No model writes it, it loads nothing from the
network, and it can be deleted at any time.
"""
import datetime
import html
import os
import re
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import brief  # noqa: E402
import record  # noqa: E402

STORY = 40  # newest record entries shown
PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><style>
:root{{--bg:#f7f8fb;--card:#fff;--ink:#1b2440;--soft:#5b6684;--line:#dfe4ef;--gold:#9a6700;--goldbg:#fff6dc}}
@media(prefers-color-scheme:dark){{:root{{--bg:#0f1730;--card:#182242;--ink:#edf0fa;--soft:#a5b0d0;--line:#2b3762;--gold:#ffcb52;--goldbg:#2b2a3a}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,"Segoe UI",sans-serif}}
main{{max-width:920px;margin:0 auto;padding:40px 20px 80px}}h1{{font-size:30px;margin:0;line-height:1.2;overflow-wrap:anywhere}}
h2{{font-size:18px;margin:0 0 10px}}.when{{color:var(--soft);margin:6px 0 28px}}
section{{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px 22px;margin:0 0 18px}}
.you{{background:var(--goldbg);border-color:var(--gold)}}.you h2{{color:var(--gold)}}
.two{{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:18px;margin-bottom:18px}}.two section{{margin:0}}
p{{margin:0 0 8px;overflow-wrap:anywhere}}ul{{margin:0;padding:0;list-style:none}}li{{padding:9px 0;border-top:1px solid var(--line);overflow-wrap:anywhere}}
li:first-child{{border-top:0;padding-top:0}}small{{color:var(--soft);white-space:nowrap}}#story small,p small{{white-space:normal}}q{{quotes:none;font-size:17px}}.none{{color:var(--soft)}}
a{{color:inherit;text-decoration-color:var(--gold);text-underline-offset:3px}}summary{{cursor:pointer;color:var(--soft);padding-top:10px}}input{{width:100%;font:inherit;padding:9px 12px;margin:0 0 12px;border-radius:9px;border:1px solid var(--line);background:var(--bg);color:var(--ink)}}
input:focus-visible,summary:focus-visible{{outline:2px solid var(--gold);outline-offset:2px}}[hidden]{{display:none}}
</style></head><body><main><h1>{name}</h1><p class="when">{when}</p>
{body}</main>{script}</body></html>
"""
SCRIPT = """<script>
const f=document.getElementById('find'),n=document.getElementById('hits');
f.oninput=()=>{const q=f.value.toLowerCase();let k=0;document.querySelectorAll('#story li').forEach(li=>{
const on=li.textContent.toLowerCase().includes(q);li.hidden=!on;k+=on});n.textContent=q?k+' found':''};
</script>"""


def esc(s):
    return html.escape(s, quote=True)


def clean(s):
    """Record text for a reader: no provenance marks or Markdown signs."""
    s = re.sub(r"\[(?:read|inherited)[^\]]*\]", "", s)
    s = re.sub(r"\*\*|`", "", s)
    return re.sub(r"\s+", " ", s).strip()


def items(text):
    return [c for c in map(clean, record.items(text)) if c]


def linked(project, text):
    """Escaped text in which each file the project has opens from the page. A path out of the
    project is left as text."""
    def link(m):
        name = m[0].rstrip(".")
        if ".." in name.split("/") or not os.path.exists(os.path.join(project, name)):
            return m[0]
        return '<a href="../{}">{}</a>{}'.format(urllib.parse.quote(name), name, m[0][len(name):])
    return re.sub(r"(?<![\w./~&;-])[\w.-]+(?:/[\w.-]+)+", link, esc(text))


def lst(rows, empty):
    if not rows:
        return '<p class="none">{}</p>'.format(esc(empty))
    return "<ul>" + "".join("<li>{}</li>".format(r) for r in rows) + "</ul>"


def section(title, inner, cls=""):
    return '<section{}><h2>{}</h2>{}</section>'.format(' class="{}"'.format(cls) if cls else "", esc(title), inner)


def story(project):
    """[(date, id and what its STATUS says when it no longer stands or is open, text)] newest first."""
    path = record.store(project, "witness.md")
    found = record.load("tools/witness-status.py").entries(record.text_of(path)) if path else []
    return [((re.match(r"\d{4}-\d\d-\d\d", e["when"] or "") or [""])[0], e["id"] + (" \u00b7 " + clean(record.standing(e)) if record.standing(e) else ""),
             clean(e["what_full"] or e["what"] or "")) for e in found[::-1]]


def first_sentences(text, room=230):
    """(shown, rest) cut at a sentence end, else at a word."""
    if len(text) <= room:
        return text, ""
    cut = max((m.end() for m in re.finditer(r"[.!?][\"\u201d')]*\s", text[:room])), default=0)
    if cut < 40:
        cut = text.rfind(" ", 0, room)
    return text[:cut].strip(), text[cut:].strip()


def build(project):
    f = brief.gather(project)
    hand = f["handoff"]
    base = os.path.realpath(project)
    get = lambda k: record.part(hand, k)
    now, nxt = get("NOW"), get("NEXT")
    show = lambda text: [linked(project, x) for x in items(text)]
    ask, owed = show(get("ASK")), show(get("OWED"))
    if not record.ours(hand):  # an older file kept the two in one list
        ask, owed = ask + owed, []
    body = [section("Waiting for you" if ask else "Nothing is waiting for you",
                    lst(ask, "The last session left no question for you."), "you" if ask else "")]
    two = [section("Where it stands", lst(show(now), "No handoff has been saved yet.")),
           section("Next", lst(show(nxt), "Nothing is planned."))]
    body.append('<div class="two">{}</div>'.format("".join(two)))
    if owed:
        body.append(section("Still open", lst(owed, "")))
    kept = []
    for p in f["promises"]:
        m = re.match(r'"(.*)"\s*\((\d{4}-\d\d-\d\d)\)(.*)$', p)
        kept.append("<q>\u201c{}\u201d</q> <small>{}{}</small>".format(esc(m[1]), m[2], esc(m[3])) if m
                    else "<q>{}</q>".format(esc(p)))
    body.append(section("Promises kept in view", lst(
        kept, "None yet. Say what must stay true, and Soul keeps it beside every request.")))
    run = show(get("RUNNING"))
    if run:
        body.append(section("Running at the last save", lst(run, "")))
    if f["plan"]:
        body.append(section("In the plan now", lst([esc(re.sub(r"^\S+\s+(Doing|Todo|Blocked)\s+", r"\1: ", p)) for p in f["plan"]], "")))
    rows = []
    tale = story(base)
    for day, eid, text in tale[:STORY]:
        a, b = first_sentences(text)
        rows.append("<small>{} \u00b7 {}</small><br>{}{}".format(
            esc(day), esc(eid), esc(a), "<details><summary>more</summary>{}</details>".format(esc(b)) if b else ""))
    find = ('<input id="find" type="search" placeholder="Find in the story" aria-label="Find in the story">'
            '<small id="hits" role="status"></small>') if len(rows) > 8 else ""
    more = "<p><small>The newest {} of {}; the rest is in the record.</small></p>".format(STORY, len(tale)) if len(tale) > STORY else ""
    body.append('<section id="story"><h2>The story so far</h2>{}{}{}</section>'.format(find, lst(rows, "No entries yet."), more))
    made = datetime.datetime.now()
    when = "Last saved {}. Page made {} from the project\u2019s own files.".format(
        f["when"] or "never", made.strftime("%Y-%m-%d %H:%M"))
    name = os.path.basename(base)
    return PAGE.format(title=esc(name) + " \u00b7 where it stands", name=esc(name), when=esc(when),
                       body="\n".join(body), script=SCRIPT if find else "")


def write(project):
    """Never where git would pick it up: the page holds the record's words."""
    if not record.private(project, "soul-home.html"):
        raise record.Refuse(1, "git does not ignore .ai/soul-home.html here, and the page holds private notes")
    path = os.path.join(project, ".ai", "soul-home.html")
    record.write(path, build(project))
    return path


if __name__ == "__main__":
    if os.name == "nt":
        import winutf8
        winutf8.ensure()
    if len(sys.argv) > 2 or sys.argv[1:2] == ["-h"]:
        sys.exit(__doc__.split("\n\n")[1])
    try:
        print(write(record.need_home(sys.argv[1] if sys.argv[1:] else ".")))
    except record.Refuse as e:
        print("home.py: nothing written. {}".format(e.args[1]), file=sys.stderr)
        sys.exit(e.args[0])
