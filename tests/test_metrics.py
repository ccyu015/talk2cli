import unittest

from breeze_voice.pipeline import Recognition, Result
from scripts.replay import ReplayMetrics, normalize, percentile_95


class ReplayNormalizationTests(unittest.TestCase):
    def test_numeric_meaning_is_preserved(self):
        for first, second in (
            ("金額-＄50", "金額＄50"), ("價格<100元", "價格>100元"),
            ("3.5", "35"), (".5", "5"), ("-80", "80"), ("+80", "80"),
            ("報酬率為 - 3.5%", "報酬率為 3.5%"), ("3.5%", "3.5"),
            ("12:30", "1230"), ("12/30", "1230"), ("3~5", "35"),
            ("$100", "100"), ("5‰", "5%"), ("5‱", "5‰"), ("3×5", "35"),
            ("±80", "80"), ("三十%", "三十"), ("3–5", "35"), ("3^5", "35"),
            ("80+", "80"), ("100$", "100"),
        ):
            with self.subTest(first=first, second=second):
                self.assertNotEqual(normalize(first), normalize(second))

    def test_equivalent_formats(self):
        for first, second in (
            ("成交價格 −３．５％。", "成交價格 -3.5%"),
            ("正常 零、〇、一、二。", "0012"),
            ("一二三，零一二三。", "123 0123"),
            ("零.五%", "0.5%"), ("1,000", "1000"),
            ("測試一下 GPU，測試一下 GPU。", "測試一下 gpu 測試一下 gpu"),
        ):
            with self.subTest(first=first, second=second):
                self.assertEqual(normalize(first), normalize(second))
        self.assertNotEqual(normalize("測試一下 GPU，測試一下 GPU。"), normalize("測試一下 GPU"))


class ReplayMetricTests(unittest.TestCase):
    def test_gate_verification_and_timing_only_records(self):
        metrics = ReplayMetrics()

        def record(target, raw, final, hold, trace, elapsed):
            result = Result(Recognition(raw, 0.1, "local"), final, 0.1, hold=hold)
            metrics.record(target, result, trace, elapsed)

        record("-3.5%", "3.5", "-3.5%", False, {}, 1)
        record("3.5", "3.5", "35", False, {"second_error": "RuntimeError"}, 2)
        record("12", "一二", "12", True, {"second_seconds": 0.2, "second_text": "13"}, 3)
        record("12", "13", "13", True,
               {"second_seconds": 0.2, "second_text": "", "second_error": "InvalidText"}, 4)
        record(None, "12", "13", True, {"second_seconds": 0.2, "second_text": "12"}, 5)
        record(None, "12", "12", False, {"second_error": "RuntimeError"}, 6)
        stats = metrics.summary()
        for key, expected in dict(
            clips=6, scored=4, unscored=2, raw=2, final=2, regressions=1,
            correct_pass=1, wrong_pass=1, false_hold=1, correct_hold=1,
            checked=3, failures=3, held=3, verify_success=2, verify_failure=3,
            unscored_held=1, unscored_verify_success=1, unscored_verify_failure=1,
            mean=3.5, p95=5.75, scored_mean=2.5, scored_p95=3.85,
            unscored_mean=5.5, unscored_p95=5.95,
        ).items():
            self.assertEqual(stats[key], expected, key)

    def test_empty_recognition_does_not_paste(self):
        metrics = ReplayMetrics()
        metrics.record("hello", Result(Recognition("", 1., "local"), "", 0.), {}, 1.)
        stats = metrics.summary()
        self.assertEqual(stats["empty"], 1)
        self.assertEqual(stats["wrong_pass"], 0)

    def test_empty_and_single_clip_timing(self):
        stats = ReplayMetrics().summary()
        self.assertEqual(stats["clips"], 0)
        self.assertIsNone(stats["mean"])
        self.assertIsNone(stats["p95"])
        self.assertEqual(percentile_95([1.2345]), 1.234)
        self.assertEqual(percentile_95([10, 1]), 9.55)


if __name__ == "__main__":
    unittest.main()
