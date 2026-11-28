# Deploying

The repository is its own Render Blueprint. Nothing is shared with the real
board's repository or service.

## What a deploy does

1. Render builds the image from `Dockerfile` at the repository root. Only
   `app/`, `story/` and `tools/` go in; `.dockerignore` keeps the docs,
   build notes, tests and git history out of the image.
2. The container runs `start.sh`: `tools/lint.py`, then `tools/seed.py`,
   then gunicorn. A lint error or a seed failure exits before anything
   serves, and Render keeps the previous deploy live.
3. The database is written fresh inside the container on every start. There
   is no persistent disk and nothing to back up: the manuscript in git is
   the source of truth.

## Setting it up (once)

1. In Render: New, Blueprint, pick the `ledger` repository, branch `main`.
   Render reads `render.yaml` and creates one web service named `ledger`.
2. It will ask for `STAGING_PASSWORD`, because the blueprint marks it
   `sync: false`. Set it. The whole site then sits behind that password and
   tells search engines to stay out.
3. Wait for the first deploy. Render assigns the service address; the bare
   `ledger` subdomain was taken, so ours is `ledger-1j1i.onrender.com`.
   Never share it; it is a tell.
4. Register the real domain and attach it under the service's Settings,
   Custom Domains, the same way the real board's was attached. Put the
   domain on Cloudflare (proxied, orange cloud) and add a Response Header
   Transform Rule: Rules, Transform Rules, Modify Response Header, applying
   to all incoming requests, with three "Remove" actions for
   `x-render-origin-server`, `rndr-id` and `via`. Check with
   `curl -I https://DOMAIN/` that none of the three remain.
5. Set `moved_on` in `story/board.yaml` to the domain's real registration
   date and write the `moved_note`.
6. At launch, unset `STAGING_PASSWORD` (or keep it until the premiere).

## Environment variables

| Name | Set by | Purpose |
| --- | --- | --- |
| `SECRET_KEY` | the blueprint, generated | signs the session cookie that carries flash messages |
| `DATA_DIR` | the blueprint, `/srv/data` | where the seed writes the database inside the container |
| `STAGING_PASSWORD` | you, in the dashboard | password on the whole site plus noindex; unset for launch |
| `STORY_DIR` | not needed | the app and tools find `story/` beside `app/`; set only to point elsewhere |
| `REVEAL_SCHEDULE` | you, in the dashboard, for the live premiere only | path to the restore schedule inside the container, `/srv/story/reveal.yaml`; the board then shows only posts whose time has passed on that clock. Unset for the archive. Check a plan first with `python3 tools/reveal_check.py`. |

Every push to `main` deploys. The branch deploys on push, so nothing is
pushed without a go-ahead.

## Checking a deploy from outside

With the staging password: `curl -u anyone:PASSWORD -I https://ADDRESS/`
should answer 200 with `x-robots-tag: noindex, nofollow` and no `server:
gunicorn`. Without the password it answers 401.
