# Board Novel: standing rules

These rules apply to every session that works in this folder.

This folder is a work of fiction presented as the archive of a dead Michigan football fan message board. It must pass as real. Full context is in `docs/STORY_BIBLE.md`. Build instructions are in `BUILD.md`.

- Change nothing under `victors-board/`, and do not alter the Victors service's entry in `render.yaml`. Never read from or write to the live board's database.
- No real member data in this folder. No copied database, user table, exports, email lists, uploads, logs or `.env` files.
- No real Victors handles in the fiction, in fixtures or in test data.
- Do not write, reword or add story posts under `story/manuscript/` unless Nick asks. Fixtures and throwaway test data are fine when clearly marked.
- `docs/MANUSCRIPT_FORMAT.md` is the contract with the people writing the posts. Propose changes to Nick. Do not change it on your own.
- Never invent a football fact. Scores, dates, opponents, players, kickoff times and weather come from `docs/STORY_BIBLE.md` or from Nick.
- This is a frozen copy of the engine as it was in 2015. Do not add features without asking.
- No stranger can ever create an account or post through the site.
- Nothing a visitor can reach may reveal the real build date or the tools used. The one exception is the dated header note about the move.
- `story/`, `docs/`, `BUILD.md` and this file must never be reachable over HTTP.
- Run lint before seed. Lint errors block the build.
- Never push or deploy without Nick's go-ahead in the current session. The deploy branch deploys on push.
