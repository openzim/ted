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
  a slow phone. Readers who scroll that far without searching are assumed
  rare; a windowed list would be the answer.
- **Plural forms.** Messages with a count offer three forms (none, one,
  several). Languages which need more (Russian, Arabic, Polish…) will need
  plural rules to be given to vue-i18n when their translation arrives.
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
