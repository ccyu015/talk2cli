"""Private scratch WAVs, separate from opt-in diagnostic recordings."""
import logging
import re
import stat
import uuid

logger = logging.getLogger(__name__)
_NAMES = re.compile(r"(?:clip_\d{13}|mic_test|breeze-[a-f0-9]{32})\.wav")


def scratch_path(directory):
    return directory / f"breeze-{uuid.uuid4().hex}.wav"


def discard(path):
    try:
        path.unlink(missing_ok=True)
    except OSError:
        logger.warning("Cannot remove scratch audio; will retry at startup")


def prepare(directory):
    """Run after acquiring the app's single-instance mutex."""
    directory.mkdir(parents=True, exist_ok=True)
    if directory.is_symlink() or getattr(directory.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise OSError("Unsafe temporary audio directory")
    for path in directory.iterdir():
        if _NAMES.fullmatch(path.name) and not path.is_symlink() and path.is_file():
            discard(path)
