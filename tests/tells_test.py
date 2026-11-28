"""Tells: nothing a visitor can reach names the real build date or the
tools. Checked by requesting the site: pages, headers, error pages,
redirects, the staging gate, and every path that must not be served.

    python3 tests/tells_test.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from base64 import b64encode
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TMP = Path(tempfile.mkdtemp(prefix="tells_"))
os.environ["DATA_DIR"] = str(TMP)
sys.path.insert(0, str(ROOT / "tools"))
from manuscript import load_manuscript  # noqa: E402
from seed import plan, write  # noqa: E402

write(TMP / "board.db", *plan(*load_manuscript(ROOT / "story")))
fails = []

TOOL_WORDS = ("claude", "anthropic", "render.com", "onrender", "flask", "werkzeug",
              "gunicorn", "jinja", "github", "python", "sourcemap", "generator")


def check_page(name, html):
    low = html.lower()
    for w in TOOL_WORDS:
        if w in low:
            fails.append("%s names %r" % (name, w))
    if "<!--" in html:
        fails.append("%s carries an HTML comment" % name)
    if "?v=" in html:
        fails.append("%s carries the boot stamp" % name)
    # the dated note about the move is the one place a later year may appear
    dated = re.sub(r'<p class="moved-note">.*?</p>', "", html, flags=re.S)
    for y in re.findall(r"\b(20\d\d)\b", dated):
        if int(y) > 2024:
            fails.append("%s shows the year %s" % (name, y))
    if "<meta name=\"generator\"" in low:
        fails.append("%s has a generator tag" % name)


# ---- in-process: pages, errors, redirects, reachability
sys.path.insert(0, str(ROOT / "app"))
import app as appmod  # noqa: E402
appmod.app.config["TESTING"] = True
c = appmod.app.test_client()

for path in ("/", "/scores", "/message/1", "/message/19", "/message/24", "/search?q=FaceValue",
             "/search?q=tester", "/login", "/register", "/robots.txt", "/static/style.css"):
    r = c.get(path)
    if r.status_code != 200:
        fails.append("%s answered %s" % (path, r.status_code))
    check_page(path, r.get_data(as_text=True))
    for h in ("X-Powered-By", "Server"):
        if h in r.headers:
            fails.append("%s sends %s" % (path, h))

# error pages in the board's own style, for every code a visitor can trigger
for path, want in (("/no-such-page", 404), ("/message/999999", 404), ("/static/nope.css", 404)):
    r = c.get(path)
    h = r.get_data(as_text=True)
    if r.status_code != want or "Back to the board" not in h or "Not Found" not in h:
        fails.append("%s is not the board's 404: %s" % (path, r.status_code))
    check_page(path, h)
r = c.post("/search")
if r.status_code != 405 or "Back to the board" not in r.get_data(as_text=True):
    fails.append("405 is not the board's page")
check_page("405", r.get_data(as_text=True))
r = c.post("/register", data={"handle": "x" * 300000, "password": "y"})
if r.status_code not in (200, 302, 413):
    fails.append("a big form answered %s" % r.status_code)
if r.status_code == 413 and "Back to the board" not in r.get_data(as_text=True):
    fails.append("413 is not the board's page")

# redirects carry no body
r = c.get("/post")
if r.status_code != 302 or r.get_data():
    fails.append("the redirect has a body: %r" % r.get_data()[:40])

# the story, docs, tools and git are not served, by any spelling
for path in ("/story/board.yaml", "/story/cast.yaml", "/story/manuscript/2015/2015-10-17-msu-game-thread.txt",
             "/docs/STORY_BIBLE.md", "/docs/MANUSCRIPT_FORMAT.md", "/BUILD.md", "/CLAUDE.md",
             "/tools/seed.py", "/tools/lint.py", "/.git/config", "/.git/HEAD", "/app.py", "/schema.sql",
             "/gunicorn.conf.py", "/requirements.txt", "/Dockerfile", "/templates/base.html",
             "/static/../story/board.yaml", "/static/..%2fstory/board.yaml", "/static/../app.py",
             "/static/../../story/board.yaml", "/static/%2e%2e/story/board.yaml", "/data/board.db",
             "/board.db", "/.env", "/README.md"):
    r = c.get(path)
    if r.status_code != 404:
        fails.append("%s answered %s" % (path, r.status_code))
    if b"handles:" in r.get_data() or b"=== post" in r.get_data() or b"import" in r.get_data():
        fails.append("%s leaked content" % path)

# no "now": the pages are the same a minute apart except for nothing
a = c.get("/").get_data(as_text=True)
time.sleep(1.1)
if c.get("/").get_data(as_text=True) != a:
    fails.append("the front page changes with the clock")

# ---- gunicorn: the headers a visitor actually receives
env = dict(os.environ, DATA_DIR=str(TMP))
port = 5096
proc = subprocess.Popen([sys.executable, "-m", "gunicorn", "-c", "gunicorn.conf.py",
                         "-b", "127.0.0.1:%d" % port, "app:app"],
                        cwd=ROOT / "app", env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    for _ in range(40):
        try:
            urllib.request.urlopen("http://127.0.0.1:%d/robots.txt" % port, timeout=1)
            break
        except Exception:
            time.sleep(0.25)
    for path in ("/", "/no-such-page", "/post"):
        req = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path))
        try:
            resp = urllib.request.urlopen(req, timeout=5)
            headers = dict(resp.headers)
        except urllib.error.HTTPError as e:
            headers = dict(e.headers)
        for h in headers:
            if h.lower() in ("server", "x-powered-by"):
                fails.append("gunicorn sends %s: %s on %s" % (h, headers[h], path))
finally:
    proc.terminate()
    proc.wait(timeout=10)

# ---- the staging gate
proc = subprocess.Popen([sys.executable, "-m", "gunicorn", "-c", "gunicorn.conf.py",
                         "-b", "127.0.0.1:%d" % (port + 1), "app:app"],
                        cwd=ROOT / "app", env=dict(env, STAGING_PASSWORD="hush"),
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    base = "http://127.0.0.1:%d" % (port + 1)
    for _ in range(40):
        try:
            urllib.request.urlopen(base + "/robots.txt", timeout=1)
            break
        except urllib.error.HTTPError:
            break
        except Exception:
            time.sleep(0.25)
    for path in ("/", "/message/1", "/static/style.css", "/robots.txt", "/no-such-page"):
        try:
            urllib.request.urlopen(base + path, timeout=5)
            fails.append("staging let %s through without a password" % path)
        except urllib.error.HTTPError as e:
            if e.code != 401 or "Basic" not in e.headers.get("WWW-Authenticate", ""):
                fails.append("staging answered %s on %s" % (e.code, path))
    req = urllib.request.Request(base + "/", headers={
        "Authorization": "Basic " + b64encode(b"anyone:hush").decode()})
    resp = urllib.request.urlopen(req, timeout=5)
    if resp.status != 200 or "noindex" not in resp.headers.get("X-Robots-Tag", ""):
        fails.append("staging with the password did not answer 200 + noindex")
    req = urllib.request.Request(base + "/robots.txt", headers={
        "Authorization": "Basic " + b64encode(b"anyone:hush").decode()})
    if "Disallow: /\n" not in urllib.request.urlopen(req, timeout=5).read().decode():
        fails.append("staging robots.txt does not disallow everything")
    req = urllib.request.Request(base + "/", headers={
        "Authorization": "Basic " + b64encode(b"anyone:wrong").decode()})
    try:
        urllib.request.urlopen(req, timeout=5)
        fails.append("a wrong staging password got in")
    except urllib.error.HTTPError as e:
        if e.code != 401:
            fails.append("a wrong staging password answered %s" % e.code)
finally:
    proc.terminate()
    proc.wait(timeout=10)

# unset: no gate, no noindex, the normal robots
r = c.get("/")
if "X-Robots-Tag" in r.headers:
    fails.append("noindex is sent without staging")
if "Disallow: /\n" in c.get("/robots.txt").get_data(as_text=True):
    fails.append("robots disallows everything without staging")

shutil.rmtree(TMP, ignore_errors=True)
print("FAILURES:\n  " + "\n  ".join(fails) if fails else "ALL PASS")
sys.exit(1 if fails else 0)
