# ted2zim manual

What the [README](../README.md) leaves out. `ted2zim --help` lists all options.

- [Selecting talks](#selecting-talks)
- [Languages and subtitles](#languages-and-subtitles)
- [Videos](#videos)
- [Metadata of the ZIM](#metadata-of-the-zim)
- [What readers get](#what-readers-get)
- [How it works](#how-it-works)
- [ted2zim-multi](#ted2zim-multi)

## Selecting talks

One of these three options is required:

| Option | Selects |
|---|---|
| `--links` | Talks given by their address, `https://www.ted.com/talks/<talk_slug>`, comma-separated |
| `--topics` | All talks of the given topics, comma-separated and named as on [ted.com/talks](https://www.ted.com/talks). `all` selects every topic, that is every talk of TED |
| `--playlist` | The talks of a playlist, given by its ID: the number in its address, `https://www.ted.com/playlists/<ID>/…` |

## Languages and subtitles

A talk is spoken in one language, and TED volunteers translate its title, description and subtitles in many others.

- without `--languages`, all talks are kept, with all their translations;
- `--languages fra,deu` keeps talks spoken in French or German. Add `--subtitles-enough` to also keep talks spoken in another language but translated in French or German;
- `--subtitles` tells which subtitles to include: `all`, `matching` (those of `--languages`, the default), `none`, or a comma-separated list of languages.

The user interface follows the language of the reader, falling back on English. `--locale` forces it to one language.

`--language-threshold` tells which languages the ZIM declares in its metadata: those at least this share of the talks are available in (0.5 by default).

## Videos

Videos are always re-encoded, so that all talks of a ZIM look and weigh alike.

- `--format` chooses between `webm` (the default, smaller) and `mp4`;
- `--quality` trades size for sharpness: `low`, `medium` (webm only) or `high` (the default). `--low-quality` is the same as `--quality low`;
- `--threads` is the number of talks processed at the same time (1 by default).

Encoding is what takes most of the time. With `--optimization-cache`, encoded videos are stored in an S3 bucket and taken from there on later runs, so that a video is only encoded once. The value is the URL of the bucket with its credentials. `--use-any-optimized-version` takes what the cache holds even when it was encoded by another version of the encoding settings.

## Metadata of the ZIM

`--name` is required: it identifies the ZIM and names its file, to which the date is added. `--zim-file` names the file otherwise, and `--output` tells in which folder it is written (`/output` by default, which is what the Docker examples mount).

`--title` (30 characters at most), `--description` (80 at most) and `--long-description` are based on the selection when they are not given. `--creator`, `--publisher` and `--tags` set the corresponding metadata.

> [!NOTE]
> The title of a playlist ZIM defaults to the title of the playlist, which is often longer than 30 characters, and so is the default title of a topic with a long name. Titles are never shortened for you: `ted2zim` stops and asks for a `--title` then.

`--disable-metadata-checks` skips the checks of metadata against openZIM conventions.

## What readers get

The ZIM embeds a Vue.js application:

- all talks, which can be searched by title or speaker, sorted (newest, oldest, most viewed) and filtered by duration;
- a page listing all topics, and a page per topic and per speaker listing their talks;
- a page per talk, with its player, subtitles, speakers, topics, transcript (which plays the video from any paragraph) and what to watch next;
- settings for the language talks are listed and presented in, for subtitles, and for the language of the interface;
- dark pages when the system asks for them.

Talks and speakers are found through the search of the reader itself.

Readers without JavaScript, or in which the application fails to start, get plain pages instead: a list of all talks, a page per talk whose video is played by the browser itself and can be downloaded with its subtitles, and a page per speaker.

## How it works

Talks are listed and described through the GraphQL API of ted.com, the one its own website uses. Videos are downloaded from TED's HLS streams, then re-encoded. The ZIM holds JSON files describing the talks, which its user interface reads.

- `--stats-filename` makes the scraper report its progress in a JSON file, as the [Zimfarm](https://farm.openzim.org) expects;
- the scraper exits with code 3 when TED persistently refuses its requests: the run is then worth trying again later;
- `--tmp-dir` tells where the temporary folder is created; it receives all data before the ZIM is written. `--keep` leaves it in place at the end, and `--no-zim` only creates it, without any ZIM: both are meant for debugging;
- `--debug` makes the log verbose.

## ted2zim-multi

`ted2zim-multi` creates several ZIMs in a single command: one per topic, or one per playlist. It comes with `ted2zim`, in the Docker image as well. Options it does not know are passed to `ted2zim`, which is run once per ZIM.

One ZIM per topic:

```sh
docker run --rm -v "$PWD/output:/output" ghcr.io/openzim/ted \
  ted2zim-multi --topics "drawing,hinduism" --indiv-zims --name-format "ted_{identity}"
```

One ZIM per playlist (several playlists always give several ZIMs):

```sh
docker run --rm -v "$PWD/output:/output" ghcr.io/openzim/ted \
  ted2zim-multi --playlists "570,260" --name-format "ted_playlist-{identity}" --title-format "TED playlist {identity}"
```

| Option | What it does |
|---|---|
| `--topics`, `--playlists` | Comma-separated topics or playlist IDs; `all` takes them all |
| `--indiv-zims` | One ZIM per topic, instead of a single ZIM for all topics |
| `--name-format` | How to build the `--name` of each ZIM; required when several ZIMs are created |
| `--zim-file-format`, `--title-format`, `--description-format` | Same for `--zim-file`, `--title` and `--description` |
| `--metadata-from` | Path or URL of a JSON file holding metadata for some topics or playlists |

Formats can hold `{identity}`, replaced by the topic name or the playlist ID, and `{slug}`, replaced by the slug of the topic or playlist; both with dashes in place of spaces.

The file given to `--metadata-from` looks like this; each value takes over the corresponding format, and can hold `{identity}` and `{slug}` as well:

```json
{
    "<playlist-id/topic-name-with-underscores>": {
        "name": "sample_name_{identity}",
        "description": "Sample description",
        "title": "Custom title",
        "zim-file": "sample.zim",
        "tags": "tag",
        "creator": "Yourself"
    }
}
```

See `ted2zim-multi --help` for details.
