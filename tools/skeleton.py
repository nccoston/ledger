#!/usr/bin/env python3
"""Write one stub pregame thread per game in story/schedule.yaml.

The board does not do one long game thread. Game day is many short
threads, the way the real engine's community posts: a pregame post, then
a thread for every swing of the game, then the postgame. This tool writes
only the first of them, a manuscript file with a comment block carrying
the game's facts and a single pregame post; the rest of the day is
written by hand beside it. It never overwrites: a game whose date already
has any thread file is skipped, so running it again only adds games that
are missing. Games inside the board's lost range, before its founding or
after its end are skipped, and so are canceled games.

    python3 tools/skeleton.py            # write missing stubs
    python3 tools/skeleton.py --dry-run  # list what would be written
    python3 tools/skeleton.py --through 2023-12-31

--through stops at a date. The default leaves out the two January 2024
games on purpose: the title-night thread is the ending and is written by
hand, and whether a Rose Bowl thread exists at all is a story decision.
"""
import argparse
import hashlib
import os
import re
import sys
from datetime import date, datetime, timedelta

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
STORY = os.environ.get("STORY_DIR") or os.path.join(os.path.dirname(HERE), "story")

# Who opens game threads. HooverSt ran the board and made the threads until
# he burned out after 2020; FaceValue, who took over the hosting bill, makes
# them from 2021 on. Both are story decisions and can be changed here.
def thread_starter(season):
    return "HooverSt" if season <= 2020 else "FaceValue"


BOWLS = [
    ("NATIONAL CHAMPIONSHIP", "National Championship"),
    ("ROSE BOWL", "Rose Bowl"),
    ("FIESTA", "Fiesta Bowl"),
    ("ORANGE", "Orange Bowl"),
    ("PEACH", "Peach Bowl"),
    ("CITRUS", "Citrus Bowl"),
    ("OUTBACK", "Outback Bowl"),
    ("BIG TEN CHAMPIONSHIP", "Big Ten Championship"),
]


def bowl_name(note):
    up = (note or "").upper()
    for key, name in BOWLS:
        if key in up:
            return name
    return None


def clock(kick):
    """'12:00 PM' -> 'Noon', '3:30 PM' -> '3:30', '8:00 PM' -> '8'."""
    if not kick:
        return "Kickoff TBA"
    t = datetime.strptime(kick, "%I:%M %p")
    if t.hour == 12 and t.minute == 0:
        return "Noon"
    return t.strftime("%I:%M").lstrip("0").replace(":00", "")


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def op_time(game):
    """Thread goes up 40 to 55 minutes before kickoff, same every run."""
    kick = datetime.strptime(f"{game['date']} {game['kickoff_et']}", "%Y-%m-%d %I:%M %p")
    h = int(hashlib.sha1(game["date"].encode()).hexdigest(), 16)
    return kick - timedelta(minutes=40 + h % 16)


def pregame(game, handle, bowl):
    """Subject and body of the day's first post. Body None means subject only."""
    when = clock(game["kickoff_et"])
    tv = (game.get("tv") or "").split(",")[0].strip() or "TV TBA"
    opp = game["opponent"]
    night = game["kickoff_et"] and datetime.strptime(game["kickoff_et"], "%I:%M %p").hour >= 19
    if handle == "HooverSt":
        subject = f"{opp}. {when}, {tv}."
        if bowl:
            subject = f"{bowl}. {when}, {tv}."
        if game["opponent"] == "Ohio State":
            return subject, "The Game. Don't make me lock anything today."
        if night:
            return subject + " Night game. *", None
        return subject + " *", None
    # FaceValue, from 2021 on
    if game["site"] == "home":
        return (f"{when} kick. Tailgate from {clock_minus(game['kickoff_et'], 3)} at the usual spot *", None)
    where = game["city"].split(",")[0]
    return (f"{when} on {tv} from {where}",
            "House is open if anyone is around. Plenty of chairs.\n\nGo Blue, be well.")


def clock_minus(kick, hours):
    t = datetime.strptime(kick, "%I:%M %p") - timedelta(hours=hours)
    return clock(t.strftime("%I:%M %p"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--through", default="2023-12-31", help="last game date to write (YYYY-MM-DD)")
    args = ap.parse_args()
    through = date.fromisoformat(args.through)

    board = yaml.safe_load(open(os.path.join(STORY, "board.yaml")))
    cast = yaml.safe_load(open(os.path.join(STORY, "cast.yaml")))["handles"]
    games = yaml.safe_load(open(os.path.join(STORY, "schedule.yaml")))["games"]
    founded, ends = board["founded"], board["ends"]
    lost = board.get("lost_range") or {}

    written, skipped = [], []
    for g in games:
        d = date.fromisoformat(g["date"])
        why = None
        if g.get("canceled"):
            why = "canceled"
        elif d < founded or d > ends:
            why = "outside founded..ends"
        elif lost and lost["start"] <= d <= lost["end"]:
            why = "lost range"
        elif d > through:
            why = f"after --through {through}"
        if why:
            skipped.append((g["date"], g["opponent"], why))
            continue

        folder = os.path.join(STORY, "manuscript", str(d.year))
        os.makedirs(folder, exist_ok=True)
        existing = [f for f in os.listdir(folder) if f.startswith(g["date"])]
        if existing:
            skipped.append((g["date"], g["opponent"], f"day exists: {existing[0]}"))
            continue

        handle = thread_starter(g["season"])
        if handle not in cast:
            sys.exit(f"{handle} is not in cast.yaml")
        bowl = bowl_name(g.get("game"))
        subject, body = pregame(g, handle, bowl)
        name = f"{g['date']}-{slug(g['opponent'])}-pregame.txt"

        rank = f"No. {g['opponent_rank']} " if g.get("opponent_rank") else ""
        site = {"home": f"{g['venue']}, {g['city']}",
                "away": f"at {g['venue']}, {g['city']}",
                "neutral": f"{g['venue']}, {g['city']} (neutral)"}[g["site"]]
        if bowl:
            site = f"{bowl}, {site}"
        att = f" Attendance {g['attendance']:,}." if g.get("attendance") else ""
        head = datetime.strptime(g["date"], "%Y-%m-%d").strftime("%a %b %d, %Y").replace(" 0", " ")
        lines = [
            "# Game day skeleton, written by tools/skeleton.py from story/schedule.yaml.",
            f"# {head}, {g['kickoff_et']} ET, {g.get('tv') or 'TV not recorded'}. {rank}{g['opponent_full']}, {site}.",
            f"# Final: Michigan {g['michigan']}, {g['opponent']} {g['opponent_score']}.{att}",
            "# This is the day's first thread. The rest of the day is many short threads in files beside it.",
            "# Nothing past this line is known. Scoring plays, weather and stats need a source before a post names them.",
            "",
            "=== post",
            "label: op",
            f"handle: {handle}",
            f"time: {op_time(g).strftime('%Y-%m-%d %H:%M')}",
            f"subject: {subject}",
        ]
        if body is not None:
            lines += ["---", body]
        lines.append("")
        path = os.path.join(folder, name)
        if not args.dry_run:
            with open(path, "w") as f:
                f.write("\n".join(lines))
        written.append(os.path.relpath(path, STORY))

    for w in written:
        print(("would write " if args.dry_run else "wrote ") + w)
    for s in skipped:
        print("skipped", *s)
    print(f"{len(written)} written, {len(skipped)} skipped")


if __name__ == "__main__":
    main()
