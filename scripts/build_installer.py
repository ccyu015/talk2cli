"""Build a per-user Windows bootstrap installer from tracked source files only."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import zipfile

root = Path(__file__).resolve().parents[1]
output = Path(sys.argv[1]).resolve()
output.parent.mkdir(parents=True, exist_ok=True)
compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
with tempfile.TemporaryDirectory() as tmp:
    payload = Path(tmp) / "payload.zip"
    files = subprocess.check_output(["git", "ls-files", "-z", "--", "app.py", "setup.ps1",
        "requirements.txt", "config.example.json", "hotwords.example.txt", "start_background.vbs",
        "start_console.bat", "transcribe_breeze.py", "README*.md", "LICENSE",
        "breeze_voice/*.py", "scripts/*.py"], cwd=root).decode().split("\0")
    with zipfile.ZipFile(payload, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(filter(None, files)):
            if name != "scripts/build_installer.py":
                print(name)
                archive.write(root / name, name)
    subprocess.run([compiler, "/nologo", "/target:winexe", "/codepage:65001",
                    "/reference:System.IO.Compression.dll", "/reference:System.IO.Compression.FileSystem.dll",
                    f"/resource:{payload},payload", f"/out:{output}", root / "scripts/Setup.cs"], check=True)
    subprocess.run([output, "--verify"], check=True)
