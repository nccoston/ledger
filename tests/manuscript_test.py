"""The manuscript tools: the fixture threads load and lint clean; the seed
is deterministic, orders IDs by time, honors id_jumps, converts the clock
across daylight saving, and keeps a removed post's ID; every lint rule
fails on a deliberately broken copy; the seeded board renders.

    python3 tests/manuscript_test.py
"""
import os
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from lint import lint  # noqa: E402
from manuscript import load_manuscript  # noqa: E402
from seed import plan, write  # noqa: E402

fails = []
STORY = ROOT / "story"
TMP = Path(tempfile.mkdtemp(prefix="ms_"))

board, cast, threads = load_manuscript(STORY)
errors, warnings = lint(board, cast, threads)
if errors:
    fails.append("the fixtures do not lint clean: %r" % errors)
if warnings:
    fails.append("the fixtures carry warnings: %r" % warnings)

users, messages = plan(board, cast, threads)
again = plan(*load_manuscript(STORY))
if (users, messages) != again:
    fails.append("the seed is not deterministic")
all_ids = {m["id"] for m in messages}
if len(all_ids) != len(messages):
    fails.append("post ids are not unique")
# swapped pairs and orphans step out of the numbering on purpose; the rest is in order
swapped = [m for m in messages if m["swapped"]]
swap_ids = {m["id"] for m in swapped} | {m["parent_id"] for m in swapped}
ids = [m["id"] for m in messages if m["id"] not in swap_ids and not m["orphan"]]
if ids != sorted(ids) or min(all_ids) != int(board["id_start"]):
    fails.append("ids are not in order from id_start: %r" % ids[:5])
times = [m["created_at"] for m in messages]
if times != sorted(times):
    fails.append("messages do not follow timestamps")
if len({m["created_at"][-2:] for m in messages}) < 5:
    fails.append("seconds look constant: %r" % sorted({m["created_at"][-2:] for m in messages}))
if {m["created_at"][-2:] for m in messages if m["author_name"] == "FaceValue"} != {"17"}:
    fails.append("FaceValue's seconds are not pinned to :17")
no = [m for m in messages if m["subject"].rstrip("* ") == "no"
      and m["created_at"].startswith("2015-10-17")][0]
if no["created_at"] != "2015-10-17T23:08:%s" % no["created_at"][-2:]:
    fails.append("2015-10-17 19:08 Detroit should store as 23:08 UTC, got %s" % no["created_at"])
removed = [m for m in messages if m["deleted"]]
if not removed or not all(m["deleted"] == 1 for m in removed):
    fails.append("the removed posts did not seed with their flag")
below = [m for m in messages if m["parent_id"] and m["parent_id"] >= m["id"]]
if {m["id"] for m in below} != {m["id"] for m in swapped} or not swapped:
    fails.append("the replies numbered below their parent are not exactly the swap_id posts: %r"
                 % [m["id"] for m in below])
if any(m["parent_id"] != m["id"] + 1 for m in swapped):
    fails.append("a swapped reply is not exactly one below its parent: %r"
                 % [(m["id"], m["parent_id"]) for m in swapped])
# orphans: numbered inside the gap by date, answering posts that do not exist
lost_start, lost_end = str(board["lost_range"]["start"]), str(board["lost_range"]["end"])
before_gap = max(m["id"] for m in messages if m["created_at"][:10] < lost_start)
after_gap = min(m["id"] for m in messages if m["created_at"][:10] > lost_end and not m["orphan"])
orphans = [m for m in messages if m["orphan"]]
if len(orphans) < 3:
    fails.append("expected the orphans, found %d" % len(orphans))
for m in orphans:
    if not before_gap < m["id"] < after_gap:
        fails.append("orphan %d is not inside the gap %d..%d" % (m["id"], before_gap, after_gap))
    if m["thread_id"] in all_ids or m["parent_id"] in all_ids:
        fails.append("orphan %d answers a post that exists" % m["id"])
    if not before_gap < m["thread_id"] <= m["parent_id"] < m["id"]:
        fails.append("orphan %d has thread %r and parent %r" % (m["id"], m["thread_id"], m["parent_id"]))
if [m["id"] for m in orphans] != sorted(m["id"] for m in orphans):
    fails.append("orphans are not numbered in date order")
if not all(m["created_at"][:10] >= lost_start and m["created_at"][:10] <= lost_end for m in orphans):
    fails.append("an orphan is dated outside the lost range (allowed, but none should be yet)")
