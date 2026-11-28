# Tells audit

Checked November 27, 2026 by requesting the running site as a visitor would.
`tests/tells_test.py` repeats every check below on each run, including a
real gunicorn for the headers.

| Check | Result |
| --- | --- |
| **Boot stamp** | Gone. Static URLs carry no `?v=`. The engine's `url_defaults` hook was not carried over. |
| **Changelog** | Gone. No file, route or link. |
| **Dates** | No year later than 2024 on any served page. The only source of a later date is `moved_on` in `board.yaml`, by design. Timestamps come from the manuscript; nothing is computed from today. |
| **Tool names** | No Claude, Anthropic, Render, Flask, Werkzeug, gunicorn, Jinja, GitHub or Python in any served page, stylesheet, error page or redirect. No generator tag, no HTML comments, no JavaScript, no source maps. |
| **Response headers** | No `X-Powered-By`. gunicorn's `Server: gunicorn` is removed by `app/gunicorn.conf.py`, which patches the response's default headers before the workers fork. Flask's dev server still sends its own `Server` header, so never run the dev server in public. |
| **Error pages** | 403, 404, 405, 413 and 500 render `templates/error.html` in the board's style. Every unknown URL, including the real board's old routes, gets the same 404 body. |
| **Redirects** | Bodiless. The framework's default "Redirecting..." page was replaced. |
| **Footer** | `footer` in `board.yaml`, fixed text, blank by default. Nothing computed. |
| **No "now"** | No relative times, no current date, no live counts, no visitor counter. Two requests a second apart return identical bytes. The one exception is the restore clock below, and only while it is switched on. |
| **Restore clock** | With `REVEAL_SCHEDULE` set, the engine serves only posts whose time has passed on a fiction clock that runs against the real one (`app/reveal.py`, schedule in `story/reveal.yaml`). Hidden posts are 404s, off the front page and out of search, so the page count and the number bar move as the restore advances. The header note follows the schedule. Unset, nothing is consulted and the board is whole. |
| **Reachability** | `story/`, `docs/`, `BUILD.md`, `CLAUDE.md`, `tools/`, `.git`, `app.py`, `schema.sql`, `gunicorn.conf.py`, `requirements.txt`, `Dockerfile`, `templates/`, the database and `.env` all answer 404, by plain path and by `..` and `%2e%2e` through `/static/`. Only `/static/style.css` is served as a file. |
| **Staging** | With `STAGING_PASSWORD` set: every URL answers 401 with a Basic challenge (realm "Private") until the password is given, every response carries `X-Robots-Tag: noindex, nofollow`, and `robots.txt` disallows everything. Unset: none of this. |
| **Images** | `python3 tools/lint.py --images` lists every image URL in the manuscript with its post. The fixtures carry none. |
| **Favicon** | None. Browsers get the board's 404. Decide whether the board had one (see below). |
| **Page titles** | `Subject - BOARD NAME`, `Search - BOARD NAME`, and so on. |
| **Meta tags** | `charset` and `viewport` only. |
| **Search and removed posts** | The 2015 engine never purged its search index when a post was pulled. A search still matches the words of a removed post and lists it as `[removed by moderator]` with its author and time; opening it shows the thread with the words gone. The words themselves never render anywhere. This is deliberate: it is the reader's noclip. |
| **Post numbers** | 2015 runs from 1. `id_jumps` in `board.yaml` set 60,000 numbers aside over the lost range, so 2018 starts past 60,000 and typing a number in between gets the 404, except where an orphan sits. HooverSt's New Year's 2018 post warns that the numbers will look strange. Six replies by FaceValue carry a number one below the post they answer (`swap_id`), which no working board does; the move covers it. The first of them is `/message/1`: the first post on the board, by its number, is FaceValue's, and the founder's is number 2. The last of them is the final reply on the board, numbered before the post it answers. Every FaceValue timestamp reads :17 seconds. His account's registration date in the database is the day before the board was founded; nothing on the site renders user dates, so this is true without being visible. All deliberate, all in the clues report. |
| **Orphans** | Five posts dated inside the lost years survive with no thread around them (`state: orphan`). Each renders alone at its own address, appears in search, and is on no front page. Their thread and parent numbers point at posts that do not exist, so the engine serves exactly the page a one-post thread gets: no "Thread:" outline, nothing to tell them apart. No engine change was needed. |
| **Cookies** | A `session` cookie, only when a flash message is pending. No analytics, no third-party requests of any kind. |

## Beyond the app's reach

- **Render's edge headers.** Render adds headers of its own in front of the
  app (`x-render-origin-server`, `rndr-id`, `cf-ray` and others). The app
  cannot remove them. Put the domain on Cloudflare and add a Response Header
  Transform Rule that removes `x-render-origin-server`, `rndr-id` and `via`.
  Cloudflare then adds `server: cloudflare` and `cf-ray`, which thousands of
  old sites carry. The `onrender.com` address itself is a tell and is never
  shared.
- **The domain.** Its registration date is public. The `moved_note` is the
  cover.
- **The public engine.** The real board's code is public under Nick's name.
  Class names such as `board-title`, `links-row`, `nav-row`, `message-box`,
  `thread-list`, `byline` and `board-form` match it exactly. A reader who
  pastes one into a code search reaches the real board in one step. Renaming
  them is cheap and still open (Phase 1).
- **TLS certificate.** Render's certificates are Let's Encrypt, issued on
  attachment, logged publicly in certificate transparency with the date.
  Cloudflare's universal certificate is the same. Nothing to do; every site
  renews certificates.

## Decisions for Nick

1. **Indexing at launch.** Staging stays on until the domain is attached.
   At launch, unset `STAGING_PASSWORD` for a findable board, or keep the
   `noindex` behavior with a separate switch if the board should be found
   only by link. Say which.
2. **Favicon.** Boards2Go boards had the host's favicon, or none. If the
   board had one, supply a file that predates 2024.
3. **Footer text.** Blank now. Period-appropriate text, or nothing.
4. **CSS class names.** Rename or keep.
