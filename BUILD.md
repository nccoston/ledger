# Board Novel: build instructions for Claude Code

You are helping Nick build a work of fiction presented as the archive of a dead Michigan football fan message board. It runs on a frozen copy of the code behind his real board, The Victors.

Read these before doing anything else:

1. `docs/STORY_BIBLE.md` (what the work is and the rules that keep it passing as real)
2. `docs/MANUSCRIPT_FORMAT.md` (how the story is stored and checked)

**The goal of the build:** a read-only site that renders a message board from plain-text manuscript files, looks and behaves like the engine did in 2015, and carries no sign of when or how it was really made.

**Division of labor.** Claude Code builds the engine side in this repository. Nick writes the posts, with drafting help from a separate claude.ai chat that cannot read this repository. `docs/MANUSCRIPT_FORMAT.md` is the contract between the two. If the engine needs the format changed, propose the change to Nick. Do not change it on your own.

---

## What is already known

An earlier Claude Code session reported these. Verify them, then build on them.

- Repository `nccoston/nccoston`. The real board is in `victors-board/app`. It deploys from the branch `claude/boards2go-migration-m2tgaf`. `master` is stale.
- This project lives in the same repository as a sibling folder, and deploys as a second service in the existing `render.yaml` with its own `rootDir`.
- Timestamps are a plain text column.
- Search already matches on handle.
- Deletes are hard purges. There is no tombstone.
- Every static URL carries a boot stamp that is a current Unix time.

---

## Rules for the whole project

1. **Never touch the real board.** Change nothing under `victors-board/`. Do not alter the existing service's entry in `render.yaml`. Never read from or write to the live board's database.
2. **No real member data.** The copy must not contain the Victors database, user table, user exports, email lists, uploaded images, logs or `.env` files. If any came along, delete them from the copy and tell Nick.
3. **No real Victors handles in the fiction.** Not in fixtures, not in test data, not as cameos.
4. **You do not write the story.** Nick writes the posts. You may write fixtures and throwaway test data, clearly marked. Do not add, reword or "improve" anything under `story/manuscript/` unless Nick asks.
5. **Never invent a football fact.** No score, date, opponent, player, kickoff time or weather that is not in `docs/STORY_BIBLE.md` or supplied by Nick. If code or a fixture needs one, ask.
6. **Copy, then freeze.** This is a copy of the engine, not shared code. It should stop changing once it works. Do not add features the 2015 board lacked without asking.
7. **Leave no tells.** Nothing a visitor can reach may reveal the real build date or the tools used. Phase 5 lists the checks. Keep them in mind from the start.
8. **No stranger can ever write to this board.** No account can be created and no post can be made through the site, under any route.
9. **Stop at the end of every phase.** Report what you did, what you found, and what Nick has to decide. Wait for him.
10. **Never push or deploy without Nick's go-ahead in that session.** The deploy branch deploys on push. Never register a domain or create a hosted service yourself.
11. **The story files must stay private.** Confirm in Phase 0 that this repository is private. If it is public, stop: `docs/` and `story/` give the whole work away and cannot live here.

---

## Folder layout

The kit unzips to one folder at the repository root, next to `victors-board/`. The folder name `board-novel` is a working name and is never visible to visitors.

```
board-novel/
  BUILD.md                   this file
  CLAUDE.md                  standing rules for every session in this folder
  docs/STORY_BIBLE.md
  docs/MANUSCRIPT_FORMAT.md
  story/board.yaml           board identity and timeline settings
  story/cast.yaml            handles, active dates, voice rules
  story/manuscript/2015/     one file per thread (two fixtures to start)
  app/                       you create this in Phase 0
```

---

## Phase 0: Set up and orient

1. Confirm the repository is private. If it is not, stop and tell Nick.
2. Copy `victors-board/app` to `board-novel/app`. Leave out database files, exports, `.env` files, uploads and logs.
3. Read the copy and report:
   - Every route and feature, marked "existed on the 2015 board" or "added since".
   - Where board identity lives: title, header, rules, staff block, link bar, announcement line.
   - How a removed post should look. Deletes are hard purges today, so say what a tombstone needs.
   - Every source of a real date or tool name: the boot stamp on static URLs, the changelog, footer years, generator tags, HTML comments, default error pages, response headers.

Stop and report.

## Phase 1: Freeze it in 2015

- Strip everything that did not exist on the board in 2015. The earlier session listed: chat and voice, polls, the pod box, pick 'em, Story, Receipts, Stats, the changelog, the MCP server, the Ko-fi and Amazon wiring, the Impact tag, the countdown and the new sign. Remove anything else your Phase 0 survey marked "added since".
- Remove every Victors-specific name, link, staff entry and admin address.
- Move all board identity into `story/board.yaml`. Use the placeholders there until Nick supplies the real text.
- Add the header note about the board having moved to a new address. Its wording and date come from `board.yaml`.
- Change nothing else about the look.

Stop and report.

## Phase 2: Manuscript loader

