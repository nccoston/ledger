"""The restore clock: with REVEAL_SCHEDULE set, only posts whose fiction
time has passed are served, everywhere a post can surface; the header
note follows the schedule; with it unset nothing changes.

    python3 tests/reveal_test.py
"""
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TMP = Path(tempfile.mkdtemp(prefix="reveal_"))
os.environ["DATA_DIR"] = str(TMP)
sys.path.insert(0, str(ROOT / "tools"))
from manuscript import load_manuscript  # noqa: E402
from seed import plan, write  # noqa: E402

board, cast, threads = load_manuscript(ROOT / "story")
users, messages = plan(board, cast, threads)
write(TMP / "board.db", users, messages)

SCHED = TMP / "reveal.yaml"
SCHED.write_text("""
knots:
  - {real: 2027-09-04T16:00Z, fiction: 2015-01-10 23:59}
  - {real: 2027-09-11T16:00Z, fiction: 2015-10-18 12:00}
  - {real: 2027-09-18T16:00Z, fiction: 2024-01-10 00:00}
notice: "Restoring from backup. Posts are coming back in order."
notice_after: "Restore complete."
""")
os.environ["REVEAL_SCHEDULE"] = str(SCHED)
sys.path.insert(0, str(ROOT / "app"))
import reveal  # noqa: E402
import app as appmod  # noqa: E402
appmod.app.config["TESTING"] = True
c = appmod.app.test_client()
fails = []


def at(iso):
    fixed = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(timezone.utc)
    reveal.now = lambda: fixed


def get(path):
    r = c.get(path)
    return r.status_code, r.get_data(as_text=True)


by_id = {m["id"]: m for m in messages}
first = min(messages, key=lambda m: m["created_at"])          # founding day
no = [m for m in messages if m["subject"].rstrip("* ") == "no" and m["created_at"].startswith("2015-10-17")][0]
goodbye = [m for m in messages if m["subject"] == "Stepping away for a while"][0]   # Oct 21, 2015
last = max(messages, key=lambda m: m["created_at"])
orphan = [m for m in messages if m["orphan"]][0]

# before the first knot: an empty board with the notice
at("2027-09-04T15:00Z")
code, home = get("/")
if code != 200 or "No messages yet." not in home or "Restoring from backup" not in home:
    fails.append("before the first knot the board is not empty with the notice")
if get("/message/%d" % first["id"])[0] != 404:
    fails.append("the founding post is served before the restore starts")
if "message/" in get("/search?q=FaceValue")[1]:
    fails.append("search finds posts before the restore starts")

# at the first knot: founding day only
at("2027-09-04T16:00Z")
code, home = get("/")
if '/message/%d"' % first["id"] not in home:
    fails.append("the founding post is not on the front page at the first knot")
if '/message/%d"' % no["id"] in home or get("/message/%d" % no["id"])[0] != 404:
    fails.append("October 2015 is visible on founding day")

# midway through the second week: the clock runs. The State game is in; the goodbye is not.
at("2027-09-11T16:00Z")
code, page = get("/message/%d" % no["id"])
if code != 200 or "27-23" not in page:
    fails.append("the State game is not served when the clock has passed it")
if get("/message/%d" % goodbye["id"])[0] != 404:
    fails.append("the goodbye is served before its time")
code, home = get("/")
if '/message/%d"' % goodbye["id"] in home:
    fails.append("the goodbye is on the front page before its time")
if "message/" in get("/search?q=Stepping+away")[1]:
    fails.append("search finds the goodbye before its time")
# a thread view hides replies from later than the clock
thread_root = [m for m in messages if m["id"] == no["thread_id"]][0]
later = [m for m in messages if m["thread_id"] == thread_root["id"] and m["created_at"] > "2015-10-18T16:00:00"]
code, page = get("/message/%d" % thread_root["id"])
for m in later:
    if '/message/%d"' % m["id"] in page:
        fails.append("a reply from after the clock shows in its thread")
        break
# interpolation: between the second and third knots the clock crosses the lost years
at("2027-09-13T16:00Z")
if get("/message/%d" % orphan["id"])[0] != 200 or get("/message/%d" % last["id"])[0] != 404:
    fails.append("the clock did not interpolate between knots as expected")
if "Restoring from backup" not in get("/")[1]:
    fails.append("the notice is not shown while the restore runs")

# after the last knot: everything, and the after-notice
at("2027-12-25T00:00Z")
code, page = get("/message/%d" % last["id"])
if code != 200 or "Come up for a game" not in get("/")[1]:
    fails.append("the restore did not complete")
code, home = get("/")
if "Restore complete." not in home or "Restoring from backup" in home:
    fails.append("the after-notice did not replace the notice")

# the tool reads the same schedule
import subprocess  # noqa: E402
out = subprocess.run([sys.executable, str(ROOT / "tools" / "reveal_check.py"), "--schedule", str(SCHED),
                      "--at", "2027-09-11T16:00Z"], capture_output=True, text=True)
if out.returncode != 0 or "clock 2015-10-18 12:00" not in out.stdout:
    fails.append("tools/reveal_check.py did not report the clock: %r %r" % (out.stdout, out.stderr))

# no schedule: everything shows and board.yaml's note stands
reveal.SCHEDULE = None
code, home = get("/")
if "Come up for a game" not in home or "Restoring from backup" in home or "Restore complete." in home:
    fails.append("with no schedule the board is not whole")

print("FAILURES:\n  " + "\n  ".join(fails) if fails else "ALL PASS")
sys.exit(1 if fails else 0)
