# ted2zim 4.0 — working plan

Working document for the `v4` branch, with its decisions log
([DECISIONS.md](DECISIONS.md)) and the list of what could not be verified
([UNVERIFIED.md](UNVERIFIED.md)). They are kept on the branch for the review
of the final PR, which links to them; removing `docs/v4/` is the last thing to
do before `v4` is merged to `main`, once the maintainer has read them. What
must outlive the branch is in `README.md`, `CONTRIBUTING.md` and
`CHANGELOG.md`.

## Goal

A release-ready ted2zim 4.0 on the `v4` branch:

- repository laid out like [openzim/papers](https://github.com/openzim/papers):
  Python scraper in `scraper/`, Vue 3 UI in `ui/`, translations in `locales/`;
- the scraper produces JSON data + media, the UI renders them (no more
  server-side rendered Jinja pages);
- every open issue of the repository handled, except #200;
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
- The ZIM validating each work package is kept locally, outside of git, in
  `output/v4-evidence/zims/` of the main checkout, for the maintainer to browse
  (`output/v4-evidence/serve.sh`).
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
| 0 | Baseline integration harness on the 3.3.0 code: Docker build, small real ZIM over several topics, `zimcheck`, reference screenshots | #286 | done (#308) |
| 1 | Restructure to `scraper/` + `ui/` + `locales/`; multi-stage Dockerfile; CI and QA for both halves | – | done (#308) |
| 2 | New scraper: GraphQL client with pacing, retries and blockage detection; HLS download; always re-encode with selectable quality; ZIM written on the fly with deduplication; JSON contract; progress file; playlists and `ted2zim-multi` on the new API. Minimal interface on the contract | #21, #71, #117, #138, #160, #186, #193, #263, #267, #296, #302, #304 | done (#309) |
| 3 | Interface shell: home with fast pagination, language filter, search, topics index, per-topic page, playlist header | #56, #218, #233, #284, #191, #195 | done (#310) |
| 4 | Talk page: video.js 10, ogv.js fallback, touch-sized subtitle menu, transcript, related talks and topics, layout | #305, #236, #178, #179, #281, #282, #283 | done (#312) |
| 5 | i18n: gettext catalog to `locales/*.json`, Vuetify's own messages, interface language switcher | #191, #195 | done (#314) |
| 6 | End-to-end tests in headless Chromium against `kiwix-serve`, wired in CI; daily run against live TED | #286 | done (#313) |
| 8 | Subtitles from batched API transcripts, for the scraper to scale to the whole catalogue | #71 | done (#315) |
| 9 | Listings in pages instead of one file; preferences (talks language, subtitles) in a settings dialog | #218, #236 | done (#316) |
| 10 | Dark pages for readers whose system asks for them | — | done (#318) |
| 11 | Browse by speaker: a page per speaker, found by the search of readers | #319 | done (#320) |
| 12 | Plain HTML pages for readers without JavaScript or in which the interface fails; what the search of readers finds | — | this PR |
| 7 | Docs, changelog, `offliner-definition.json`, release issue, final PR | #307 | done (#321, final PR #322) |

Packages were re-cut after WP1, see D7 in the decisions log.

Not in 4.0: #200 (cache titles/descriptions/subtitles). #117 came back in scope,
see D6.

## Reference selection for live tests

`--topics "ideas studio,drawing,public service,hinduism"`: 5 talks, about 42
minutes of video (measured on 2026-12-11), see D5 in the decisions log.

Selections drift as TED publishes; tests must assert on structure and lower
bounds, never on exact totals.
