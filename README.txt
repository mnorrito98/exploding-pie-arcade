EXPLODING PIE STUDIOS / PIE ARCADE V02 — AUTOMATIC CABINETS

V01's original artwork, CSS, and existing themed cabinets are preserved.
Open index.html to preview the initial five-game snapshot, including
Pick It Up From Here. Its cover is served from itch.io and requires internet.
If a cover cannot load, the studio logo is used instead.

HOW THE AUTOMATION WORKS
1. Publish a game and make it visible on your public itch.io studio profile.
2. The sync script reads the public profile, extracts title, cover, tagline,
   genre, project link and browser-play indicator, and removes duplicates.
3. A generated catalog feeds the existing arcade cabinet renderer. New
   cabinets get a deterministic accent palette and are appended after the
   existing four custom machines. Unlisted or removed projects disappear
   after a successful sync if they are no longer on the public profile.
4. Old hand-designed machines retain their supplied artwork, text, color
   schemes and manual embed settings. No game upload or code change needed.

LOCAL REFRESH (requires Python 3 and internet)
Open Terminal, cd to this folder, and run:
    python3 tools/sync_itch.py
Then refresh index.html in your browser.
Read-only public profile sync. No itch.io login, API key or game upload.
The generated itch-catalog.js is replaced atomically only on success.

OPTIONAL AUTOMATIC HOSTING (GitHub Pages)
1. Create a GitHub repository (public for free Pages on GitHub Free).
2. Upload the CONTENTS of this folder to its main branch, including the
   hidden .github folder. A Git client is easiest; Finder hides dot folders.
3. In repository Settings > Pages > Build and deployment choose GitHub Actions.
4. In Actions choose Sync and deploy arcade > Run workflow. After a
   successful run, Settings > Pages shows the deployed site URL.
5. The included workflow checks itch.io twice per hour, at :17 and :47 UTC,
   generates the catalog, and deploys the static website. Timing is best
   effort; GitHub may delay or disable inactive scheduled workflows.
6. After testing the generated site, configure explodingpiestudios.com as
   the custom domain in Pages and add the DNS records GitHub specifies at
   your domain registrar. Enforce HTTPS once available; redirect .net via
   your registrar or another redirect service. No DNS changes were made.

If you already have another web host, schedule the Python script there
(e.g. every 30 minutes via cron) and serve the updated catalog alongside
the original site files. The GitHub workflow is optional, not a dependency.
A blocked or unrecognized profile prevents deployment; the prior successful
site stays online. The parser relies on itch.io's public HTML layout, which
could change. It does not discover drafts, hidden projects, or projects not
shown on the profile. This is a read-only, low-frequency sync.

GAMEPLAY
New cabinets use the discovered itch.io game URL. Browser titles link to
the browser version, download-only titles link to the project page.
The playable iframe still requires an official embed URL; it is NOT
automatically obtained from the profile. To override an auto-discovered
title, copy its full generated record into games.js, customize it, and
set embed to its official playable iframe src. Use the same project URL.
Do not edit the generated catalog directly. In-arcade player behavior
remains the same as V01.

VALIDATION
    python3 -m unittest discover -s tests
    node tests/test_catalog.js
Parser tests use representative HTML fixtures, not a live profile fetch.
The initial snapshot was checked against the public profile available
on Dec 18, 2026; live sync and GitHub Pages deployment must be verified
once internet-enabled hosting is configured.
