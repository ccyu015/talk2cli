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

    def test_model(self):
        model = SimpleNamespace(is_api_mode=False, is_loaded=True, base_url="http://127.0.0.1")
        answer = '[["南店","南電"],["不存在","無效"],["南店","a=b"]]'
        reply = {"choices": [{"message": {"content": answer}}]}
        with patch("urllib.request.urlopen", return_value=io.BytesIO(json.dumps(reply).encode())) as call:
            self.assertEqual(local_candidates(model, "今天南店"), [("南店", "南電")])
            model.is_api_mode = True
            with self.assertRaises(RuntimeError):
                local_candidates(model, "今天南店")
            call.assert_called_once()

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

    def test_settings(self):
        with tempfile.TemporaryDirectory() as folder:
            root = tk.Tk()
            root.withdraw()
            self.addCleanup(root.destroy)
            app = Mock()
            app.cfg = SimpleNamespace(hotkey="f9", recording_mode="toggle", idle_unload_minutes=5,
                                      show_hud=True, restore_clipboard=True, llm_polish_enabled=True,
                                      asr_backend="local", llm_backend="local")
            path = Path(folder) / "words"
            app.hotwords = HotwordsManager(path)
            app._reviews = [("扣得斯", "Codex")]
            show(root, app, [("f9", "F9")])
            panel = root.children["preferences"]
            panel.withdraw()
            def descend(widget):
                for child in widget.winfo_children():
                    yield child
                    yield from descend(child)
            self.assertFalse(path.exists())
            next(w for w in descend(panel) if isinstance(w, tk.ttk.Button)
                 and w["text"] == "同意加入熱詞").invoke()
            self.assertEqual(path.read_text("utf8"), "Codex\n")


if __name__ == "__main__":
    unittest.main()
