"""Synthetic modal dialog tests, with no recording or personal settings."""
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

from breeze_voice import settings_theme


class Dialogs(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.parent = tk.Toplevel(self.root)
        self.edit = tk.Text(self.parent, exportselection=False)
        self.edit.pack()
        self.edit.insert("1.0", "合成編輯文字")
        self.edit.tag_add("sel", "1.0", "1.2")
        self.root.update()

    def widgets(self, parent, kind):
        for child in parent.winfo_children():
            if isinstance(child, kind):
                yield child
            yield from self.widgets(child, kind)

    def interact(self, name, inspect, open_dialog):
        failures = []

        def respond(attempt=0):
            dialog = self.parent.children.get(name)
            if dialog is None or not dialog.winfo_viewable():
                if attempt < 100:
                    self.parent.after(20, respond, attempt + 1)
                    return
                failures.append(AssertionError(f"{name} did not become visible"))
                if dialog is not None:
                    dialog.destroy()
                return
            try:
                inspect(dialog)
            except Exception as error:
                failures.append(error)
            finally:
                if dialog.winfo_exists():
                    dialog.destroy()

        self.parent.after(50, respond)
        result = open_dialog()
        if failures:
            raise failures[0]
        self.assertNotIn(name, self.parent.children)
        return result

    def test_themed_messages_and_explicit_confirmation(self):
        for dark, action, expected in ((True, "取消", False),
                                       (False, "確定", True),
                                       (True, "close", False)):
            with self.subTest(dark=dark, action=action):
                def inspect(dialog):
                    buttons = {w["text"]: w for w in self.widgets(dialog, ttk.Button)}
                    self.assertEqual(dialog.title(), "確認")
                    self.assertEqual(dialog.dark_mode, dark)
                    self.assertEqual(dialog["background"], "#202329" if dark else "SystemButtonFace")
                    self.assertEqual(str(buttons["取消"]["default"]), "active")
                    self.assertEqual(dialog.grab_current(), dialog)
                    self.assertIn("合成確認內容", [w["text"] for w in self.widgets(dialog, ttk.Label)])
                    width, height = dialog.winfo_width(), dialog.winfo_height()
                    self.assertEqual(dialog.geometry(),
                                     f"{width}x{height}+{(1200-width)//2}+{(800-height-32)//2}")
                    if action == "close":
                        dialog.tk.call(dialog.protocol("WM_DELETE_WINDOW"))
                    else:
                        buttons[action].invoke()

                with patch.object(settings_theme, "prefers_dark", return_value=dark), \
                        patch.object(settings_theme, "_work_area", return_value=(0, 0, 1200, 800)):
                    result = self.interact("message_dialog", inspect, lambda: settings_theme.message(
                        self.parent, "合成確認內容", confirm=True, title="確認"))
                self.assertEqual(result, expected)

    def test_information_message(self):
        def inspect(dialog):
            buttons = list(self.widgets(dialog, ttk.Button))
            self.assertEqual(len(buttons), 1)
            self.assertEqual(buttons[0]["text"], "確定")
            self.assertEqual(str(buttons[0]["default"]), "active")
            self.assertEqual(dialog.title(), "talk2cli")
            buttons[0].invoke()

        self.assertTrue(self.interact("message_dialog", inspect, lambda: settings_theme.message(
            self.parent, "合成通知")))

    def test_long_message_is_scrollable(self):
        content = "\n".join(f"合成提示第 {n} 行" for n in range(30))

        def inspect(dialog):
            body, = dialog.theme_texts
            self.assertEqual(body.get("1.0", "end-1c"), content)
            self.assertEqual(body["state"], "disabled")
            button = next(self.widgets(dialog, ttk.Button))
            self.assertTrue(button.winfo_viewable())
            button.invoke()

        with patch.object(settings_theme, "_work_area", return_value=(0, 0, 800, 480)):
            self.assertTrue(self.interact("message_dialog", inspect, lambda: settings_theme.message(
                self.parent, content)))

    def test_preview_selection_and_whole_title(self):
        for whole in (False, True):
            def inspect(dialog):
                self.assertEqual(dialog.title(), "全文修正預覽" if whole else "反白修正預覽")
                original, proposal = dialog.theme_texts
                for selected, other in ((original, proposal), (proposal, original), (original, proposal)):
                    selected.tag_add("sel", "1.0", "1.2")
                    dialog.update()
                    self.assertTrue(selected.tag_ranges("sel"))
                    self.assertFalse(other.tag_ranges("sel"))
                    self.assertEqual(tuple(map(str, self.edit.tag_ranges("sel"))), ("1.0", "1.2"))
                buttons = {w["text"]: w for w in self.widgets(dialog, ttk.Button)}
                buttons["保留原文"].invoke()

            self.assertFalse(self.interact("selection_preview", inspect, lambda: settings_theme.confirm_selection(
                self.parent, "合成原文", "合成建議", whole=whole)))
            self.assertEqual(tuple(map(str, self.edit.tag_ranges("sel"))), ("1.0", "1.2"))
