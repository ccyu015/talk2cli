"""Synthetic checks for spoken pauses and context-specific selection previews."""
import io
import json
import unittest
from unittest.mock import Mock, patch

from breeze_voice import corrections as c, selection
from breeze_voice.text_polisher import LocalLLMPolisher, remove_hesitations
from breeze_voice.config import AppConfig


class ScopedPreview(unittest.TestCase):
    def setUp(self):
        for module in (selection, c):
            mock = patch.object(module, "learned_pairs", return_value=([], set()))
            mock.start()
            self.addCleanup(mock.stop)

    def test_mixed(self):
        for raw, expected in [
            ("比較難電與僅說營收", "比較南電與景碩營收"),
            ("對比能點於僅說近兩季的股價，央行政策緊縮", "對比南電與景碩近兩季的股價，央行政策緊縮"),
            ("執行城市之前先備份", "執行程式之前先備份"),
            ("按預覽版白修正按鈕", "按預覽反白修正按鈕"),
            ("用 CoreDS 開發軟體，用 Reg 檢索通訊規格", "用 Codex 開發軟體，用 RAG 檢索通訊規格"),
        ]:
            with self.subTest(raw=raw):
                self.assertEqual(selection.preview_draft(raw), expected)
                fragment, pairs = c.prepare(raw, [])
                self.assertEqual(c.apply_ids(fragment, pairs, json.dumps(list(range(1,len(pairs)+1)))), expected)

    def test_numbers_only_in_preview(self):
        text = "程式引用三 G P P 規格第 12 章，禁止推送到 G 二"
        self.assertEqual(selection.preview_draft(text), "程式引用3GPP 規格第 12 章，禁止推送到 GitHub")
        self.assertEqual(c.prepare(text, []), (text, []))
        self.assertIn(("G 二", "GitHub"), c.candidates(text, []))

    def test_unrelated(self):
        for text in ("花園除蟲，央行貨幣政策緊縮，千萬不要動用一千萬元",
                     "執行城市更新計畫", "這個城市適合旅遊", "CoreDS 套件開發 Python",
                     "每個 CCE 有六個 REG 在 3GPP 文件中", "第二組資料上傳到G二",
                     "上傳照片到 G 二", "匯入 .reg 登錄檔與通訊規格",
                     "把報告推送到 G 二號伺服器", "比較門市能點於僅說的營收"):
            self.assertEqual(selection.preview_draft(text), text)
            self.assertEqual(c.prepare(text, []), (text, []))

    @patch("breeze_voice.selection.open_without_redirect")
    def test_unsafe_proposal(self, send):
        model = Mock(is_api_mode=False, base_url="http://127.0.0.1:18432")
        for output in ("執行程式 51 次", "不要執行程式 52 次", "不要執行城市 51 次"):
            send.return_value = io.BytesIO(json.dumps({"choices":[{"message":{"content":output}}]}).encode())
            self.assertEqual(selection.suggest(model, "不要執行城市，限 51 次"), "不要執行程式，限 51 次")

    def test_pauses(self):
        original = "呃，明天呃開會，呃，請準備呃USB 隨身碟。"
        expected = "明天開會，請準備USB 隨身碟。"
        p = LocalLLMPolisher(AppConfig())
        trace = {}
        with patch.object(p, "wait_until_ready") as load:
            self.assertEqual(p.polish(original, trace=trace)[0], expected)
            load.assert_not_called()
            self.assertEqual(trace["raw_text"], original)
            self.assertEqual(trace["rule_text"], expected)
            p.cfg.llm_polish_enabled = False
            self.assertEqual(p.polish(original)[0], original)
        for text in ("請把呃換成啊", "呃。", "那個人就是老師。", "請寫「她說呃你好」", "治療呃逆",
                     "不要不要", "一呃二三", "好 OK 好 OK", "請記錄語助詞呃的出現次數"):
            self.assertEqual(remove_hesitations(text), text)

    @patch("breeze_voice.selection.open_without_redirect")
    def test_rejected_and_literal(self, send):
        model = Mock(is_api_mode=False, base_url="http://127.0.0.1:18432")
        selection.learned_pairs.return_value = ([], {("城市", "程式")})
        for source, output in [("請執行城市", "請執行程式"), ("花園去蟲", "花園去重"),
                               ("3GPP 的 CCE 與 REG", "3GPP 的 CCE 與 RAG")]:
            send.return_value = io.BytesIO(json.dumps({"choices":[{"message":{"content":output}}]}).encode())
            self.assertEqual(selection.suggest(model, source), source)

    def test_policy_and_company(self):
        raw = "對比難定義景碩近兩季股價以及亞航貨幣政策景碩對產業的影響"
        expected = "對比南電與景碩近兩季股價以及央行貨幣政策緊縮對產業的影響"
        self.assertEqual(selection.preview_draft(raw), expected)
        fragment, pairs = c.prepare(raw, [])
        self.assertEqual(c.apply_ids(fragment, pairs, "[1,2,3]"), expected)
        for text in ("談到央行貨幣政策景碩將對股東作出說明",
                     "警方查詢南電與景碩的財報，研判央行貨幣政策緊縮是否影響兩家公司的股價",
                     "警方調查亞航與景碩", "受到央行貨幣政策景碩對獲利保守",
                     "比較難定義景碩的做法", "亞航航班取消", "警方比較南電與景碩的股價"):
            self.assertEqual(selection.preview_draft(text), text)

    def test_casing(self):
        from breeze_voice.text_polisher import clean_asr_rules
        self.assertEqual(clean_asr_rules("用 codex 開發軟體，透過 rag 檢索資料"),
                         "用 Codex 開發軟體，透過 RAG 檢索資料")
        for example in ("程式用 .codex 開發", r"向量索引 C:\\rag\\index", "a wet rag", "程式 my_codex", "檢索 rag_model", "開發 /codex/bin"):
            self.assertEqual(clean_asr_rules(example), example)
