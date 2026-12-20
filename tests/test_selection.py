"""Selected-text review uses synthetic inputs, isolated UI and mocked transport."""
import gc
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
    @patch("breeze_voice.feedback.history", return_value=[])
    def test_local_only(self, _history):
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
        # Dispose any old Tk cycles on the owning thread before spawning workers.
        gc.collect()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        data = Path(folder.name)
        self.app = app = Mock(cfg=AppConfig(),diagnostics=Diagnostics(data/"diagnostics"),
                              hotwords=HotwordsManager(data/"words"),_busy_transcribing=False)
        app.recorder.is_recording = app.polisher.is_api_mode = False
        app._reviews=[("raw","前文重念後文",()),("other","另一筆",())]
        show(root,app,[("f9","F9")])
        panel = root.children["preferences"]
        panel.withdraw()
        def widgets(w):
            for child in w.winfo_children():
                yield child
                yield from widgets(child)
        self.root = root
        self.panel = panel
        self.button = next(w for w in widgets(panel) if isinstance(w,ttk.Button) and w["text"]=="AI 校對")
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
            style = ttk.Style(self.root)
            self.assertEqual(style.theme_use() == "breeze-dark", dark)
            for text in self.panel.theme_texts:
                scrollbar = next(w for w in text.master.winfo_children() if isinstance(w, ttk.Scrollbar))
                self.assertIsInstance(text.master, ttk.Frame)
                self.assertEqual(str(scrollbar["orient"]), "vertical")
                self.assertEqual(style.lookup("Vertical.TScrollbar", "troughcolor") == "#15181d", dark)

    def test_theme_applied_before_first_map(self):
        deiconify = tk.Toplevel.deiconify
        appearance = []

        def inspect(window):
            appearance.append((window.state(), window.dark_mode, window.theme_texts[0]["background"]))
            return deiconify(window)

        with patch("breeze_voice.settings_theme.prefers_dark", return_value=True), \
                patch.object(tk.Toplevel, "deiconify", inspect):
            self.setUpPanel()
        self.assertEqual(appearance, [("withdrawn", True, "#15181d")])

    def test_confirmation_dialog_theme_and_cancel(self):
        self.setUpPanel()
        self.panel.deiconify()
        self.root.update_idletasks()
        def widgets(parent):
            for child in parent.winfo_children():
                yield child
                yield from widgets(child)

        for dark, accept in ((True, False), (False, True)):
            observed = []
            def respond():
                dialog = self.panel.children["selection_preview"]
                buttons = {w["text"]: w for w in widgets(dialog) if isinstance(w, ttk.Button)}
                try:
                    observed.append((dialog.dark_mode, [t["background"] for t in dialog.theme_texts],
                                     [t.get("1.0", "end-1c") for t in dialog.theme_texts],
                                     str(buttons["保留原文"]["default"]), dialog.grab_current() == dialog))
                    buttons["套用修正" if accept else "保留原文"].invoke()
                finally:
                    if dialog.winfo_exists():
                        dialog.destroy()
            with patch("breeze_voice.settings_theme.prefers_dark", return_value=dark):
                settings_theme.apply(self.panel, dark)
                self.panel.after(30, respond)
                self.assertEqual(settings_theme.confirm_selection(self.panel, "原文", "建議"), accept)
            color = "#15181d" if dark else "SystemWindow"
            self.assertEqual(observed, [(dark, [color, color], ["原文", "建議"], "active", True)])

    @patch("breeze_voice.preferences.confirm_selection",return_value=False)
    @patch("breeze_voice.selection.suggest",return_value="建議")
    def test_preview(self, suggest, confirm):
        self.setUpPanel()
        edit=self.edit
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

    @patch("breeze_voice.preferences.confirm_selection",return_value=True)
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
        with patch("breeze_voice.preferences.message", return_value=True):
            self.history.event_generate("<<ComboboxSelected>>")
        self.wait()
        self.assertEqual(self.edit.get("1.0","end-1c"),"另一筆")
        confirm.assert_not_called()

        with self.assertRaises(tk.TclError):
            self.edit.edit_undo()

    @patch("breeze_voice.preferences.confirm_selection")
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


    def find_widgets(self, kind):
        def walk(parent):
            for child in parent.winfo_children():
                if isinstance(child, kind):
                    yield child
                yield from walk(child)
        return list(walk(self.panel))

    def tick(self):
        fired = tk.BooleanVar(self.root)
        self.root.after(830, fired.set, True)
        self.root.wait_variable(fired)

    @patch("breeze_voice.preferences.message", return_value=False)
    def test_follow_unless_dirty(self, ask):
        self.setUpPanel()
        self.app._reviews = [("第一筆", "第一筆", ())]
        self.tick()
        self.assertEqual(self.edit.get("1.0","end-1c"), "第一筆")
        buttons = {w["text"]: w for w in self.find_widgets(ttk.Button)}
        self.assertFalse(buttons["只改本段"].master.master.winfo_manager())
        self.edit.insert("end","草稿")
        self.app._reviews = [("下一筆","下一筆",())]
        self.tick()
        self.assertTrue(buttons["有新紀錄"].winfo_manager())
        buttons["有新紀錄"].invoke()
        self.assertEqual(self.edit.get("1.0","end-1c"), "第一筆草稿")
        ask.return_value = True
        buttons["有新紀錄"].invoke()
        self.assertEqual(self.edit.get("1.0","end-1c"), "下一筆")
        buttons["手動修正"].invoke()
        self.app._reviews = [("第三筆","第三筆",())]
        self.panel.review_latest()
        self.assertEqual(self.edit.get("1.0","end-1c"), "下一筆")

    @patch("breeze_voice.preferences.confirm_selection", return_value=True)
    @patch("breeze_voice.selection.suggest", return_value="專案進度報告。")
    def test_full_editor_and_compare(self, suggest, confirm):
        self.setUpPanel()
        self.app._reviews = [("專案近渡","專案近渡",())]
        self.panel.review_latest()
        self.edit.insert("end","報告")
        self.button.invoke()
        self.wait()
        suggest.assert_called_once_with(self.app.polisher, "專案近渡報告")
        confirm.assert_called_once_with(self.panel,"專案近渡報告","專案進度報告。",whole=True)
        self.assertEqual(self.edit.get("1.0","end-1c"), "專案進度報告。")
        self.edit.edit_undo()
        self.assertEqual(self.edit.get("1.0","end-1c"), "專案近渡報告")
        self.edit.tag_add("sel","1.0","end-1c")
        confirm.return_value = False
        self.button.invoke()
        self.wait()
        self.assertEqual(suggest.call_args_list[0], suggest.call_args_list[1])
        self.assertFalse(confirm.call_args.kwargs["whole"])
        self.app._copy_text.assert_not_called()

    @patch("breeze_voice.preferences.confirm_selection")
    @patch("breeze_voice.selection.suggest", return_value="前文重唸後文")
    def test_stale_full_review(self, suggest, confirm):
        self.setUpPanel()
        self.button.invoke()
        self.edit.insert("end","改")
        self.wait()
        confirm.assert_not_called()

    @patch("breeze_voice.preferences.message", return_value=False)
    def test_history_live_with_edits(self, ask):
        self.setUpPanel()
        self.edit.insert("end","草稿")
        for n in range(2):
            self.app._reviews = [(str(n),str(n),()), *self.app._reviews]
            self.panel.review_latest()
            self.assertEqual(self.history.current(), n+1)
            self.assertIn(str(n), self.history["values"][0])
            self.assertEqual(self.edit.get("1.0","end-1c"), "前文重念後文草稿")
        self.history.current(0)
        self.history.event_generate("<<ComboboxSelected>>")
        self.assertEqual(self.history.current(), 2)
        ask.return_value=True
        self.history.current(0)
        self.history.event_generate("<<ComboboxSelected>>")
        self.assertEqual(self.edit.get("1.0","end-1c"), "1")

    @patch("breeze_voice.preferences.message")
    def test_manual_draft_and_copy(self, alert):
        self.setUpPanel()
        self.app._reviews = [("測試內容","測試內容",())]
        self.panel.review_latest()
        buttons = {w["text"]:w for w in self.find_widgets(ttk.Button)}
        manual = buttons["手動修正"]
        manual.invoke()
        fields = [w for w in self.find_widgets(ttk.Entry) if not isinstance(w,ttk.Combobox)]
        buttons["修正並複製"].invoke()
        self.assertIn("原詞",alert.call_args.args[1])
        self.assertIn("改成",alert.call_args.args[1])
        self.app._copy_text.assert_not_called()
        fields[0].insert(0,"測試")
        fields[1].insert(0,"驗收")
        manual.invoke()
        manual.invoke()
        self.assertEqual([w.get() for w in fields[:2]], ["測試","驗收"])
        buttons["修正並複製"].invoke()
        self.app._copy_text.assert_called_once_with("驗收內容")
        self.panel.destroy()
        show(self.root,self.app,[("f9","F9")])
        self.panel=self.root.children["preferences"]
        next(w for w in self.find_widgets(ttk.Button) if w["text"]=="手動修正").invoke()
        fields = [w for w in self.find_widgets(ttk.Entry) if not isinstance(w,ttk.Combobox)]
        self.assertEqual([w.get() for w in fields[:2]], ["",""])

    @patch("breeze_voice.preferences.confirm_selection",return_value=False)
    @patch("breeze_voice.selection.suggest",return_value="修改建議")
    def test_preview_waits_for_grab(self, suggest, confirm):
        self.setUpPanel()
        self.panel.deiconify()
        self.root.update()
        self.panel.grab_set()
        try:
            self.button.invoke()
            self.tick()
            confirm.assert_not_called()
        finally:
            self.panel.grab_release()
        self.wait()
        confirm.assert_called_once()

    def test_prefer_active_edits_over_saved_pair(self):
        self.setUpPanel()
        self.app._reviews = [("甲乙", "甲乙", (("甲","丙"),("乙","丁")))]
        self.panel.review_latest()
        inputs = [w for w in self.find_widgets(ttk.Entry) if not isinstance(w, ttk.Combobox)]
        manual = next(w for w in self.find_widgets(ttk.Button) if w["text"] == "手動修正")
        manual.invoke()
        inputs[1].insert("end","舊")
        manual.invoke()
        inputs[1].insert("end","新")
        manual.invoke()
        self.assertEqual(inputs[1].get(), "丙新")
        choices = self.find_widgets(ttk.Combobox)[1]
        choices.current(1)
        choices.event_generate("<<ComboboxSelected>>")
        self.assertEqual(inputs[1].get(),"丁")
        manual.invoke()
        self.assertEqual(inputs[1].get(),"丙新")

    def test_undo_removes_inferred_change(self):
        self.setUpPanel()
        self.app._reviews = [("今天吃蘋果","今天吃蘋果",())]
        self.panel.review_latest()
        self.edit.replace("1.3","1.5","香蕉")
        self.tick()
        choices = self.find_widgets(ttk.Combobox)[1]
        self.assertIn("香蕉", choices.get())
        self.edit.edit_undo()
        self.tick()
        self.assertFalse(choices["values"])

    @patch("breeze_voice.preferences.local_candidates", return_value=[("重念", "重唸")])
    def test_keep_full_results_after_arrival(self, analyze):
        self.setUpPanel()
        self.edit.insert("end","文字"*181)
        self.edit.edit_reset()
        self.button.invoke()
        self.app._reviews = [("下一筆","下一筆",())]
        self.wait()
        self.tick()
        self.assertEqual(self.edit.get("1.0","end-1c"), "前文重念後文"+"文字"*181)
        self.assertIn("重唸", self.find_widgets(ttk.Combobox)[1].get())

    def test_center_and_selection(self):
        with patch("breeze_voice.settings_theme._work_area", return_value=(0, 0, 1440, 900)):
            self.setUpPanel()
        self.assertIn("+310+114", self.panel.geometry())
        settings_theme.apply(self.panel, True)
        self.edit.tag_add("sel", "1.0", "1.2")
        self.root.update()
        self.assertEqual(self.edit.tag_cget("sel", "background"), "#255e9d")
        def labels(parent):
            for child in parent.winfo_children():
                if isinstance(child, ttk.Label):
                    yield child["text"]
                yield from labels(child)
        self.assertIn("已選取 2 字", list(labels(self.panel)))
        self.edit.tag_remove("sel", "1.0", "end")
        self.root.update()
        self.assertNotIn("已選取 2 字", list(labels(self.panel)))

    def test_small_work_area(self):
        with patch("breeze_voice.settings_theme._work_area", return_value=(0, 0, 800, 480)):
            self.setUpPanel()
        self.assertLessEqual(self.panel.minsize()[1], 432)
        self.assertIn("780x432+10+8", self.panel.geometry())

    def test_pending_suggestion(self):
        self.setUpPanel()
        text = "檢查專案進渡"
        self.app._reviews = [(text, text, (("進渡", "進度"),))]
        self.panel.review_latest()
        self.root.update()
        self.assertEqual(self.edit.get("1.0", "end-1c"), text)
        def combos(parent):
            for child in parent.winfo_children():
                if isinstance(child, ttk.Combobox):
                    yield child
                yield from combos(child)
        self.assertTrue(any("進渡" in w.get() and "進度" in w.get() for w in combos(self.panel)))
        self.app._copy_text.assert_not_called()
