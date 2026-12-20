"""Synthetic GitHub metadata only. No credentials or network required."""
import unittest

from tools.check_release import ABOUT, check


class ReleaseChecks(unittest.TestCase):
    def setUp(self):
        tag = "v1.0.0-alpha.1"
        exe = f"talk2cli-Setup-{tag}.exe"
        link = f"[download](https://github.com/ccyu015/talk2cli/releases/tag/{tag}) {exe}"
        self.about = ABOUT
        self.title = f"talk2cli {tag} · Windows 語音輸入工具"
        section = f"## {tag}\n\n**talk2cli · Windows 語音輸入工具**\n\n{exe}"
        self.docs = ["**Voice dictation for Windows** " + link,
                     "**Windows 語音輸入工具** " + link,
                     "# Changelog\n\n" + section + "\n\n## v0.9.0\n\nPrevious notes"]
        self.release = dict(tag_name=tag, name=self.title, draft=False, prerelease=True,
                            body="# Changelog\r\n\r\n" + section.replace("\n", "\r\n"),
                            assets=[dict(name=exe), dict(name=exe+".sha256")])

    def test_matching_section(self):
        check(self.docs, self.about, self.release)

    def test_stale_remote_even_with_correct_readmes(self):
        for change in (dict(name=self.title.replace("Windows", "Windows 全系統")),
                       dict(body=self.release["body"] + " outdated"), dict(assets=[]),
                       dict(prerelease=False), dict(assets=self.release["assets"][:1]),
                       dict(draft=True), dict(tag_name="v1.0.1")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                check(self.docs, self.about, self.release | change)
        with self.assertRaises(ValueError):
            check(self.docs, self.about + " extra", self.release)

    def test_mismatched_download_links(self):
        self.docs[1] = self.docs[1].replace("v1.0.0-alpha.1", "v0.9.0")
        with self.assertRaises(ValueError):
            check(self.docs, self.about, self.release)
