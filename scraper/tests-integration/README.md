End-to-end checks: the scraper is run for real against ted.com on a small
reference selection, then the resulting ZIM is inspected.

The reference selection is four TED topics which hold very few and short talks
(5 talks, about 42 minutes of video in December 2026), so that several topics
are covered without spending long on video encoding. It has a talk translated
in 29 languages, one which is not translated at all, recent talks only
available as HLS streams and an older one:

```
ted2zim --topics "ideas studio,drawing,public service,hinduism" \
  --name ted_mul_tests --title "TED tests" \
  --description "TED talks for integration tests" \
  --low-quality --format webm --subtitles all --threads 4 \
  --zim-file ted_tests.zim
```

In CI the encoded videos come from an S3 optimization cache, so only the first
run after a change of encoding settings pays for the encoding.

The suite runs from the scraper Docker image (see the `IntegrationTests`
workflow, which then serves the ZIM and runs the end-to-end tests of `ui/e2e`
in a browser), against `/output/ted_tests.zim` unless
`ZIM_FILE_PATH` says otherwise.
