import pathlib

import pytest
from zimscraperlib.zim import Archive

from ted2zim.output import FolderOutput, ZimOutput

# the illustration of real ZIMs, which has to be a 48x48 PNG
ILLUSTRATION = (
    pathlib.Path(__file__).parents[2] / "ui" / "public" / "favicon.png"
).read_bytes()


def make_zim_output(fpath) -> ZimOutput:
    return ZimOutput(
        fpath,
        name="ted_en_tests",
        title="Tests",
        description="A ZIM for tests",
        long_description=None,
        languages=["eng", "fra"],
        creator="TED",
        publisher="openZIM",
        tags=["ted", "_videos:yes"],
        scraper="ted2zim tests",
        illustration=ILLUSTRATION,
        disable_metadata_checks=True,
    )


def test_folder_output(tmp_path):
    output = FolderOutput(tmp_path / "zim")
    source = tmp_path / "source.bin"
    source.write_bytes(b"binary")
    moved = tmp_path / "moved.bin"
    moved.write_bytes(b"moved")

    output.add_file("config.json", content='{"a": 1}')
    output.add_file("videos/1/thumbnail.webp", content=b"webp")
    output.add_file("videos/1/video.webm", fpath=source)
    output.add_file("videos/2/video.webm", fpath=moved, delete_fpath=True)
    output.add_page(
        "plain/talks/a_talk.html", title="A talk", html="<p>A</p>", search_content="A"
    )
    output.finish(success=True)

    folder = tmp_path / "zim"
    assert (folder / "config.json").read_text() == '{"a": 1}'
    assert (folder / "videos/1/thumbnail.webp").read_bytes() == b"webp"
    assert (folder / "videos/1/video.webm").read_bytes() == b"binary"
    assert source.exists()
    assert (folder / "videos/2/video.webm").read_bytes() == b"moved"
    assert not moved.exists()
    assert (folder / "plain/talks/a_talk.html").read_text() == "<p>A</p>"


def test_folder_output_needs_something_to_write(tmp_path):
    with pytest.raises(ValueError, match="Nothing to write"):
        FolderOutput(tmp_path).add_file("config.json")


def test_zim_output(tmp_path):
    fpath = tmp_path / "out" / "tests.zim"
    output = make_zim_output(fpath)
    output.add_file(
        "index.html",
        content="<html><head><title>Tests</title></head></html>",
        mimetype="text/html",
        is_front=True,
    )
    output.add_file("config.json", content='{"a": 1}', mimetype="application/json")
    video = tmp_path / "video.webm"
    video.write_bytes(b"not really a video")
    output.add_file(
        "videos/1/video.webm", fpath=video, mimetype="video/webm", delete_fpath=True
    )
    output.add_page(
        "plain/talks/a_talk.html",
        title="A talk about things",
        html="<html><body>The page of the talk</body></html>",
        search_content="Jane Doe and her zebras",
    )
    output.add_page("plain/all/0.html", title="Tests", html="<html>All</html>")
    output.finish(success=True)

    zim = Archive(fpath)
    assert zim.get_text_metadata("Name") == "ted_en_tests"
    assert zim.get_text_metadata("Language") == "eng,fra"
    assert zim.get_text_metadata("Tags").split(";")[:2] == ["ted", "_videos:yes"]
    assert zim.main_entry.get_item().path == "index.html"
    assert zim.get_item("config.json").mimetype == "application/json"
    assert bytes(zim.get_item("config.json").content) == b'{"a": 1}'
    assert zim.get_item("videos/1/video.webm").mimetype == "video/webm"
    assert not video.exists()

    entry = zim.get_item("plain/talks/a_talk.html")
    assert entry.mimetype == "text/html"
    assert entry.title == "A talk about things"
    assert (
        bytes(entry.content).decode()
        == "<html><body>The page of the talk</body></html>"
    )
    assert zim.get_item("plain/all/0.html").mimetype == "text/html"

    # readers find the page by its title and by what was said to be searched for,
    # and are suggested it; a page which is not searched for is not suggested
    from libzim.search import Query, Searcher  # noqa: PLC0415
    from libzim.suggestion import SuggestionSearcher  # noqa: PLC0415

    def found(text: str) -> list[str]:
        search = Searcher(zim).search(Query().set_query(text))
        return list(search.getResults(0, 10))

    def suggested(text: str) -> list[str]:
        suggestion = SuggestionSearcher(zim).suggest(text)
        return list(suggestion.getResults(0, 10))

    assert found("zebras") == ["plain/talks/a_talk.html"]
    assert found("things") == ["plain/talks/a_talk.html"]
    assert found("page") == []
    assert suggested("A talk") == ["plain/talks/a_talk.html"]
    assert suggested("Tests") == []


def test_zim_output_stores_identical_files_once(tmp_path):
    fpath = tmp_path / "tests.zim"
    output = make_zim_output(fpath)
    output.add_file("index.html", content="<html></html>", mimetype="text/html")
    subtitles = "WEBVTT\n\n00:00:01.000 --> 00:00:02.000\nSame in both languages\n"
    output.add_file("videos/1/subs/ckb.vtt", content=subtitles, mimetype="text/vtt")
    output.add_file("videos/1/subs/kmr.vtt", content=subtitles, mimetype="text/vtt")
    output.add_file("videos/1/subs/en.vtt", content="WEBVTT\n", mimetype="text/vtt")
    # JSON files are not looked at: they are all different
    output.add_file("talks/a.json", content="{}", mimetype="application/json")
    output.add_file("talks/b.json", content="{}", mimetype="application/json")
    output.finish(success=True)

    # the second identical subtitle was added as an alias of the first one
    assert set(output.deduplicator.added_items.values()) == {
        "videos/1/subs/ckb.vtt",
        "videos/1/subs/en.vtt",
    }
    zim = Archive(fpath)
    first = zim.get_entry_by_path("videos/1/subs/ckb.vtt").get_item()
    second = zim.get_entry_by_path("videos/1/subs/kmr.vtt").get_item()
    assert bytes(first.content) == bytes(second.content) == subtitles.encode()


def test_zim_output_is_discarded_on_failure(tmp_path):
    fpath = tmp_path / "tests.zim"
    output = make_zim_output(fpath)
    output.add_file("index.html", content="<html></html>", mimetype="text/html")
    output.finish(success=False)
    assert not fpath.exists()
