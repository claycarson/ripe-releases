# Session Notes — 2026-12-03

## What's done

- **Releases from `e815918`** (Ripe HEAD at 15:35 on 12-03, 40 commits past the 12-02 build):
  - Mac `20261203.2018` published by `ripe/scripts/mac-release.sh publish`: app + DMG notarized (Accepted),
    GitHub release in this repo, builds.json/index.html/appcast.xml rebuilt, Sparkle offers it to 12-02 installs.
  - iOS `20261203.2020` uploaded by `ripe/scripts/testflight.sh` and live for the internal group "Ripe Testers".
    The script printed `testflight: couldn't set What to Test`, so that field is blank in App Store Connect.
- **Download page is now two columns** (`render.py` → `index.html`): Mac on the left (3fr), "Ripe for iPhone & iPad"
  on the right (2fr). Below `md` the iPhone column comes first (`order-first md:order-none`). The iPhone column is
  four numbered steps: 1 Get TestFlight (Apple's official App Store badge, `badges/app-store-{black,white}.svg`
  from toolbox.marketingtools.apple.com, swapped with `dark:hidden` / `hidden dark:block`, links to
  apps.apple.com/app/testflight/id899247664), 2 Ask to join (password → email + optional name form),
  3 Accept the App Store Connect team invite, 4 Install from the TestFlight email. `<title>` is "Ripe Test Builds".
  Checked in Playwright WebKit at 1280 and 390 wide, light and dark: no page errors, no horizontal scroll.
- **ripe-join service** (`deploy/`), live at https://ripe.clay.lol on the droplet (`ssh ocean`):
  - `deploy/join.py`, stdlib Python on 127.0.0.1:8798 as `ripe-join.service` (DynamicUser, StateDirectory
    `ripe-join`). `POST /check {password}` → 200/403; `POST /join {password,email,name}` → appends to
    `/var/lib/ripe-join/requests.jsonl` (deduped by email, case-insensitive) and opens a GitHub issue if a token is
    set; `GET /feed/<RIPE_JOIN_FEED_TOKEN>` → Atom feed of the last 50 requests. CORS allows
    https://claycarson.github.io plus 127.0.0.1:8000/localhost:8000 for local previews. 8 wrong passwords per IP per
    hour → 429; nginx adds `limit_req` 10r/m burst 5. `/` redirects to the Pages site.
  - Secrets in `/etc/ripe-join.env` (mode 600, never in this public repo): `RIPE_JOIN_PASSWORD_SHA256`,
    `RIPE_JOIN_FEED_TOKEN`, `RIPE_JOIN_GITHUB_REPO=claycarson/ripe-requests`. Password IS set (verified: a wrong one
    gets 403, not 503). The feed URL is in Clay's chat. Recover it with
    `ssh ocean 'grep FEED_TOKEN /etc/ripe-join.env'`.
  - `deploy/deploy.sh` installs/updates (scp join.py + unit; first run also writes nginx site + certbot). Re-runnable;
    never overwrites the env file. `deploy/set-password.sh` hashes locally and sends only the sha256.
- **Private repo `claycarson/ripe-requests`** created for the request issues (empty).

## What's next

1. **GitHub token** (waiting on Clay): fine-grained PAT, only `claycarson/ripe-requests`, Issues read+write. Add
   `RIPE_JOIN_GITHUB_TOKEN=<token>` to `/etc/ripe-join.env`, then `systemctl restart ripe-join`. Test with a
   real `/join` and close the test issue. Until then requests only reach the feed.
2. Clay adds the feed URL to Miniflux (rss.clay.lol, same droplet).
3. Fill in "What to Test" for iOS 20261203.2020 by hand. Optionally fix why `testflight.sh` can't set it
   (that script lives in the ripe repo).
4. Offered, not decided: drop `SESSION-NOTES:` / `Session notes:` commits from release notes. Both
   `mac-release.sh` and `testflight.sh` build notes from commit subjects, and 2 of 15 lines in 20261203.2018 are
   session-notes commits.
5. Offered, not decided: have `testflight.sh` record the iOS build so the iPhone column can show "Latest build".

## Current blockers

- GitHub issue pings need the PAT above. Only Clay can create it (the GitHub web UI is the only place to make
  fine-grained PATs).

## Files modified

- `/Users/claycarson/Documents/Repositories/ripe-releases/render.py`: two-column `page()`, plus new `step()`,
  `ios_steps()`, `ios_card()`, `ios_script()`, `JOIN`, `TESTFLIGHT`
- `/Users/claycarson/Documents/Repositories/ripe-releases/head.html`: title and description
- `/Users/claycarson/Documents/Repositories/ripe-releases/index.html`: regenerated
- `/Users/claycarson/Documents/Repositories/ripe-releases/badges/app-store-black.svg`, `app-store-white.svg`: new
- `/Users/claycarson/Documents/Repositories/ripe-releases/deploy/`: `join.py`, `ripe-join.service`,
  `nginx-ripe.clay.lol.conf`, `deploy.sh`, `set-password.sh` (all new)
- Droplet: `/opt/ripe-join/join.py`, `/etc/systemd/system/ripe-join.service`, `/etc/ripe-join.env`,
  `/etc/nginx/sites-{available,enabled}/ripe.clay.lol` (certbot added the 443 block)
- Commits: 2a1f224, 8cb98c9, 13604be (plus the release commit c14a342 from mac-release.sh)

## Key decisions made

- **Server-side password, not client-side.** This repo is public and Pages is static, so a password in the page is
  readable by anyone. The droplet keeps only the sha256.
- **Ping only, not auto-add** (Clay's choice). Testers stay **internal** ("Ripe Testers"): builds are flagged
  internal-only, and external Beta App Review would likely reject Ripe for dlopen'd private ReminderKit
  (guideline 2.5.1, ripe ADR 0002) and the Things copy (4.1, ADR 0005). See ripe
  `docs/adr/0003-personal-use-sideloaded.md`. So each request means a Users and Access invite (minimal role,
  Ripe only), then adding them to Ripe Testers. 100-seat cap.
- **No automated team invites.** The App Store Connect API can send them, but it needs an Admin key. An Admin key on
  a public-facing droplet isn't worth it for a handful of friends; the existing key is App Manager.
- **Ping = GitHub issue + own Atom feed.** Clay picked GitHub issues and wanted RSS. GitHub has no issue feeds and
  no feeds for private repos at all, so `join.py` serves its own feed for Miniflux. ntfy and email were offered and
  not chosen (Fastmail DNS is still on hold).
- **iPhone column first on phones**, because less tech-savvy iPhone visitors shouldn't have to scroll past the Mac
  build notes.
