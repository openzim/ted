# ted2zim 4.0 — decisions log

One entry per judgment call, newest last. Format: what was decided, why, and
what was rejected.

## D1 — Work is isolated on a long-lived `v4` branch

`main` stays releasable for 3.3.x patches. Work packages are merged into `v4`
through PRs with merge commits, so the history stays bisectable; the
maintainer reviews a single `v4 -> main` PR. Rejected: PRs straight into
`main` (about a dozen PRs each changing most of the repository, none
reviewable on its own, and `main` unreleasable in between).

## D2 — CLI stays compatible

`ted2zim` and `ted2zim-multi` keep their flags and semantics, because about
360 Zimfarm recipes call them. New behaviour comes with new flags; a flag is
only removed if it has become meaningless, and then it is kept as a
deprecated no-op for the 4.x series. Rejected: a clean-slate CLI.

## D3 — #200 is out of scope

Decided with the maintainer: it needs investigation that is independent of the
architecture change. #117 was first left out on the same ground, then brought
back in scope, see D6.

## D4 — Layout and tooling follow openzim/papers, not openzim/youtube

`scraper/` + `ui/` + `locales/`, npm with a committed `package-lock.json`,
Node 26, UI built into `scraper/src/ted2zim/zimui`, Vuetify 4, vue-i18n with
nested JSON messages. Where papers and youtube differ (`ui/` vs `zimui/`, npm
vs yarn, vitest vs cypress), papers wins because it is the reference the
maintainer named as "modern". youtube stays the reference for the video player
only.

## D5 — Reference selection for live tests: 5 talks, about 42 minutes

`ideas studio` (1 talk, 4 min, no subtitles), `drawing` (2 talks, 15 min, 10
languages each), `public service` (1 talk, 9 min), `hinduism` (1 talk, 14 min,
29 languages). Each talk carries 6 to 9 topics, so the topics index holds
about thirty topics. The first pick (`soccer`, `hinduism`, `veganism`,
`drawing`, `esports`, `judaism`) was 12 talks but 4.4 hours of video to
re-encode, because a few of those talks are hour-long; counting talks is not
enough, the total duration is what makes a run slow.

## D6 — HLS download (#117) comes back in scope

The maintainer asked to keep #117 aside. The baseline run of 3.3.0 on the
reference selection showed it cannot be: 1 talk out of 5 was downloaded.
Among the fourteen talks probed (those of the small topics considered for
the reference selection), every one published after January 2026 has an empty
`resources.h264` list and only an HLS stream, and one of the remaining MP4
links answers 403. The scraper then falls back on YouTube, which refuses it
("Sign in to confirm you're not a bot", or private video). A 4.0 without HLS
support would silently drop every recent talk.

The maintainer agreed once shown these numbers. So the video work package downloads from the HLS stream first (ffmpeg reads
the manifest directly, and we always re-encode anyway per #160), keeps the MP4
file as a fallback, and keeps YouTube only as a last resort. Rejected: leaving
it for later, as asked, because the release would not be usable.

Side benefit found on the way: the HLS `metadata.json` lists ready-made WebVTT
subtitle files, already aligned with the stream (intro included), which
removes the need to rebuild WebVTT from transcript cues and to compute an
offset.
