#!/usr/bin/env python3
"""Build the board's database from the manuscript, from scratch.

    python3 tools/seed.py [--story DIR] [--out PATH]

The output defaults to $DATA_DIR/board.db, or app/data/board.db. Lint runs
first and errors stop the build. The database is written beside the target
and moved into place in one step, so an existing one is never edited.

Deterministic: the same manuscript gives the same rows and the same post
IDs. IDs go in timestamp order across the whole manuscript, starting at
board.yaml's id_start and skipping ahead at each id_jump. Seconds are added
to each minute from a hash of the post, so the clock does not read :00."""

import argparse
import hashlib
import os
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lint import lint  # noqa: E402
from manuscript import ROOT, as_date, load_manuscript  # noqa: E402

SCHEMA = ROOT / "app" / "schema.sql"


def seconds_for(post):
    key = "%s|%s|%s|%s" % (post.file.name, post.index, post.handle, post.headers.get("time"))
    return int(hashlib.sha1(key.encode()).hexdigest(), 16) % 60


def to_utc_iso(local_naive, tz):
    """A naive board-local datetime -> the naive UTC ISO string the app stores."""
    return (local_naive.replace(tzinfo=tz).astimezone(timezone.utc)
            .replace(tzinfo=None).isoformat(timespec="seconds"))


def plan(board, cast, threads):
    """Decide every row before touching SQLite. -> (users, messages)"""
    tz = ZoneInfo(board["timezone"])
    posts = []
    for t in threads:
        for p in t.posts:
            when = p.time.replace(second=seconds_for(p))
            posts.append((when, t.file.name, p.index, t, p))
    posts.sort(key=lambda x: (x[0], x[1], x[2]))

    jumps = sorted(((as_date(j.get("after")), int(j.get("skip", 0)))
                    for j in (board.get("id_jumps") or [])), key=lambda j: j[0])
    next_id = int(board.get("id_start") or 1)
    jumped = set()
    ids = {}                     # (file, index) -> id
    messages = []
    for when, fname, index, thread, p in posts:
        for after, skip in jumps:
            if after not in jumped and when.date() > after:
                next_id += skip
                jumped.add(after)
        pid = next_id
        next_id += 1
        ids[(fname, index)] = pid
    label_ids = {}               # file -> {label: id}
    for t in threads:
        label_ids[t.file.name] = {p.label: ids[(t.file.name, p.index)]
                                  for p in t.posts if p.label}
    for when, fname, index, thread, p in posts:
        root = thread.posts[0]
        parent_id = label_ids[fname][p.reply_to] if p.reply_to else None
        messages.append({
            "id": ids[(fname, index)],
            "thread_id": ids[(fname, 0)],
            "parent_id": parent_id,
            "subject": p.subject,
            "body": p.body or None,
            "image_url": p.headers.get("image") or None,
            "author_name": p.handle,
            "created_at": to_utc_iso(when, tz),
            "board": "scores" if root.headers.get("board") == "scores" else "main",
            "deleted": 1 if p.deleted else 0,
        })

    users = []
    for n, (handle, entry) in enumerate(cast.items(), start=1):
        reg = as_date((entry or {}).get("registered"))
        registered = datetime.combine(reg, datetime.min.time()) if reg else datetime(1970, 1, 1)
        users.append({"id": n, "handle": handle, "password_hash": "!",
                      "created_at": to_utc_iso(registered + timedelta(hours=12), tz)})
    return users, messages


def write(path, users, messages):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".building")
    for p in (tmp, tmp.with_name(tmp.name + "-journal")):
        if p.exists():
            p.unlink()
    db = sqlite3.connect(tmp)
    db.executescript(SCHEMA.read_text())
    db.executemany("INSERT INTO users (id, handle, password_hash, created_at) VALUES (?, ?, ?, ?)",
                   [(u["id"], u["handle"], u["password_hash"], u["created_at"]) for u in users])
    by_handle = {u["handle"]: u["id"] for u in users}
    db.executemany(
        "INSERT INTO messages (id, thread_id, parent_id, subject, body, image_url,"
        " author_name, user_id, created_at, board, deleted)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [(m["id"], m["thread_id"], m["parent_id"], m["subject"], m["body"], m["image_url"],
          m["author_name"], by_handle.get(m["author_name"]), m["created_at"], m["board"],
          m["deleted"]) for m in messages])
    db.execute("INSERT INTO settings (key, value) VALUES ('registration_open', '1')")
    db.commit()
    db.close()
    os.replace(tmp, path)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--story", default=os.environ.get("STORY_DIR", str(ROOT / "story")))
    ap.add_argument("--out", default=str(Path(os.environ.get("DATA_DIR", ROOT / "app" / "data")) / "board.db"))
    args = ap.parse_args(argv)
    try:
        board, cast, threads = load_manuscript(args.story)
    except ValueError as e:
        print("error:", e)
        return 1
    errors, _ = lint(board, cast, threads)
    if errors:
        for rule, where, text in errors:
            print("error %d: %s: %s" % (rule, where, text))
        print("lint failed; nothing written")
        return 1
    users, messages = plan(board, cast, threads)
    write(args.out, users, messages)
    print("wrote %s: %d users, %d posts in %d threads, ids %s to %s"
          % (args.out, len(users), len(messages), len(threads),
             min((m["id"] for m in messages), default="-"),
             max((m["id"] for m in messages), default="-")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
