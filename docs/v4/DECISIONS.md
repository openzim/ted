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

The HLS `metadata.json` also lists ready-made WebVTT subtitle files, aligned
with the stream. WP2 used them; D26 explains why the scraper went back to
transcripts.

## D7 — Work packages re-cut: the scraper is rewritten in one go

The first plan changed the scraper in four steps (data model, on-the-fly ZIM,
video pipeline, robustness) while keeping the legacy Jinja pages alive until
the new interface was ready. Each of these steps would have needed throwaway
glue to keep the legacy pages fed. Instead, WP2 replaces the whole scraper and
ships a minimal but real interface (list of talks, talk page with a native
video element), so that the ZIM works at every merge. The interface is then
grown in the next packages. See the table in PLAN.md.

## D8 — Talks are fetched through TED's GraphQL API only

`https://gql.ted.com/graphql` is what ted.com itself queries. A `video(slug,
language)` field returns everything the talk page used to embed, a query can
alias it many times, and so 25 talks, or all 30 translations of a talk, come
in one request of a fraction of a second. The legacy scraper fetched one HTML
page per talk and per language, with a one second sleep before each. Listing
and describing the 5 talks of the reference selection went from about 4
minutes to 2 seconds, in 33 requests.

Introspection is disabled on this API: fields were found in the website's own
queries and by trial. Rejected: keeping HTML scraping as a fallback, which
would double the code for a source that already broke (#302).

## D9 — Videos are fetched at 480p from the HLS stream

TED's HLS streams go up to 1080p. We fetch the best rendition not taller than
480 pixels: it is what TED's downloadable MP4 was (854x480), so videos already
in the optimization cache and new ones are alike, and it is plenty for presets
which target 140 to 340 kbit/s. Rejected: fetching the best rendition, four
times heavier to download for no visible gain after encoding.

Both sources share the same timeline (the MP4 also starts with TED's 3.5
second intro; durations measured at 866.98s and 867.03s on talk 2011), so the
WebVTT files TED publishes next to the HLS stream fit both, and encoded videos
already in the production cache stay valid.

## D10 — `--languages` follows its documentation

Documented behaviour: `--languages` filters on the language talks are spoken
in, `--subtitles-enough` extends it to talks translated in these languages.
Actual legacy behaviour: talks translated in a requested language were always
kept, `--subtitles-enough` or not. The rewrite implements the documentation.
No recipe of the Zimfarm uses `--languages` (they all are multilingual, with
`--subtitles all`), so nothing in production changes; it is flagged as
breaking in the changelog.

## D11 — Optimization cache keys

Videos keep their key (`<format>/<quality>/<talk id>`) and version tag, so
that the production cache of low quality webm videos is reused as is. Legacy
"high" entries are not reused: they were produced with the wrong preset
(#160), under the version number of the low preset, which differs from the
one now asked for. Pictures get new keys, since their size changed:
`thumbnail/640x360/<talk id>` and `speaker/192x192/<speaker slug>`.

## D12 — A file handed to the ZIM is not ours anymore

libzim reads the content of an item when it writes its cluster, from another
thread, possibly long after the item was added. Deleting a talk's working
folder once its files had been added crashed the writer (segmentation fault,
found by the first end-to-end run and reproduced by a unit test). Files are
now handed over with `delete_fpath`, and the working folder is only removed
once the ZIM is finished.

## D13 — What counts as being blocked

Review of WP2 showed the first implementation could only detect a blockage
while listing talks: everything a talk needs afterwards (video, pictures,
subtitles) comes from TED's CDN or through yt-dlp, where a refusal looked like
an ordinary failure of that talk. A blocked run would have ended "successfully"
with a fraction of its talks. The run now stops, with exit code 3, when:

- TED's API answers 403 or 429 to six attempts in a row;
- any TED server answers 429 to six attempts in a row, or asks to wait more
  than five minutes (`Retry-After`);
- ten talks fail one after the other, whatever the reason. Talks which fail
  for good reasons exist (hosted on YouTube only, private) but are scattered;
  ten in a row has not been seen and means something is wrong with the run,
  not with the talks.

A 403 from the CDN stays the failure of one talk: it is how TED says a file is
gone.

## D14 — Only Vuetify's core styles are loaded

`vuetify/styles` brings utility classes (`ma-2`, `d-flex`…) which, compiled
for old browsers by the legacy plugin, weigh 1.05 MB of the 1.2 MB stylesheet
embedded in every ZIM. The interface used twelve of them. It now loads
`vuetify/styles/core` and defines the few utilities it needs: the stylesheet
is 143 kB. Rejected: a Sass settings file trimming Vuetify's utilities map,
which needs a Sass toolchain for the same result.

## D15 — Lists of talks are filtered in the browser, from one file (superseded by D27)

`talks.json` holds one short entry per talk, and every list (home, topic,
search, filters, sorts) is computed from it in memory. For the largest ZIM
(about 7700 talks) this is a file of about 4 MB, half a megabyte once
compressed in the ZIM, fetched once. Measured on a synthetic ZIM of 7000 talks
with the processor slowed down six times, to stand for a low-end phone: first
cards after 1.7 s, a search or a sort updated in 0.2 to 0.4 s. Rejected: one file per topic or per page of results, which multiplies
files and round trips for no gain at this size, and would not allow searching
across everything.

Only a batch of 24 cards is rendered at a time, more being added as the
reader scrolls: the cost of a long list is in the number of elements on the
page, not in the data.

`titles/<language>.json` only holds the titles which differ from the default
title of their talk: the English file, which would otherwise repeat
`talks.json`, is nearly empty.

## D16 — What a reader chooses lives in the address

Search, duration and order are query parameters of the route
(`#/?q=…&duration=…`); the language was one too until it became a setting
(D28). Coming back from a talk restores the list as it was,
including how far it had been scrolled: the number of talks shown is kept in
the entry of the browser's history, so this survives a reload, while any new
visit of the same address starts from the top. A filtered list can be
bookmarked where the reader exposes the address of the page (the viewer of
kiwix-serve keeps its own). Typing in the search replaces the current history entry instead
of adding one per letter.

## D17 — Language of titles (superseded by D28)

Talks are not hidden according to the language of the reader: by default all
talks of the ZIM are listed. Titles are shown in the language talks are
filtered on if any, else in the language of the interface when talks have
titles in it, else in the default language of each talk (English when
translated to, its own language otherwise). This answers #195 without making
talks disappear for readers whose language has few translations.

## D18 — Subtitles are chosen below the video, not only in the player (#236) (superseded by D28)

Video.js 10 keeps its captions menu inside the shadow DOM of its skin. Measured
on a 390 pixels wide screen: entries 32 pixels high, in a list showing three of
them at a time, for talks which have 30 to 60 subtitle languages. The only
public knob scales the whole skin. So the page has its own menu right below
the video: entries 48 pixels high in a list which scrolls. The menu of the
skin keeps working, it is the only one in fullscreen, and both follow each
other. Rejected: styling the internals of the skin, which its documentation
warns against.

## D19 — The ogv.js fallback shows subtitles

The media element ported from openzim/youtube had no text tracks. Talks are
mostly watched with subtitles, so the port hands its `<track>` children to a
hidden native `<video>` and draws the current cues over the canvas. Only the
decoders ogv.js needs for WebM (VP8, VP9, Vorbis, Opus) are shipped: 764 kB
instead of 4 MB, fetched only by browsers which need them.

## D20 — The player is loaded with the talk page only

Video.js and its skin weigh 430 kB. The talk page is a lazy route: lists of
talks do not pay for the player.

## D21 — Suggested talks

TED relates three talks to each talk, which are rarely in a ZIM about one
topic. The page shows those which are, then completes up to eight with talks
sharing topics with the talk, a topic weighing the less the more talks have
it: two talks about origami have more in common than two talks about
technology. First computed in the browser from the list of all talks, now by
the scraper and stored with each talk (D27).

## D22 — Legacy Hindi strings are not carried over

The gettext catalog had five Hindi strings for the legacy pages ("Back to the
list", "Filter by language", "Back to the top", "Page", "TED Talks"). None of
them is a message of the new interface, and a locale with one or two
approximate matches would make the interface half Hindi, half English.
Translations start again from `locales/en.json` on translatewiki.

## D23 — Plural forms follow the language

vue-i18n counts as English does unless told otherwise, which leaves Russian,
Arabic or Polish without the forms they need. Messages with a count have one
form per plural category of the language (`Intl.PluralRules`), in the order
zero, one, two, few, many, other: two in English, four in Russian, six in
Arabic, one in Japanese. One rule built on the browser's knowledge of
languages serves them all, instead of a table of rules per language to
maintain.

Having nothing to count is a message of its own ("No talk"), not a form:
a first version had it as a leading form, told apart by the number of forms,
which went wrong as soon as a language had more forms than English.

Translators on translatewiki.net do not all follow such instructions; the
same messages of openzim/papers came back with one form, or with two in
languages which need more. So a translation with one form is used for every
count, one with two forms as a singular and a plural, and the check run in
CI accepts both next to the exact number of forms of the language. The same
check refuses what would break a message: a stray `@`, `{` or `|`, an empty
text, a placeholder missing.

Vuetify's own components have a few texts this interface shows ("Clear…",
the empty list of a menu): they are translated with ours, under `components`
in locale files, rather than shipping Vuetify's forty language packs in
every ZIM for five texts.

## D24 — The interface language can be chosen, once there is a choice

The interface follows the language of the reader (#195). A menu in the top bar
lets one choose another, the choice being remembered: it appears as soon as a
second translation exists, and is absent until then. Translations are JSON
files in `locales/`, in the format translatewiki.net handles; a script run in
CI checks them (messages documented, placeholders, forms, unused messages).

## D25 — No WebP polyfill

The legacy pages shipped webp-hero for browsers without WebP, that is Safari
before 14. The new interface cannot run there anyway: Vuetify 4 needs CSS
cascade layers, hence Safari 15.4. The polyfill would be 350 kB in every ZIM
for browsers which cannot show the page.

## D26 — Subtitles come from transcripts after all

WP2 fetched the WebVTT files TED publishes next to its HLS streams: one
request per language and per talk. The scale probe (7732 talks, 22 languages
for the median talk) makes that about 200,000 requests for the whole
catalogue, ten hours at the pace we keep.

The API gives the transcripts of a talk for as many languages as asked in one
request. Cues are timed on the talk rather than on its video, which starts
with TED's intro: they are shifted by the duration of what precedes the talk,
read from the side-car of the stream (one request per talk). Twenty languages
are asked per request (about 1 MB), so a talk costs two or three requests
instead of thirty.

The two sources were compared on the 99 subtitle files of three talks: same
number of cues, starts identical to the millisecond, texts identical. Ends
differ in two files where TED's WebVTT lets a cue overlap the next one; ours
stops at the next cue. TED's files also lose cues whose text holds a blank
line (it ends the cue in WebVTT); transcripts have them, and blank lines are
removed when writing.

Rejected: keeping the WebVTT files as the source and fetching them faster,
which would mean hammering TED's CDN with requests a browser never makes at
that rate.

When subtitles cannot be had, a talk does without them, as before. What
changed with requests for twenty languages at once is what a failure costs,
so:

- a request which fails is asked again by halves, which finds the one
  transcript TED chokes on in about ten requests and loses only that one;
  at most twelve such requests per talk, since asking more of a TED which
  fails on everything helps nobody;
- when the side-car of the stream cannot be read, subtitles are kept and
  not shifted: a few seconds early at worst, rather than none;
- when every talk TED has subtitles for ends up without any (five talks at
  least), the run fails: this is TED changing something, and a ZIM without
  subtitles would not be noticed.

## D27 — Lists come in pages, never as a whole (supersedes D15)

D15 had the interface fetch one file describing every talk, then search,
filter and sort in memory. Measured on 7000 talks, that file is 3.9 MB (half
a megabyte compressed in the ZIM), fetched before anything shows, and it is
1.5 kB for five talks only because five talks is nothing. The maintainer
asked for the approach of openzim/papers instead: nothing big to load the
interface.

The scraper now writes lists as sets of pages of 120 talks (about 50 kB):
all talks most recent first, all talks most viewed first, and the talks of
each topic. Titles in each language are cut the same way, a page of titles
covering the talks of the same page of the list of all talks; each talk
carries its rank so that its page of titles can be found wherever the talk
is listed. What to watch after a talk is computed by the scraper and stored
with the talk.

The interface reads pages one after the other and stops as soon as it has a
batch of 24 talks to show:

- no search nor filter: one page, whatever the size of the ZIM;
- oldest first: the list by date, read from its end;
- most viewed in a topic: the pages of the topic are all read, then sorted
  (the largest topic is a fifth of all talks);
- search, duration, language: pages are read until enough talks match. A
  search for something rare ends up reading every page, about 4 MB in all for
  the whole of TED: only who searches pays, and progressively.

Consequences accepted:

- the number of talks of a filtered list is only shown once all pages have
  been read; it is known from the start otherwise. The language of the reader
  is such a filter: the number is still known for the list of all talks (each
  language knows its own) and for a topic when all talks are in that language,
  as with English in most ZIMs;
- titles in a language are fetched for the talks about to be shown: one small
  file when talks come by date, up to one per talk when they come by views;
- sorting by title is gone: it needs every title of the language at hand.
  ted.com does not offer it either;
- talks duplicated across lists make the JSON of a full ZIM some 30 MB before
  compression, next to tens of gigabytes of video.

Rejected: keeping one compact index for search, fetched on demand. It is the
same megabytes in one piece, with nothing to show until it has arrived.

## D28 — Languages and subtitles are settings (supersedes D18 and part of D17)

The talk page had two menus under the video: subtitles (D18) and the language
to read the talk in. The maintainer found them ugly and repeated on every
page, for choices which are the same for all talks and already follow the
language of the reader. They are now in a dialog of settings opened from the
top bar:

- **Language of talks**: "my language" (default: when talks exist in it),
  "all languages", or a language of the ZIM. "My language" is the first
  language of the browser the ZIM has talks in, after the one chosen for the
  interface if any: the interface itself exists in far fewer languages than
  talks, so its language alone would not tell. Lists show the talks available
  in it, under their title in it; talks are presented in it. A line next to
  the number of talks reminds that the list is restricted, and opens the
  settings.
- **Subtitles**: automatic (shown when a talk is not spoken in the language
  it is read in), off, or a language.
- **Language of the interface**, once it exists in more than one (was D24's
  menu of the top bar).

This is also the answer to #236 now: lists of languages are in the dialog,
with entries 48 pixels high which can be searched; the small captions menu of
the player remains for a change on the spot. The language filter of lists and
the per-list language of titles (D17) are replaced by the setting: by
default a reader sees the talks available in their language, as the legacy
pages did and as #195 asks.

Three things found when the dialog was reviewed and tried:

- its choices are named shortly ("My language", "Automatic"), what they do
  being told under the field: long names did not fit small phones and made
  the dialog look more complicated than it is;
- a language chosen while reading another ZIM (settings are shared by the
  ZIMs of a same server) and absent from this one counts as the automatic
  choice;
- settings are written on top of what is stored, so that two tabs do not
  undo each other's choices; a tab does not follow a change made in another
  one until it is reloaded.

## D29 — Dark pages follow the system, without a setting

The legacy pages turned dark with `prefers-color-scheme`; the first versions
of the new interface lost this. It is back the same way: a dark theme, the
same neutral scale turned over, used when the system of the reader asks for
dark pages and followed when that changes. No switch of our own, not even in
the settings (maintainer's call): readers set this once, for everything.

The page is given its background before the interface loads, so that who
reads in the dark gets no white flash.

## D30 — Speakers have a page, found by name (#319)

Readers could browse talks by topic, not by who gives them. Each speaker now
has a page: who they are, as the talk page already said, and their talks,
most recent first. The name of a speaker on a talk leads there, and the page
is added to the search of readers next to talks, so that typing a name finds
the person rather than only their talks.

- A speaker is who TED gives a profile to (its slug names their files), or
  failing that a name: the same name on several talks is one speaker.
- Their talks are a list in pages like any other (`lists/speakers/<slug>`),
  so the page behaves as the page of a topic does. Searching and sorting only
  show from a dozen talks: most speakers have one or two.
- All their talks are listed, whatever the language the reader lists talks
  in: the reader asked for that speaker, and an empty page would say they
  have no talk. Titles are still shown in the language of the reader.
- What is said of a speaker is what TED says with their most recent talk.
- No index of all speakers: thousands of names for the whole of TED, which
  nobody reads through; the search of the reader is the way in. This can be
  added if readers ask.

## D31 — Plain pages for readers in which the interface does not run

The interface is an application: without JavaScript it showed one sentence,
and nothing could be watched. The scraper now also writes plain HTML pages
(`plain/`): the list of all talks in pages of 120, a page per talk, a page
per speaker. No script is needed for any of it.

- **The video is the browser's.** `<video controls>` with its subtitle
  tracks, and no player of ours: nothing which could fail. A link downloads
  the video, others the subtitles, for who would rather use another player.
- **They are what the search of readers finds**, in place of the pages which
  only redirected to the interface (`index/…`): a reader without scripts who
  searches lands on something which works. Where scripts run, a small script
  forwards to the same talk or speaker in the interface, before anything is
  drawn and without leaving a trace in history.
- **Without scripts, `index.html` sends to the plain list** (a refresh in
  `<noscript>`, and a link for readers which ignore it).
- **Scripts run but the interface does not start**: `index.html` holds a
  message with a link to the plain page of what was asked for. The interface
  replaces it when it starts; it shows at once when a script fails or the
  content cannot be read, after six seconds otherwise, by a CSS animation:
  a failure nobody thought of needs no code of ours to be noticed. That
  link says so to plain pages (`#plain`, remembered for the tab), which then
  stay instead of forwarding, and offer the way back to the interface.
  Errors only count in browsers taking the modern build: the others throw
  two on their way to the legacy build, which then starts fine (found by the
  review); for them a missing file shows the message at once, anything else
  after six seconds.
- **The interface starts, then misbehaves**: once started, nothing of the
  above is left. Every page of the interface therefore ends with a discreet
  link to its plain version. Always there rather than shown on failure: a
  player which does not play in some reader raises no error to catch.
- **The same idea in the player**: the video keeps the controls of the
  browser until the Video.js skin is seen to have made its own. Failures are
  not detected; the fallback is what is there until success is proven.
- **English only, talks in their default language.** Without scripts,
  nothing can follow the language of the reader; texts are a dozen words.
- **No plain pages for topics.** The list, talks and speakers are enough to
  reach and watch everything; topics would multiply pages for a fallback.
  Topics of a talk are named on its plain page.
- Rejected: Video.js on plain pages with a fallback on failure (the
  maintainer asked for robust first); server-side rendering of the Vue
  application (a second way to build the same pages, for a fallback).

Plain pages are written for engines in which little works: their script and
the one of `index.html` are ES5, colours are given before their custom
properties, spacing does without flex gaps.

Cost, measured on the reference selection: 2 to 10 kB per talk before
compression, 1 to 2 kB after, depending on its number of subtitles; so in the
order of 15 MB for the whole of TED, next to tens of gigabytes of video.

