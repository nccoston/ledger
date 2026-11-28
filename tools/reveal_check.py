#!/usr/bin/env python3
"""Check a reveal schedule against the manuscript.

    python3 tools/reveal_check.py                          # every knot: fiction clock, posts and threads visible
    python3 tools/reveal_check.py --at 2027-10-13T20:00Z   # one real instant
    python3 tools/reveal_check.py --schedule other.yaml

Counts come from the seed plan, so they are what the site would show."""

import argparse
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "app"))
from manuscript import load_manuscript  # noqa: E402
from seed import plan  # noqa: E402
import reveal  # noqa: E402


def counts(messages, cutoff):
    vis = [m for m in messages if m["created_at"] <= cutoff]
    return len(vis), sum(1 for m in vis if m["parent_id"] is None)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--story", default=os.environ.get("STORY_DIR", str(ROOT / "story")))
    ap.add_argument("--schedule", default=None, help="default: <story>/reveal.yaml")
    ap.add_argument("--at", default=None, help="a real instant, e.g. 2027-10-13T20:00Z")
    args = ap.parse_args(argv)
    board, cast, threads = load_manuscript(args.story)
    tz = ZoneInfo(board["timezone"])
    sched = reveal.load(args.schedule or str(Path(args.story) / "reveal.yaml"), tz)
    _, messages = plan(board, cast, threads)
    total = len(messages)

    def line(real):
        f = sched.fiction_now(real)
        if f is None:
            return "%s  board empty" % real.strftime("%Y-%m-%d %H:%M UTC")
        local = f.replace(tzinfo=timezone.utc).astimezone(tz).strftime("%Y-%m-%d %H:%M")
        n, roots = counts(messages, f.isoformat(timespec="seconds"))
        done = "  restore complete" if sched.done(real) and n == total else ""
        return "%s  clock %s  %5d posts  %4d threads%s" % (
            real.strftime("%Y-%m-%d %a %H:%M UTC"), local, n, roots, done)

    if args.at:
        print(line(reveal._real(args.at)))
        return 0
    print("%d posts in the manuscript. Notice: %r" % (total, sched.notice))
    print(line(sched.knots[0][0] - timedelta(minutes=1)))
    for i, (real, _) in enumerate(sched.knots):
        print(line(real))
        if i + 1 < len(sched.knots):
            nxt = sched.knots[i + 1][0]
            step = (nxt - real) / 7
            if step >= timedelta(hours=12):
                for d in range(1, 7):
                    print("   " + line(real + step * d))
    return 0


if __name__ == "__main__":
    sys.exit(main())
