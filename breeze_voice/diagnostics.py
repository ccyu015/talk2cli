"""Opt-in local text traces, retained for seven local calendar days."""
import json
import logging
import threading
from datetime import date, datetime, timedelta

logger = logging.getLogger(__name__)


class Diagnostics:
    def __init__(self, directory):
        self.directory = directory
        self.lock = threading.Lock()
        self.checked = None

    def _remove(self, cutoff=None):
        count = 0
        for path in self.directory.glob("dictation-????-??-??.jsonl"):
            try:
                day = date.fromisoformat(path.stem[10:])
            except ValueError:
                continue
            if path.is_file() and not path.is_symlink() and (cutoff is None or day < cutoff):
                path.unlink()
                count += 1
        return count

    def clear(self):
        with self.lock:
            return self._remove()

    def expire(self):
        today = date.today()
        with self.lock:
            if self.checked != today:
                try:
                    self._remove(today - timedelta(days=6))
                    self.checked = today
                except OSError:
                    logger.warning("Could not expire dictation diagnostics")

    def write(self, enabled, trace, **fields):
        if enabled is not True or trace is None:
            return
        try:
            self.expire()
            with self.lock:
                now = datetime.now().astimezone()
                record = dict(time=now.isoformat(timespec="seconds"), **trace, **fields)
                self.directory.mkdir(exist_ok=True)
                path = self.directory / f"dictation-{now.date()}.jsonl"
                if path.is_symlink():
                    raise OSError()
                with path.open("a", encoding="utf-8") as stream:
                    stream.write(json.dumps(record, ensure_ascii=False) + "\n")
        except (OSError, ValueError, TypeError):
            logger.warning("Could not write dictation diagnostics")
