# Manuscript format

The story is stored as plain-text files, one file per thread. A seed tool turns them into the board's database. A lint tool checks them first.

## Where files go

```
story/manuscript/<year>/<YYYY-MM-DD>-<short-name>.txt
```

The date in the file name is the date of the thread's first post. The name is for humans. The tools read the contents.

## What a thread file looks like

```
# Lines starting with # before the first post are comments. They are ignored.

=== post
label: op
handle: HooverSt
time: 2015-10-17 14:48
subject: GAME THREAD: Michigan State
---
3:30 on ESPN. Keep it in here.

=== post
reply_to: op
handle: southquad04
time: 2015-10-17 15:02
subject: in the building *
```

### Structure

- A post starts with a line that reads exactly `=== post`.
- Header lines follow, one per line, as `key: value`. The value is everything after the first colon and space, so a subject may contain colons.
- A line that reads exactly `---` ends the headers and starts the body.
- The body runs to the next `=== post` or the end of the file. Blank lines at its start and end are dropped. Blank lines inside it are kept.
- A post with no `---` line has no body. That is a subject-only post.
- The first post in a file starts the thread and has no `reply_to`. Every other post has one.

### Header keys

| Key | Required | Meaning |
| --- | --- | --- |
| `handle` | yes | Who posted. Must exist in `story/cast.yaml`. |
| `time` | yes | `YYYY-MM-DD HH:MM`, 24-hour, in the board's time zone. |
| `subject` | yes | The subject line exactly as the poster typed it, including any `*` or `nm`. |
| `label` | if replied to | A short name for this post, unique within the file. |
| `reply_to` | on replies | The `label` of the post this one answers. |
| `image` | no | A URL to embed, as the board's image field allows. |
| `state` | no | `deleted` marks a post that existed and was removed. It uses up a post ID and shows as a removed post, the way the original board showed one. Its subject and body are never displayed. `orphan` marks a reply whose thread was lost in the move; see below. |
| `clue` | no | A note that this post breaks a rule on purpose, and why. It is never shown on the site. It switches off the voice and active-date checks for this post. |
| `note` | no | Any other private note. Never shown on the site. |
| `sloppy` | no | `true` silences the subject-marker warnings for this post. |
| `swap_id` | no | `true` on a reply gives it the post number of the post it answers, and gives that post the reply's number. On a working board a reply never has a lower number than its parent; the move is the explanation, and nobody on the page remarks on it. Requires a `clue`. |

### Orphans

An orphan is a post that survived the move when the thread around it did not. It is written as the only post in its file, with no `reply_to`, and it must carry a `clue`, so every one is in the continuity ledger. It is the one kind of post allowed inside `lost_range`.

The seed gives it a post number inside the gap that `id_jumps` leave over the lost range, in date order, and a thread number and parent number that point into the same gap at posts that do not exist. On the site it renders alone at its own address, turns up in search, and never appears on the front page. An orphan dated after the lost range takes an ordinary number and still answers a post in the gap.

### Seed settings in cast.yaml

`seconds: 17` on a handle pins the seconds of every timestamp on that handle's posts. Without it the seed draws the seconds from a hash, post by post, so the clock does not read :00.

### Subject-only posts

The board's convention is that a post with nothing in the body ends its subject with `*` or `nm`. The writer types the marker. The tools do not add it. Real posters sometimes forget, so a missing marker is a warning, not an error.

## Lint rules

### Errors (the build stops)

1. A post is missing `handle`, `time` or `subject`, or its `time` cannot be read.
2. The `handle` is not in `story/cast.yaml`.
3. A `reply_to` names a label that is not in the same file, or a label is used twice in one file.
4. A reply is timestamped earlier than the post it answers.
5. The first post in a file has a `reply_to`, or a later post lacks one.
6. A post falls before the board's `founded` date, after its `ends` date, or, unless it is an orphan, inside its `lost_range`.
7. A post falls outside its handle's active dates in `cast.yaml` (before `registered` or after `last_post`), and has no `clue`.
8. A post breaks one of its handle's voice rules in `cast.yaml`, and has no `clue`.
9. A `state` value other than `deleted` or `orphan`.
10. An orphan has a `reply_to`, shares its file with another post, or has no `clue`; or an orphan exists and `id_jumps` leave no gap over the lost range for it to sit in.
11. `swap_id` is not `true`, or is on a post with no `reply_to`, or on a post with no `clue`.

### Warnings (printed, build continues)

1. The body is empty and the subject does not end with `*` or `nm`.
2. The body is not empty and the subject does end with `*` or `nm`.
3. The post has an `image`. Every image URL is listed so each can be checked by hand.
4. The body or subject contains a four-digit year later than the post's own year.

## Voice rules in cast.yaml

Two kinds of voice rule can be checked by machine:

- `lowercase: true` means no capital letter appears in the handle's subjects or bodies.
- `signoff: "<text>"` means every post by the handle that has a body ends with that exact line.

Anything else about a voice goes in the handle's `notes` for the writer, and is not checked.

## The clues report

`lint --clues` prints every post with a `clue` key, in date order, with its file, handle, time and the clue text. That list is the story's continuity ledger: every intentional break in one place.
