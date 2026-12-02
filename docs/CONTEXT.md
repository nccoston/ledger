# Board Novel: full context

A handoff for anyone, Nick or a future session, picking this up cold. State as of
December 2, 2026, main at `cfc0f9e`. Where this disagrees with a file it names,
the file wins; where it disagrees with Nick, Nick wins.

## What this is

A work of horror fiction presented as the archive of a dead Michigan football
message board, built to pass as real. Forty people leave a bigger board in
January 2015 and found "Conquering Heroes". Nine seasons later one regular is
left. The horror is human and nobody on the board ever names it: a warm local
poster called FaceValue, twenty minutes from the stadium, sells tickets at face,
stores the tailgate gear, and offers his spare room. Everyone who vanishes dealt
with him offline first. The last thread on the board is the last regular, blue71,
celebrating the 2024 national title alone, and FaceValue's reply inviting him up
for a game next fall. A newcomer reads that as kindness. Someone who has read the
archive reads it as the threat. The book is that one post, read twice.

Inspirations: House of Leaves and MyHouse.wad. There is no narrator. Every word
is a post, a subject line, a handle or a timestamp.

The engine is a frozen read-only copy of the Victors board code as it was in
2015, deployed under its own name and domain. Nothing a stranger does can
create an account or post.

## Standing rules (CLAUDE.md, in force every session)

- Change nothing under `victors-board/`. Never read from or write to the live
  board's database. Nick allowed aggregate and style reads through the live
  board's public MCP for voice calibration; nothing from it is stored here.
- No real member data in this folder. No real Victors handles in fiction,
  fixtures or tests. All invented handles are pending Nick's check against the
  real roster.
- Never invent a football fact. Scores, dates, opponents, kickoff times, TV,
  attendance and plays come from `docs/STORY_BIBLE.md`, `story/schedule.yaml`,
  `story/plays.yaml`, or Nick. Nothing else about games is known.
- Frozen 2015 engine. No features without asking. (Nick has asked for, and
  got, three engine-level things: search that still finds removed posts, the
  reveal clock, and nothing else. Orphans needed no engine change.)
- Nothing a visitor can reach may reveal the real build date or the tools.
  `story/`, `docs/`, `BUILD.md`, `CLAUDE.md`, `tools/`, `tests/` are never
  served; `tests/tells_test.py` checks.
- `docs/MANUSCRIPT_FORMAT.md` is the contract with the people writing posts.
  Propose changes to Nick; do not change it alone. (Nick approved `state:
  orphan`, `swap_id` and `seconds` on November 28, 2026.)
- Run lint before seed. Lint errors block the build; `start.sh` does both.
- Never push or deploy without Nick's go-ahead in the current session. Nick
  gave a rolling go-ahead on November 28 ("I'll keep pushing as I go unless you
  tell me to stop"); confirm it still stands in a new session. `main` deploys
  on push.
- Never register a domain. Never share the `onrender.com` address.

## Where things are

| Path | What |
| --- | --- |
| `app/` | The engine. `app.py` routes, `reveal.py` the restore clock, `story.py` reads board.yaml, `postmarkup.py` renders bodies, `schema.sql`, `templates/`, `static/style.css`. |
| `story/board.yaml` | Name, header, rules, staff block, timezone, founded/ends, `lost_range`, `id_start`, `id_jumps`, `moved_on`, `moved_note`, `registration_contact`, footer. |
| `story/cast.yaml` | Every handle: `registered`, `last_post`, voice rules, `seconds`, notes. 11 plot handles, 25 background. |
| `story/manuscript/<year>/*.txt` | The posts. One file per thread. 294 files, 1,471 posts. |
| `story/schedule.yaml`, `docs/SCHEDULE.md` | 117 games 2015 to the January 2024 title, from ESPN's public data. |
| `story/plays.yaml` | Scoring plays, drives, team stats for every played game. |
| `story/reveal.yaml` | Draft schedule for the live premiere. Inert unless the env var is set. |
| `tools/lint.py` | Checks the manuscript. `--clues` prints the continuity ledger. `--images` lists image URLs. |
| `tools/seed.py` | Builds the database from the manuscript. Deterministic. |
| `tools/skeleton.py` | Writes one pregame stub per game from the schedule. Never overwrites. |
| `tools/reveal_check.py` | Prints what the board shows at each knot of a reveal schedule. |
| `tools/manuscript.py` | Shared parser, `id_jumps`, `lost_gap`. |
| `tests/` | `manuscript_test.py`, `tells_test.py`, `readonly_test.py`, `load_test.py`, `reveal_test.py`. Standalone scripts, each prints ALL PASS. |
| `docs/STORY_BIBLE.md` | Premise, rules, cast, timeline, the archive's devices. Snapshot of Nick's doc; the doc wins. |
| `docs/MANUSCRIPT_FORMAT.md` | The file format and lint rules. The contract. |
| `docs/VOICE.md` | How the real board posts, measured from 6,200 posts. The standard for polish. |
| `docs/TELLS_AUDIT.md` | Every check that the site passes as a 2015 board, and the deliberate wrongnesses. |
| `docs/DEPLOY.md` | Render and Cloudflare setup, environment variables, how to check a deploy. |
| `BUILD.md` | The phased build plan, all seven phases done. |

Run everything with the project's Python (a venv with Flask, PyYAML, gunicorn;
`app/requirements.txt`):

