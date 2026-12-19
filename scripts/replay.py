"""Offline replay. .private/replay.json maps diagnostic filenames to targets (null = timing only)."""
import argparse
import json
from pathlib import Path
import re
import sys
import tempfile
import time
import wave
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app import ASRWorkerManager, LocalLLMPolisher, normalize_audio, save_wav_16k
from breeze_voice.config import load_config, HOTWORDS_PATH
from breeze_voice.hotwords import HotwordsManager
from breeze_voice.pipeline import process


def normalize(text):
    compact = re.sub(r"[\W_]", "", text.casefold())
    compact = re.sub(r"^正常(?=[零〇一二三四五六七八九0-9]+$)", "", compact)
    if re.fullmatch("[零〇一二三四五六七八九0-9]+", compact):
        return compact.translate(str.maketrans("零〇一二三四五六七八九", "00123456789"))
    return compact


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("backend", choices=["local", "qwen_asr"])
    parser.add_argument("--polish", action="store_true")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.verify and args.backend != "local":
        parser.error("--verify requires local Breeze")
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
    times = []
    checked = held = failed = 0
    total = raw_ok = final_ok = lost = 0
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
                checked += "second_seconds" in trace
                failed += "second_error" in trace
                held += result.hold
                times.append(time.monotonic()-start)
                if target is not None:
                    total += 1
                    before = normalize(result.recognition.text) == normalize(target)
                    after = normalize(result.text) == normalize(target)
                    raw_ok += before
                    final_ok += after
                    lost += before and not after
        print(dict(clips=len(times), scored=total, raw=raw_ok, final=final_ok,
                   regressions=lost, checked=checked, held=held, failures=failed, mean=round(float(np.mean(times)),3)))
    finally:
        worker.unload_vram()
        model.unload_vram()


if __name__ == "__main__":
    main()
