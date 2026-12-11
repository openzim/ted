"""S3 cache of optimized files, shared by all runs of the scraper"""

import pathlib

from kiwixstorage import KiwixStorage
from pif import get_public_ip

from ted2zim.constants import get_logger

logger = get_logger()


class OptimizationCache:
    """Files which are expensive to produce are stored on S3 and reused

    An entry is only reused when produced by the same version of the encoding
    settings, unless any_version is set.
    """

    def __init__(self, url_with_credentials: str, *, any_version: bool = False):
        self.storage = KiwixStorage(url_with_credentials)
        self.any_version = any_version

    def check_credentials(self) -> bool:
        logger.info("Testing S3 Optimization Cache credentials")
        if self.storage.check_credentials(
            list_buckets=True, bucket=True, write=True, read=True, failsafe=True
        ):
            logger.info(
                f"Using cache: {self.storage.url.netloc} with bucket: "
                f"{self.storage.bucket_name}"
            )
            return True
        logger.error("S3 cache connection error testing permissions.")
        logger.error(f"  Server: {self.storage.url.netloc}")
        logger.error(f"  Bucket: {self.storage.bucket_name}")
        logger.error(f"  Key ID: {self.storage.params.get('keyid')}")
        logger.error(f"  Public IP: {get_public_ip()}")
        return False

    def download(self, key: str, fpath: pathlib.Path, version: str | int) -> bool:
        """Whether the entry was found and downloaded to fpath"""

        try:
            if self.any_version:
                found = self.storage.has_object(key, self.storage.bucket_name)
            else:
                found = self.storage.has_object_matching_meta(
                    key, tag="encoder_version", value=f"v{version}"
                )
            if not found:
                return False
            fpath.parent.mkdir(parents=True, exist_ok=True)
            self.storage.download_file(key, fpath)
        except Exception as exc:
            logger.warning(f"{key} failed to download from cache: {exc}")
            fpath.unlink(missing_ok=True)
            return False
        logger.debug(f"Downloaded {key} from cache")
        return True

    def upload(self, key: str, fpath: pathlib.Path, version: str | int) -> bool:
        """Whether fpath was stored in the cache"""

        try:
            self.storage.upload_file(
                fpath, key, meta={"encoder_version": f"v{version}"}
            )
        except Exception as exc:
            logger.warning(f"{key} failed to upload to cache: {exc}")
            return False
        logger.debug(f"Uploaded {key} to cache")
        return True
