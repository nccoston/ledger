#!/usr/bin/env python3
"""Check the manuscript against docs/MANUSCRIPT_FORMAT.md.

    python3 tools/lint.py [--story DIR] [--clues]

Errors stop the build (exit 1). Warnings print. --clues prints every post
that carries a clue tag, in date order, and nothing else."""

import argparse
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from manuscript import (ROOT, Post, as_date, has_marker, load_manuscript,  # noqa: E402
                        lost_gap, KNOWN_KEYS, YEAR_RE)

# a picture link in a body renders as the picture, so it counts as an image
IMG_IN_TEXT = re.compile(r"https?://\S+\.(?:gif|jpe?g|png)(?:\?\S*)?", re.IGNORECASE)


def lint(board, cast, threads):
    """-> (errors, warnings), each a list of (rule, where, text)."""
    errors, warnings = [], []
    founded = as_date(board.get("founded"))
    ends = as_date(board.get("ends"))
    lost = board.get("lost_range") or {}
    lost_start, lost_end = as_date(lost.get("start")), as_date(lost.get("end"))
    gap = lost_gap(board)

    for t in threads:
        labels = {}
        times = {}
        for p in t.posts:
            w = p.where()
            # E1: required headers and a readable time
            missing = [k for k in ("handle", "time", "subject") if not p.headers.get(k)]
            if missing:
                errors.append((1, w, "missing " + ", ".join(missing)))
            when = p.time
            if p.headers.get("time") and when is None:
                errors.append((1, w, "time %r is not YYYY-MM-DD HH:MM" % p.headers["time"]))
            # E2: handle in cast
            entry = cast.get(p.handle)
            if p.handle and entry is None:
                errors.append((2, w, "handle %r is not in cast.yaml" % p.handle))
            # E3: labels unique; reply_to resolves (checked after the pass)
            if p.label:
                if p.label in labels:
                    errors.append((3, w, "label %r used twice" % p.label))
                else:
                    labels[p.label] = p
            if when is not None:
                times[p.index] = when
            # E5: first post has no reply_to, later posts have one
            if p.index == 0 and p.reply_to:
                errors.append((5, w, "the first post has a reply_to"))
            if p.index > 0 and not p.reply_to:
                errors.append((5, w, "a reply has no reply_to"))
            # E6: inside the board's life, outside the lost range (an orphan may be inside it)
            if when is not None:
                d = when.date()
                if founded and d < founded:
                    errors.append((6, w, "before the board's founded date %s" % founded))
                if ends and d > ends:
                    errors.append((6, w, "after the board's ends date %s" % ends))
                if lost_start and lost_end and lost_start <= d <= lost_end and not p.orphan:
                    errors.append((6, w, "inside the lost range %s to %s" % (lost_start, lost_end)))
            # E7: the handle's active dates (a clue switches this off)
            clue = p.headers.get("clue")
            if entry is not None and when is not None and not clue:
                reg, last = as_date(entry.get("registered")), as_date(entry.get("last_post"))
                if reg and when.date() < reg:
                    errors.append((7, w, "%s posts before registering on %s" % (p.handle, reg)))
                if last and when.date() > last:
                    errors.append((7, w, "%s posts after their last_post date %s" % (p.handle, last)))
            # E8: voice rules (a clue switches this off)
            if entry is not None and not clue and not p.deleted:
                voice = entry.get("voice") or {}
                if voice.get("lowercase"):
                    for what, text in (("subject", p.subject), ("body", p.body)):
                        if any(c.isupper() for c in text):
                            errors.append((8, w, "%s types in lowercase; the %s has a capital" % (p.handle, what)))
                signoff = voice.get("signoff")
                if signoff and p.body and not p.body.rstrip().endswith(signoff):
                    errors.append((8, w, "%s signs off %r; this body does not" % (p.handle, signoff)))
            # E9: state
            state = p.headers.get("state")
            if state and state not in ("deleted", "orphan"):
                errors.append((9, w, "state %r (only 'deleted' or 'orphan' is allowed)" % state))
            # E10: an orphan answers nothing that survives, sits alone in its
            # file, carries a clue, and has a gap of lost numbers to sit in
            if p.orphan:
                if p.reply_to:
                    errors.append((10, w, "an orphan has a reply_to"))
                if len(t.posts) > 1:
                    errors.append((10, w, "an orphan shares its file with another post"))
                if not clue:
                    errors.append((10, w, "an orphan without a clue"))
                if not gap:
                    errors.append((10, w, "an orphan, but id_jumps leave no gap over the lost range"))
            # E11: a swapped number needs a parent to swap with, and a clue
            if "swap_id" in p.headers:
                if p.headers["swap_id"] != "true":
                    errors.append((11, w, "swap_id must be 'true'"))
                if not p.reply_to:
                    errors.append((11, w, "swap_id on a post that answers nothing"))
                if not clue:
                    errors.append((11, w, "swap_id without a clue"))
            # warnings
            unknown = set(p.headers) - KNOWN_KEYS
            if unknown:
                warnings.append((0, w, "unknown header(s): " + ", ".join(sorted(unknown))))
            sloppy = p.headers.get("sloppy") == "true"
            if not p.deleted and not sloppy:
                if not p.body and not has_marker(p.subject):
                    warnings.append((1, w, "subject-only post without * or nm: %r" % p.subject))
                if p.body and has_marker(p.subject):
                    warnings.append((2, w, "subject ends with a marker but the body is not empty: %r" % p.subject))
            if p.headers.get("image"):
                warnings.append((3, w, "image: " + p.headers["image"]))
            if when is not None:
                for m in YEAR_RE.finditer(p.subject + "\n" + p.body):
                    if int(m.group(0)) > when.year:
                        warnings.append((4, w, "mentions the year %s" % m.group(0)))
        # E3 / E4: reply_to resolves, and a reply is not earlier than its parent
        for p in t.posts:
            if p.reply_to:
                parent = labels.get(p.reply_to)
                if parent is None:
                    errors.append((3, p.where(), "reply_to %r is not a label in this file" % p.reply_to))
                elif p.time and parent.time and p.time < parent.time:
                    errors.append((4, p.where(), "earlier than the post it answers (%s)" % parent.where()))
    return errors, warnings


