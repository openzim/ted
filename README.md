# ted2zim

##### Get the best :bulb: TED videos offline :arrow_down:
An offliner to create ZIM :package: files from TED talks

[![CodeFactor](https://www.codefactor.io/repository/github/openzim/ted/badge)](https://www.codefactor.io/repository/github/openzim/ted)
[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](https://www.gnu.org/licenses/gpl-3.0)
[![codecov](https://codecov.io/gh/openzim/ted/branch/main/graph/badge.svg)](https://codecov.io/gh/openzim/ted)
[![PyPI version shields.io](https://img.shields.io/pypi/v/ted2zim.svg)](https://pypi.org/project/ted2zim/)
[![PyPI - Python Version](https://img.shields.io/pypi/pyversions/ted2zim.svg)](https://pypi.org/project/ted2zim)
[![Docker](https://ghcr-badge.egpl.dev/openzim/ted/latest_tag?label=docker)](https://ghcr.io/openzim/ted)

TED (Technology, Entertainment, Design) is a global set of conferences under the slogan "ideas worth spreading". They address a wide range of topics within the research and practice of science and culture, often through storytelling. The speakers are given a maximum of 18 minutes to present their ideas in the most innovative and engaging ways they can. One can eaisly find all the TED videos [here](https://ted.com/talks).

This project is aimed at creating a sustainable solution to make TED accessible offline by creating ZIM files providing these videos in a similar manner like online.

`ted2zim` adheres to openZIM's [Contribution Guidelines](https://github.com/openzim/overview/wiki/Contributing).

`ted2zim` has implemented openZIM's [Python bootstrap, conventions and policies](https://github.com/openzim/_python-bootstrap/docs/Policy.md) **v2.0.0**.

## Getting started :rocket:

#### Install the dependencies
Make sure that you have `python3` (3.14) and `ffmpeg` installed on your system before running the scraper. [deno](https://deno.com) is only needed for the few talks which have to be downloaded from YouTube.

#### Setup the package
One can easily install the PyPI version but let's setup the source version.

First, clone this repository. It holds two projects: the scraper, in Python, lives in `scraper/` and the user interface embedded in the ZIMs, in Vue.js, lives in `ui/`. See [CONTRIBUTING.md](CONTRIBUTING.md) for details.

Build the user interface (Node.js 26 is required); the result lands in `scraper/src/ted2zim/zimui`, from where the scraper picks it up.

```bash
cd ui
npm ci
npm run build
cd ..
```

If you do not already have it on your system, install hatch to build the software and manage virtual environments (you might be interested by our detailed [Developer Setup](https://github.com/openzim/_python-bootstrap/wiki/Developer-Setup) as well).

```bash
pip3 install hatch
```

Start a hatch shell from the `scraper` folder: this will install software including dependencies in an isolated virtual environment.

```bash
cd scraper
hatch shell
```

That's it. You can now run `ted2zim` from your terminal

```bash
ted2zim --topics [TOPICS] --name [NAME]
```

For the full list of arguments, see [this](scraper/src/ted2zim/entrypoint.py) file or run the following
```bash
ted2zim --help
```

**Example usage**
Sample of creating a ZIM for `augmented reality` topic, with a custom name, mp4 format and so on.

```bash
ted2zim --topics="augmented reality" --debug --name="augumented_reality" --format=mp4 --title="Augmented Reality" --description="TED videos in AR category" --creator="TED" --publisher="openzim" --output="output" --keep --low-quality
```

Sample of creating a ZIM for specific URLs, with a custom name, mp4 format and so on.

```bash
ted2zim --links https://www.ted.com/talks/gautam_shah_can_the_metaverse_bring_us_closer_to_wildlife,https://www.ted.com/talks/micaela_mantegna_how_to_stop_the_metaverse_from_becoming_the_internet_s_bad_sequel --debug --name="sample_links" --format=mp4 --title="Sample Links" --description="TED talks from two different URLs" --creator="TED" --publisher="openzim" --output="output" --keep --low-quality
```

This project can also be run with docker. Use the provided [Dockerfile](Dockerfile) or [pre-build images](https://github.com/orgs/openzim/packages/container/package/ted) to run it with Docker. See steps [here](https://docs.docker.com/get-started/part2/).

## Features :robot:
You can create ZIMs for multiple topics (should be same as given [here](https://ted.com/talks)), for a playlist or for a list of talks, choose between different video formats (webm/mp4) and qualities (`--quality low|medium|high`), choose languages and which subtitles to include, and use an S3 based optimization cache so that videos are only encoded once.

#### Languages

A talk is spoken in one language, and TED volunteers translate its title, description and subtitles in many others.

- without `--languages`, all talks are kept, with all their translations;
- `--languages fra,deu` keeps talks spoken in French or German. Add `--subtitles-enough` to also keep talks spoken in another language but translated in French or German;
- `--subtitles` tells which subtitles to include: `all`, `matching` (those of `--languages`, the default), `none`, or a list of languages.

#### How it works

Talks are listed and described through the GraphQL API of ted.com, the one its own website uses. Videos are downloaded from TED's HLS streams, then always re-encoded so that all talks of a ZIM look and weigh alike. The ZIM embeds a Vue.js application, which reads JSON files describing the talks.

`--stats-filename` makes the scraper report its progress in a JSON file.

The scraper exits with code 3 when TED persistently refuses its requests: the run is then worth trying again later.

#### Want more flexibility? There's a multitool
`ted2zim-multi` is an extra command available that allows you to do much more with the scraper. It falls back to `ted2zim` if normal commands are passed. It supports creation of multiple ZIMs with single command for both playlists and topics and even getting metadata from a specified JSON file. It supports the following extra arguments -

- `--indiv-zims` - Allows you to create one zim/topic or one zim/playlist
- `--{name|description|zim-file|title}-format` - Allows you to add custom format for the equivalent `ted2zim` arguments. You can add `{identity}` as a placeholder in these values to get the playlist ID / topic name in it's place (spaces replaced by `-`). You can now also add `{slug}` to get the topic/playlist slug.
- `--metadata-from` - Path to a JSON file containing the metadata.

Should be of the following format:

```bash
{
    "<playlist-id/topic-name-with-underscores>": {
        "name": "sample_name_{identity}",
        "description": "Sample description",
        "title": "Custom title",
        "zim-file": "sample.zim",
        "tags": "tag",
        "creator": "Yourself",
        "build-dir": "/custom_build_dir"
    }
}
```

See `ted2zim-multi --help` for details.

## License :book:

[GPLv3](https://www.gnu.org/licenses/gpl-3.0) or later, see
[LICENSE](LICENSE) for more details.
