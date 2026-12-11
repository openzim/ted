# ted2zim 4.0 — what could not be verified

Things the unattended run had no way to check. Each entry says what to look
at and how.

- **Safari / iOS playback.** The ogv.js fallback only triggers where WebM is
  not natively supported; headless Chromium never takes that path.
- **kiwix-apple, kiwix-android, kiwix-desktop, kiwix-js readers.** Only
  `kiwix-serve` + Chromium is exercised.
- **Full-size ZIM.** Tests run on about ten talks; behaviour on thousands of
  talks (build time, memory, UI responsiveness) is extrapolated, not measured.
