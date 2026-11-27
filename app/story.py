"""The board's identity and timeline, read from story/board.yaml.

Shared by the app (which shows the identity) and the tools (which check the
timeline). STORY_DIR names the folder; it defaults to ../story next to app/.
"""

import os
from pathlib import Path

import yaml

APP_DIR = Path(__file__).resolve().parent
STORY_DIR = Path(os.environ.get("STORY_DIR", APP_DIR.parent / "story"))

DEFAULTS = {
    "name": "BOARD NAME",
    "timezone": "America/Detroit",
    "founded": None,
    "ends": None,
    "lost_range": {},
    "id_start": 1,
    "id_jumps": [],
    "header": "",
    "rules": "",
    "staff_block": "",
    "link_bar": [],
    "announcement": "",
    "moved_on": "",
    "moved_note": "",
    "registration_contact": "",
    "footer": "",
}


def load_board(path=None):
    """board.yaml as a dict, with every key present."""
    path = Path(path) if path else STORY_DIR / "board.yaml"
    data = {}
    if path.exists():
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    out = dict(DEFAULTS)
    out.update({k: v for k, v in data.items() if v is not None})
    out["link_bar"] = [
        {"text": str(l.get("text", "")), "url": str(l.get("url", ""))}
        if isinstance(l, dict) else {"text": str(l), "url": ""}
        for l in (out.get("link_bar") or [])]
    return out


def load_cast(path=None):
    """cast.yaml's handles as a dict of handle -> its entry."""
    path = Path(path) if path else STORY_DIR / "cast.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return data.get("handles") or {}
