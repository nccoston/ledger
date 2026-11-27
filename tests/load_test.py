"""Load: about 20,000 throwaway posts in a temp directory (never under
story/), through lint and seed, then the front page, deep pages, the
biggest thread and search are timed. Fails if any page is slow or wrong.

    python3 tests/load_test.py
"""
import os
import random
import shutil
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TMP = Path(tempfile.mkdtemp(prefix="load_"))
STORY = TMP / "story"
os.environ["DATA_DIR"] = str(TMP / "data")
sys.path.insert(0, str(ROOT / "tools"))
from lint import lint  # noqa: E402
from manuscript import load_manuscript  # noqa: E402
from seed import plan, write  # noqa: E402

rng = random.Random(7)
HANDLES = ["tester%02d" % i for i in range(1, 41)]      # throwaway, clearly not cast
WORDS = ("game punt defense offense quarter half drive kick tailgate lot ticket "
         "weather snow rain section row seat radio stream coach play call flag "
         "review timeout touchdown field goal pick fumble").split()

(STORY / "manuscript" / "2015").mkdir(parents=True)
(STORY / "board.yaml").write_text(
    "name: LOAD TEST\ntimezone: America/Detroit\nfounded: 2015-01-10\nends: 2024-01-09\n"
    "lost_range: {start: 2016-01-01, end: 2017-12-31}\nid_start: 1\nid_jumps: []\n"
    "header: ''\nrules: ''\nstaff_block: ''\nlink_bar: []\nannouncement: ''\n"
    "moved_on: ''\nmoved_note: ''\nregistration_contact: ''\n")
(STORY / "cast.yaml").write_text("handles:\n" + "".join(
    "  %s:\n    registered: 2015-01-10\n    last_post:\n    voice: {}\n" % h for h in HANDLES))


def line():
    return " ".join(rng.choice(WORDS) for _ in range(rng.randint(2, 7)))


t0 = time.time()
day = datetime(2015, 9, 1, 9, 0)
n_posts = 0
f = 0
while n_posts < 20000:
    f += 1
    size = 500 if f == 1 else rng.choice((3, 5, 8, 12, 20, 30, 45))
    day += timedelta(hours=rng.randint(2, 9))
    if day >= datetime(2015, 12, 28):          # clear of the lost years
        day = datetime(2018, 1, 10, 9, 0)
    when = day
    out = ["=== post", "label: p0", "handle: " + rng.choice(HANDLES),
           "time: " + when.strftime("%Y-%m-%d %H:%M"), "subject: " + line().capitalize(),
           "---", line() + " " + line(), ""]
    labels = ["p0"]
    for i in range(1, size):
        when += timedelta(minutes=rng.randint(1, 20))
        parent = labels[max(0, len(labels) - 1 - rng.choice((0, 0, 1, 2, 5, 9, 30)))] \
            if rng.random() < 0.6 else "p0"
        body = rng.random() < 0.5
        subj = line() + ("" if body else rng.choice((" *", " nm")))
        out += ["=== post", "label: p%d" % i, "reply_to: " + parent,
                "handle: " + rng.choice(HANDLES), "time: " + when.strftime("%Y-%m-%d %H:%M"),
                "subject: " + subj]
        if body:
            out += ["---", line(), ""]
        else:
            out.append("")
        labels.append("p%d" % i)
    (STORY / "manuscript" / "2015" / ("%s-t%04d.txt" % (when.strftime("%Y-%m-%d"), f))).write_text("\n".join(out))
    n_posts += size
print("wrote %d posts in %d files (%.1fs)" % (n_posts, f, time.time() - t0))

t0 = time.time()
board, cast, threads = load_manuscript(STORY)
errors, warnings = lint(board, cast, threads)
assert not errors, errors[:3]
users, messages = plan(board, cast, threads)
write(TMP / "data" / "board.db", users, messages)
print("lint + seed: %.1fs, %d posts" % (time.time() - t0, len(messages)))

sys.path.insert(0, str(ROOT / "app"))
import app as appmod  # noqa: E402
appmod.app.config["TESTING"] = True
c = appmod.app.test_client()
fails = []


def timed(path, must=None, limit=0.5, n=3):
    best = 9
    for _ in range(n):
        t = time.time()
        r = c.get(path)
        best = min(best, time.time() - t)
    h = r.get_data(as_text=True)
    if r.status_code != 200:
        fails.append("%s answered %s" % (path, r.status_code))
    if must and must not in h:
        fails.append("%s lacks %r" % (path, must))
    if best > limit:
        fails.append("%s took %.2fs" % (path, best))
    print("%-34s %5.0f ms  %6d bytes" % (path, best * 1000, len(h)))
    return h


home = timed("/", must="Next&gt;&gt;")
pages = int(home.split("Page:")[1].split("Next")[0].split(">")[-2].split("<")[0]) if False else None
last = max(int(x) for x in __import__("re").findall(r"page=(\d+)", home))
timed("/?page=%d" % (last // 2))
h = timed("/?page=%d" % last)
if "Next&gt;&gt;" in h:
    fails.append("the last page still offers Next")
if c.get("/?page=%d" % (last + 50)).status_code != 200:
    fails.append("a page past the end is not a plain empty page")
big = max(messages, key=lambda m: sum(1 for x in messages if x["thread_id"] == m["thread_id"]))
timed("/message/%d" % big["thread_id"], must="Thread:", limit=1.0)
timed("/message/%d" % messages[-1]["id"])
timed("/search?q=tester07", must="result(s)")
timed("/search?q=punt", must="result(s)")
timed("/search?q=zzzz", must="<b>0</b>")
h = c.get("/search?q=tester07").get_data(as_text=True)
if "showing first 200" not in h:
    fails.append("a handle search did not cap at 200")

# the front page lists every thread exactly once across all pages
seen = []
for p in range(1, last + 1):
    h = c.get("/?page=%d" % p).get_data(as_text=True)
    seen += __import__("re").findall(r'<li>\s*<a href="/message/(\d+)">', h)
# every post, root or reply, appears exactly once across the pages
listed = [int(x) for x in seen]
if len(listed) != len(messages) or set(listed) != {m["id"] for m in messages}:
    fails.append("pagination lost or doubled posts: %d listed, %d seeded" % (len(set(listed)), len(messages)))

shutil.rmtree(TMP, ignore_errors=True)
print("FAILURES:\n  " + "\n  ".join(fails) if fails else "ALL PASS")
sys.exit(1 if fails else 0)
