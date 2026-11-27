# Phase 0 survey

Surveyed November 27, 2026 against `victors-board/app` on the deploy branch.

## Blocker: the repository is public

`nccoston/nccoston` is public. `brij`, `nick-coston` and `agents` are private.
Rule 11 applies: `docs/` and `story/` cannot live in the public repo. Nothing
was committed; the kit was removed from the working tree.

Recommended fix: a new private repository holding the whole kit (engine copy,
story, docs, tools). Render deploys it as its own service from its own
`render.yaml`, so nothing needs to be shared with the Victors repo at all. The
earlier "sibling folder, second service in the same render.yaml" plan is
withdrawn.

A related tell worth knowing: the engine's markup and CSS are public under
Nick's name, and the Victors board itself links to him. A reader who pastes a
class name like `board-title` into GitHub search lands on the real board in
one step. Renaming classes is cheap insurance; whether it is worth doing is a
decision for Phase 1.

## Routes

"2015" means the Boards2Go board had the feature. "Added" means it came with
the 2026 rebuild. "Ask" means Nick knows and I do not.

| Route | Verdict |
| --- | --- |
| `/` front page (threaded outline, newest first, paged) | 2015 |
| `/message/<id>` thread view | 2015 |
| `/post`, `/post/<reply_to>` | 2015 (image file upload and paste: added; image URL field: ask) |
| `/edit/<id>` | ask |
| `/search` | 2015 (matches subject, body, handle, alias) |
| `/register`, `/login`, `/logout` | 2015 |
| `/delete/<id>` member self-delete | added |
| `/scores`, `/cards` sub-boards | ask (Scores board may have existed) |
| `/replies`, `/replies/seen`, `/settings/replies` reply notifications | added |
| `/settings` theme and text size | added |
| `/poll/*` polls | added |
| `/game/*`, `/scores/leaderboard`, `/scores/live.json` pick 'em | added |
| `/chat`, `/chat/voice/*` | added |
| `/story`, `/thanks`, `/receipts`, `/stats`, `/stats/log`, `/pervert` | added |
| `/bowl/*`, `/games/*` arcade | added |
| `/hof`, `/hof/nominate` | added |
| `/rss.xml` | added |
| `/admin/*` (settings, users, games, pickem, backups, pin, delete, hof, latency, lights, voice-check, pod-check, sru-check, pickem-seed) | added |
| `/mcp` | added |
| `/healthz` | added |
| `/uploads/<file>` | added |
| `/robots.txt`, `/favicon.ico`, apple touch icons, `manifest.json` | robots 2015-ish; PWA icons and manifest added |

Non-route features to strip: pinned threads, countdown, the humiliation sign,
aliases, the pod box, the Ko-fi, Amazon and tickets wiring, the Impact tag,
Twitter/Reddit/TikTok embed scripts, dark and "goblue" themes, the fart
button and the egg, the Block M and university images, the fight song and
flag files, `lame.min.js` (voice recording).

## Where identity lives

- `settings` table, admin-set: `site_title`, `header_html` (rules and staff
  block are free HTML inside it), `links_html` (the link bar).
- `base.html` hard-codes the rest of the link bar (Scores, Cards, Chat, HOF,
  Games), the nav row, and the footer ("Self-hosted by Nick Coston · RSS ·
  Stats · Receipts" plus optional Server cost and Tickets links).
- There is no announcement line. The pinned-thread row is the nearest thing;
  the header note about the move can be rendered there or as its own line.
- `ROBOTS_TXT` lists 2026 routes.

In the fiction, all of this comes from `story/board.yaml` at seed time and the
settings table holds the result, so templates need no new wiring.

## Removed posts

Deletes are hard purges (`purge_messages`), recursive through replies, so a
deleted post today leaves no gap in the thread tree. A tombstone needs:

- a `deleted` flag on `messages`, the row kept so the ID is used up and the
  replies under it stay attached;
- thread view and front-page outline render a placeholder subject and no
  body, and reply links on it go nowhere;
- search skips it; counts are Nick's call;
- what the placeholder shows: subject text, whether the handle and timestamp
  stay visible, and whether a mod-removed post differed from a
  self-removed one. **Ask Nick. Not guessing.**

## Sources of a real date or tool name

| Where | What |
| --- | --- |
| every static URL | `?v=<boot time>` from `ASSET_VERSION = int(time.time())` (app.py:94, url_defaults at :98) |
| `/admin/lights` | `board_started` from the same stamp |
| `changelog.json`, `changelog.html` | dated entries back to August 2026 |
| footer in `base.html` | Nick's name and site, RSS, Stats, Receipts |
| `story.html` | 2026 dates, "Claude Code", "Flask + SQLite", Render pricing |
| `admin.html`, `admin_settings.html` | Render disk note, 2026 placeholder dates |
| `receipts.json`, `receipts.html` | 2026 season |
| `base.html` head | Impact verification meta tag, `manifest.json`, RSS alternate link |
| `manifest.json` | board name and icons |
| response headers | `Server: gunicorn` from gunicorn itself; no `X-Powered-By` |
| error pages | Flask/Werkzeug defaults for 404, 405, 500 (titled "Not Found" etc., recognisable markup); only 413 has a handler |
| HTML comments | none in `base.html`; JS comments in the page scripts describe 2026 features ("the old board", aliases, paste upload) |
| external scripts | platform.twitter.com, embed.reddit.com, tiktok.com (TikTok embeds did not exist in 2015) |
| `robots.txt` | names `/chat`, `/mcp`, `/bowl`, `/games/` |
| `postmarkup.py` | Amazon affiliate rewriting, `rel="sponsored"` |
| static files | `fart.mp3`, `victors.mp3`, `goblu*.gif`, Block M images, `U-M-seal.svg`, `usmap.json`, `stadiums.js`, `bowl.js`, `voice.js`, `chatvoice.js`, `postcheck.js` |
| `.git` | not served by the app; confirm at the proxy in Phase 5 |
| cookies | Flask default `session` cookie, no tell |

## Decisions Nick owes before Phase 1

1. The private repository's name (neutral; it is also the Render service's
   name until the domain is attached).
2. The board's name, header text, rules, staff block, the move date and the
   header note wording. Placeholders are fine to start.
3. Did the 2015 board have a Scores board, post editing, and an image URL
   field on the post form?
4. How Boards2Go showed a removed post.
