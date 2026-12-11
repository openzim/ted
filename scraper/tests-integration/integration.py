"""Checks on the ZIM built from the reference selection (see README.md)

TED keeps publishing: assertions are on structure and lower bounds, never on
exact totals.
"""

import os
from pathlib import Path

import pytest
from zimscraperlib.zim import Archive

ZIM_FILE_PATH = Path(os.getenv("ZIM_FILE_PATH") or "/output/ted_tests.zim")

# talks of the reference selection which are not expected to ever go away
EXPECTED_TALK_IDS = {"2011"}
# Only one talk of the selection still has a downloadable MP4 file: recent talks
# are published as HLS streams only, which the scraper cannot fetch yet (#117).
# To be raised once it can.
MIN_TALKS = 1


@pytest.fixture(scope="module")
def zim() -> Archive:
    return Archive(ZIM_FILE_PATH)


def test_zim_file_exists():
    assert ZIM_FILE_PATH.is_file()


def test_zim_metadata(zim: Archive):
    assert zim.get_text_metadata("Name") == "ted_mul_tests"
    assert zim.get_text_metadata("Title") == "TED tests"
    assert zim.get_text_metadata("Description") == "TED talks for integration tests"
    assert zim.get_text_metadata("Creator") == "TED"
    assert zim.get_text_metadata("Publisher") == "openZIM"
    assert zim.get_text_metadata("Scraper").startswith("ted2zim ")
    assert "eng" in zim.get_text_metadata("Language").split(",")
    tags = zim.get_text_metadata("Tags").split(";")
    assert "ted" in tags
    assert "_videos:yes" in tags


def test_zim_illustration(zim: Archive):
    assert zim.has_illustration(48)


def test_zim_main_page(zim: Archive):
    main_entry = zim.main_entry
    if main_entry.is_redirect:
        main_entry = main_entry.get_redirect_entry()
    assert main_entry.get_item().mimetype.startswith("text/html")


def test_zim_videos(zim: Archive):
    videos = [
        path
        for path in (zim.get_entry_by_id(i).path for i in range(zim.all_entry_count))
        if path.startswith("videos/") and path.endswith("/video.webm")
    ]
    assert len(videos) >= MIN_TALKS
    for talk_id in EXPECTED_TALK_IDS:
        assert f"videos/{talk_id}/video.webm" in videos
    for path in videos:
        item = zim.get_item(path)
        assert item.mimetype == "video/webm"
        assert item.size > 100_000


def test_zim_subtitles(zim: Archive):
    paths = [zim.get_entry_by_id(i).path for i in range(zim.all_entry_count)]
    subtitles = [path for path in paths if path.endswith(".vtt")]
    assert len(subtitles) >= 20
    english = zim.get_item("videos/2011/subs/subs_en.vtt")
    assert bytes(english.content).startswith(b"WEBVTT")
