"""Read-only check of the GitHub release linked from the committed READMEs."""
import argparse
import base64
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
REPO = "ccyu015/talk2cli"
ABOUT = "Voice dictation for Windows. Dictate in Taiwanese Mandarin, mix in English terms, and keep speech processing on your PC by default."
DOCS = ("README.md", "README.zh-TW.md", "CHANGELOG.md")
OLD = re.compile(r"全\s*系統|system[\s‑–-]*wide", re.I)


def run(*args):
    return subprocess.check_output(args, cwd=ROOT).decode("utf-8")


def api(path=""):
    return json.loads(run("gh", "api", f"repos/{REPO}{path}"))


def linked_tag(readme):
    links = re.findall(r"\]\(([^)]+/releases/tag/[^)]+)\)", readme)
    prefix = f"https://github.com/{REPO}/releases/tag/"
    if len(set(links)) != 1 or not links[0].startswith(prefix):
        raise ValueError("Expected one consistent talk2cli release URL per README")
    tag = links[0][len(prefix):]
    if not re.fullmatch(r"v[0-9][a-zA-Z0-9._-]*", tag):
        raise ValueError("Invalid release tag")
    return tag


def check(docs, about, release):
    en, zh, changes = docs
    tag = linked_tag(en)
    if linked_tag(zh) != tag or release["tag_name"] != tag or release["draft"]:
        raise ValueError("README links must point to the same published release")
    if "-" in tag and not release["prerelease"]:
        raise ValueError("Expected a GitHub pre-release")
    title = release["name"] or ""
    body = release["body"] or ""
    errors = [f"{name}: outdated wording" for name, text in
              zip((*DOCS[:2], "About", "Release title", "Release notes"),
                  (en, zh, about, title, body)) if OLD.search(text)]
    if "**Voice dictation for Windows**" not in en or about != ABOUT:
        errors.append("English subtitle mismatch")
    if "**Windows 語音輸入工具**" not in zh or title != f"talk2cli {tag} · Windows 語音輸入工具":
        errors.append("Chinese subtitle or release title mismatch")
    section = next((s for s in re.split(r"(?m)(?=^## v\d)", changes)
                    if re.match(rf"## {re.escape(tag)}(?:\s|$)", s)), None)
    notes = body.replace("\r\n", "\n").strip().removeprefix("# Changelog").strip()
    if not section or notes != section.replace("\r\n", "\n").strip():
        errors.append("Release notes differ from the matching CHANGELOG section")
    exe = f"talk2cli-Setup-{tag}.exe"
    assets = {a["name"] for a in release["assets"]}
    if not all(exe in text for text in (en, zh, body)) or not {exe, exe + ".sha256"} <= assets:
        errors.append("Installer name or release asset mismatch")
    if errors:
        raise ValueError("\n".join(errors))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--published", action="store_true", help="also verify the remote main commit and files")
    args = parser.parse_args()
    head = run("git", "rev-parse", "HEAD").strip()
    docs = [run("git", "show", f"{head}:{name}") for name in DOCS]
    if args.published:
        if api("/commits/main")["sha"] != head:
            raise ValueError("GitHub main differs from HEAD")
        for name, text in zip(DOCS, docs):
            data = api(f"/contents/{name}?ref=main")
            if base64.b64decode(data["content"]).decode("utf-8") != text:
                raise ValueError(f"GitHub main differs for {name}")
    tag = linked_tag(docs[0])
    check(docs, api()["description"] or "", api(f"/releases/tags/{tag}"))
    print(f"OK {head[:8]} {tag}: READMEs, About, release title, notes and installer")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
