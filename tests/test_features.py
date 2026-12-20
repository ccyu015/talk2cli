import io
import json
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from breeze_voice import clipboard_paste as cp
from breeze_voice.learning import differences, local_candidates, save_words
from breeze_voice.hotwords import HotwordsManager
from breeze_voice.preferences import show


class Features(unittest.TestCase):
    def test_changes(self):
        self.assertEqual(differences("今天南店", "今天南電"), [("店", "電")])
        self.assertFalse(differences("今天。", "今天！"))
        self.assertFalse(differences("100", "200"))

    def test_context(self):
        from breeze_voice.context_terms import review_terms, context_hint
        self.assertEqual(review_terms("比較難電跟緊縮的營收，論文用 reg 處理文件"),
                         [("難電", "南電"), ("緊縮", "景碩"), ("reg", "RAG")])
        for phrase in ("貨幣政策緊縮會影響營收", "文件問答使用伺服器 rack", "論文中提到 .reg 登錄檔"):
            self.assertFalse(review_terms(phrase))
            self.assertFalse(context_hint(phrase))
        self.assertFalse(differences("codex", "Codex"))

    def test_mixed_context(self):
        from breeze_voice.context_terms import classified_terms, correction_span, review_terms
        for sep in ("，", ""):
            raw = f"央行貨幣政策緊縮{sep}幫我比較難念跟緊縮的營收，碩士任務使用 reg 處理 3GPP"
            start, end = correction_span(raw, "緊縮", "景碩")
            edited = raw[:start] + "景碩" + raw[end:]
            self.assertIn("政策緊縮", edited)
            self.assertIn(("緊縮", "景碩"), classified_terms(raw, edited)[0])
            self.assertIn(("難念", "南電"), classified_terms(raw, edited)[1])
            self.assertIn(("碩士任務", "碩士論文"), review_terms(raw))
        self.assertIsNone(correction_span("政策緊縮", "緊縮", "景碩"))
        self.assertIsNone(correction_span("兩個詞兩個詞", "詞", "字"))

    def test_model(self):
        model = SimpleNamespace(is_api_mode=False, is_loaded=True, base_url="http://127.0.0.1")
        answer = '[["南店","南電"],["不存在","無效"],["南店","a=b"]]'
        reply = {"choices": [{"message": {"content": answer}}]}
        with patch("breeze_voice.learning.open_without_redirect", return_value=io.BytesIO(json.dumps(reply).encode())) as call:
            self.assertEqual(local_candidates(model, "今天南店"), [("南店", "南電")])
            model.is_api_mode = True
            with self.assertRaises(RuntimeError):
                local_candidates(model, "今天南店")
            call.assert_called_once()

    def test_duplicate_preview(self):
        from breeze_voice.learning import duplicate_preview
        text = "南電\n南電\n\n# 分類\n# 分類\n" + "景碩\n" * 6
        cleaned, removed = duplicate_preview(text)
        self.assertEqual(len(removed), 6)
        self.assertEqual(removed[0], (2, 1, "南電"))
        self.assertEqual(removed[-1], (11, 6, "景碩"))
        self.assertEqual(cleaned, "南電\n\n# 分類\n# 分類\n景碩\n")

    def test_short_digits(self):
        from breeze_voice.text_polisher import clean_asr_rules
        for text in ("一二三四五六", "1 2 3 4 5 6", "123456"):
            self.assertEqual(clean_asr_rules(text), "123456")
        for text in ("一個單字都不一樣", "一二三四個人", "一百二十三"):
            self.assertEqual(clean_asr_rules(text), text)

    def test_dictation_context(self):
        from breeze_voice.context_terms import review_terms
        for a, b, phrase in [("去蟲", "去重", "去蟲了五行，空白行呢"),
                             ("蟲父", "重複", "蟲父的蟲而不是昆蟲"),
                             ("千萬", "千問", "我讓千萬分析錯誤")]:
            self.assertIn((a,b), review_terms(phrase))
        self.assertFalse(review_terms("千萬不要忘了幫小狗去蟲"))

    def test_deduplication(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "words"
            original = "# 台股\n南電\n 南電 \n\n# 台股\n南店 = 南電\n南店=南電\n難電=南電\nRAG\nrag"
            expected = "# 台股\n南電\n\n# 台股\n南店 = 南電\n難電=南電\nRAG\nrag"
            self.assertEqual(save_words(path, "", original), (expected, 2))
            self.assertEqual(path.read_text("utf8"), expected)
            self.assertEqual(save_words(path, expected, expected), (expected, 0))

    def test_repeated_dictation(self):
        from breeze_voice.text_polisher import _needs_llm_polish, clean_asr_rules
        for text in ("好 OK 好 ok", "測試一下 GPU，測試一下 GPU。",
                     " ".join(["804762953"] * 3), "不要 GitHub。不要 GitHub。"):
            self.assertFalse(_needs_llm_polish(clean_asr_rules(text)))
        self.assertTrue(_needs_llm_polish("我想確認這個程式是否完成"))
        self.assertEqual(clean_asr_rules("零一二三，零一二三，零一二三。"), "0123 0123 0123")
        self.assertEqual(clean_asr_rules("一、二、三、四。"), "1234")
        self.assertEqual(clean_asr_rules("8765432100"*3), "8765432100"*3)
        for text in ("成交價是 123.45 元", "版本一、二、三", "123.45", "一萬二千三百"):
            self.assertEqual(clean_asr_rules(text), text)

    def test_qwen_audio_chunks(self):
        import wave
        import numpy as np
        from breeze_voice.qwen_speech import QwenSpeech
        model = QwenSpeech.__new__(QwenSpeech)
        model.convert = lambda text: text
        model.model = Mock()
        stream = model.model.create_stream.return_value
        stream.result.text = "中文"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "clip.wav"
            with wave.open(str(path), "wb") as wav:
                wav.setparams((1, 2, 16000, 0, "NONE", "none"))
                wav.writeframes(np.zeros(16000 * 55, dtype="<i2").tobytes())
            self.assertEqual(model.transcribe(path), "中文中文中文")
            self.assertEqual(sum(len(call.args[1]) for call in stream.accept_waveform.call_args_list), 55*16000)

    def test_asr_terms(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "terms"
            path.write_text("南店=南電\n南電\nPython\n# 註解", encoding="utf8")
            self.assertEqual(HotwordsManager(path).asr_terms(), "南電,Python")

    def test_dictionary(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "words"
            save_words(path, "", "南店=南電")
            self.assertEqual(HotwordsManager(path).merged_replacements(), {"南店":"南電"})
            with self.assertRaises(ValueError):
                save_words(path, "", "覆蓋")
            with self.assertRaises(ValueError):
                save_words(path, "南店=南電", "a=b\na=c")
            self.assertEqual(path.read_text("utf8"), "南店=南電")

    def test_elevated_copy_respects_history(self):
        with (patch.object(cp, "inspect_foreground_window", return_value=("app", True)),
              patch.object(cp, "is_current_process_elevated", return_value=False),
              patch.object(cp, "set_clipboard_text", return_value=True) as write):
            for restore in (True, False):
                self.assertTrue(cp.paste_text_at_cursor("sample", restore=restore).uac_blocked)
                write.assert_called_with("sample", exclude_from_history=restore)

    def test_focus(self):
        with patch.object(cp, "foreground_handle", side_effect=[2, 1, 2]), \
             patch.object(cp, "inspect_foreground_window", return_value=("x", False)), \
             patch.object(cp, "set_clipboard_text", return_value=True) as write, \
             patch.object(cp, "send_paste_chord") as paste:
            for _ in range(2):
                result = cp.paste_text_at_cursor("x", expected_window=1, restore=False)
                self.assertEqual(result.method, "focus_changed")
            write.assert_called_once()
            paste.assert_not_called()

    def test_logging(self):
        from datetime import date, timedelta
        from breeze_voice.config import AppConfig, load_config, save_config
        from breeze_voice.diagnostics import Diagnostics
        from breeze_voice.text_polisher import LocalLLMPolisher
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            path = base / "config.json"
            path.write_text("{}", encoding="utf8")
            cfg = load_config(path)
            self.assertFalse(cfg.dictation_log)
            log = Diagnostics(base / "diagnostics")
            log.write(cfg.dictation_log, {"raw_text": "private"})
            self.assertFalse(log.directory.exists())
            cfg.dictation_log = True
            save_config(cfg, path)
            self.assertTrue(load_config(path).dictation_log)
            model = LocalLLMPolisher(AppConfig(full_rewrite=True))
            trace = {}
            result = {"choices":[{"message":{"content":"這是一個科學功能"}}]}
            with patch.object(model, "wait_until_ready", return_value=True), patch(
                    "breeze_voice.text_polisher.open_without_redirect", return_value=io.BytesIO(json.dumps(result).encode())):
                final, _, used = model.polish("這是一個可選功能", trace=trace)
            self.assertTrue(used)
            log.write(True, trace, final_text=final)
            file = next(log.directory.glob("*.jsonl"))
            data = json.loads(file.read_text("utf8"))
            self.assertIn("可選", data["raw_text"])
            self.assertIn("可選", data["rule_text"])
            self.assertIn("科學", data["llm_output"])
            self.assertIn("科學", data["final_text"])
            log.write(False, trace)
            self.assertEqual(len(file.read_text("utf8").splitlines()), 1)
            for age in (6, 7):
                (log.directory / f"dictation-{date.today()-timedelta(days=age)}.jsonl").touch()
            other = log.directory / "other.jsonl"
            other.touch()
            Diagnostics(log.directory).expire()
            self.assertEqual(log.clear(), 2)
            self.assertTrue(other.exists())

    def test_local_audio(self):
        import numpy as np
        import wave
        from datetime import date, timedelta
        from breeze_voice.diagnostics import Diagnostics
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            directory = base / "diagnostics"
            sound = np.zeros(1600, dtype=np.float32)
            log = Diagnostics(directory)
            self.assertFalse(log.developer)
            (base / ".local-audio-debug").touch()
            log = Diagnostics(directory)
            log.write(True, {}, audio=sound)
            self.assertFalse(list(directory.glob("*.wav")))
            log.audio_enabled = True
            log.write(False, {}, audio=sound)
            self.assertFalse(list(directory.glob("*.wav")))
            log.write(True, {}, audio=sound)
            data = next(directory.glob("*.jsonl")).read_text("utf8").splitlines()
            clip = directory / json.loads(data[-1])["audio_file"]
            with wave.open(str(clip)) as wf:
                self.assertEqual(wf.getnframes(), 1600)
            old = directory / ("clip-" + str(date.today()-timedelta(days=7)) + "-" + "a"*32 + ".wav")
            old.touch()
            fresh = Diagnostics(directory)
            self.assertFalse(fresh.audio_enabled)
            fresh.expire()
            self.assertFalse(old.exists())
            self.assertEqual(fresh.clear(), 2)
            self.assertFalse(clip.exists())

    def test_settings(self):
        self.check_settings(True)

    def test_public_settings(self):
        self.check_settings(False)

    def check_settings(self, developer):
        from breeze_voice.diagnostics import Diagnostics
        with tempfile.TemporaryDirectory() as folder:
            root = tk.Tk()
            root.withdraw()
            self.addCleanup(root.destroy)
            app = Mock()
            if developer:
                (Path(folder) / ".local-audio-debug").touch()
            app.diagnostics = Diagnostics(Path(folder) / "diagnostics")
            app.cfg = SimpleNamespace(dictation_log=False, hotkey="f9", recording_mode="toggle", idle_unload_minutes=5,
                                      show_hud=True, restore_clipboard=True, llm_polish_enabled=True,
                                      asr_backend="local", llm_backend="local")
            path = Path(folder) / "words"
            app.hotwords = HotwordsManager(path)
            app._reviews = [("扣得斯", "Codex", ())]
            from PIL import Image
            show(root, app, [("f9", "F9")], Image.new("RGBA", (64, 64), "green"))
            panel = root.children["preferences"]
            panel.withdraw()
            root.update_idletasks()
            def descend(widget):
                for child in widget.winfo_children():
                    yield child
                    yield from descend(child)
            switch = next(w for w in descend(panel) if isinstance(w, tk.ttk.Checkbutton)
                          and "儲存辨識文字" in w["text"])
            app.recorder.is_recording = app._busy_transcribing = False
            app._toggle_bool_setting.side_effect = lambda field: lambda: setattr(
                app.cfg, field, not getattr(app.cfg, field))
            self.assertFalse(switch.instate(["selected"]))
            switch.invoke()
            self.assertTrue(app.cfg.dictation_log)
            audio = [w for w in descend(panel) if isinstance(w, tk.ttk.Checkbutton)
                     and "同步儲存" in w["text"]]
            self.assertEqual(len(audio), int(developer))
            if developer:
                audio[0].invoke()
                self.assertTrue(app.diagnostics.audio_enabled)
            switch.invoke()
            self.assertFalse(app.diagnostics.audio_enabled)
            self.assertFalse(app.cfg.dictation_log)
            self.assertFalse(path.exists())
            self.assertTrue(panel.mic_icon)
            next(w for w in descend(panel) if isinstance(w, tk.ttk.Button)
                 and w["text"] == "修正並加入熱詞").invoke()
            self.assertEqual(path.read_text("utf8"), "Codex\n")
            app._reviews = [("比較難電跟緊縮的營收", "比較南電跟景碩的營收", ())]
            show(root, app, [("f9", "F9")])
            boxes = [w for w in descend(panel) if isinstance(w, tk.ttk.Combobox)]
            self.assertIn("景碩", str(boxes[1]["values"]))
            edits = [w for w in descend(panel) if isinstance(w, tk.Entry)
                     and not isinstance(w, tk.ttk.Combobox)]
            edits[0].delete(0,"end")
            edits[0].insert(0,"營收")
            edits[1].delete(0,"end")
            edits[1].insert(0,"股價")
            next(w for w in descend(panel) if isinstance(w, tk.ttk.Button)
                 and w["text"] == "只改本段").invoke()
            self.assertTrue(any("股價" in w.get("1.0", "end") for w in descend(panel) if isinstance(w, tk.Text)))
            self.assertEqual(path.read_text("utf8"), "Codex\n")
            phrase = "政策緊縮，比較南電跟緊縮的營收"
            app._reviews = [(phrase, phrase, ())]
            panel.review_latest()
            with patch("breeze_voice.preferences.message", return_value=True):
                next(w for w in descend(panel) if isinstance(w, tk.ttk.Button)
                     and w["text"] == "有新紀錄").invoke()
            next(w for w in descend(panel) if isinstance(w, tk.ttk.Button)
                 and w["text"] == "修正並加入熱詞").invoke()
            self.assertTrue(any("政策緊縮，比較南電跟景碩的營收" in w.get("1.0", "end")
                                for w in descend(panel) if isinstance(w, tk.Text)))
            self.assertEqual(path.read_text("utf8"), "景碩\nCodex\n")
            sample = "用 codecs 開發程式"
            app._reviews = [(sample, sample, ())]
            controls = {w["text"]:w for w in descend(panel) if isinstance(w, tk.ttk.Button)}
            with patch("breeze_voice.preferences.message", return_value=True):
                controls["有新紀錄"].invoke()
            self.assertIn("Codex", str(boxes[1]["values"]))
            controls["修正並複製"].invoke()
            app._copy_text.assert_called_once_with("用 Codex 開發程式")
            self.assertEqual(path.read_text("utf8"), "景碩\nCodex\n")
            editor = next(w for w in descend(panel) if isinstance(w, tk.Text)
                          and w.get("1.0", "end-1c") == "景碩\nCodex\n")
            editor.insert("end", "南電\n南電\n")
            buttons = {w["text"]:w for w in descend(panel) if isinstance(w, tk.ttk.Button)}
            buttons["移除重複"].invoke()
            self.assertEqual(editor.get("1.0", "end-1c"), "景碩\nCodex\n南電\n")
            self.assertEqual(path.read_text("utf8"), "景碩\nCodex\n")
            buttons["儲存字典"].invoke()
            self.assertEqual(path.read_text("utf8"), "景碩\nCodex\n南電\n")


if __name__ == "__main__":
    unittest.main()
