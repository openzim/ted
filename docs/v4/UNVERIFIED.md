# ted2zim 4.0 — what could not be verified

Things the unattended run had no way to check. Each entry says what to look
at and how.

- **Safari / iOS playback.** The ogv.js fallback only triggers where WebM is
  not natively supported; headless Chromium never takes that path.
- **kiwix-apple, kiwix-android, kiwix-desktop, kiwix-js readers.** Only
  `kiwix-serve` + Chromium is exercised.
- **Full-size ZIM.** Tests run on about ten talks; behaviour on thousands of
  talks (build time, memory, UI responsiveness) is extrapolated, not measured.
- **Talks without HLS stream.** All fourteen talks probed have one, except one
  hosted on YouTube only, which cannot be downloaded from here (YouTube
  refuses automated downloads). The share of such talks over the whole
  catalogue is not known; they are reported as failed at the end of a run.
- **Dubbed audio tracks.** TED offers AI-dubbed audio for some talks
  (`hasDubbedStreams`); they are ignored, the original audio is always used.
- **`ted2zim-multi` end to end.** Its listing of topics and playlists is
  covered by unit tests and was checked against the live API, a full
  multi-ZIM run was not done.
- **Old browsers.** The JavaScript has an ES6 legacy build, but Vuetify 4 puts
  its styles in CSS cascade layers, which need Chrome 99, Firefox 97 or Safari
  15.4. An older engine would run the application unstyled. Nothing older than
  current Chromium was tried.
- **Right-to-left languages the compiler does not know.** Styles which depend
  on the direction of text are compiled into rules keyed on a fixed list of
  right-to-left languages, which differs slightly from the one the interface
  uses to set the direction of the page (`azb`, `ks`, `skr` are missing from
  it, `ku-latn` is in). To be looked at when such a translation is added.
- **`--use-any-optimized-version`.** It reuses whatever the cache has,
  including "high quality" videos encoded by versions up to 3.3.0 with the
  wrong preset (see D11).
- **Very long lists once scrolled.** Cards are added as the reader scrolls and
  never removed: after 1200 cards, coming back to the list takes about 3 s on
  a slow phone (measured before lists came in pages, which does not change
  what is on screen). Readers who scroll that far without searching are
  assumed rare; a windowed list would be the answer.
- **Paged lists at full size.** Reading lists by pages is covered by unit
  tests on synthetic lists of a few hundred talks, and by end-to-end tests on
  the five talks of the reference ZIM, which fit in one page. Files made up
  for 7000 talks with the scraper's own code were browsed from a plain web
  server (first page shown from 78 kB; a search with no match reads 2.8 MB);
  a real ZIM of that size has not been built nor browsed with this version.
- **Translations.** English is the only language of the interface: the
  project has to be registered on translatewiki.net. Plural forms are checked
  against the browser's own rules for thirteen languages and counts up to
  1000, and the machinery (detection, choice, right-to-left, fallback on
  English) was tried in a browser with made-up French, Russian, Arabic and
  Japanese files during a review, but no real translation has gone through
  it. Known limits: every language file is offered however little of it is
  translated; a few codes of translatewiki (`map-bms`, `zh-yue`…) are shown
  as codes, for want of a name the browser knows; choosing two languages in
  a row quickly may end on the first one if it loads last.
- **Real devices.** Timings on slow phones are Chromium with a slowed down
  processor, not phones.
- **Fallback player on real devices.** Forced in Chromium, the ogv.js path
  loads, plays, seeks and shows subtitles, also under the kiwix-serve prefix.
  Not verified: whether an old WebKit loads the cues of a `<track>` on a
  `<video>` which has no source (the fallback would then play without
  subtitles), decoding speed on old iPads, fullscreen and autoplay there.
- **Texts of the player's own controls** ("Captions", "Settings"…) are
  Video.js's, in English: its locale registry is not wired to the interface
  language.
- **Subtitles above the controls outside Chromium.** Subtitles are moved up
  while the controls of the player show, and back down when they hide, by
  telling each cue the line to sit on: a standard which Firefox and Safari
  implement, but only Chromium was tried. How many lines it takes is computed
  from the height Chromium gives to a line; a browser with taller lines puts
  subtitles somewhat higher than needed. The player skin does not document
  how it tells that its controls show (an attribute of its inner container):
  if an update of Video.js changes it, subtitles stay up, as if controls
  always showed.