Build two tools (names and locations should fit the project's conventions):

**Seed.** Reads `story/board.yaml`, `story/cast.yaml` and every file under `story/manuscript/`, then writes a fresh SQLite database from scratch.

- It never edits an existing database in place.
- It is deterministic. The same manuscript always produces the same content and the same post IDs.
- Users: one per handle in `cast.yaml`, with its registration date, a password hash that can never match, and no email address.
- Post IDs: assigned in timestamp order across the whole manuscript, starting at `id_start`. Posts with `state: deleted` use up an ID. `id_jumps` in `board.yaml` lets IDs skip ahead the way a real board's would after lost data.
- Timestamps: manuscript times are board local time in the zone given in `board.yaml`, to the minute. Convert correctly across daylight saving changes if the stored form needs it. Add seconds deterministically from a hash of the post so they do not all read `:00`. Store them in the text form the engine already uses.

**Tombstones.** Add a deleted flag to the copy's schema. A post with `state: deleted` renders the way Boards2Go showed a removed post. If you cannot establish how Boards2Go showed one, ask Nick. Do not guess.

**Lint.** Applies every rule in `docs/MANUSCRIPT_FORMAT.md`. Errors block the seed. Warnings print. A `--clues` option prints every post that carries a `clue:` tag, in date order.

**Tests.** The two fixture threads load and pass lint. For each lint rule, a deliberately broken copy in a temp directory fails.

Stop and report.

## Phase 3: Read-only

- The running app opens the database read-only (SQLite `mode=ro`), so no code path can write to it.
- Registration must look open and quietly go nowhere. Keep the page and its instructions as the 2015 board showed them, with `registration_contact` from `board.yaml`. Nothing a visitor submits creates an account.
- Login always answers with the original's wrong-password message.
- Posting and replying require login, as in the original.
- Remove admin and moderator routes. They return the same 404 as any unknown URL.
- Cap search query length.

**First milestone.** At the end of this phase the fixture week should render locally and look like the original board did. Show Nick screenshots of the front page and the game thread.

Stop and report.

## Phase 4: The reader's tools

- Search already matches on handle. Make sure the wording on the search page tells a visitor so, in words the 2015 board could have used.
- Generate about 20,000 throwaway posts in a temp directory (never under `story/`) and check the front page, thread view, pagination and search for correctness and speed. Add indexes as needed.

Stop and report.

## Phase 5: Tells audit

Write the results to `docs/TELLS_AUDIT.md`. Check by requesting the running site as a visitor would.

- **The boot stamp.** Static URLs must not carry a current Unix time. Use a fixed value or none.
- **The changelog.** Gone, along with any route or link to it.
- **Dates.** No year later than the board's `ends` date anywhere a visitor can reach, with one exception: the header note about the move, which carries the date in `board.yaml`.
- **Tool names.** No "Claude", "Anthropic", "Render", "Flask", "Werkzeug", no generator tags, no HTML comments, no source maps.
- **Response headers.** No framework banner, no `X-Powered-By`.
- **Error pages.** Custom 404 and 500 in the board's plain style.
- **Footer and copyright.** Fixed text that fits the story's period. Nothing computed from today's date.
- **No "now".** No relative times, no current date, no live user counts.
- **Reachability.** `story/`, `docs/`, `BUILD.md`, `CLAUDE.md`, the tools and `.git` must not be reachable over HTTP. Test each.
- **Staging.** When the `STAGING_PASSWORD` environment variable is set, the whole site sits behind a password and sends `noindex`. When it is unset, neither applies. Nick decides the launch setting.
- **Images.** List every image URL in the manuscript so Nick can confirm each host and file predates its post.
- **Favicon, page titles, meta tags.**

Stop and report.

## Phase 6: Deploy preparation

- Add a second service to the existing `render.yaml` with its own `rootDir`. Do not change the Victors service's entry.
- Give the service a neutral name. The `onrender.com` address is a tell, so the site is never shared at that address.
- The site gets its own domain from the first deploy. Nick registers it and attaches it. Until then, `STAGING_PASSWORD` stays set.
- Lint runs, then seed, before the app serves. Follow the pattern the existing service uses for when that happens.
- No persistent disk. The database is rebuilt each time.
- List the environment variables.

Do not push. Tell Nick what is ready and wait.

## Phase 7: Reveal clock (built November 28, 2026, at Nick's request)

For a live premiere, one filter under an environment variable hides posts whose time has not yet passed. It applies everywhere a post can surface: the front page and its page count, thread views, the message page itself (a hidden post is a 404), and search. With the variable unset, everything shows.

- `REVEAL_SCHEDULE` names a YAML file of knots, each a real UTC instant and the board's clock at that instant. `app/reveal.py` reads it; between knots the fiction clock runs at a constant rate, before the first knot the board is empty, after the last it holds. `story/reveal.yaml` is the draft schedule and documents the format.
- `notice` in the schedule replaces the header note while the restore runs, `notice_after` once it is done. Nick writes both.
- `python3 tools/reveal_check.py` prints what the board shows at every knot and in between; `--at` checks one instant. `tests/reveal_test.py` covers the filter.
- The tells audit's "nothing computed from today" rule bends only here, and only while the variable is set.

---

## Decisions Nick owes at each phase

- **Before Phase 1:** the board's name, header text, rules and staff block. The date of the move and the wording of the header note.
- **Phase 2:** exact edges of the lost range, and how far post IDs jump across it. How Boards2Go showed a removed post.
- **Phase 3:** what the registration contact address is, and whether it exists.
- **Phase 5:** indexing at launch.
- **Phase 6:** the domain.
