import logging
import sys

import pytest

from ted2zim import entrypoint
from ted2zim import scraper as scraper_module
from ted2zim.constants import EXIT_CODE_BLOCKED, UsageError
from ted2zim.multi import entrypoint as multi_entrypoint
from ted2zim.ted.client import TedBlockedError


@pytest.fixture
def run_cli(monkeypatch):
    """Runs the command line with a scraper which records what it is given"""

    calls: dict = {"kwargs": None, "runs": 0, "error": None}

    class RecordingScraper(scraper_module.Ted2Zim):
        def __init__(self, **kwargs):
            calls["kwargs"] = kwargs
            # the real constructor decides whether arguments are acceptable
            super().__init__(**kwargs)

        def run(self):
            calls["runs"] += 1
            if calls["error"]:
                raise calls["error"]

    monkeypatch.setattr(scraper_module, "Ted2Zim", RecordingScraper)

    def _run_cli(*args: str) -> int:
        monkeypatch.setattr(sys, "argv", ["ted2zim", *args])
        try:
            entrypoint.main()
        except SystemExit as exc:
            return int(exc.code or 0)
        return 0

    _run_cli.calls = calls  # pyright: ignore[reportFunctionMemberAccess]
    return _run_cli


def test_arguments_of_zimfarm_recipes_are_accepted(run_cli, tmp_path):
    code = run_cli(
        "--topics",
        "augmented reality",
        "--name",
        "ted_mul_augmented-reality",
        "--format",
        "webm",
        "--low-quality",
        "--optimization-cache",
        "",
        "--output",
        str(tmp_path / "output"),
        "--tmp-dir",
        str(tmp_path / "tmp"),
        "--subtitles",
        "all",
        "--publisher",
        "openZIM",
        "--tags",
        "technology",
        "--title",
        "Augmented reality",
        "--description",
        "TED talks about augmented reality",
        "--threads",
        "3",
        "--language-threshold",
        "0.5",
        "--stats-filename",
        str(tmp_path / "stats.json"),
    )
    assert code == 0
    assert run_cli.calls["runs"] == 1
    kwargs = run_cli.calls["kwargs"]
    assert kwargs["topics"] == "augmented reality"
    assert kwargs["video_format"] == "webm"
    assert kwargs["low_quality"] is True
    assert kwargs["quality"] is None
    assert kwargs["subtitles_setting"] == "all"
    assert kwargs["s3_url_with_credentials"] == ""
    assert kwargs["fname"] is None
    assert kwargs["threads"] == 3
    assert kwargs["locale_name"] is None


def test_every_other_argument_reaches_the_scraper(run_cli, tmp_path):
    code = run_cli(
        "--playlist",
        "171",
        "--name",
        "ted_mul_playlist",
        "--languages",
        "fra",
        "--subtitles-enough",
        "--quality",
        "medium",
        "--autoplay",
        "--locale",
        "fra",
        "--long-description",
        "A longer description",
        "--creator",
        "TED",
        "--use-any-optimized-version",
        "--zim-file",
        "playlist_{period}.zim",
        "--no-zim",
        "--keep",
        "--debug",
        "--disable-metadata-checks",
        "--tmp-dir",
        str(tmp_path / "tmp"),
    )
    assert code == 0
    kwargs = run_cli.calls["kwargs"]
    assert kwargs["playlist"] == "171"
    assert kwargs["languages"] == "fra"
    assert kwargs["subtitles_enough"] is True
    assert kwargs["quality"] == "medium"
    assert kwargs["autoplay"] is True
    assert kwargs["locale_name"] == "fra"
    assert kwargs["fname"] == "playlist_{period}.zim"
    assert kwargs["no_zim"] is True
    assert kwargs["keep_build_dir"] is True
    assert kwargs["disable_metadata_checks"] is True
    assert kwargs["use_any_optimized_version"] is True


@pytest.mark.parametrize(
    "args",
    [
        pytest.param(["--name", "x"], id="no_source"),
        pytest.param(
            ["--topics", "a", "--playlist", "1", "--name", "x"], id="two_sources"
        ),
        pytest.param(["--topics", "a"], id="no_name"),
        pytest.param(
            ["--topics", "a", "--name", "x", "--threads", "0"], id="no_thread"
        ),
        pytest.param(
            ["--topics", "a", "--name", "x", "--subtitles", ""], id="no_subtitles"
        ),
        pytest.param(
            ["--topics", "a", "--name", "x", "--language-threshold", "2"],
            id="threshold",
        ),
        pytest.param(
            ["--topics", "a", "--name", "x", "--low-quality", "--quality", "high"],
            id="contradicting_quality",
        ),
        pytest.param(
            ["--topics", "a", "--name", "x", "--format", "mp4", "--quality", "medium"],
            id="no_medium_mp4",
        ),
        pytest.param(["--topics", "a", "--name", "x", "--format", "avi"], id="format"),
    ],
)
def test_wrong_usage_is_refused(run_cli, args):
    assert run_cli(*args) == 2
    assert run_cli.calls["runs"] == 0