```
python3 tools/lint.py
python3 tools/seed.py --out /tmp/x/board.db
python3 tests/manuscript_test.py && python3 tests/tells_test.py && python3 tests/readonly_test.py && python3 tests/reveal_test.py
python3 tools/lint.py --clues
python3 tools/reveal_check.py
```

## Where it runs

- Render web service `ledger` (Docker, starter plan, auto-deploy from `main`),
  same region as the Victors service. The container lints, seeds and serves on
  every boot; no persistent disk. The assigned Render address is recorded in
  `docs/DEPLOY.md` and is never shared.
- Domain `conquering-heroes.com`, registered November 27, 2026, on Cloudflare.
  CNAME flattening to the Render address. SSL mode is Full; Full (strict) is a
  launch step. A Response Header Transform Rule removes `x-render-origin-server`
  and `rndr-id` (deployed and verified). Nick deleted a Cloudflare Worker that
  was in the way.
- `STAGING_PASSWORD` is set on the service: every page answers 401 without
  Basic auth (any username), carries `X-Robots-Tag: noindex, nofollow`, and
  `robots.txt` disallows everything. The password is in Render's dashboard,
  not in this folder. Unset it to launch.
- `REVEAL_SCHEDULE` is not set. Set it to `/srv/story/reveal.yaml` for the
  live premiere.
- Verified from outside after every deploy: Render's rollover briefly serves
  both the old and new container, so a check that fails right after "live" is
  usually the old one answering. Wait a minute and check again.

## The story, year by year

The archive is islands, not full density: dense around the key events, stubs
and small connective threads between. Nick chose islands so readers wouldn't
drown or miss the point.

**2015.** Founding day January 10 (`2015-01-10-were-up.txt`): FaceValue offers
the spare room in the fourth post and offers to pay the host bill; Hoov
refuses ("My board, my bill. You do the tent"). DieHardDan68's introduction,
answered by Peg. Season stubs. The dense island is Michigan State week, October
10 to 25: southquad04 flies in from Chicago, stays in the spare room, posts
"ok. walking over*" after the punt-return loss, flies home, and on October 21
posts "Stepping away for a while" in full capitalized sentences, the only post
he ever capitalized (clue). Commish asks if he's alive in Ohio State week; no
reply. Thanksgiving at FaceValue's house. Christmas.

**2016 and 2017, the lost years.** Blamed on a server move; "FaceValue gave up
his Christmas week to help me move what we had." Only five orphan posts
survive (see below).

**2018.** New Year's Day: "We're back. Two years are gone." Peg asks if anyone
hears from southquad04; FaceValue: "He texted me a while back." fortwhispers
leaves for a pay site in September. LongHaulBlue (Mike, a trucker) comes up for
the Wisconsin night game October 13, his first time meeting any of them, stays
in the room, is dropped at his truck in Dundee October 14, posts "Heading out."
November 6: "This is Denise, Mike's wife. Has anyone heard from him?" from his
account (clue). Truck found in Nebraska, phone and wallet in the cab. FaceValue
organizes the search, drives US-23 to the Ohio line, prints flyers with
TailgateTom, is thanked as "the best of them." Denise stops posting November
12. Christmas cards for her go through FaceValue's mailbox. Steve posts "five
weeks, nothing"; no reply.

