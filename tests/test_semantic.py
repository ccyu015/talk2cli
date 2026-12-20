"""Local prompt selection and review-only semantic candidates."""
import io
import json
import unittest
from unittest.mock import Mock, patch

from breeze_voice import corrections, pipeline
from breeze_voice.config import AppConfig
from breeze_voice.text_polisher import LocalLLMPolisher


class Semantic(unittest.TestCase):
    def setUp(self):
        self.cfg = AppConfig()
        self.model = LocalLLMPolisher(self.cfg)
        self.model._state = "ready"
        self.model._proc = Mock()
        self.model._proc.poll.return_value = None
        self.words = Mock()
        self.words.terms.return_value = ["案例"]
        self.words.build_initial_prompt.side_effect = lambda base: (base + " 常用詞彙：案例。").strip()
        self.words.merged_replacements.return_value = {}
        self.worker = Mock()
        self.text = "請整理上個月的測試資料，並把專案進渡寄給辦公室的負責同仁。"
        self.worker.recognize.return_value = pipeline.Recognition(self.text, 1, "local")
        feedback = patch.object(corrections, "learned_pairs", return_value=([], set()))
        self.feedback = feedback.start()
        self.addCleanup(feedback.stop)

    def test_prompt(self):
        self.cfg.llm_polish_enabled = False
        base = self.cfg.initial_prompt
        for backend, duration, prompt, changed in [
                ("local", 5, base, True), ("local", 20, base, True),
                ("local", 4.9, base, False), ("local", 20.1, base, False),
                ("local", 9, "個人提示", False), ("qwen_asr", 9, base, False),
                ("gemini", 9, base, False)]:
            self.cfg.initial_prompt, self.cfg.asr_backend = prompt, backend
            pipeline.process(None, self.cfg, self.worker, self.model, self.words, duration=duration)
            sent = self.worker.recognize.call_args.args[1]
            self.assertEqual("口述內容" in sent, changed)
            self.assertEqual(sent.count("常用詞彙"), 1)
            if not changed:
                self.assertTrue(sent.startswith(prompt))

    @patch("breeze_voice.text_polisher.open_without_redirect")
    def test_review_only(self, send):
        message = dict(content='[["進渡","進度"]]')
        send.return_value = io.BytesIO(json.dumps(dict(choices=[dict(message=message)])).encode())
        result = pipeline.process(None, self.cfg, self.worker, self.model, self.words)
        self.assertEqual(result.text, self.text)
        self.assertEqual(result.suggestions, (("進渡", "進度"),))
        send.assert_called_once()
        self.assertTrue(send.call_args.args[0].full_url.startswith("http://127.0.0.1:"))
        self.assertLessEqual(send.call_args.kwargs["timeout"], 2)
        send.side_effect = TimeoutError()
        result = pipeline.process(None, self.cfg, self.worker, self.model, self.words)
        self.assertEqual((result.text, result.suggestions), (self.text, ()))

    @patch("breeze_voice.text_polisher.open_without_redirect")
    def test_skip(self, send):
        for text in ("好的", "123456", "自然說話。" * 6, "測試" * 200):
            self.model.polish(text, suggestions=[])
        self.cfg.llm_backend = "openai_compatible"
        self.model.polish(self.text, suggestions=[])
        self.cfg.llm_backend = "local"
        self.model._state = "idle"
        with patch.object(self.model, "wait_until_ready") as wait:
            self.model.polish(self.text, suggestions=[])
            wait.assert_not_called()
        send.assert_not_called()

    def test_validation(self):
        for text, pair, words in [
            ("做空單", ["空單","控單"], []),
            ("這是台積電的產品", ["台積電的","台積店的"], ["台積電"]),
            ("測試進渡表", ["進渡","進度"], ["渡表"]),
            ("更換硬碟", ["硬碟","刪除"], []),
            ("進渡和進渡", ["進渡","進度"], []),
            ("貨幣政策緊縮", ["緊縮","景碩"], []),
        ]:
            self.assertEqual(corrections.semantic_options(text, json.dumps([pair]), words, text), [])
        check = lambda msg,raw: corrections.semantic_options(self.text,msg,[],raw)
        for reply in ("{}", "非法", "[true]", "[[1,2]]", '[["進渡","進度"]] trailing'):
            self.assertFalse(check(reply,self.text))
        msg = '[["進渡","進度"]]'
        self.assertFalse(check(msg, "不同的原文"))
        self.feedback.return_value = ([], {("進渡","進度")})
        self.assertFalse(check(msg, self.text))
