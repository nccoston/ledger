"""The restore clock, for a live premiere.

With REVEAL_SCHEDULE set to a YAML file, the board shows only the posts
whose time has passed on a fiction clock that runs against the real one.
Unset, everything shows and nothing here is consulted.

The file:

    knots:
      - real: 2027-09-04T16:00Z        # a real instant, UTC
        fiction: 2015-01-10 00:00      # the board's clock at that instant, board local
      - real: 2027-09-11T16:00Z
        fiction: 2015-10-10 00:00
    notice: "..."         # replaces the header note while the restore runs
    notice_after: ""      # the header note once the last knot has passed

Before the first knot nothing is visible. Between knots the fiction clock
runs at a constant rate, so a week of real time can replay a day or a
year. Two knots a minute apart restore a batch at once. After the last
knot the clock holds, and if that knot is past the board's end, the
restore is complete and the board is an archive again.
"""

import os
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from story import load_board


class Schedule:
    def __init__(self, knots, notice="", notice_after=""):
        self.knots = knots                  # [(real aware UTC datetime, fiction naive UTC datetime)]
        self.notice = notice
        self.notice_after = notice_after

    def fiction_now(self, real):
        """The fiction clock at a real instant, as a naive UTC datetime, or
        None before the first knot."""
        k = self.knots
        if real < k[0][0]:
            return None
        if real >= k[-1][0]:
            return k[-1][1]
        for (r0, f0), (r1, f1) in zip(k, k[1:]):
            if r0 <= real < r1:
                span = (r1 - r0).total_seconds()
                frac = (real - r0).total_seconds() / span if span else 1.0
                return f0 + (f1 - f0) * frac
        return k[-1][1]

    def done(self, real):
        return real >= self.knots[-1][0]


def _real(value):
    s = str(value).strip().replace("Z", "+00:00")
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _fiction(value, tz):
    dt = datetime.strptime(str(value).strip(), "%Y-%m-%d %H:%M")
    return dt.replace(tzinfo=tz).astimezone(timezone.utc).replace(tzinfo=None)


def load(path, tz):
    """A Schedule from the YAML file, or None when path is empty."""
    if not path:
        return None
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    knots = sorted((_real(k["real"]), _fiction(k["fiction"], tz)) for k in data.get("knots") or [])
    if not knots:
        raise ValueError("%s: a reveal schedule needs at least one knot" % path)
    return Schedule(knots, data.get("notice") or "", data.get("notice_after") or "")


BOARD_TZ = ZoneInfo(load_board()["timezone"])
SCHEDULE = load(os.environ.get("REVEAL_SCHEDULE"), BOARD_TZ)


def now():
    """Patched by the tests."""
    return datetime.now(timezone.utc)


def state():
    """-> (cutoff, notice). cutoff is None when everything shows, or the
    stored-form timestamp a post must not exceed to be visible. notice is
    the header note for this moment, or None to leave board.yaml's."""
    if SCHEDULE is None:
        return None, None
    real = now()
    f = SCHEDULE.fiction_now(real)
    if f is None:
        return "0000-00-00T00:00:00", SCHEDULE.notice
    if SCHEDULE.done(real):
        return f.isoformat(timespec="seconds"), SCHEDULE.notice_after
    return f.isoformat(timespec="seconds"), SCHEDULE.notice
