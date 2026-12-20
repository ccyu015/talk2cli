"""Synthetic tests at the Windows and dictation boundaries."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import numpy as np
import app
from breeze_voice import clipboard_paste as cp
from breeze_voice.diagnostics import Diagnostics
from breeze_voice.pipeline import Recognition


class PasteTests(unittest.TestCase):
    def test_new_clipboard_content_prevents_injection(self):
        with (patch.object(cp, "user32") as win,
              patch.object(cp, "inspect_foreground_window", return_value=("editor", False)),
              patch.object(cp, "snapshot_clipboard", return_value={1: b"old"}),
              patch.object(cp, "set_clipboard_text", return_value=True),
              patch.object(cp, "restore_clipboard") as restore,
              patch.object(cp, "send_paste_chord") as send):
            win.GetClipboardSequenceNumber.side_effect = [7, 8]
            result = cp.paste_text_at_cursor("sample")
            self.assertFalse(result.ok)
            self.assertEqual(result.method, "clipboard_changed")
            restore.assert_not_called()
            send.assert_not_called()

    def test_failed_write_recovers_original_before_close(self):
        with (patch.object(cp, "user32") as win, patch.object(cp, "_open_clipboard_retry", return_value=True),
              patch.object(cp, "_set_raw_format", side_effect=[False, True]) as write,
              patch.object(cp, "inspect_foreground_window", return_value=("editor", False)),
              patch.object(cp, "snapshot_clipboard", return_value={1: b"old"})):
            self.assertFalse(cp.paste_text_at_cursor("sample").ok)
            self.assertEqual(write.call_count, 2)
            write.assert_called_with(1, b"old")
            win.CloseClipboard.assert_called_once()
            win.SendInput.assert_not_called()

    def test_injection_and_clipboard_ownership(self):
        for sent, sequence, expected_restore in [(0, 7, True), (1, 7, True), (2, 8, False), (4, 7, True)]:
            with (self.subTest(sent=sent), patch.object(cp, "user32") as win,
                  patch.object(cp, "inspect_foreground_window", return_value=("editor", False)),
                  patch.object(cp, "snapshot_clipboard", return_value={1: b"old"}),
                  patch.object(cp, "set_clipboard_text", return_value=True),
                  patch.object(cp, "restore_clipboard") as restore,
                  patch.object(cp, "time"), patch.object(cp, "threading") as threads):
                win.GetAsyncKeyState.return_value = 0
                win.SendInput.return_value = sent
                win.GetClipboardSequenceNumber.side_effect = [7, 7, sequence]
                result = cp.paste_text_at_cursor("sample")
                if threads.Thread.called:
                    threads.Thread.call_args.kwargs["target"]()
                self.assertEqual(result.ok, sent == 4)
                if expected_restore:
                    restore.assert_called_once_with({1: b"old"})
                else:
                    restore.assert_not_called()
                if sent in (1, 2):
                    count, keys, _ = win.SendInput.call_args.args
                    self.assertEqual(count, sent)
                    self.assertEqual([k.union.ki.wVk for k in keys], [cp.VK_CONTROL, cp.VK_V][:sent][::-1])
                    self.assertTrue(all(k.union.ki.dwFlags & cp.KEYEVENTF_KEYUP for k in keys))


class DictationTests(unittest.TestCase):
    def test_processing_boundaries(self):
        for case in ("success", "conflict", "asr_failure", "paste_failure"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as folder:
                base = Path(folder)
                target = Mock()
                target.cfg = app.AppConfig(second_pass=True, dictation_log=False)
                target._temp_dir = base
                target._reviews = []
                target._audio_this_clip = target._log_this_clip = False
                target.diagnostics = Diagnostics(base / "diagnostics")
                target.worker.is_api_mode = False
                target.worker.backend = "local"
                calls = []
                def recognize(path, prompt=None, *, verify=False):
                    calls.append((verify, path.read_bytes()[:4]))
                    if case == "asr_failure":
                        raise RuntimeError("synthetic")
                    text = "不要存檔" if verify and case == "conflict" else "要不要存檔"
                    return Recognition(text, 0, "qwen_asr" if verify else "local")
                target.worker.recognize.side_effect = recognize
                target.polisher.polish.side_effect = lambda text, **kw: (text, 0, False)
                audio = np.zeros(16000, dtype=np.float32)
                with patch.object(app, "paste_text_at_cursor", return_value=cp.PasteResult(case != "paste_failure")) as paste:
                    app.VoiceInputApp._transcribe_and_paste(target, audio, 1, audio.copy(), .1, .2, 1)
                self.assertEqual(calls, [(False, b"RIFF")] + ([(True, b"RIFF")] if case != "asr_failure" else []))
                self.assertFalse(target._busy_transcribing)
                self.assertEqual(list(base.iterdir()), [])
                self.assertEqual(paste.call_count, int(case in ("success", "paste_failure")))
                if case == "conflict":
                    self.assertEqual([c.args[0] for c in target._record_history.call_args_list], ["不要存檔", "要不要存檔"])
                if case == "paste_failure":
                    self.assertIn("無法確認貼上", target.hud.show.call_args.args[0])
                if case == "success":
                    self.assertIn("✅", target.hud.show.call_args.args[0])