def clues(threads):
    """Every post with a clue, in date order."""
    out = [p for t in threads for p in t.posts if p.headers.get("clue")]
    out.sort(key=lambda p: (p.time or p.headers.get("time", ""), p.file.name, p.index))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--story", default=os.environ.get("STORY_DIR", str(ROOT / "story")))
    ap.add_argument("--clues", action="store_true")
    ap.add_argument("--images", action="store_true",
                    help="list every image URL in the manuscript, with its post")
    args = ap.parse_args(argv)
    try:
        board, cast, threads = load_manuscript(args.story)
    except ValueError as e:
        print("error:", e)
        return 1
    if args.clues:
        for p in clues(threads):
            print("%s  %s  %s\n    %s" % (p.headers.get("time"), p.handle, p.where(), p.headers["clue"]))
        return 0
    if args.images:
        n = 0
        for t in threads:
            for p in t.posts:
                urls = ([p.headers["image"]] if p.headers.get("image") else []) + \
                    [u for u in IMG_IN_TEXT.findall(p.body)]
                for u in urls:
                    n += 1
                    print("%s  %s  %s\n    %s" % (p.headers.get("time"), p.handle, p.where(), u))
        print("%d image URL(s)" % n)
        return 0
    errors, warnings = lint(board, cast, threads)
    for rule, where, text in warnings:
        print("warning %s: %s: %s" % (rule or "-", where, text))
    for rule, where, text in errors:
        print("error %d: %s: %s" % (rule, where, text))
    n = sum(len(t.posts) for t in threads)
    print("%d thread file(s), %d post(s), %d error(s), %d warning(s)"
          % (len(threads), n, len(errors), len(warnings)))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