- **Things the player skin brings which make little sense offline.** Its
  right-click menu links to videojs.org, and a greyed "cast" button shows in
  Chromium. Neither makes a request; both were left as they are rather than
  patching the skin.
- **A browser which says it may play WebM, then cannot decode it.** The
  fallback player is chosen from what the browser says about the container,
  without naming codecs; nothing switches to it when playback then fails.
- **Positioned subtitles in the fallback player.** It draws every subtitle at
  the bottom, whatever position its file asks for. TED's files ask for none.
- **Licence texts of bundled JavaScript.** ogv.js and its codecs ship their
  licence files; Video.js (Apache-2.0) and the other libraries are minified
  into the bundle without theirs, as in other openZIM scrapers.
- **Blocked autoplay with the fallback player.** When the browser refuses to
  start a video by itself, ogv.js logs a rejection of its own; whether a real
  browser then starts the picture without sound could not be established.
- **The daily run against live TED.** GitHub only runs schedules of the
  default branch: it has never run, and will start once this work is on
  `main`. It then encodes the videos of the reference selection again (they
  are not taken from the cache, so that downloads from TED are exercised),
  which was not timed. A failure is only reported the way GitHub reports any
  failed scheduled workflow, by e-mail to who last changed it.
- **Timing of subtitles on talks without HLS stream.** Subtitles are shifted
  by the length of TED's intro, read from the side-car of the HLS stream. A
  talk downloaded as MP4 for want of a stream gets no shift, though its video
  may start with the same intro: no such talk with subtitles was found to
  check (all 34 talks looked at during a review have a stream).
- **Failures while fetching subtitles.** Partial failures of TED's API
  (one transcript failing in a request for twenty, timeouts, unexpected
  shapes) could not be provoked against the live API: the handling of each is
  covered by unit tests on made-up answers only.
- **Dark pages in readers with a night mode of their own.** Some readers
  (kiwix-android, kiwix-js) darken pages by inverting their colours: a page
  already dark may come out light there. Dark pages were only looked at in
  Chromium, where every text was measured against its background.
- **Who counts as one speaker.** Every speaker of the 465 talks sampled
  during a review has a slug and a name on TED, one name per slug. Cases
  which did not show up are handled as follows, without real data to check:
  a speaker TED gives no slug to is named after their name, so two such
  people with the same name, or names which only differ by their script,
  would share a page; a name made of symbols only gets no page. People who
  host a talk count as its speakers, as on TED. Slugs holding `?`, `#` or `%`
  would break the address of their page: none exists today.
- **Speaker pages at full size.** Measured on files made up for 7700 talks
  and 6000 speakers: 18,000 more small files, 4 MB more in the ZIM before
  videos, three more seconds to write them. Each speaker also adds an entry
  to what readers count as articles of the ZIM.
- **Plain pages outside Chromium.** They were tried in Chromium with
  JavaScript disabled, on `kiwix-serve`: the video plays, subtitles are
  offered by the browser, download links answer. Not tried: readers which
  really have no JavaScript or a broken one, what the `download` attribute
  does in each Kiwix reader, browsers which cannot play WebM (the page then
  only offers the download), and whether every reader follows the refresh
  which sends from `index.html` to the plain list (a link is there if not).
- **The interface failing for real.** The message offering plain pages was
  tried by blocking the scripts of the interface or its configuration, and
  by slowing it down. No reader in which the interface really fails was at
  hand: there, the message shows after six seconds at the latest. Browsers
  taking the legacy build (Chrome 61 to 104, Safari 11 to 16.3) were played
  by Chromium made to fail the test of modernity, not run for real.
- **Plain pages in old engines.** Their stylesheet has fallbacks for
  engines without custom properties or flex gaps, written without such an
  engine to look at the result.
- **Search results in readers.** What the search of readers finds are now
  the plain pages, which forward to the interface by script. Tried through
  the search and suggestions of `kiwix-serve` only.

