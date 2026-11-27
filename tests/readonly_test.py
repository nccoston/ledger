"""Read-only: the app opens the seeded database read-only and no route can
write to it; registration looks open and keeps nothing; login never
succeeds; posting needs a login; admin routes are plain 404s; the search
query is capped.

    python3 tests/readonly_test.py
"""
import hashlib
import os
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TMP = Path(tempfile.mkdtemp(prefix="ro_"))
DB = TMP / "board.db"
os.environ["DATA_DIR"] = str(TMP)
sys.path.insert(0, str(ROOT / "tools"))
from manuscript import load_manuscript  # noqa: E402
from seed import plan, write  # noqa: E402

write(DB, *plan(*load_manuscript(ROOT / "story")))
before = hashlib.sha256(DB.read_bytes()).hexdigest()

sys.path.insert(0, str(ROOT / "app"))
import app as appmod  # noqa: E402
appmod.app.config["TESTING"] = True
c = appmod.app.test_client()
fails = []

# the connection refuses writes
with appmod.app.app_context():
    try:
        appmod.get_db().execute("INSERT INTO settings (key, value) VALUES ('x', 'y')")
        fails.append("the app's connection accepted a write")
    except sqlite3.OperationalError:
        pass

# registration looks open and keeps nothing
page = c.get("/register").get_data(as_text=True)
if 'name="handle"' not in page or "closed" in page.lower():
    fails.append("the registration form is not shown")
r = c.post("/register", data={"handle": "stranger", "password": "hunter22"}, follow_redirects=True)
if "approved by hand" not in r.get_data(as_text=True):
    fails.append("registration did not answer with the by-hand note")
if "stranger" in r.get_data(as_text=True).split("approved by hand")[0][-200:]:
    pass
with appmod.app.app_context():
    if appmod.get_db().execute("SELECT 1 FROM users WHERE handle = 'stranger'").fetchone():
        fails.append("registration created an account")
r = c.post("/register", data={"handle": "FaceValue", "password": "hunter22"}, follow_redirects=True)
if "taken" not in r.get_data(as_text=True):
    fails.append("a cast handle did not read as taken")

# login never succeeds, with any handle and any password
for handle, pw in (("FaceValue", "!"), ("FaceValue", ""), ("HooverSt", "password"), ("nobody", "x")):
    r = c.post("/login", data={"handle": handle, "password": pw}, follow_redirects=True)
    h = r.get_data(as_text=True)
    if "Wrong handle or password" not in h or "Logout" in h:
        fails.append("login did not fail for %s" % handle)

# posting, replying and editing need a login
for path in ("/post", "/post/1", "/edit/1"):
    r = c.get(path)
    if r.status_code != 302 or "/login" not in r.headers.get("Location", ""):
        fails.append("%s did not ask for a login: %s" % (path, r.status_code))
    r = c.post(path, data={"subject": "x", "body": "y"})
    if r.status_code != 302:
        fails.append("POST %s did not redirect: %s" % (path, r.status_code))

# admin and the rest are the same 404 as any unknown URL
c.get("/")   # drain the "log in first" flash the redirects above left behind
unknown = c.get("/no-such-page")
for path in ("/admin", "/admin/settings", "/admin/users", "/admin/delete/1", "/delete/1",
             "/chat", "/stats", "/story", "/receipts", "/rss.xml", "/hof", "/settings",
             "/mcp", "/healthz", "/admin/lights", "/uploads/x.png", "/replies"):
    r = c.get(path)
    if r.status_code != 404 or r.get_data() != unknown.get_data():
        fails.append("%s is not a plain 404: %s" % (path, r.status_code))
    r = c.post(path)
    if r.status_code not in (404, 405):
        fails.append("POST %s answered %s" % (path, r.status_code))

# the search query is capped
r = c.get("/search?q=" + "a" * 500)
if r.status_code != 200 or ("a" * 101) in r.get_data(as_text=True):
    fails.append("the search query was not capped")

# the removed post has no reply path and no edit path
if c.get("/post/19").status_code != 302:
    fails.append("the removed post's reply path answered")

# after everything, the database is byte-for-byte what the seed wrote
if hashlib.sha256(DB.read_bytes()).hexdigest() != before:
    fails.append("the database changed")
for stray in TMP.glob("board.db*"):
    if stray.name != "board.db":
        fails.append("a journal or stray file appeared: %s" % stray.name)

shutil.rmtree(TMP, ignore_errors=True)
print("FAILURES:\n  " + "\n  ".join(fails) if fails else "ALL PASS")
sys.exit(1 if fails else 0)
