"""Selected-text review uses synthetic inputs, isolated UI and mocked transport."""
import io
import json
import tempfile
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk
import unittest
from unittest.mock import Mock, patch

from breeze_voice.config import AppConfig
from breeze_voice.diagnostics import Diagnostics
from breeze_voice.hotwords import HotwordsManager
from breeze_voice.preferences import show
from breeze_voice import selection, settings_theme


class Selection(unittest.TestCase):
    def test_local_only(self):
        model = Mock(is_api_mode=False, base_url="http://127.0.0.1:18432")
        with patch("breeze_voice.selection.open_without_redirect") as send:
            for result in ("取消部署","不要部署 50","不要部署 5"):
                data = {"choices":[{"message":{"content":result}}]}
                send.return_value = io.BytesIO(json.dumps(data).encode())
                actual = selection.suggest(model,"不要部署 5")
                self.assertEqual(actual, result if result == "不要部署 5" else None)
                self.assertEqual(json.loads(send.call_args.args[0].data)["messages"][1]["content"],"不要部署 5")
            send.reset_mock()
            for invalid in ("  ", "x"*361):
                with self.assertRaises(ValueError):
                    selection.suggest(model, invalid)
            model.is_api_mode=True
            with self.assertRaises(RuntimeError):
                selection.suggest(model,"這段")
            model.is_api_mode=False
            model.base_url="https://example.invalid"
            with self.assertRaises(ValueError):
                selection.suggest(model,"這段")
            send.assert_not_called()

    def setUpPanel(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        data = Path(folder.name)
        self.app = app = Mock(cfg=AppConfig(),diagnostics=Diagnostics(data/"diagnostics"),
                              hotwords=HotwordsManager(data/"words"),_busy_transcribing=False)
        app.recorder.is_recording = app.polisher.is_api_mode = False
        app._reviews=[("raw","前文重念後文"),("other","另一筆")]
        show(root,app,[("f9","F9")])
        panel = root.children["preferences"]
        panel.withdraw()
        def widgets(w):
            for child in w.winfo_children():
                yield child
                yield from widgets(child)
        self.root = root
        self.panel = panel
        self.button = next(w for w in widgets(panel) if isinstance(w,ttk.Button) and w["text"]=="預覽反白修正")
        self.edit = panel.theme_texts[1]
        self.history = next(w for w in widgets(panel) if isinstance(w,ttk.Combobox))

    def wait(self):
        deadline=time.monotonic()+3
        while self.button.instate(["disabled"]) and time.monotonic()<deadline:
            self.root.update()
            time.sleep(.01)
        self.assertFalse(self.button.instate(["disabled"]))

    def test_theme(self):
        self.setUpPanel()
        for dark in (True, False, True):
            settings_theme.apply(self.panel,dark)
            self.root.update()
            self.assertEqual(self.edit.cget("background")=="#15181d",dark)
            self.assertEqual(self.edit.get("1.0","end-1c"),"前文重念後文")
            self.assertEqual(ttk.Style(self.root).theme_use()=="breeze-dark",dark)

    @patch("breeze_voice.preferences.messagebox.askyesno",return_value=False)
    @patch("breeze_voice.selection.suggest",return_value="建議")
    def test_preview(self, suggest, confirm):
        self.setUpPanel()
        edit=self.edit
        self.button.invoke()
        suggest.assert_not_called()
        edit.tag_add("sel","1.2","1.4")
        self.button.invoke()
        self.wait()
        suggest.assert_called_once_with(self.app.polisher,"重念")
        confirm.assert_called_once()
        self.assertEqual(edit.get("1.0","end-1c"),"前文重念後文")
        confirm.return_value=True
        self.button.invoke()
        self.wait()
        self.assertEqual(edit.get("1.0","end-1c"),"前文建議後文")
        edit.edit_undo()
        self.assertEqual(edit.get("1.0","end-1c"),"前文重念後文")
        self.app._copy_text.assert_not_called()

    @patch("breeze_voice.preferences.messagebox.askyesno",return_value=True)
    @patch("breeze_voice.selection.suggest",return_value="建議")
    def test_stale(self, suggest, confirm):
        self.setUpPanel()
        self.edit.tag_add("sel","1.2","1.4")
        self.button.invoke()
        self.edit.insert("end","改")
        self.wait()
        self.assertEqual(self.edit.get("1.0","end-1c"),"前文重念後文改")
        self.edit.tag_add("sel","1.2","1.4")
        self.button.invoke()
        self.history.current(1)
        self.history.event_generate("<<ComboboxSelected>>")
        self.wait()
        self.assertEqual(self.edit.get("1.0","end-1c"),"另一筆")
        confirm.assert_not_called()

        with self.assertRaises(tk.TclError):
            self.edit.edit_undo()

    @patch("breeze_voice.preferences.messagebox.askyesno")
    @patch("breeze_voice.selection.suggest", return_value="建議")
    def test_reselected(self, suggest, confirm):
        self.setUpPanel()
        edit = self.edit
        edit.insert("end", "重念")
        def move_selection(*args, **kwargs):
            edit.tag_remove("sel", "1.0", "end")
            edit.tag_add("sel", "1.6", "1.8")
            return True
        for during_dialog in (False, True):
            edit.tag_remove("sel", "1.0", "end")
            edit.tag_add("sel", "1.2", "1.4")
            confirm.side_effect = move_selection
            self.button.invoke()
            if not during_dialog:
                move_selection()
            self.wait()
            self.assertEqual(confirm.call_count, int(during_dialog))
            self.assertEqual(edit.get("1.0", "end-1c"), "前文重念後文重念")
