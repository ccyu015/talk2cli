"""Synthetic checks through candidate selection, model response and review."""
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from breeze_voice import corrections as c
from breeze_voice.config import AppConfig
from breeze_voice.text_polisher import LocalLLMPolisher


class Review(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)/"feedback.json"

    def options(self, text, words=()):
        return c.allowed(text, c.candidates(text, words, self.path), self.path)

    def test_model_name_and_amount(self):
        text = "請使用千萬模型，預算一千萬元，千萬不要下單。"
        self.assertEqual(c.apply_ids(text, self.options(text), "[1]"),
                         "請使用千問模型，預算一千萬元，千萬不要下單。")
        for value in ["一千萬元", "千萬不要刪除", "這次需要千萬預算"]:
            self.assertEqual(c.apply_ids(value,[("千萬","千問")],"[1]"),value)

    def test_local_terms(self):
        for phrase, pair in [
            ("用 codecs 開發程式",("codecs","Codex")),
            ("執行 Pyton 腳本",("Pyton","Python")),
            ("推送到 git hup",("git hup","GitHub")),
            ("開啟 check GPT 對話",("check GPT","ChatGPT")),
            ("向量檢索使用 reg",("reg","RAG")),
        ]:
            with self.subTest(phrase=phrase):
                self.assertIn(pair,self.options(phrase))
                self.assertEqual(c.apply_ids(phrase,[pair],"[1]"),phrase.replace(*pair))

    def test_unsafe_context(self):
        for phrase in ["查閱 codecs", "ARM Cortex 處理器開發", "拍攝 Python 教學影片",
                       "先幫花園去蟲，晚上再整理字典重複的項目", "文件問答使用伺服器 rack",
                       "查閱 codecs，下午開發程式", "查閱 codecs. 下午開發程式", "Python import codecs", "今天可以拍攝", "使用 R 語言做統計",
                       "編解碼器 codecs 的程式碼", "票價千萬元，千萬不要開啟模型"]:
            self.assertFalse(self.options(phrase,["Codex","Python","RAG"]),phrase)

    def test_accept_then_reject_through_polisher(self):
        text = "分析晶圓的營收"
        pair = ("晶圓","金源")
        polisher = LocalLLMPolisher(AppConfig())
        def choose_one(*args, **kwargs):
            return io.BytesIO(json.dumps({"choices":[{"message":{"content":"[1]"}}]}).encode())
        from breeze_voice.feedback import learned_pairs
        with (patch.object(c,"learned_pairs",side_effect=lambda text,path:learned_pairs(text,self.path)),
              patch.object(polisher,"wait_until_ready",return_value=True),
              patch("breeze_voice.text_polisher.open_without_redirect",side_effect=choose_one) as call):
            self.assertEqual(polisher.polish(text)[0],text)
            self.assertTrue(c.remember(text,*pair,True,self.path))
            self.assertEqual(polisher.polish(text)[0],"分析金源的營收")
            other = "晶圓代工產業營收創新高"
            self.assertEqual(polisher.polish(other)[0],other)
            self.assertTrue(c.remember(text,*pair,False,self.path))
            self.assertEqual(polisher.polish(text)[0],text)
            call.assert_not_called()

    def test_only_manual_duplicate_correction(self):
        text = "查閱 codecs，查閱 codecs。"
        self.assertFalse(self.options(text))
        spans = c.manual_spans(text, "codecs", "Codex")
        for i,j in reversed(spans):
            text = text[:i]+"Codex"+text[j:]
        self.assertEqual(text,"查閱 Codex，查閱 Codex。")
        self.assertFalse(c.manual_spans("查閱 codecs，匯出 codecs。","codecs","Codex"))

    def test_accepted_pairs_cannot_bypass_exclusions(self):
        for reference, pair, blocked in [
            ("使用 codecs 開發程式", ("codecs","Codex"),"使用 codecs 開發影音編解碼器程式"),
            ("分析南店的營收", ("南店","南電"),"分析南店的營收比北店多多少"),
            ("分析南店的營收", ("南店","南電"),"台南店與台北店營收"),
            ("用千萬幫我分析股票", ("千萬","千問"),"用千萬幫我買股票剩下的錢存銀行"),
        ]:
            with self.subTest(blocked=blocked):
                self.assertTrue(c.remember(reference,*pair,True,self.path))
                self.assertEqual(c.prepare(blocked,[],self.path),(blocked,[]))

    def test_one_call_mirrors_identical_clauses(self):
        model = LocalLLMPolisher(AppConfig())
        data = {"choices":[{"message":{"content":"[1]"}}]}
        with (patch.object(c, "learned_pairs", return_value=([],set())),
              patch.object(model,"wait_until_ready",return_value=True),
              patch("breeze_voice.text_polisher.open_without_redirect",
                    return_value=io.BytesIO(json.dumps(data).encode())) as call):
            self.assertEqual(model.polish("測試開啟 check GPT。測試開啟 check GPT。")[0],
                             "測試開啟 ChatGPT。測試開啟 ChatGPT。")
            self.assertEqual(model.polish("週末拍攝，週末拍攝。")[0],"週末拍攝，週末拍攝。")
            self.assertEqual(model.polish("查閱 codecs，查閱 codecs。")[0],"查閱 codecs，查閱 codecs。")
            call.assert_called_once()
