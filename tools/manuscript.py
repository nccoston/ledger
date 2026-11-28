"""Read the manuscript: story/board.yaml, story/cast.yaml and every thread
file under story/manuscript/. The format is docs/MANUSCRIPT_FORMAT.md.

Shared by lint and seed. Nothing here writes anything."""

import re
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
from story import load_board, load_cast  # noqa: E402

KNOWN_KEYS = {"handle", "time", "subject", "label", "reply_to", "image",
              "state", "clue", "note", "sloppy", "board", "swap_id"}
MARKER_RE = re.compile(r"(\*|\(?nm\)?)\s*$", re.IGNORECASE)
YEAR_RE = re.compile(r"\b(19|20)\d\d\b")


@dataclass
class Post:
    file: Path
    line: int                 # line of its "=== post"
    index: int                # position in the file, from 0
    headers: dict
    body: str

    @property
    def handle(self):
        return self.headers.get("handle", "")

    @property
    def subject(self):
        return self.headers.get("subject", "")

    @property
    def label(self):
        return self.headers.get("label")

    @property
    def reply_to(self):
        return self.headers.get("reply_to")

    @property
    def deleted(self):
        return self.headers.get("state") == "deleted"

    @property
    def orphan(self):
        """A reply whose thread was lost in the move. Seeds alone, inside the gap."""
        return self.headers.get("state") == "orphan"

    @property
    def swap_id(self):
        """Takes the post number of the post it answers, which takes this one's."""
        return self.headers.get("swap_id") == "true"

    @property
    def time(self):
        """The post's time as a naive datetime in board time, or None."""
        raw = self.headers.get("time", "")
        try:
            return datetime.strptime(raw, "%Y-%m-%d %H:%M")
        except ValueError:
            return None

    def where(self):
        return "%s:%d" % (self.file.name, self.line)


@dataclass
class Thread:
    file: Path
    posts: list = field(default_factory=list)


def parse_thread(path):
    """One thread file -> Thread. Problems with the shape of the file itself
    (a header line that isn't key: value) are raised as ValueError."""
    text = Path(path).read_text(encoding="utf-8")
    lines = text.split("\n")
    posts = []
    i = 0
    # comments and blank lines before the first post
    while i < len(lines) and lines[i].strip() != "=== post":
        if lines[i].strip() and not lines[i].startswith("#"):
            raise ValueError("%s:%d: text before the first '=== post'" % (path.name, i + 1))
        i += 1
    while i < len(lines):
        start = i
        i += 1
        headers = {}
        while i < len(lines) and lines[i].strip() not in ("---", "=== post"):
            line = lines[i]
            if line.strip():
                m = re.match(r"^([a-z_]+): ?(.*)$", line)
                if not m:
                    raise ValueError("%s:%d: not a header line: %r" % (path.name, i + 1, line))
                headers[m.group(1)] = m.group(2).strip()
            i += 1
        body_lines = []
        if i < len(lines) and lines[i].strip() == "---":
            i += 1
            while i < len(lines) and lines[i].strip() != "=== post":
                body_lines.append(lines[i])
                i += 1
        while body_lines and not body_lines[0].strip():
            body_lines.pop(0)
        while body_lines and not body_lines[-1].strip():
            body_lines.pop()
        posts.append(Post(Path(path), start + 1, len(posts), headers, "\n".join(body_lines)))
    return Thread(Path(path), posts)


def manuscript_files(story_dir):
    return sorted((Path(story_dir) / "manuscript").rglob("*.txt"))


def load_manuscript(story_dir):
    """-> (board, cast, [Thread])"""
    story_dir = Path(story_dir)
    board = load_board(story_dir / "board.yaml")
    cast = load_cast(story_dir / "cast.yaml")
    threads = [parse_thread(p) for p in manuscript_files(story_dir)]
    return board, cast, threads


def as_date(value):
    """A YAML date, a string, or None -> date or None."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value).strip())


def has_marker(subject):
    return bool(MARKER_RE.search(subject or ""))


def id_jumps(board):
    """board.yaml's id_jumps as (after, skip) pairs in date order."""
    return sorted(((as_date(j.get("after")), int(j.get("skip", 0)))
                   for j in (board.get("id_jumps") or [])), key=lambda j: j[0])


def lost_gap(board):
    """How many post numbers the id_jumps set aside over the lost range: the
    skips of every jump that fires at its start or at its end. Orphans sit
    in these numbers. 0 means there is no gap."""
    lost = board.get("lost_range") or {}
    start, end = as_date(lost.get("start")), as_date(lost.get("end"))
    if not (start and end):
        return 0
    return sum(skip for after, skip in id_jumps(board)
               if start - timedelta(days=1) <= after <= end)
