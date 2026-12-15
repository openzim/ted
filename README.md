# ted2zim

[![CodeFactor](https://www.codefactor.io/repository/github/openzim/ted/badge)](https://www.codefactor.io/repository/github/openzim/ted)
[![Docker](https://ghcr-badge.egpl.dev/openzim/ted/latest_tag?label=docker)](https://ghcr.io/openzim/ted)
[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](https://www.gnu.org/licenses/gpl-3.0)
[![codecov](https://codecov.io/gh/openzim/ted/branch/main/graph/badge.svg)](https://codecov.io/gh/openzim/ted)
[![PyPI version shields.io](https://img.shields.io/pypi/v/ted2zim.svg)](https://pypi.org/project/ted2zim/)
[![PyPI - Python Version](https://img.shields.io/pypi/pyversions/ted2zim.svg)](https://pypi.org/project/ted2zim)

`ted2zim` creates [ZIM files](https://openzim.org) from [TED talks](https://www.ted.com/talks), to watch them offline: a single talk, all talks of a topic, or a playlist.

It downloads the videos, their thumbnails, subtitles and transcripts, and the photos of the speakers. The ZIM embeds a user interface to browse talks by topic or speaker, search them, and watch them with subtitles in the language of the reader.

| All talks | A talk | On a phone |
|---|---|---|
| ![List of talks, with topics, search and filters](https://raw.githubusercontent.com/openzim/ted/main/docs/screenshots/home.png) | ![A talk, with its player, speaker and transcript](https://raw.githubusercontent.com/openzim/ted/main/docs/screenshots/talk.png) | ![A talk on a phone, in the dark](https://raw.githubusercontent.com/openzim/ted/main/docs/screenshots/phone.png) |

`ted2zim` adheres to openZIM's [Contribution Guidelines](https://github.com/openzim/overview/wiki/Contributing).

`ted2zim` has implemented openZIM's [Python bootstrap, conventions and policies](https://github.com/openzim/_python-bootstrap/blob/main/docs/Policy.md) **v2.0.0**.

## Getting started

The recommended way to run `ted2zim` is its Docker image. You need [Docker](https://docs.docker.com/engine/install/), on an amd64 or arm64 machine.

```sh
docker pull ghcr.io/openzim/ted
```

The examples below write the ZIM in an `output` folder of the current directory. Open it with any [Kiwix reader](https://get.kiwix.org).

A given talk, or several, from their address on ted.com (comma-separated):

```sh
docker run --rm -v "$PWD/output:/output" ghcr.io/openzim/ted \
  ted2zim --links "https://www.ted.com/talks/kwame_anthony_appiah_is_religion_good_or_bad_this_is_a_trick_question" \
  --name "ted_talk_example"
```

A given topic, named as on [ted.com/talks](https://www.ted.com/talks) (several topics are comma-separated, `all` takes them all):

```sh
docker run --rm -v "$PWD/output:/output" ghcr.io/openzim/ted \
  ted2zim --topics "coral reefs" --name "ted_coral-reefs"
```

A given playlist, from the number in its address ([ted.com/playlists/570/…](https://www.ted.com/playlists/570/when_you_need_to_feel_awe_about_the_world_again)):

```sh
docker run --rm -v "$PWD/output:/output" ghcr.io/openzim/ted \
  ted2zim --playlist 570 --name "ted_playlist_awe" --title "TED talks to feel awe"
```

`--name` is required: it identifies the ZIM and names its file, to which the date is added (`ted_coral-reefs_2026-12.zim`).

> [!NOTE]
> Videos are always re-encoded, which is what takes time. On a desktop computer, with the default settings, which favour small and sharp videos, the 14-minute talk above takes about 25 minutes, the eight talks of the playlist about 3 hours and the twelve talks of the topic about 4 hours. The same topic takes 4 minutes with `--format mp4 --quality low --threads 6`, at the cost of sharpness and size.

## Main options

| Option | What it does |
|---|---|
| `--languages fra,deu` | Only keeps talks spoken in these languages |
| `--subtitles all` | Which subtitles to include: `all`, `matching` (those of `--languages`, the default), `none` or a list of languages |
| `--format mp4` | Video format: `webm` (default, smaller) or `mp4` |
| `--quality low` | Quality videos are re-encoded with: `low`, `medium` (webm only) or `high` (default) |
| `--threads 4` | Number of talks processed at the same time (default: 1) |
| `--title`, `--description` | Title (30 characters at most) and description of the ZIM, otherwise based on what was selected |

`ted2zim --help` lists all options, and the [manual](docs/manual.md) tells more about:

- [languages and subtitles](docs/manual.md#languages-and-subtitles)
- [videos: format, quality, and encoding them only once](docs/manual.md#videos)
- [what readers get](docs/manual.md#what-readers-get)
- [how the scraper works, and how it reports progress and failures](docs/manual.md#how-it-works)
- [`ted2zim-multi`, to create one ZIM per topic or per playlist in a single command](docs/manual.md#ted2zim-multi)

<details>

<summary>Run from source code</summary>

> [!WARNING]
> Running from source requires manual setup. Using the Docker image is strongly recommended.

You need Python 3.14, Node.js 26 and [`ffmpeg`](https://ffmpeg.org/). [`deno`](https://deno.com) is only needed for the few talks which have to be downloaded from YouTube.

This repository holds two projects: the scraper, in Python, lives in `scraper/` and the user interface embedded in the ZIMs, in Vue.js, lives in `ui/`.

Build the user interface first; the result lands in `scraper/src/ted2zim/zimui`, from where the scraper picks it up:

```sh
cd ui && npm ci && npm run build && cd ..
```

Install [hatch](https://hatch.pypa.io/), then start a hatch shell from the `scraper` folder: it installs the scraper and its dependencies in an isolated virtual environment.

```sh
pip3 install hatch
cd scraper && hatch shell
ted2zim --help
```

Without `--output`, ZIMs are written in `/output`.

You might be interested in our detailed [Developer Setup](https://github.com/openzim/_python-bootstrap/blob/main/docs/Developer-Setup.md) as well.

</details>

## Development

Before contributing, be sure to check out the [CONTRIBUTING.md](CONTRIBUTING.md) guidelines.

## License

[GPLv3](https://www.gnu.org/licenses/gpl-3.0) or later, see [LICENSE](LICENSE) for more details.
