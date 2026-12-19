import unittest

from breeze_voice.context_terms import (
    classified_terms, context_hint, correction_span, polish_messages,
    qwen_span, review_terms,
)


class ClauseTests(unittest.TestCase):
    def test_clause_boundaries(self):
        for sep in ("，", "。", "！", "？", "；", ",", "!", "?", ";", ".", "\n"):
            with self.subTest(sep=sep):
                text = f"字典出現重複{sep}花園去蟲"
                self.assertNotIn(("去蟲", "去重"), review_terms(text))
                self.assertIsNone(correction_span(text, "去蟲", "去重"))
                for phrase in (
                    f"公司營收增加{sep}央行政策緊縮",
                    f"論文使用新方法{sep}把 rack 搬走",
                    f"程式更新版本{sep}跟他說 keyhob",
                ):
                    self.assertFalse(context_hint(phrase))

    def test_dedup_mixed(self):
        for sep in ("，", ""):
            text = f"花園去蟲{sep}字典去蟲刪除重複資料"
            self.assertIn(("去蟲", "去重"), review_terms(text))
            self.assertEqual(correction_span(text, "去蟲", "去重"),
                             (text.rfind("去蟲"), text.rfind("去蟲") + 2))
        raw = "字典去蟲刪除重複資料，花園去蟲，盆栽去蟲"
        edited = raw.replace("字典去蟲", "字典去重")
        self.assertEqual(classified_terms(raw, edited), ([("去蟲", "去重")], []))
        self.assertIsNone(correction_span("字典去蟲，詞庫去蟲了五行", "去蟲", "去重"))
        hint = polish_messages(raw, [])[0]["content"]
        self.assertIn("第1子句第1次「去蟲」可能是「去重」", hint)
        self.assertNotIn("第2子句第1次「去蟲」可能是", hint)

    def test_stock_mixed(self):
        for sep in ("，", ""):
            text = f"央行貨幣政策緊縮{sep}比較難念跟緊縮的營收"
            self.assertEqual(correction_span(text, "緊縮", "景碩"),
                             (text.rfind("緊縮"), text.rfind("緊縮") + 2))
        for text in ("比較貨幣政策和緊縮的營收", "央行政策與緊縮的影響股價"):
            self.assertNotIn(("緊縮", "景碩"), review_terms(text))
            self.assertIsNone(correction_span(text, "緊縮", "景碩"))
            self.assertFalse(context_hint(text))
        text = "央行政策緊縮，南電跟緊縮的營收"
        self.assertIn("第2子句第1次「緊縮」", context_hint(text))
        self.assertNotIn("第1子句第1次「緊縮」", context_hint(text))

    def test_qwen(self):
        for text in (
            "我讓千萬分析錯誤",
            "請千萬模型校對文字",
            "使用本機千萬辨識",
            "本機千萬模型",
            "我讓千萬幫我分析，請千萬不要忘記，金額三千萬",
        ):
            with self.subTest(text=text):
                self.assertIn(("千萬", "千問"), review_terms(text))
                start, end = qwen_span(text)
                self.assertEqual(text[start:end], "千萬")
                self.assertEqual(start, text.index("千萬"))
                self.assertEqual(correction_span(text, "千萬", "千問"), (start, end))
        for text in (
            "請千萬幫我分析這些資料",
            "請千萬分析正確",
            "模型需要千萬參數",
            "三千萬",
            "使用三千萬模型",
            "投入千萬台幣開發模型",
            "請千萬不要開啟模型",
            "使用千萬個樣本",
            "先使用模型，請千萬幫我",
        ):
            with self.subTest(text=text):
                self.assertIsNone(qwen_span(text))
                self.assertNotIn(("千萬", "千問"), review_terms(text))
        self.assertIsNone(qwen_span("讓千萬分析，再使用千萬模型"))


if __name__ == "__main__":
    unittest.main()