def test_failure_exits_with_1(run_cli, tmp_path):
    run_cli.calls["error"] = RuntimeError("No talk could be fetched")
    code = run_cli("--topics", "a", "--name", "x", "--tmp-dir", str(tmp_path))
    assert code == 1


def test_usage_error_is_reported_without_traceback(run_cli, tmp_path, monkeypatch):
    errors: list[str] = []
    tracebacks: list[object] = []
    monkeypatch.setattr(
        logging.Logger, "error", lambda _, message: errors.append(message)
    )
    monkeypatch.setattr(
        logging.Logger, "exception", lambda _, exc: tracebacks.append(exc)
    )
    run_cli.calls["error"] = UsageError("Please set a title with --title")
    code = run_cli("--playlist", "570", "--name", "x", "--tmp-dir", str(tmp_path))
    assert code == 1
    assert errors == ["FAILED. Please set a title with --title"]
    assert not tracebacks


def test_blockage_has_its_own_exit_code(run_cli, tmp_path):
    run_cli.calls["error"] = TedBlockedError("TED keeps refusing our requests")
    code = run_cli("--topics", "a", "--name", "x", "--tmp-dir", str(tmp_path))
    assert code == EXIT_CODE_BLOCKED


def test_bad_argument_value_exits_with_1(run_cli):
    assert run_cli("--topics", "a", "--name", "x", "--languages", "xyz") == 1
    assert run_cli.calls["runs"] == 0


def test_version(run_cli, capsys):
    assert run_cli("--version") == 0
    assert capsys.readouterr().out.startswith("ted2zim ")


@pytest.fixture
def run_multi(monkeypatch):
    calls: dict = {"options": None, "extra_args": None, "error": None, "result": 0}

    class RecordingHandler:
        def __init__(self, options, extra_args):
            calls["options"] = options
            calls["extra_args"] = extra_args

        def run(self):
            if calls["error"]:
                raise calls["error"]
            return calls["result"]

    monkeypatch.setattr("ted2zim.multi.scraper.TedHandler", RecordingHandler)

    def _run_multi(*args: str) -> int:
        monkeypatch.setattr(sys, "argv", ["ted2zim-multi", *args])
        try:
            multi_entrypoint.main()
        except SystemExit as exc:
            return int(exc.code or 0)
        return 0

    _run_multi.calls = calls  # pyright: ignore[reportFunctionMemberAccess]
    return _run_multi


def test_multi_keeps_its_arguments_and_forwards_the_others(run_multi):
    code = run_multi(
        "--topics", "all", "--indiv-zims", "--name-format", "ted_mul_{identity}",
        "--format", "webm", "--low-quality", "--subtitles", "all",
    )  # fmt: skip
    assert code == 0
    assert run_multi.calls["options"]["topics"] == "all"
    assert run_multi.calls["options"]["indiv_zims"] is True
    assert run_multi.calls["extra_args"] == [
        "--format", "webm", "--low-quality", "--subtitles", "all",
    ]  # fmt: skip


@pytest.mark.parametrize(
    "args",
    [
        pytest.param(["--name", "x"], id="nothing_to_scrape"),
        pytest.param(["--topics", "a", "--indiv-zims"], id="no_name_format"),
        pytest.param(
            [
                "--topics",
                "a",
                "--indiv-zims",
                "--name-format",
                "{identity}",
                "--title",
                "T",
            ],
            id="title_in_indiv_mode",
        ),
    ],
)
def test_multi_wrong_usage_is_refused(run_multi, args):
    assert run_multi(*args) == 2


@pytest.mark.parametrize(
    "args",
    [
        pytest.param(["--playlist", "171", "--name", "x"], id="single_playlist"),
        pytest.param(
            ["--links", "https://www.ted.com/talks/a", "--name", "x"], id="links"
        ),
    ],
)
def test_multi_accepts_plain_ted2zim_usage(run_multi, args):
    assert run_multi(*args) == 0
    assert run_multi.calls["extra_args"] == args


def test_multi_exit_codes(run_multi):
    run_multi.calls["result"] = 1
    assert run_multi("--topics", "a") == 1
    run_multi.calls["error"] = TedBlockedError("TED keeps refusing our requests")
    assert run_multi("--topics", "a") == EXIT_CODE_BLOCKED
    run_multi.calls["error"] = RuntimeError("boom")
    assert run_multi("--topics", "a") == 1
