"""Optional offline Qwen3-ASR. Loaded only inside the selected ASR worker."""
import importlib.util
from pathlib import Path
import wave

MODEL = "sherpa-onnx-qwen3-asr-0.6B-int8-2026-03-25"
DIRECTORY = Path(__file__).resolve().parents[1] / "models" / MODEL
FILES = ("conv_frontend.onnx", "encoder.int8.onnx", "decoder.int8.onnx",
         "tokenizer/vocab.json", "tokenizer/merges.txt", "tokenizer/tokenizer_config.json")


def available():
    return (all((DIRECTORY / f).is_file() for f in FILES)
            and importlib.util.find_spec("sherpa_onnx") is not None)


class QwenSpeech:
    def __init__(self, folder, hotwords=""):
        import sherpa_onnx
        from opencc import OpenCC
        self.convert = OpenCC("s2tw").convert
        self.model = sherpa_onnx.OfflineRecognizer.from_qwen3_asr(
            conv_frontend=str(folder / FILES[0]), encoder=str(folder / FILES[1]),
            decoder=str(folder / FILES[2]), tokenizer=str(folder / "tokenizer"),
            num_threads=5, hotwords=hotwords, max_total_len=1024, max_new_tokens=384)

    def transcribe(self, path):
        import numpy as np
        with wave.open(str(path), "rb") as f:
            if (f.getframerate(), f.getnchannels(), f.getsampwidth()) != (16000, 1, 2):
                raise ValueError("Expected mono 16 kHz PCM16")
            samples = np.frombuffer(f.readframes(f.getnframes()), dtype="<i2").astype("float32") / 32768
        pieces = []
        # Keep each request below the audio context limit. Cut near a pause.
        while len(samples):
            end = len(samples)
            if end > 25 * 16000:
                frames = samples[20 * 16000:25 * 16000].reshape(-1, 800)
                end = 20 * 16000 + int(np.argmin(np.mean(frames**2, axis=1))) * 800 + 400
            stream = self.model.create_stream()
            stream.accept_waveform(16000, samples[:end])
            self.model.decode_stream(stream)
            pieces.append(stream.result.text.strip())
            samples = samples[end:]
        return self.convert("".join(pieces))