goodbye = [m for m in messages if m["subject"] == "Stepping away for a while"]
if not goodbye or goodbye[0]["thread_id"] != goodbye[0]["id"] or goodbye[0]["parent_id"] is not None:
    fails.append("the goodbye thread root is wrong")
if any(u["password_hash"] != "!" for u in users) or len(users) != len(cast):
    fails.append("users are not one per handle with an unusable hash")


def copy_story(mutate=None):
    """A copy of story/ in a temp directory, with mutate(dir) applied."""
    d = TMP / ("s%d" % len(os.listdir(TMP)))
    shutil.copytree(STORY, d)
    # a test-only thread the rules below break on purpose; never part of the story
    shutil.copy(ROOT / "tests" / "fixtures" / "msu-game-thread.txt", d / GAME)
    if mutate:
        mutate(d)
    return d


def lint_dir(d):
    b, c, t = load_manuscript(d)
    return lint(b, c, t)


GAME = "manuscript/2015/2015-10-17-zz-test-fixture.txt"
BYE = "manuscript/2015/2015-10-21-southquad04-goodbye.txt"
ORPHAN = "manuscript/2016/2016-09-24-walking-over.txt"


def edit(d, rel, old, new):
    p = d / rel
    s = p.read_text()
    if old not in s:
        raise AssertionError("fixture text not found: %r" % old)
    p.write_text(s.replace(old, new, 1))


def yaml_edit(d, name, old, new):
    edit(d, name, old, new)


# daylight saving: a December post stores five hours ahead, not four
def dec(d):
    edit(d, BYE, "time: 2015-10-21 10:03", "time: 2015-12-21 10:03")
    yaml_edit(d, "cast.yaml", "last_post: 2015-10-21", "last_post: 2015-12-31")
dd = copy_story(dec)
_, msgs = plan(*load_manuscript(dd))
late = [m for m in msgs if m["author_name"] == "FaceValue" and m["created_at"].startswith("2015-12-21")]
if not late or not late[0]["created_at"].startswith("2015-12-21T15:03"):
    fails.append("a December post did not convert at UTC-5: %r" % (late and late[0]["created_at"]))

# id_jumps: ids skip ahead after the given date, and the orphans move with the gap
def jump(d):
    yaml_edit(d, "board.yaml", "skip: 40000}", "skip: 41000}")
_, base = plan(*load_manuscript(copy_story()))
_, msgs = plan(*load_manuscript(copy_story(jump)))
def first_after(ms):
    return min(m["id"] for m in ms if m["created_at"] > "2018" and not m["orphan"])
if first_after(msgs) != first_after(base) + 1000:
    fails.append("id_jumps did not skip: %d vs %d" % (first_after(msgs), first_after(base)))
if [m["id"] for m in msgs if m["orphan"]] == [m["id"] for m in base if m["orphan"]]:
    fails.append("the orphans did not move with the gap")
def midjump(d):
    yaml_edit(d, "board.yaml", "id_jumps:\n", "id_jumps:\n  - {after: 2015-10-18, skip: 1000}\n")
base_bye = min(m["id"] for m in base if m["created_at"].startswith("2015-10-21"))
_, msgs = plan(*load_manuscript(copy_story(midjump)))
bye_ids = [m["id"] for m in msgs if m["created_at"].startswith("2015-10-21")]
if min(bye_ids) != base_bye + 1000:
    fails.append("a mid-season id_jump did not skip: %r" % bye_ids[:2])

# the scores board, from a board: scores header on the first post
_, msgs = plan(*load_manuscript(copy_story(
    lambda d: edit(d, GAME, "label: op\n", "label: op\nboard: scores\n"))))
if {m["board"] for m in msgs if m["subject"] == "GAME THREAD: Michigan State"} != {"scores"}:
    fails.append("board: scores did not put the thread on Scores")

# every error rule fails on a broken copy
broken = {
    1: lambda d: edit(d, GAME, "time: 2015-10-17 14:48", "time: Saturday afternoon"),
    2: lambda d: edit(d, GAME, "handle: Commish\ntime: 2015-10-17 16:21", "handle: Nobody\ntime: 2015-10-17 16:21"),
    3: lambda d: edit(d, GAME, "reply_to: sq-in\nhandle: Section23Peg", "reply_to: nope\nhandle: Section23Peg"),
    4: lambda d: edit(d, GAME, "time: 2015-10-17 15:02", "time: 2015-10-17 14:02"),
    5: lambda d: edit(d, GAME, "reply_to: op\nhandle: Commish\ntime: 2015-10-17 16:21\n", "handle: Commish\ntime: 2015-10-17 16:21\n"),
    6: lambda d: yaml_edit(d, "board.yaml", "founded: 2015-01-10", "founded: 2015-10-20"),
    7: lambda d: yaml_edit(d, "cast.yaml", "registered: 2015-01-10         # PLACEHOLDER, founding week\n    last_post: 2015-10-21",
                           "registered: 2015-10-18\n    last_post: 2015-10-21"),
    8: lambda d: edit(d, GAME, "subject: no *", "subject: No *"),
    9: lambda d: edit(d, GAME, "state: deleted", "state: hidden"),
    10: lambda d: edit(d, ORPHAN, "state: orphan\nclue:", "state: orphan\nnote:"),
    11: lambda d: edit(d, GAME, "label: op\n", "label: op\nswap_id: true\n"),
}
for rule, mut in broken.items():
    errs, _ = lint_dir(copy_story(mut))
    if rule not in {e[0] for e in errs}:
        fails.append("rule %d did not fire: %r" % (rule, errs))
