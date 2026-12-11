"""Where the scraper writes: a ZIM file, or a folder for development"""

import datetime as dt
import pathlib
import re
import shutil
import threading
from abc import ABC, abstractmethod
from collections.abc import Sequence

from zimscraperlib.zim import metadata
from zimscraperlib.zim.creator import Creator
from zimscraperlib.zim.dedup import Deduplicator
from zimscraperlib.zim.indexing import IndexData

from ted2zim.constants import get_logger

logger = get_logger()

# Files which often are the same from one talk to another: subtitles of a talk
# in close languages, pictures of a speaker who gave several talks
DEDUPLICATED_PATHS = [r"^videos/.+\.vtt$", r"^speakers/", r"^videos/.+\.webp$"]

MAIN_PATH = "index.html"


class Output(ABC):
    """Receives the files of the ZIM as soon as they are ready"""

    @abstractmethod
    def add_file(
        self,
        path: str,
        *,
        fpath: pathlib.Path | None = None,
        content: str | bytes | None = None,
        mimetype: str | None = None,
        is_front: bool = False,
        delete_fpath: bool = False,
    ) -> None:
        """Adds a file, from disk (fpath) or from memory (content)"""

    @abstractmethod
    def add_search_entry(self, name: str, title: str, content: str, route: str) -> None:
        """Makes a page of the user interface findable through the reader's search"""

    @abstractmethod
    def finish(self, *, success: bool) -> None:
        """Completes the output, or discards it if the run failed"""


class ZimOutput(Output):
    """Writes a ZIM file, item by item

    Nothing is staged on disk: an item is handed to libzim as soon as it is
    added. Safe to use from several threads.
    """

    def __init__(
        self,
        fpath: pathlib.Path,
        *,
        name: str,
        title: str,
        description: str,
        long_description: str | None,
        languages: Sequence[str],
        creator: str,
        publisher: str,
        tags: Sequence[str],
        scraper: str,
        illustration: bytes,
        disable_metadata_checks: bool = False,
    ):
        self.fpath = fpath
        self._lock = threading.Lock()
        metadata.APPLY_RECOMMENDATIONS = not disable_metadata_checks
        fpath.parent.mkdir(parents=True, exist_ok=True)
        self.creator = Creator(
            filename=fpath, main_path=MAIN_PATH, ignore_duplicates=True
        ).config_metadata(
            metadata.StandardMetadataList(
                Name=metadata.NameMetadata(name),
                Title=metadata.TitleMetadata(title),
                Description=metadata.DescriptionMetadata(description),
                LongDescription=(
                    metadata.LongDescriptionMetadata(long_description)
                    if long_description
                    else None
                ),
                Date=metadata.DateMetadata(dt.datetime.now(tz=dt.UTC).date()),
                Language=metadata.LanguageMetadata(list(languages)),
                Creator=metadata.CreatorMetadata(creator),
                Publisher=metadata.PublisherMetadata(publisher),
                Tags=metadata.TagsMetadata(list(tags)) if tags else None,
                Scraper=metadata.ScraperMetadata(scraper),
                Illustration_48x48_at_1=metadata.DefaultIllustrationMetadata(
                    illustration
                ),
            )
        )
        self.deduplicator = Deduplicator(self.creator)
        self.deduplicator.filters = [
            re.compile(pattern) for pattern in DEDUPLICATED_PATHS
        ]
        self.creator.start()

    def add_file(
        self,
        path: str,
        *,
        fpath: pathlib.Path | None = None,
        content: str | bytes | None = None,
        mimetype: str | None = None,
        is_front: bool = False,
        delete_fpath: bool = False,
    ) -> None:
        with self._lock:
            self.deduplicator.add_item_for(
                path,
                fpath=fpath,
                content=content,
                mimetype=mimetype,
                is_front=is_front,
                delete_fpath=delete_fpath,
                # the search index is fed through add_search_entry only
                auto_index=False,
            )

    def add_search_entry(self, name: str, title: str, content: str, route: str) -> None:
        # Readers open what their search finds as a page of its own: this tiny
        # page sends them to the right place of the user interface
        html = (
            f"<html><head><title>{_escape(title)}</title>"
            '<meta http-equiv="refresh" '
            f"content=\"0;URL='../{MAIN_PATH}#/{_escape(route)}'\" />"
            f"</head><body>{_escape(content)}</body></html>"
        )
        with self._lock:
            self.creator.add_item_for(
                path=f"index/{name}",
                title=title,
                content=html,
                mimetype="text/html",
                index_data=IndexData(title=title, content=content),
            )

    def finish(self, *, success: bool) -> None:
        with self._lock:
            if not success:
                # prevents libzim from finalizing an incomplete ZIM
                self.creator.can_finish = False
            self.creator.finish()
        if not success:
            self.fpath.unlink(missing_ok=True)


class FolderOutput(Output):
    """Writes plain files in a folder, which a web server can then serve

    Meant for development: the user interface can be worked on against it
    without building a ZIM.
    """

    def __init__(self, folder: pathlib.Path):
        self.folder = folder
        folder.mkdir(parents=True, exist_ok=True)

    def add_file(
        self,
        path: str,
        *,
        fpath: pathlib.Path | None = None,
        content: str | bytes | None = None,
        mimetype: str | None = None,  # noqa: ARG002
        is_front: bool = False,  # noqa: ARG002
        delete_fpath: bool = False,
    ) -> None:
        target = self.folder / path
        target.parent.mkdir(parents=True, exist_ok=True)
        if fpath is not None:
            if delete_fpath:
                shutil.move(fpath, target)
            else:
                shutil.copyfile(fpath, target)
        elif isinstance(content, str):
            target.write_text(content, encoding="utf-8")
        elif content is not None:
            target.write_bytes(content)
        else:
            raise ValueError(f"Nothing to write at {path}")

    def add_search_entry(self, name: str, title: str, content: str, route: str) -> None:
        """A folder has no search index"""

    def finish(self, *, success: bool) -> None:
        if success:
            logger.info(f"Files are in {self.folder}")


def _escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#x27;")
    )
