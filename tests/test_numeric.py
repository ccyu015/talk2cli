import unittest
from unittest.mock import Mock

from breeze_voice.config import AppConfig
from breeze_voice.pipeline import Recognition, process, safe_change


class NumericSafety(unittest.TestCase):
    def test_important_changes_are_rejected(self):
        pairs = [
            ("金額-＄50", "金額＄50"), ("價格<100元", "價格>100元"),
            ("報酬率-3.5%", "報酬率3.5%"),
            ("報酬率＋3.5％", "報酬率-3.5%"),
            ("變化- 3.5 %", "變化+ 3.5 %"),
            ("負三點五趴", "正三點五趴"),
            ("0.5元", "5元"),
            (".5元", "5元"),
            ("3 點 5", "3 5"),
            ("營收20%", "營收20"),
            ("營收百分之二十", "營收二十"),
            ("增加5個百分點", "增加5個百分比"),
            ("10 percent", "10"),
            ("價格$50", "價格50"),
            ("0050", "50"),
            ("三千元", "三萬元"),
            ("50股", "50張"),
            ("買進100股", "賣出100股"),
            ("不買入也不賣出", "買入也不賣出"),
            ("increase by 5 percent", "increase by 6 percent"),
            ("營收增加10%", "營收減少10%"),
            ("請sell 10 shares", "請buy 10 shares"),
            ("don't sell", "sell"),
            ("請勿取消", "請取消"),
        ]
        for source, target in pairs:
            with self.subTest(source=source, target=target):
                self.assertFalse(safe_change(source, target))
                self.assertFalse(safe_change(target, source))

    def test_formatting_and_equivalent_digits_still_allowed(self):
        pairs = [
            ("報酬率−3.5％", "報酬率-3.5%。"),
            ("報酬率-3.5 %", "報酬率-3.5%。"),
            ("買進100股", "買進 100 股。"),
            ("不要跑8.12", "不要跑 8.12。"),
            ("零零一二", "0012"),
            ("一、二、三、四", "1234"),
        ]
        for source, target in pairs:
            with self.subTest(source=source, target=target):
                self.assertTrue(safe_change(source, target))

    def recognize_twice(self, text, second, *, suspicious=True, backend="local", enabled=True):
        cfg = AppConfig(second_pass=enabled)
        words, polisher, worker = Mock(), Mock(), Mock()
        polisher.polish.return_value = (text, 0., False)
        segments = ({"avg_logprob": -1.5, "no_speech_prob": .1},) if suspicious else ()
        worker.recognize.side_effect = [Recognition(text, 1., backend, segments), second]
        trace = {}
        result = process(None, cfg, worker, polisher, words, trace)
        return result, trace, worker.recognize.call_count

    def test_failed_review_holds_important_text(self):
        for text in ("1234", "報酬率-3.5%", "不可以刪除", "買入台積電"):
            for second, error in ((RuntimeError("unavailable"), "RuntimeError"),
                                  (Recognition("", 1., "qwen_asr"), "InvalidText"),
                                  (Recognition("<asr_text>", 1., "qwen_asr"), "InvalidText")):
                with self.subTest(text=text, error=error):
                    result, trace, calls = self.recognize_twice(text, second)
                    self.assertTrue(result.hold)
                    self.assertEqual(result.text, text)
                    self.assertEqual(result.alternative, "")
                    self.assertEqual(trace["second_error"], error)
                    self.assertEqual(calls, 2)

    def test_review_gate_unchanged(self):
        failure = RuntimeError("unavailable")
        result, trace, calls = self.recognize_twice("請確認設定", failure)
        self.assertFalse(result.hold)
        self.assertEqual(trace["second_error"], "RuntimeError")
        self.assertEqual(calls, 2)
        for options in ({"suspicious": False}, {"backend": "gemini"}, {"enabled": False}):
            result, trace, calls = self.recognize_twice("買進50股", failure, **options)
            self.assertFalse(result.hold)
            self.assertNotIn("second_error", trace)
            self.assertEqual(calls, 1)

    def test_review_detects_sign_conflict_and_preserves_digit_equivalence(self):
        result, trace, _ = self.recognize_twice("報酬率-3.5%", Recognition("報酬率3.5%", 1., "qwen_asr"))
        self.assertTrue(result.hold)
        self.assertEqual(result.alternative, "報酬率3.5%")
        self.assertNotIn("second_error", trace)
        result, trace, _ = self.recognize_twice("0012", Recognition("零零一二", 1., "qwen_asr"))
        self.assertFalse(result.hold)
        self.assertEqual(result.alternative, "")
        self.assertNotIn("second_error", trace)


if __name__ == "__main__":
    unittest.main()
