"""Opt-in local text traces, retained for seven local calendar days."""
import json
import re
import uuid
import logging
import threading
from datetime import date, datetime, timedelta

logger = logging.getLogger(__name__)


class Diagnostics:
    def __init__(self, directory):
        self.directory = directory
        self.lock = threading.Lock()
        self.checked = None
        self.developer = (directory.parent / ".local-audio-debug").is_file()
        self.audio_enabled = False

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
        for path in self.directory.glob("clip-*.wav"):
            if not re.fullmatch(r"clip-[0-9]{4}-[0-9]{2}-[0-9]{2}-[a-f0-9]{32}\.wav", path.name):
                continue
            try:
                day = date.fromisoformat(path.name[5:15])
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

    def write(self, enabled, trace, *, audio=None, rate=16000, **fields):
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
                clip = None
                if self.developer and self.audio_enabled and audio is not None:
                    from .audio_recorder import save_wav_16k
                    target = self.directory / f"clip-{now.date()}-{uuid.uuid4().hex}.wav"
                    try:
                        save_wav_16k(audio, target, sample_rate=rate)
                        clip = target
                        record["audio_file"] = target.name
                    except Exception:
                        logger.warning("Cannot save debug audio")
                        target.unlink(missing_ok=True)
                try:
                    with path.open("a", encoding="utf-8") as stream:
                        stream.write(json.dumps(record, ensure_ascii=False) + "\n")
                except Exception:
                    if clip:
                        clip.unlink(missing_ok=True)
                    raise
        except (OSError, ValueError, TypeError):
            logger.warning("Could not write dictation diagnostics")
