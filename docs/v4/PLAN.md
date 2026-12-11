# ted2zim 4.0 — working plan

Working document for the `v4` branch. It is removed before `v4` is merged to
`main`; what must outlive the branch goes to `README.md`, `CONTRIBUTING.md`,
`CHANGELOG.md` and the final PR description.

## Goal

A release-ready ted2zim 4.0 on the `v4` branch:

- repository laid out like [openzim/papers](https://github.com/openzim/papers):
  Python scraper in `scraper/`, Vue 3 UI in `ui/`, translations in `locales/`;
- the scraper produces JSON data + media, the UI renders them (no more
  server-side rendered Jinja pages);
- every open issue of the repository handled, except #200 and #117;
- a page listing all talks of a given topic;
- look and feel inspired by the current ted.com;
- CLI flags of `ted2zim` and `ted2zim-multi` stay compatible, so existing
  Zimfarm recipes keep working.

"Release-ready" means: final `v4 -> main` PR open, `Release 4.0.0` issue
prepared, nothing merged to `main`, nothing tagged, nothing published.

## Rules of the branch

- One PR per work package, targeting `v4`, branch named `v4-wpN-<slug>`.
- A PR is merged (merge commit, never squashed) once CI is green **and** an
  independent review pass found nothing blocking.
- Every judgment call is recorded in [DECISIONS.md](DECISIONS.md) when it is
  made, with the alternative that was rejected.
- Anything that could not be verified is recorded in
  [UNVERIFIED.md](UNVERIFIED.md), not silently assumed.
- Never push to `main`, never push a tag, never publish.

## Verification

Human review is replaced by, for every work package:

1. unit tests (pytest for the scraper, vitest for the UI), lint, type check;
2. the integration harness: build the Docker image, scrape the reference
   selection (several small topics, a handful of talks, low quality, videos
   reused from the optimization cache in CI), run `zimcheck`;
3. end-to-end tests in headless Chromium against `kiwix-serve`: pages render,
   navigation works, a video really plays, subtitles can be switched;
4. screenshots at phone / tablet / desktop widths, kept as artifacts;
5. an independent review of the diff by a separate agent.

Out of reach from here, handled by the maintainer: Safari / iOS (ogv.js
fallback path), kiwix-apple and kiwix-android readers, a full-size ZIM.

## Work packages

| # | Package | Issues | Status |
|---|---|---|---|
| 0 | Baseline integration harness on the 3.3.0 code: Docker build, small real ZIM over several topics, `zimcheck`, reference screenshots | #286 | todo |
| 1 | Restructure to `scraper/` + `ui/` + `locales/`; multi-stage Dockerfile; CI and QA for both halves | – | todo |
| 2 | Scraper data model: typed schemas, JSON output instead of rendered HTML; deduplicated speaker images and subtitles | #263, #267 | todo |
| 3 | Add items to the ZIM on the fly instead of staging everything on disk | #21 | todo |
| 4 | Video pipeline: always re-encode, quality preset selectable | #160 | todo |
| 5 | Robustness: surfaced exceptions, blockage detection, request pacing, log levels, progress JSON | #304, #138, #71, #193, #186 | todo |
| 6 | UI shell: Vue 3 + Vuetify + Pinia + vue-router + vue-i18n; home with fast pagination, language filter, topics index, per-topic page | #56, #218, #233, #284, #191, #195 | todo |
| 7 | Talk page: video.js 10, ogv.js fallback, touch-sized subtitle menu, transcript, related talks and topics, layout fixes | #305, #236, #178, #179, #281, #282, #283 | todo |
| 8 | Playlists and `ted2zim-multi` | #302, #296 | todo |
| 9 | i18n: gettext catalog to `locales/*.json` (translatewiki format) | – | todo |
| 10 | Integration + e2e tests wired in CI, daily run against live TED | #286 | todo |
| 11 | Docs, changelog, `offliner-definition.json`, release issue, final PR | #307 | todo |

Not in 4.0: #200 (cache titles/descriptions/subtitles), #117 (videos in
unsupported formats).

## Reference selection for live tests

TED topics with very few talks (counts on 2026-12-11), so that several topics
are covered by about ten talks:

`soccer` (1), `hinduism` (1), `veganism` (2), `drawing` (2), `esports` (3),
`judaism` (3).

Counts drift as TED publishes; tests must assert on structure and lower
bounds, never on exact totals.