# E6: an orphan is the one post allowed inside the lost range
errs, _ = lint_dir(copy_story(lambda d: edit(d, ORPHAN, "state: orphan\n", "")))
if 6 not in {e[0] for e in errs}:
    fails.append("a lost-range post without state: orphan did not fire rule 6")
# E10 again: an orphan with a reply_to, with company, or with no gap to sit in
for what, mut in (
        ("reply_to", lambda d: edit(d, ORPHAN, "state: orphan\n", "reply_to: op\nstate: orphan\n")),
        ("company", lambda d: edit(d, ORPHAN, "state: orphan\n", "state: orphan\nlabel: op\n") or
            (d / ORPHAN).write_text((d / ORPHAN).read_text() +
                                    "\n=== post\nreply_to: op\nhandle: FaceValue\ntime: 2016-09-24 15:30\n"
                                    "subject: Chairs are out *\nclue: test\n")),
        ("gap", lambda d: (yaml_edit(d, "board.yaml", "skip: 40000}", "skip: 0}"),
                           yaml_edit(d, "board.yaml", "skip: 20000}", "skip: 0}")))):
    errs, _ = lint_dir(copy_story(mut))
    if 10 not in {e[0] for e in errs}:
        fails.append("an orphan with %s did not fire rule 10: %r" % (what, errs))
# E11 again: swap_id on a reply with no clue
errs, _ = lint_dir(copy_story(lambda d: edit(d, GAME, "label: fb\n", "label: fb\nswap_id: true\n")))
if 11 not in {e[0] for e in errs}:
    fails.append("swap_id without a clue did not fire rule 11")
# a swap in the fixture trades exactly the two numbers (here with the root, hours earlier)
_, plain = plan(*load_manuscript(copy_story()))
_, msgs = plan(*load_manuscript(copy_story(
    lambda d: edit(d, GAME, "label: fb\n", "label: fb\nswap_id: true\nclue: test\n"))))
def fixture(ms, start):
    return [m for m in ms if m["subject"].startswith(start) and m["created_at"].startswith("2015-10-17")][0]
fb, root = fixture(msgs, "74 yards to the FULLBACK"), fixture(msgs, "GAME THREAD: Michigan State")
fb0, root0 = fixture(plain, "74 yards to the FULLBACK"), fixture(plain, "GAME THREAD: Michigan State")
if (fb["id"], root["id"]) != (root0["id"], fb0["id"]) or fb["parent_id"] != root["id"] or fb["thread_id"] != root["id"]:
    fails.append("swap_id did not trade numbers with the parent: %r" % ((fb0["id"], root0["id"], fb["id"], root["id"]),))
# E3 again: a duplicate label
errs, _ = lint_dir(copy_story(lambda d: edit(d, GAME, "label: fb\n", "label: op\n")))
if 3 not in {e[0] for e in errs}:
    fails.append("a duplicate label did not fire rule 3")
# E6 again: the lost range
errs, _ = lint_dir(copy_story(lambda d: yaml_edit(d, "board.yaml", "start: 2016-01-01", "start: 2015-10-01")))
if 6 not in {e[0] for e in errs}:
    fails.append("the lost range did not fire rule 6")
# E8 signoff
errs, _ = lint_dir(copy_story(lambda d: edit(d, GAME, "Come eat something.\n\nGo Blue, be well.", "Come eat something.")))
if 8 not in {e[0] for e in errs}:
    fails.append("a missing signoff did not fire rule 8")
# a clue switches rules 7 and 8 off
errs, _ = lint_dir(copy_story(lambda d: edit(d, GAME, "subject: no *", "subject: No *\nclue: on purpose")))
if errs:
    fails.append("a clue did not switch the voice check off: %r" % errs)
