import json
import tempfile
import unittest
from pathlib import Path

from breeze_voice.feedback import history, learned_pairs, remember, topic


class ContextFeedback(unittest.TestCase):
    pair = ("晶圓", "金源")
    example = "分析晶圓的營收"

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "feedback.json"

    def record(self, text, accept):
        self.assertTrue(remember(text, *self.pair, accept, self.path))

    def matching(self, text):
        return learned_pairs(text, self.path)

    def test_local_scope_and_reporting_periods(self):
        self.record(self.example, True)
        for text in (self.example, "分析晶圓上個月的營收", "比較晶圓的2026年11月營收",
                     "晶圓本月營收", "比較晶圓的第三季營收，還有其他公司的財報"):
            self.assertEqual(self.matching(text), ([self.pair], set()), text)
        for text in ("晶圓代工產業營收", "分析半導體晶圓的營收", "分析晶圓的代工營收",
                     "分析晶圓製程，另查公司的營收", "分析晶圓的股價",
                     "晶圓製程有很多不同技術與製造成本改善問題可以討論以及營收",
                     "分析晶圓的營收，再談晶圓代工"):
            self.assertEqual(self.matching(text), ([], set()), text)
        self.assertFalse(remember("晶圓代工產業營收", *self.pair, True, self.path))
        data = self.path.read_text("utf8")
        for private in (self.example, "分析", "的營收"):
            self.assertNotIn(private, data)
        self.assertEqual(topic(self.example, self.pair[0]), "finance")

    def test_rejections_are_scoped_and_take_effect_immediately(self):
        for _ in range(3):
            self.record(self.example, True)
        compound = "分析晶圓代工產業營收"
        self.record(compound, False)
        self.assertEqual(self.matching(compound), ([], {self.pair}))
        self.assertEqual(self.matching(self.example), ([self.pair], set()))
        self.record("分析晶圓上個月的營收", False)
        self.assertEqual(self.matching(self.example), ([], {self.pair}))
        self.record(self.example, True)
        self.assertEqual(self.matching(self.example), ([self.pair], set()))
        self.assertEqual(self.matching(compound), ([], {self.pair}))
        row = next(r for r in history(self.path) if r["last_accepted"])
        self.assertEqual((row["yes"], row["no"]), (4, 1))

    def test_legacy_history_requires_reconfirmation(self):
        old = dict(src=self.pair[0], dst=self.pair[1], topic="finance", yes=5, no=1)
        self.path.write_text(json.dumps([old]), "utf8")
        self.assertEqual(history(self.path), [old])
        self.assertEqual(self.matching(self.example), ([], set()))
        old.update(yes=2, no=3)
        self.path.write_text(json.dumps([old]), "utf8")
        self.assertEqual(self.matching(self.example), ([], {self.pair}))
        self.record(self.example, True)
        self.assertEqual(self.matching(self.example), ([self.pair], set()))
        self.assertEqual(len(history(self.path)), 2)

    def test_ambiguous_and_latin_word_boundaries(self):
        pair = ("codecs", "Codex")
        self.assertTrue(remember("使用 codecs 開發程式", *pair, True, self.path))
        self.assertEqual(self.matching("使用 codecs 開發程式"), ([pair], set()))
        for text in ("使用 mycodecs 開發程式", "使用 codecs2 開發程式",
                     "使用 codecs 開發程式，再用 codecs 編寫程式"):
            self.assertEqual(self.matching(text), ([], set()), text)
        self.assertFalse(remember("使用 mycodecs 開發程式", *pair, True, self.path))
        self.assertFalse(remember("晶圓的營收和晶圓的股價", *self.pair, True, self.path))

    def test_reject_without_topic(self):
        self.record("晶圓製造", False)
        self.assertEqual(self.matching("晶圓製造"), ([], {self.pair}))
        self.assertEqual(self.matching(self.example), ([], set()))

    def test_malformed_history(self):
        for invalid in ("null", "{}", "invalid-json", "[null, 1, {}]"):
            self.path.write_text(invalid, "utf8")
            self.assertEqual(history(self.path), [])
            self.assertEqual(self.matching(self.example), ([], set()))
        self.record(self.example, True)
        rows = history(self.path)
        rows[0]["context"] = "arbitrary text"
        self.path.write_text(json.dumps(rows), "utf8")
        self.assertEqual(history(self.path), [])


if __name__ == "__main__":
    unittest.main()
