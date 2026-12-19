"""Optional Qwen3-ASR install: pinned CPU wheels + checksum-verified model."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import shutil

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from breeze_voice.qwen_speech import DIRECTORY, FILES, MODEL

URL = f"https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/{MODEL}.tar.bz2"
SHA = "393f8a14e2f5fb96746aaab342997a40641001fbd5bf9592a080a8329178ee96"


def install():
    if sys.prefix == sys.base_prefix:
        raise RuntimeError("Run with the project .venv Python")
    subprocess.run([sys.executable, "-m", "pip", "install", "--only-binary=:all:", "--no-deps",
                    "sherpa-onnx==2.0.4", "sherpa-onnx-core==2.0.4"], check=True)
    if DIRECTORY.exists():
        if not all((DIRECTORY / f).is_file() for f in FILES):
            raise RuntimeError(f"Incomplete existing model at {DIRECTORY}")
        return
    DIRECTORY.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=DIRECTORY.parent) as tmp:
        archive = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tmp) / "model.tar.bz2"
        if len(sys.argv) == 1:
            urllib.request.urlretrieve(URL, archive)
        with archive.open("rb") as data:
            if hashlib.file_digest(data, "sha256").hexdigest() != SHA:
                raise ValueError("Model checksum mismatch")
        with tarfile.open(archive, "r|bz2") as tar:
            for member in tar:
                name = member.name.removeprefix("./")
                if member.isfile() and name in {f"{MODEL}/{f}" for f in FILES}:
                    target = Path(tmp) / name
                    target.parent.mkdir(exist_ok=True, parents=True)
                    with tar.extractfile(member) as src, target.open("xb") as dst:
                        shutil.copyfileobj(src, dst)
        staged = Path(tmp) / MODEL
        if not all((staged / f).is_file() for f in FILES):
            raise ValueError("Missing model files")
        staged.rename(DIRECTORY)


if __name__ == "__main__":
    install()
