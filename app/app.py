#!/usr/bin/env python3
"""A message board, frozen.

Threaded messages, handles, subject-only posts, image embeds, search.
Run locally:

    pip install -r requirements.txt
    python app.py            # http://localhost:8080

Production:  gunicorn -b 0.0.0.0:8080 app:app
The database is $DATA_DIR/board.db (default ./data/board.db), built by
tools/seed.py from the manuscript and opened read-only here: nothing a
visitor does can write to it. The board's name, header and link bar come
from story/board.yaml.
"""

import os
import re
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from functools import wraps
from pathlib import Path
from zoneinfo import ZoneInfo

from flask import (Flask, Response, abort, flash, g, redirect, render_template,
                   request, session, url_for)
from markupsafe import Markup
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix


import reveal
from postmarkup import render_post
from story import load_board

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("DATA_DIR", APP_DIR / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "board.db"
SECRET_FILE = DATA_DIR / "secret_key"
HANDLE_RE = r"[A-Za-z0-9_ .@&'-]{2,30}"

THREADS_PER_PAGE = 80
BOARDS = ("main", "scores")
REMOVED = "[removed by moderator]"

BOARD = load_board()
BOARD_TZ = ZoneInfo(BOARD["timezone"])


def now_utc_iso():
    """Timestamps are stored as naive UTC; displayed in the board timezone."""
    return datetime.now(timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds")


app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=365)
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = timedelta(days=30)
if os.environ.get("SECRET_KEY"):
    app.secret_key = os.environ["SECRET_KEY"]
else:
    if not SECRET_FILE.exists():
        SECRET_FILE.write_text(secrets.token_hex(32))
    app.secret_key = SECRET_FILE.read_text().strip()

DEFAULT_SETTINGS = {
    "registration_open": "1",
}

# With STAGING_PASSWORD set, the whole site sits behind a password and asks
# search engines to stay out. Unset, neither applies.
STAGING_PASSWORD = os.environ.get("STAGING_PASSWORD") or None


@app.before_request
def _staging_gate():
    if not STAGING_PASSWORD:
        return None
    auth = request.authorization
    if auth and auth.type == "basic" and auth.password == STAGING_PASSWORD:
        return None
    return Response("", 401, {"WWW-Authenticate": 'Basic realm="Private"'})


@app.after_request
def _staging_noindex(resp):
    if STAGING_PASSWORD:
        resp.headers["X-Robots-Tag"] = "noindex, nofollow"
    return resp


class _Board(Flask):
    def redirect(self, location, code=302):
        """A redirect with no body. The framework's default body names the
        target in a page of its own, which reads like no board ever did."""
        return Response("", code, {"Location": location})


app.__class__ = _Board


ERROR_TEXT = {
    403: ("Not Allowed", "You can't do that here."),
    404: ("Not Found", "There's no page at that address on this board."),
    405: ("Not Allowed", "That isn't something this page does."),
    413: ("Too Large", "That was too much to send at once."),
    500: ("Error", "Something went wrong on the board's end. Try again in a minute."),
}


@app.errorhandler(HTTPException)
def _error_page(e):
    title, text = ERROR_TEXT.get(e.code, ("Error", "Something went wrong."))
    return render_template("error.html", title=title, text=text), e.code


# ----------------------------------------------------------------- database

def get_db():
    """The seeded database, read-only. SQLite refuses every write on this
    connection, whatever the code above it tries."""
    if "db" not in g:
        g.db = sqlite3.connect("file:%s?mode=ro" % DB_PATH, uri=True)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA query_only = ON")
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def check_db():
    """The app never creates or changes the database; the seed does."""
    if not DB_PATH.exists():
        raise RuntimeError("no database at %s: run tools/seed.py first" % DB_PATH)


def get_setting(key):
    row = get_db().execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else DEFAULT_SETTINGS.get(key, "")


def visible():
    """The restore clock's filter for this request: (sql, params). The sql
    is empty with no schedule, otherwise an AND clause on created_at. It
    goes on every query that can surface a post."""
    if "reveal" not in g:
        g.reveal = reveal.state()
    cutoff, _ = g.reveal
    if cutoff is None:
        return "", ()
    return " AND created_at <= ?", (cutoff,)


# --------------------------------------------------------------- auth utils

def current_user():
    uid = session.get("user_id")
    if uid is None:
        return None
    return get_db().execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()


def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        user = current_user()
        if user is None:
            flash("Please log in first.")
            return redirect(url_for("login", next=request.path))
        if user["is_banned"]:
            session.clear()
            flash("This account is banned.")
            return redirect(url_for("index", board_name="main"))
        return f(*args, **kwargs)
    return wrapper


# ---------------------------------------------------------- template helpers

@app.template_filter("isoz")
def isoz(iso):
    """Stored naive-UTC timestamp -> an unambiguous value for <time datetime>."""
    if not iso:
        return ""
    try:
        dt = datetime.fromisoformat(iso)
    except ValueError:
        return iso
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@app.template_filter("boardtime")
def boardtime(iso):
    """Stored UTC timestamp -> 'October 17, 2015 at 07:08:41 PM' in board time."""
    if not iso:
        return ""
    try:
        dt = datetime.fromisoformat(iso)
    except ValueError:
        return iso
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    dt = dt.astimezone(BOARD_TZ)
    out = dt.strftime("%B %d, %Y at %I:%M:%S %p")
    return re.sub(r" 0(\d,)", r" \1", out)  # strip leading zero on day


@app.template_filter("rendertext")
def rendertext(text):
    """Render a post body: safe-HTML subset, auto-linked URLs, newlines kept."""
    return Markup(render_post(text))


@app.context_processor
def inject_globals():
    visible()
    _, notice = g.reveal
    board = BOARD if notice is None else dict(BOARD, moved_note=notice)
    return {
        "user": current_user(),
        "site_title": BOARD["name"],
        "board": board,
    }


def build_tree(rows):
    """rows (any order) -> list of root dicts with nested 'children' lists."""
    nodes = {r["id"]: dict(r, children=[]) for r in rows}
    roots = []
    for node in nodes.values():
        pid = node["parent_id"]
        if pid and pid in nodes:
            nodes[pid]["children"].append(node)
        else:
            roots.append(node)
    # newest replies first
    for node in nodes.values():
        node["children"].sort(key=lambda n: n["created_at"], reverse=True)
    return roots


def shown(row):
    """A removed post keeps its place in the thread and loses its words."""
    d = dict(row)
    if d.get("deleted"):
        d["subject"] = REMOVED
        d["body"] = None
        d["image_url"] = None
    return d


# ------------------------------------------------------------------- pages

@app.route("/", defaults={"board_name": "main"})
@app.route("/scores", defaults={"board_name": "scores"})
def index(board_name):
    page = max(1, request.args.get("page", 1, type=int))
    db = get_db()
    vis, vp = visible()
    total_roots = db.execute(
        "SELECT COUNT(*) c FROM messages WHERE parent_id IS NULL AND board = ?" + vis,
        (board_name,) + vp).fetchone()["c"]
    pages = max(1, -(-total_roots // THREADS_PER_PAGE))
    offset = (page - 1) * THREADS_PER_PAGE
    root_ids = [r["id"] for r in db.execute(
        "SELECT id FROM messages WHERE parent_id IS NULL AND board = ?" + vis +
        " ORDER BY created_at DESC LIMIT ? OFFSET ?",
        (board_name,) + vp + (THREADS_PER_PAGE, offset))]
    threads = []
    if root_ids:
        marks = ",".join("?" * len(root_ids))
        rows = db.execute(
            f"SELECT id, thread_id, parent_id, subject, author_name, created_at, deleted"
            f" FROM messages WHERE thread_id IN ({marks})" + vis, tuple(root_ids) + vp).fetchall()
        by_thread = {root["id"]: root for root in build_tree([shown(r) for r in rows])}
        threads = [by_thread[rid] for rid in root_ids if rid in by_thread]
    return render_template("index.html", threads=threads, page=page, pages=pages,
                           board_name=board_name)


@app.route("/message/<int:message_id>")
def message(message_id):
    db = get_db()
    vis, vp = visible()
    row = db.execute("SELECT * FROM messages WHERE id = ?" + vis, (message_id,) + vp).fetchone()
    if row is None:
        abort(404)
    msg = shown(row)
    thread_rows = db.execute(
        "SELECT id, thread_id, parent_id, subject, author_name, created_at, deleted"
        " FROM messages WHERE thread_id = ?" + vis, (msg["thread_id"],) + vp).fetchall()
    roots = build_tree([shown(r) for r in thread_rows])
    thread = roots[0] if roots else None
    reply_subject = msg["subject"]
    if not reply_subject.lower().startswith("re"):
        reply_subject = "Re: " + reply_subject
    return render_template("message.html", msg=msg, thread=thread,
                           reply_subject=reply_subject)


@app.route("/post", methods=["GET", "POST"])
@app.route("/post/<int:reply_to>", methods=["GET", "POST"])
@login_required
def post(reply_to=None):
    db = get_db()
    parent = None
    if reply_to is not None:
        parent = db.execute("SELECT * FROM messages WHERE id = ?", (reply_to,)).fetchone()
        if parent is None or parent["deleted"]:
            abort(404)
    board = request.form.get("board") or request.args.get("board") or "main"
    if board not in BOARDS:
        board = "main"
    if parent is not None:
        board = parent["board"]
    if request.method == "POST":
        subject = request.form.get("subject", "").strip()
        body = request.form.get("body", "").strip()
        image_url = request.form.get("image_url", "").strip()
        if not subject:
            flash("A subject is required.")
        else:
            if image_url and not image_url.lower().startswith(("http://", "https://")):
                image_url = ""
            user = current_user()
            now = now_utc_iso()
            cur = db.execute(
                "INSERT INTO messages (thread_id, parent_id, subject, body,"
                " image_url, author_name, user_id, created_at, board)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (parent["thread_id"] if parent else None,
                 parent["id"] if parent else None,
                 subject, body or None, image_url or None,
                 user["handle"], user["id"], now, board))
            new_id = cur.lastrowid
            if parent is None:
                db.execute("UPDATE messages SET thread_id = ? WHERE id = ?",
                           (new_id, new_id))
            db.commit()
            return redirect(url_for("message", message_id=new_id))
    subject_prefill = ""
    if parent is not None:
        subject_prefill = parent["subject"]
        if not subject_prefill.lower().startswith("re:"):
            subject_prefill = "Re: " + subject_prefill
    return render_template("post.html", parent=parent, subject_prefill=subject_prefill,
                           board=board)


@app.route("/edit/<int:message_id>", methods=["GET", "POST"])
@login_required
def edit(message_id):
    db = get_db()
    msg = db.execute("SELECT * FROM messages WHERE id = ?", (message_id,)).fetchone()
    if msg is None or msg["deleted"]:
        abort(404)
    user = current_user()
    if msg["user_id"] != user["id"] and not user["is_admin"]:
        abort(403)
    if request.method == "POST":
        subject = request.form.get("subject", "").strip()
        body = request.form.get("body", "").strip()
        image_url = request.form.get("image_url", "").strip()
        if not subject:
            flash("A subject is required.")
        else:
            if image_url and not image_url.lower().startswith(("http://", "https://")):
                image_url = ""
            db.execute(
                "UPDATE messages SET subject = ?, body = ?, image_url = ?,"
                " edited_at = ? WHERE id = ?",
                (subject, body or None, image_url or None, now_utc_iso(), message_id))
            db.commit()
            return redirect(url_for("message", message_id=message_id))
    return render_template("edit.html", msg=msg)


@app.route("/search")
def search():
    q = request.args.get("q", "").strip()[:100]
    results = []
    if q:
        like = f"%{q}%"
        vis, vp = visible()
        # The index was never purged when a post was pulled: a removed post
        # still matches on what it said, and shows up with its words gone.
        results = [shown(r) for r in get_db().execute(
            "SELECT * FROM messages WHERE"
            " (subject LIKE ? OR body LIKE ? OR author_name LIKE ?)" + vis +
            " ORDER BY created_at DESC LIMIT 200",
            (like, like, like) + vp).fetchall()]
    return render_template("search.html", q=q, results=results)


# --------------------------------------------------------------------- auth

@app.route("/register", methods=["GET", "POST"])
def register():
    if get_setting("registration_open") != "1":
        return render_template("register.html", closed=True)
    if request.method == "POST":
        handle = request.form.get("handle", "").strip()
        password = request.form.get("password", "")
        db = get_db()
        if not re.fullmatch(HANDLE_RE, handle or ""):
            flash("Handle must be 2-30 characters (letters, numbers, basic punctuation).")
        elif len(password) < 6:
            flash("Password must be at least 6 characters.")
        elif db.execute("SELECT 1 FROM users WHERE handle = ?", (handle,)).fetchone():
            flash("That handle is taken.")
        else:
            # new handles were approved by hand. Nothing is kept.
            flash("Thanks. New handles are approved by hand; check back in a day or two.")
            return redirect(url_for("index", board_name="main"))
    return render_template("register.html", closed=False)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        # no password on this board can match, and no session is ever set
        flash("Wrong handle or password.")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index", board_name="main"))


ROBOTS_TXT = """User-agent: *
Disallow: /search
Disallow: /login
Disallow: /register
Disallow: /logout
Disallow: /post
Disallow: /edit/
"""
ROBOTS_STAGING = "User-agent: *\nDisallow: /\n"


@app.route("/robots.txt")
def robots_txt():
    return app.response_class(ROBOTS_STAGING if STAGING_PASSWORD else ROBOTS_TXT,
                              mimetype="text/plain")


check_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8080)), debug=False)
