# Contributing

`ted2zim` adheres to openZIM's [Contribution Guidelines](https://github.com/openzim/overview/wiki/Contributing).

## Repository layout

| Path | What |
|---|---|
| `scraper/` | The scraper, a Python package (`ted2zim`), managed with [hatch](https://hatch.pypa.io) |
| `ui/` | The user interface embedded in the ZIMs, a Vue.js application built with Vite |
| `locales/` | Translations of the user interface, one JSON file per language |
| `Dockerfile` | Builds the user interface, then the scraper image embedding it |

The user interface is built into `scraper/src/ted2zim/zimui`. This folder is not versioned: it is produced by `npm run build` and packaged with the scraper (Python wheel and Docker image alike).

## Scraper

All commands are run from `scraper/`.

```bash
hatch run test:coverage   # unit tests, with coverage
hatch run qa:check-all    # lint, formatting and type checks
hatch run qa:fix-all      # fix what can be fixed automatically
```

## User interface

All commands are run from `ui/`, with Node.js 26.

```bash
npm ci                # install dependencies
npm run dev           # development server with hot reload, see below
npm run test:unit     # unit tests
npm run lint          # fix lint issues
npm run format        # fix formatting
npm run build         # type check and build into the scraper package
```

The development server needs talks to show. Run the scraper with `--no-zim --keep`: instead of a ZIM, it writes the files a ZIM would hold in a `zim` folder of its temporary folder, whose path it logs. Copy the content of that folder, but `index.html` and `assets`, into `ui/public` (which is not versioned).

## End-to-end tests

`ui/e2e` holds tests which drive a real browser (Playwright, Chromium, as a desktop and as a phone) against a real ZIM served by `kiwix-serve`: lists, search and filters, topics, and on a talk page the video really playing and seeking, subtitles, transcript and suggestions. Every test also fails if the page logs an error, if a request fails, or if anything is requested outside of the ZIM.

They expect the ZIM of the reference selection (see `scraper/tests-integration/README.md`):

```bash
kiwix-serve --port 8080 ted_tests.zim &
cd ui
npx playwright install chromium   # once
E2E_BASE_URL=http://localhost:8080/content/ted_tests/ npm run test:e2e
```

Set `E2E_CHROMIUM_PATH` to use a Chromium already on your system instead of the one Playwright installs.

CI runs them, after the scraper and `zimcheck`, on every pull request and push to `main`, and every day on `main` (TED changes without notice). The daily run downloads and encodes videos again instead of reusing those of previous runs, so that it also tells when TED changes the way it serves videos.

The suites run in Chromium on five talks: the fallback player for browsers without WebM, long lists and right-to-left interfaces are not covered by them.

## Translations

`locales/en.json` is the reference; `locales/qqq.json` documents every message for translators. Any message added to `en.json` must be documented in `qqq.json`. Other languages are not to be edited by hand once the project is handled by [translatewiki.net](https://translatewiki.net).

`npm run check-locales` (from `ui/`, also run in CI) checks that every message is documented and used, and that translations only use the placeholders of the message they translate.

Messages with a count have several forms separated by `|`: first the form for none, then one form per plural category of the language, in the order one, two, few, many, other. English has two categories, hence three forms: `No talk | {n} talk | {n} talks`.

A language is offered in the menu of the top bar as soon as its file exists.
