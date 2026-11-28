#!/usr/bin/env python3
"""Build the board's database from the manuscript, from scratch.

    python3 tools/seed.py [--story DIR] [--out PATH]

The output defaults to $DATA_DIR/board.db, or app/data/board.db. Lint runs
first and errors stop the build. The database is written beside the target
and moved into place in one step, so an existing one is never edited.

Deterministic: the same manuscript gives the same rows and the same post
IDs. IDs go in timestamp order across the whole manuscript, starting at
board.yaml's id_start and skipping ahead at each id_jump. Seconds are added
to each minute from a hash of the post, so the clock does not read :00,
unless the handle pins them in cast.yaml.

Three things are wrong on purpose, each by the manuscript's say-so:
an orphan (state: orphan) takes a number inside the gap the id_jumps
leave over the lost range, where its date falls, and its thread and parent
numbers point at posts in that gap that do not exist; a reply marked
swap_id takes its parent's number and the parent takes its; a handle with
seconds in cast.yaml has the same seconds on every clock."""

import argparse
import hashlib
import os
import sqlite3
import sys
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lint import lint  # noqa: E402
from manuscript import ROOT, as_date, id_jumps, load_manuscript, lost_gap  # noqa: E402

SCHEMA = ROOT / "app" / "schema.sql"


def post_hash(post, salt=""):
    key = "%s|%s|%s|%s|%s" % (salt, post.file.name, post.index, post.handle, post.headers.get("time"))
    return int(hashlib.sha1(key.encode()).hexdigest(), 16)


def seconds_for(post):
    return post_hash(post) % 60


def lost_parents(post, oid, lo, hi, taken):
    """Thread and parent numbers for an orphan: two posts that did not
    survive, somewhere in [lo, hi), both below the orphan's own number and
    neither a number anything else holds."""
    h = post_hash(post, "lost")
    top = min(oid, hi)
    thread_id = max(lo, top - 2 - h % 60)
    while thread_id in taken and thread_id > lo:
        thread_id -= 1
    room = top - thread_id - 1                 # numbers strictly between
    if room <= 0 or (h // 60) % 3 == 0:
        return thread_id, thread_id            # answered the root itself
    parent_id = thread_id + 1 + (h // 180) % room
    while parent_id in taken and parent_id > thread_id:
        parent_id -= 1
    return thread_id, parent_id


def to_utc_iso(local_naive, tz):
    """A naive board-local datetime -> the naive UTC ISO string the app stores."""
    return (local_naive.replace(tzinfo=tz).astimezone(timezone.utc)
            .replace(tzinfo=None).isoformat(timespec="seconds"))


def plan(board, cast, threads):
    """Decide every row before touching SQLite. -> (users, messages)"""
    tz = ZoneInfo(board["timezone"])
    lost = board.get("lost_range") or {}
    lost_start, lost_end = as_date(lost.get("start")), as_date(lost.get("end"))

    def in_lost(d):
        return bool(lost_start and lost_end and lost_start <= d <= lost_end)

    posts = []
    for t in threads:
        for p in t.posts:
            pinned = (cast.get(p.handle) or {}).get("seconds")
            sec = int(pinned) if pinned is not None else seconds_for(p)
            posts.append((p.time.replace(second=sec), t.file.name, p.index, t, p))
    posts.sort(key=lambda x: (x[0], x[1], x[2]))

    # Numbers run in time order and skip ahead at each jump. The jumps that
    # fire at the lost range leave a gap nothing uses, except the orphans
    # dated inside it, which sit where their dates fall.
    jumps = id_jumps(board)
    gap_size = lost_gap(board)
    gap_jumps = {after for after, _ in jumps
                 if lost_start and lost_start - timedelta(days=1) <= after <= lost_end}
    next_id = int(board.get("id_start") or 1)
    jumped = set()
    gap_start = None
    ids = {}                     # (file, index) -> id
    lost_orphans = []
    for when, fname, index, thread, p in posts:
        if p.orphan and in_lost(when.date()):
            lost_orphans.append((when, fname, index, p))
            continue
        for after, skip in jumps:
            if after not in jumped and when.date() > after:
                if after in gap_jumps and gap_start is None:
                    gap_start = next_id
                next_id += skip
                jumped.add(after)
        ids[(fname, index)] = next_id
        next_id += 1
    if gap_start is None:
        gap_start = next_id      # nothing was posted after the lost range
    gap_end = gap_start + gap_size

    taken = set(ids.values())
    if lost_orphans:
        if gap_size < 4:
            raise ValueError("orphans need id_jumps that leave a gap over the lost range")
        first = datetime.combine(lost_start, time.min)
        span = (datetime.combine(lost_end + timedelta(days=1), time.min) - first).total_seconds()
        for when, fname, index, p in lost_orphans:
            frac = min(max((when - first).total_seconds() / span, 0.0), 1.0)
            oid = gap_start + 2 + int(frac * (gap_size - 4))
            while oid in taken:
                oid += 1
            ids[(fname, index)] = oid
            taken.add(oid)

    # a reply marked swap_id trades numbers with the post it answers
    for t in threads:
        by_label = {p.label: p for p in t.posts if p.label}
        for p in t.posts:
            if p.swap_id and p.reply_to in by_label:
                a, b = (t.file.name, p.index), (t.file.name, by_label[p.reply_to].index)
                ids[a], ids[b] = ids[b], ids[a]

    label_ids = {}               # file -> {label: id}
    for t in threads:
        label_ids[t.file.name] = {p.label: ids[(t.file.name, p.index)]
                                  for p in t.posts if p.label}
    messages = []
    for when, fname, index, thread, p in posts:
        root = thread.posts[0]
        pid = ids[(fname, index)]
        if p.orphan:
            hi = pid if in_lost(when.date()) else gap_end
            thread_id, parent_id = lost_parents(p, pid, gap_start, hi, taken)
        else:
            thread_id = ids[(fname, 0)]
            parent_id = label_ids[fname][p.reply_to] if p.reply_to else None
        messages.append({
            "id": pid,
            "thread_id": thread_id,
            "parent_id": parent_id,
            "subject": p.subject,
            "body": p.body or None,
            "image_url": p.headers.get("image") or None,
            "author_name": p.handle,
            "created_at": to_utc_iso(when, tz),
            "board": "scores" if root.headers.get("board") == "scores" else "main",
            "deleted": 1 if p.deleted else 0,
            # not columns; the tests read them
            "orphan": p.orphan,
            "swapped": p.swap_id,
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
