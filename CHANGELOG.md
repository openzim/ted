## Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html) (as of version 2.0.11).

## [Unreleased]

### Added

- Download videos from TED's HLS streams, the only source of talks published since early 2026 and of many older ones; the MP4 file and YouTube are only fallbacks now (#117)
- `--quality` to choose the quality videos are re-encoded with: `low`, `medium` (webm only) or `high` (#160)
- `--stats-filename` to report progress in a JSON file, as expected by the Zimfarm (#186)
- Talks can be found through the search of readers: title, speaker and description are indexed
- Readers without JavaScript, or in which the interface fails to start, get plain pages instead of nothing: a list of all talks, a page per talk whose video is played by the browser itself and can be downloaded with its subtitles, a page per speaker. These pages are what the search of readers finds; they forward to the interface where it runs, and every page of the interface links to its plain version
- The player keeps the controls of the browser on a video whose Video.js skin did not come up
- Talks can be searched by title or speaker, sorted (newest, oldest, most viewed) and filtered by duration; these choices are kept in the address of the page (#56)
- Settings, opened from the top bar: the language talks are listed and presented in (the reader's by default, #195), subtitles (automatic, off or a language), and the language of the interface. They hold for all talks and are remembered
- A page lists all topics of the ZIM, and each topic has a page listing its talks; each leads back to the page above it, all talks and all topics (#233)
- Topics follow the language talks are listed in: they show how many talks they have in that language, those without any are left out, and readers are told when other languages have more topics or more talks (#325)
- The top bar shows the TED logo alone: the title of the ZIM, which most often names TED too, is on the home page only (#324)
- Each speaker has a page listing their talks, reached from their name on a talk and found by name through the search of readers (#319)
- The interface follows the language of the reader, and can be set to another one as soon as it is translated in more than one; translations are JSON files ready for translatewiki.net
- Talk pages suggest what to watch next: talks TED relates to the talk, then talks sharing its topics (#178)
- Talk pages list the topics of the talk, each leading to the talks of that topic (#179)
- Talk pages offer the transcript of the talk, in the language it is read in; the time of each paragraph plays the video from there
- Talks are presented in the language chosen in the settings when TED has them in it; subtitles follow that language when it is not the one spoken (#191)

### Changed

- A playlist or a topic whose default title is longer than the 30 characters a ZIM title can have is refused before the details of talks are fetched, with a message asking for `--title` instead of a traceback
- **BREAKING** ZIMs embed a Vue.js application reading JSON files, instead of one HTML page per talk: paths of talk pages change (`index.html#/talks/<slug>`, and `plain/talks/<slug>.html` for their plain version), paths of subtitles change (`videos/<id>/subs/<language>.vtt`)
- The new interface turns dark when the system of the reader asks for it, as the former pages did
- Repository is split in a Python scraper (`scraper/`) and a Vue.js user interface (`ui/`), like other openZIM scrapers
- Talks are fetched through TED's GraphQL API instead of its HTML pages: all languages of a talk come in one request instead of one page per language, and arbitrary delays between requests are gone. Listing the talks of a ZIM takes seconds instead of minutes to hours (#71)
- Subtitles of all languages of a talk are fetched in a couple of requests, instead of one request and a second and a half of pause per language. A run fails rather than making a ZIM in which no talk has the subtitles TED has for it
- Videos are always re-encoded, with the preset matching the requested quality: without `--low-quality`, webm videos were encoded with the low quality preset, and mp4 videos were not re-encoded at all (#160)
- The ZIM is written as talks are fetched, instead of staging all files on disk first (#21)
- Identical files are stored once: photo of a speaker giving several talks (#267), subtitles which are the same in two languages (#263)
- The player is Video.js 10, with the ogv.js fallback for browsers which cannot play WebM ported to its new media elements (#305)
- **BREAKING** `--languages` only keeps talks spoken in these languages, as documented; talks merely translated into them are kept with `--subtitles-enough` only. They were always kept before
- `--locale` has no default anymore: the interface follows the language of the reader, unless `--locale` forces one
- Pictures of talks are wide (640x360) instead of 248x187
- The Docker image does not ship `wget` nor all system locales anymore

### Fixed

- Subtitles are chosen in the settings, in a list sized for fingers which can be searched among dozens of languages; the menu of the player itself, too small on touch screens, is only needed for a change on the spot (#236)
- Talk pages are laid out on a grid which adapts from phones to wide screens, replacing the alignment and margin oddities of the former pages (#281, #282, #283)
- Long lists of talks are browsed without reloading the page: talks are added as the reader scrolls, and fetched from the ZIM by pages of 120, so that the interface starts as fast with thousands of talks as with a few (#218)
- The list of languages has no empty first entry anymore, and can be searched (#284, #191)
- Playlists are fetched through TED's GraphQL API: their page does not expose their description anymore, which broke `--playlist` (#302)
- `ted2zim-multi --playlists all` lists playlists through TED's GraphQL API, the former endpoint has been retired (#296)
- A talk which fails is reported with its reason, and all failed talks are listed at the end of the run; failures of the parallel phases were silently ignored (#304)
- The scraper stops with a dedicated message and exit code (3) when TED persistently refuses its requests, or when ten talks fail in a row, instead of going on and producing an incomplete ZIM (#138)
- A video whose download is truncated is rejected instead of being encoded and stored in the optimization cache
- An unknown language passed to `--languages` or `--subtitles` is an error; it was silently ignored, turning a filter into no filter at all
- `ted2zim-multi` accepts `--links`, as the Zimfarm flags definition advertises
- The details of a fatal error are always logged, not only with `--debug`; logs of yt-dlp and of the optimization cache are only shown with `--debug` (#193)

### Removed

- Legacy templates and their assets (jQuery, Tom Select, video.js 8), gettext translations

## [3.3.0] - 2026-12-11

### Changed

- Upgrade Python dependencies: zimscraperlib 5.6.0, kiwixstorage 0.11.0, python-slugify 9.2.1, ruff 0.17.7, pyright 1.1.414, pytest 9.2.0, coverage 7.18.0, pre-commit 4.7.0, debugpy 1.8.22 (#306)
- Upgrade Docker base image to Debian 13 (trixie), which brings ffmpeg 7.1 instead of 5.1 (#306)
- Upgrade front-end assets: video.js 8.24.0, jQuery 4.1.0, Tom Select 2.7.0 and webp-hero 0.0.2 (whose bundle shrinks from 989 KB to 347 KB in every ZIM) (#306)

### Fixed

- Fetch talk subtitles from TED's GraphQL transcript operation, the former subtitles endpoint has been retired, leaving every ZIM without any subtitle and with only `eng` in its language metadata (#301)
- Use TED's new GraphQL talks index to list a topic's talks, the former search endpoint has been retired (#294)
- Restore `ted2zim-multi --topics all` by listing topics from TED's GraphQL talks index (#297)
- Support `all` as `--topics` value in `ted2zim` itself, as documented (#213)
- Log enumeration progress, with an estimated remaining time, while listing the talks of topics / a playlist / links (#299)

## [3.2.1] - 2026-09-08

### Fixed

- Adapt to upstream player data change in HTML page (#288, #290, #291)

## [3.2.0] - 2026-09-07

### Changed

- Upgrade all dependencies and dev/CI tooling (Python to 3.14, zimscraperlib to 5.4.1, other Python and JS dependencies) (#276)
- Add deno runtime for better yt-dlp operation (#273)
- Introduce dark-mode theme (#256)

### Fixed

- Changed the `data.js` to `data_{lang}.js` and `data_{lang}_{slug}.js` to reduce file size (#257)
- Log more meaningful messages in warnings (#268)
- Better warnings on missing language names (#269)
- Do not crash the whole scrape with a `KeyError: 'metadata'` when a talk's `playerData.resources` has no `hls.metadata` entry (#261)
- Some subtitles are missing in the ZIM (#262)
- Do not add speaker image when its URL is known '-' bad value + do not show missing speaker profession (#264)
- Do not download unused thumbnails and subtitles from Youtube (#265, #266)

## [3.1.0] - 2025-07-22

### Changed

- Add `--language-threshold` CLI argument for considering languages that appear in at least specified percentage of videos in `compute_zim_languages` (#212)
- Circular back-to-top button and replaced text characters with icon buttons for better visual consistency (#112)
- Allow users to only get specific video from TED instead extract the entire topic or playlist (#237)

### Fixed

- Do not preload all subtitles in video.JS (#220)
- Retry video info extract on missing videoData (#222)
- Do not try to download inappropriate speaker image URL (#224)
- Fix pagination text duplication during page navigation (#217)
- Sub title selection should be done according to the language selection (#207)
- Select language is not persistent enough (#208)
- Style : added minimum height for grid (#239)
- Upgrade Video.JS to 8.23.3 (#247)
- Translation of video title and description is not working on PWA reader (#188)

## [3.0.3] - 2024-07-10

### Changed

- Change log level of "Video at {url} has not yet been translated into {requested_lang_code}" messages from warning to debug (way too verbose)
- Add `--links` CLI argument for scraping videos from specific links (#237)

### Fixed

-  Restore functionality to resist temporary bad TED responses when parsing video pages (#209)
-  Retry video data extraction if `videoData` is missing from page data (#226)
-  Skip download of speaker image if URL is "-" (#224)

## [3.0.2] - 2024-06-24

### Changed

- Updgrade to zimscraperlib 3.4.0 (including **new webm encoder presets to migrate to VP9 instead of VP8**) (#204)

### Fixed

- Retry logic is still failing because req might be null when timeout occurs (#203)
- Typo in disable-metadata-checks arg in ted2zim-multi (#202)

## [3.0.1] - 2024-05-14

### Fixed

- Change log level from ERROR to WARNING for missing translations (#197)
- Fix HTTP retries to consider any HTTP failure, not only bad HTTP status code (#162)

## [3.0.0] - 2024-04-19

### Added

- New `--long-description` CLI argument to set the ZIM long description
- New `--disable-metadata-check` CLI argument to disable the metadata checks which are automated since zimscraperlib 3.x
- When `--languages` CLI arugment is not passed, no filtering by language is done (#171)

### Changed

- Changed default publisher metadata from 'Kiwix' to 'openZIM'
- Validate ZIM metadata as early as possible
- Migrate to zimscraperlib 3.3.2 (including **new VideoLowWebm encoder preset version 2**)
- Upgrade Python dependencies, including migration to Python 3.12

## Fixed

- Fix language metadata computation (#172)
- Fix computation of automatic description and long description
- Fix subtitles time offset (#177)
- Fix rare bug in display of videos title and description on video page
- Fix support for Youtube fallback when download video from TED CDN is not working (#164 + #182)
- Do not include videos which failed to be fetched / processed in the final list of videos on main page (#167, #169)
- Fix video not working on Safari iOS / iPad (#145)

## [2.1.0] - 2024-01-08

### Changed

- fixed search by topic to use new search API instead of broken web page scraping (#149)
- download_link is renamed request_url and can also perform POST requests (in addition to previous GET requests)
- upgrade to Python 3.11 from 3.8
- upgrade to zimscraperlib 2.1 + upgrade all other dependencies
- significant refactoring to adopt openZIM Python conventions
- activate stale bot + add convenient pull requests template

## [2.0.13] - 2023-04-24

### Changed

- download_link now retries all errors but 404
- Updated ogv.js to 1.8.9
- Fixed missing speaker photo (#144)

## [2.0.12] - 2022-10-03

### Changed

- Fixed crash on videos without speakers (#134)
- Adapted for no-namespace ZIM (#139)

## [2.0.11] - 2022-08-01

### Changed

- Fixed new video DOM change
- Fixed dependency issue (markupsafe)
- Don't fail on missing whoTheyAre
- Updated scraperlib (1.6.2) to fix mime guessing bug
- Removed inline JS to comply with some CSP (#128)

## [2.0.10]

- Special handling for playlist 57 (#127)
- ZIM entries now have Titles (#126)
- Updated for new playlists DOM (#124)
- Updated for new video DOM (#129)


## [2.0.9]

- updated scraperlib

## [2.0.8]

- fixed bug in video URL finding if ted json as an h264 entry with None value

## [2.0.7]

- use `eng` as default locale

## [2.0.6]

- [multi] added retry over failure to get playlist slug
- use WebP images instead of JPEG for thumbnails and speaker images
- add multithreading support and ability to download videos hosted on youtube
- fixed usage on older browsers (without ES6 support)
- limited YoutubeDownloader threads to 1
- use slug instead of video ID to make urls meaningful
- fixed bug that required clicking the next page button twice
- add i18n support
- add translations for Hindi

## [2.0.5]

- use pylibzim to create zim
- add variable "{slug}" in ted2zim-multi which will be replaced by the playlist/topic slug (with dashes) automatically
- fix layout on mobile devices

## [2.0.4]

- ted2zim-multi forwards return-code from ted2zim process on failure
- Fixed clashing argument between `--name` and `--name-format` in ted2zim-multi

## [2.0.3]

- added ted2zim-multi for multi zim creation
- added --tmp-dir to specify the path folder where the temporary build directory will be created
- `{period}` can be passed in `--zim-file` and be replaced with date as YYYY-MM

## [2.0.2]

- now handling incorrect TED website responses with retries
- fixed crash on missing language details
- removed duplicated subtitles
- fixed auto-description when title is supplied
- removed --max-videos-per-topic option to decrease complexity
- refactoring of code

## [2.0.1]

- fixed missing files in package
- Fixed docker recipe (zimwriterfs version)

## [2.0.0]

- Rewritten the scraper in python3
- New command to run `ted2zim`
- Introduced changelog
- Topicwise scraping supported
- Support for playing webm files where not supported natively using videojs-ogvjs
- Web dependencies removed from repository
- New Dockerfile
- New project structure
- Added S3 based optimization cache support
- Add support for TED playlists
- Add support to filter videos available in a specific language based on audio and subtitles
- Add option to choose subtitle languages