**2019.** FaceValue cleans the spare room in March and finds a Bears glove
under the bed; nobody says Chicago. Peg's 72nd birthday. FireEveryone, the doom
poster, demands FaceValue's extra Ohio State ticket for the fifth year, is
refused, and posts "face value tickets. who gets them. a list" (October 22):
southquad04 2015, Mike 2018, Tampa every year, all stayed at the house. Banned
the same day. The board reads it as sour grapes. Notre Dame night game island.
TampaWolverine flies in for Ohio State as every year since 2015, same hotel,
FaceValue's extra at face; flies home December 1; December 10 FaceValue posts
"Bad news about TampaWolverine", his heart, family asked for privacy, and
nobody checks. Stories thread.

**2020.** No fly-ins, no tailgate, nobody disappears. Hoov keeps the board open
in March; FaceValue runs groceries. Six games, driveway watch parties at
FaceValue's with heaters and chairs six feet apart. December 20: "I'm done
running it." Hoov burns out and hands the hosting bill to FaceValue, who "asked
for nothing" and wants the board kept exactly as it is "for the people who
aren't here anymore." Peg and Commish take registrations.

**2021.** Peg approves an account because FaceValue sent him; it never posts.
Commish moves to Denver in June, pick'em runs from altitude. September 4, the
lot is back; TampaWolverine's account posts once, "Keep the chair warm. Back in
November. Be well.", deleted in minutes, but Peg had quoted it (clue; the
removed words are still in the search index). Commish flies in for The Game,
stays in the room, sits in Tampa's chair in the lot, is in the game threads,
and is not in the victory thread (42-27, the snow game). FaceValue: "He's on
the field." Next morning: "He was still hoarse... six o'clock flight to
Denver." Commish never posts again; FaceValue reports texts from him for a
year. A2transplant registers December 1, vouched by FaceValue, approved by
Peg: "Long time lurker, first post. The banner on the blue tent", asks who the
names are. Nine posts in total (the manuscript has ten; see open items).

**2022.** blue71's 76th birthday, the pharmacy the only call. FaceValue "heard
from Commish" in April, the last anyone does. Two empty chairs at the end of
the row. PortaJohnPaul, the bathroom humorist who stood for seven years and
never sat, is struck by a train walking the tracks to his car after the
Michigan State night game October 29; FaceValue offered the ride, was the last
call on his phone, dealt with the police, the sister and the paper. Remains
along a quarter mile of track, closed casket. His name goes inside a porta john
door in Sharpie because the banner is for chairs. Peg leaves the game early in
the fourth, first time anyone remembers. Two in a row over Ohio State.

**2023.** Peg dies in her sleep March 12, 75, the heart thing she told nobody
about; invented obituary pasted by TailgateTom; service in Dexter. blue71 buys
gloves in Arizona in April. FaceValue paints the spare room the same blue for a
November nobody is flying in for. Three chairs, Peg's name on the banner.
A2transplant sees Commish's name on the banner: "Did something happen? I
thought he just moved." FaceValue: "Nothing happened." Three in a row, Big Ten
title. Most of the board is a text chain now; blue71 is "a board person."

**2024.** Rose Bowl. January 8 title night: blue71 alone, FaceValue's
invitation. January 24 Harbaugh leaves for the Chargers: nothing. The board
ends.

## The horror layer

The posts never get darker; the reader does. The archive is read newest
first, and the warmest posts are reached last, knowing. The devices, all
documented in `docs/TELLS_AUDIT.md` and every one with a `clue` in
`lint --clues` (16 clues as of this writing):

