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

## D3 — #200 and #117 are out of scope

Decided with the maintainer. Both need investigation that is independent of
the architecture change.