# the fixture's own clue: without it, the goodbye breaks rule 8
errs, _ = lint_dir(copy_story(lambda d: edit(d, BYE, "clue: First post he has ever capitalized. The voice break is intentional and nobody on the board remarks on it.\n", "")))
if 8 not in {e[0] for e in errs}:
    fails.append("the goodbye without its clue did not fire rule 8")

# warnings
warn = {
    1: lambda d: edit(d, GAME, "subject: no *", "subject: no"),
    2: lambda d: edit(d, GAME, "subject: Glad you made it in", "subject: Glad you made it in *"),
    3: lambda d: edit(d, GAME, "label: op\n", "label: op\nimage: http://example.com/a.jpg\n"),
    4: lambda d: edit(d, GAME, "Keep it in here.", "Keep it in here. See you in 2017."),
}
for rule, mut in warn.items():
    _, ws = lint_dir(copy_story(mut))
    if rule not in {w[0] for w in ws}:
        fails.append("warning %d did not fire: %r" % (rule, ws))
# sloppy silences the marker warnings
_, ws = lint_dir(copy_story(lambda d: edit(d, GAME, "subject: no *", "subject: no\nsloppy: true")))
if 1 in {w[0] for w in ws}:
    fails.append("sloppy did not silence warning 1")

# the seeded board renders
out = TMP / "data" / "board.db"
write(out, users, messages)
write(out, users, messages)   # a second seed replaces, never edits
os.environ["DATA_DIR"] = str(out.parent)
sys.path.insert(0, str(ROOT / "app"))
import app as appmod  # noqa: E402
appmod.app.config["TESTING"] = True
c = appmod.app.test_client()
home = c.get("/").get_data(as_text=True)
newest = max((m for m in messages if m["parent_id"] is None), key=lambda m: m["created_at"])
def esc(t):   # what the templates do to a subject
    return (t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&#34;").replace("'", "&#39;"))
if esc(newest["subject"]) not in home:
    fails.append("the front page does not show the newest seeded thread")
msu_page = c.get("/message/%d" % no["id"]).get_data(as_text=True)
if "27-23" not in msu_page or "[removed by moderator]" not in msu_page:
    fails.append("the ending thread does not show its posts and its removed post")
if "(removed)" in msu_page:
    fails.append("the removed post's subject leaked")
page = c.get("/message/%d" % goodbye[0]["id"]).get_data(as_text=True)
if "Stepping away for a while" not in page or "October 21, 2015 at 09:12" not in page:
    fails.append("the goodbye thread does not render at its manuscript time")
reply = [m for m in messages if m["thread_id"] == goodbye[0]["id"] and m["author_name"] == "FaceValue"][0]
if "Go Blue, be well." not in c.get("/message/%d" % reply["id"]).get_data(as_text=True):
    fails.append("a body did not render")
# an orphan renders alone, is found by search, and is on no front page
for m in orphans:
    page = c.get("/message/%d" % m["id"]).get_data(as_text=True)
    # the same page a one-post thread gets: one byline, no "Thread:" outline
    if esc(m["subject"]) not in page or page.count('class="byline"') != 1 or "Thread:" in page:
        fails.append("orphan %d does not render as a thread of one" % m["id"])
    if c.get("/message/%d" % m["parent_id"]).status_code != 404:
        fails.append("orphan %d's parent answers" % m["id"])
if '/message/%d"' % orphans[0]["id"] not in c.get("/search?q=walking+over").get_data(as_text=True):
    fails.append("search does not find the orphan")
for pg in range(1, 20):
    home = c.get("/?page=%d" % pg).get_data(as_text=True)
    for m in orphans:
        if '/message/%d"' % m["id"] in home:
            fails.append("orphan %d is on front page %d" % (m["id"], pg))
# the swapped reply and its parent both render in their thread
sw = swapped[0]
page = c.get("/message/%d" % sw["id"]).get_data(as_text=True)
if esc(sw["subject"]) not in page or '/message/%d"' % sw["parent_id"] not in page:
    fails.append("a swapped reply does not render with its parent")
if c.get("/message/%d" % (orphans[0]["id"] + 5000)).status_code != 404:
    fails.append("a number inside the gap answered")
r = c.post("/login", data={"handle": "FaceValue", "password": "!"}, follow_redirects=True)
if "Wrong handle or password" not in r.get_data(as_text=True):
    fails.append("a seeded account can be logged into")

shutil.rmtree(TMP, ignore_errors=True)
print("FAILURES:\n  " + "\n  ".join(fails) if fails else "ALL PASS")
sys.exit(1 if fails else 0)
