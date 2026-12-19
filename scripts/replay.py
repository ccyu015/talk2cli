"""Offline replay. .private/replay.json maps diagnostic filenames to targets (null = timing only)."""
import argparse
import json
import math
from pathlib import Path
import re
from statistics import mean
import sys
import tempfile
import time
import unicodedata
import wave

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from breeze_voice.pipeline import invalid


def normalize(text):
    text = unicodedata.normalize("NFKC", text).casefold().translate(str.maketrans("−‐‑‒–", "-----"))
    text = re.sub(r"\s+", "", text)
    digits = "零〇一二三四五六七八九0-9"
    numbers = digits + "十百千萬万億亿兆兩两"
    # Keep punctuation that changes a numeric value while ignoring dictation punctuation.
    tokens = (rf"\w|[<>=≤≥≠]|[+±\-](?=[$¥€£]?\.?[{numbers}])|\.(?=[{numbers}])"
              rf"|(?<=[{numbers}])[%‰‱°+\-±$¥€£]|(?<=[{numbers}])[:/×÷*=~^](?=[{numbers}])"
              rf"|[$¥€£](?=[+\-±]?\.?[{numbers}])")
    compact = "".join(re.findall(tokens, text)).replace("_", "")
    compact = re.sub(r"^正常(?=[零〇一二三四五六七八九0-9]+$)", "", compact)
    if re.fullmatch(rf"[{digits}+.\-±%‰‱°:/×÷*=~^$¥€£]+", compact):
        return compact.translate(str.maketrans("零〇一二三四五六七八九", "00123456789"))
    return compact


def percentile_95(times):
    """Linear interpolation over the sorted elapsed times, in seconds."""
    if not times:
        return None
    ordered = sorted(times)
    index = (len(ordered) - 1) * 0.95
    lower = math.floor(index)
    upper = math.ceil(index)
    return round(ordered[lower] + (ordered[upper] - ordered[lower]) * (index - lower), 3)


class ReplayMetrics:
    def __init__(self):
        self.scored_times = []
        self.unscored_times = []
        self.counts = dict(raw=0, final=0, regressions=0, checked=0, held=0, failures=0, empty=0,
                           correct_pass=0, wrong_pass=0, false_hold=0, correct_hold=0,
                           verify_success=0, verify_failure=0, unscored_held=0,
                           unscored_verify_success=0, unscored_verify_failure=0)

    def record(self, target, result, trace, elapsed):
        counts = self.counts
        checked = "second_seconds" in trace
        error = "second_error" in trace
        verified = checked and not error and not invalid(trace.get("second_text", ""))
        verify_failed = error or (checked and not verified)
        counts["checked"] += checked
        counts["failures"] += error
        counts["held"] += result.hold
        counts["verify_success"] += verified
        counts["verify_failure"] += verify_failed
        if target is None:
            self.unscored_times.append(elapsed)
            counts["unscored_held"] += result.hold
            counts["unscored_verify_success"] += verified
            counts["unscored_verify_failure"] += verify_failed
            return

        self.scored_times.append(elapsed)
        expected = normalize(target)
        before = normalize(result.recognition.text) == expected
        after = normalize(result.text) == expected
        counts["raw"] += before
        counts["final"] += after
        counts["regressions"] += before and not after
        # Classify the pipeline hold decision against the final candidate's accuracy.
        if result.hold:
            counts["false_hold" if after else "correct_hold"] += 1
        elif not result.text.strip():
            counts["empty"] += 1
        else:
            counts["correct_pass" if after else "wrong_pass"] += 1

    def summary(self):
        times = self.scored_times + self.unscored_times
        return dict(clips=len(times), scored=len(self.scored_times), unscored=len(self.unscored_times),
                    **self.counts, mean=round(mean(times), 3) if times else None,
                    p95=percentile_95(times),
                    scored_mean=round(mean(self.scored_times), 3) if self.scored_times else None,
                    scored_p95=percentile_95(self.scored_times),
                    unscored_mean=round(mean(self.unscored_times), 3) if self.unscored_times else None,
                    unscored_p95=percentile_95(self.unscored_times))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("backend", choices=["local", "qwen_asr"])
    parser.add_argument("--polish", action="store_true")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.verify and args.backend != "local":
        parser.error("--verify requires local Breeze")
    import numpy as np
    from app import ASRWorkerManager, LocalLLMPolisher, normalize_audio, save_wav_16k
    from breeze_voice.config import load_config, HOTWORDS_PATH
    from breeze_voice.hotwords import HotwordsManager
    from breeze_voice.pipeline import process

    cfg = load_config()
    cfg.asr_backend = args.backend
    cfg.second_pass = args.verify
    cfg.llm_backend = "local"
    if args.polish:
        import socket
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            cfg.llm_port = sock.getsockname()[1]
    cfg.llm_polish_enabled = args.polish
    manifest = json.loads((ROOT/".private/replay.json").read_text("utf8"))
    words = HotwordsManager(HOTWORDS_PATH)
    worker = ASRWorkerManager(cfg, lambda: None)
    model = LocalLLMPolisher(cfg, lambda: None)
    metrics = ReplayMetrics()
    try:
        worker.start_async()
        if not worker.wait_until_ready(90):
            raise RuntimeError("ASR unavailable")
        if args.polish:
            model.start_async()
            if not model.wait_until_ready(60):
                raise RuntimeError("LLM unavailable")
        with tempfile.TemporaryDirectory() as folder:
            for name, target in manifest.items():
                if not re.fullmatch(r"clip-[\d-]+[a-f0-9]{32}\.wav", name):
                    raise ValueError("Invalid recording name")
                path = ROOT/"diagnostics"/name
                if not path.is_file() or path.is_symlink():
                    raise ValueError("Missing or expired recording")
                original = None
                with wave.open(str(path)) as wav:
                    duration = wav.getnframes()/wav.getframerate()
                if cfg.auto_gain and args.backend == "local":
                    with wave.open(str(path)) as wav:
                        data = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2")
                    path = Path(folder)/"input.wav"
                    original = data.astype("float32")/32768
                    save_wav_16k(normalize_audio(original.copy())[0], path)
                start = time.monotonic()
                trace = {}
                result = process(path, cfg, worker, model, words, trace, original=original, duration=duration)
                metrics.record(target, result, trace, time.monotonic()-start)
        print(metrics.summary())
    finally:
        worker.unload_vram()
        model.unload_vram()


if __name__ == "__main__":
    main()