- **Search finds removed posts.** The 2015 engine never purged its index. A
  search matches a removed post's words and lists it as `[removed by
  moderator]`; the words never render. "be well" returns TampaWolverine in
  2021. "cut him" returns FireEveryone's pulled post from the night of the 2015
  State game.
- **The gap.** `id_jumps` set 60,000 numbers aside over the lost years. 2015
  runs 1 to 423, 2018 starts at 60,424, the board ends at 61,422. HooverSt's
  New Year's 2018 post warns the numbers will look strange.
- **Orphans.** Five posts dated inside the lost years survive with no thread
  (`state: orphan`), numbered inside the gap by date, their thread and parent
  numbers pointing at posts that don't exist. Reachable only by number or
  search; the engine serves exactly the page a one-post thread gets. southquad04
  "ok. walking over*" September 24, 2016, eleven months after the goodbye, the
  same words as the night of the State game, in his real lowercase voice. Half
  a pick'em table with ypsi_ed in second, a name on no other post. Peg: "Fire,
  enough. He was next to me in the lot from ten till kickoff and he drove two
  people home after." Hoov: "Took it down. We don't post where a man lives."
  FaceValue at 2:12 a.m.: "House is quiet now", a phone left in the couch that
  is never claimed.
- **FaceValue's clocks.** Every timestamp of his reads :17 seconds, nine years
  running (`seconds: 17` in cast.yaml).
- **Numbers that run backward.** Six of his replies hold the number one below
  the post they answer (`swap_id`): post 1 of the board is his, the founder's
  is 2; the last reply on the board, the invitation, is numbered before blue71's
  post it answers; the dispatcher call in Denise's thread; Tampa's ticket held
  before it's asked for; "He texted me Tuesday" about Commish; "I'll be at
  arrivals" before the flight is booked.
- **Under the floor.** His account's registration date in the database is
  January 9, 2015, the day before the board existed. Nothing renders user
  dates.
- **Connective tissue.** Twenty-seven small threads between islands where
  nothing happens and someone is missing: no-reply roots, pick'em sign-ups
  whose counts fall (31, 24, 26, 19, 21, 17, 14), the room made up for nobody,
  a row on the pick'em sheet kept for a dead man and then for two.
- **The tender objects.** The chairs (one, two, three), the banner, Peg's
  gloves on blue71's shelf, the lost-and-found box, Paul's hat left in the
  tent, the Sharpie name inside the porta john door.
- **The frame.** The staff block names an admin who left in 2020, a moderator
  who is dead and one who is gone. Left stale on purpose. The registration page
  is the one working form on the site and the one door that can reach the
  reader. Not yet decided.

Measured: FaceValue is 4% of posts in 2015, 8% in 2018 to 2020, a fifth in
2021, a third in 2022, and opens 19 of 23 threads in 2022 and 18 of 23 in
2023. That gradient is deliberate; keep it rising.

## The cast and what the manuscript has fixed about them

Plot handles: FaceValue, blue71, southquad04, LongHaulBlue (Mike, wife
Denise), TampaWolverine, Commish (44 in 2021, Denver from June 2021),
A2transplant, HooverSt, Section23Peg, fortwhispers, FireEveryone. Background:
GoBlueGary (GBG), BigHouseBill (section 23, no missed home game since 1989),
maizeandblue_mel (chili), UpNorthBlue, TheRealA2 (townie), DieHardDan68,
OldSchoolMichigan, HarbaughHeir, RecruitingRandy, StatsSteve (runs pick'em from
2022), CoachKnowsBetter, ThirdAndLongBlue, WolverineInOhio, Sparty_Hater,
BlueInTexas, WestCoastWolverine, nightshift_nurse, DetroitDavey, BlueCollarBlue,
ProfEmeritus, TicketStubTim, TailgateTom (FaceValue's lot neighbor), FreshmanDad,
LurkerLou (one post a season, 2015, 2018, 2019 only), PortaJohnPaul (Milan,
surname Veenstra in the news story). One name in text only: ypsi_ed.

Pinned facts to keep straight: Peg born May 14, 1947 (67 at founding, 72 in
2019, 75 at death March 12, 2023), nephew in Dexter has her seats. blue71 born
January 5, 1946 (76 in 2022, 78 on title night), Arizona, never came to the
tent. DieHardDan68 class of 1968, born between October 20, 1945 and March 14,
1946 (74 in 2020, 76 in October 2022, 77 in March 2023). Mike parks in Dundee;
2018 was his only visit. Tampa flew in every November 2015 to 2019, same hotel
downtown, section 12 for the 2015 game. FaceValue's house: twenty minutes from
the stadium, spare room with its own bathroom, blue tent by the light pole,
two propane tanks, a lost-and-found box in the garage, the room "nobody's used
since 2019" by May 2021 and painted the same blue in July 2023. Pick'em entries
by year: 31, (lost), (lost), 24, 26, 19, 21, 17, 14. Chairs at the end of the
row: two in 2022 (Tampa, Commish), three in 2023 (plus Peg). Paul has no chair.

## Mechanics

- **Format.** `=== post`, headers `key: value`, `---`, body. Keys: handle,
  time (board local, to the minute), subject, label, reply_to, image, state
  (`deleted` or `orphan`), clue, note, sloppy, board, swap_id. Subject-only
  posts end in `*` (77% of real posts). `(m)` means more inside. See the
  format doc for the eleven lint rules.
- **Seed.** IDs in timestamp order across the manuscript from `id_start`,
  skipping at each `id_jump`; seconds from a hash per post unless the handle
  pins them; orphans placed in the gap by date; swaps applied last. Same
  manuscript, same database, every time.
- **Voice.** `docs/VOICE.md`: the subject is the post, deadpan beats loud, no
  scoreboard posts, half the posts are roots, replies read like mid-
  conversation, typing habits left in, catchphrases are the tell. Every
  island has been polished against it once.
- **Reveal clock.** `REVEAL_SCHEDULE` names a YAML of knots (real UTC instant,
  board clock at that instant). Before the first knot the board is empty with
  the notice up; between knots the clock runs at a constant rate; after the
  last it holds. Hidden posts are 404s, off the front page, out of search. The
  draft runs fifteen Saturdays from September 4 to December 11, 2027, with the
  lost years taking one week and the invitation restored last.

## Decisions Nick has made

- Board name "Conquering Heroes". Header, rules and staff block text approved.
- No header note about the move: the board is simply there, old, stumbled
  upon. (`moved_note` blank, `moved_on` 2026-11-27.) The reveal schedule's
  `notice` can carry a restore notice during a live run; Nick writes it.
- Islands, not full density. Many small threads, not long game threads.
- Profanity allowed, "a lot of it" (the real board runs 11%).
- Keep FaceValue's signoff "Go Blue, be well." as the one deliberate tic.
- Peg's obituary and the Veenstra news story are invented and said so in
  comments.
- Orphans, `id_jumps` of 40,000 + 20,000, swapped numbers, and :17 seconds all
  approved November 28, 2026.
- Plan of record for release: finish the archive; run the restore quietly
  (the Wayback Machine is the record); plant two or three links at the Denise
  beat, not the start; then the walkthrough video essay, which is where the
  audience is.

## Open

- **Registration.** `registration_contact` is PLACEHOLDER. Whether the
  address exists, who it is, and what answers. Matters most during a live run.
  Nick said: "then we'll talk registration."
- **A2transplant count.** Ten posts in the manuscript against the stated nine
  (cast.yaml and his last post). Nick's to trim or re-count.
- **Roster check.** All invented handles, plus ypsi_ed, PortaJohnPaul and the
  surname Veenstra, against the real Victors roster. Nick's.
- **Launch steps.** Cloudflare SSL to Full (strict); turn off the Render
  subdomain; set `registration_contact`; a stranger's read-through, front page
  down, marking where the dread stalls; unset `STAGING_PASSWORD`.
- **From the tells audit.** Favicon (none now), footer (blank), whether to
  rename CSS class names that match the public engine.
- **Still possible, not asked for.** A warmth pass so 2015 is unmistakably the
  happiest year; a stranger's read; the restore notice text.

## How a session should start

Read `CLAUDE.md`, this file, then the bible and the format doc. Run lint and
the tests. Check `git log` against the state line at the top of this file. Ask
Nick whether the rolling go-ahead to push still stands. Never read the live
board's database.
