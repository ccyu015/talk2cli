"""Synthetic session and interrupted-write tests. Never open the user's microphone."""
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from breeze_voice import temp_audio


class ScratchTests(unittest.TestCase):
    def test_mutex_failure_prevents_cleanup(self):
        import app
        with (patch.object(app.ctypes, "WinDLL") as win, patch.object(app.ctypes, "windll"),
              patch.object(app, "_enable_windows_crisp_dark_ui"), patch.object(app, "VoiceInputApp") as factory,
              patch.object(app.sys,"setswitchinterval")):
            win.return_value.CreateMutexW.return_value = None
            self.assertEqual(app.main(), 1)
            factory.assert_not_called()

    def test_interrupted_session(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            subprocess.run([sys.executable, "-B", "-c",
                "from breeze_voice.temp_audio import scratch_path; "
                "from pathlib import Path; import os,sys; "
                "scratch_path(Path(sys.argv[1])).write_bytes(b'fake'); os._exit(0)",
                directory], check=True, cwd=Path(__file__).resolve().parents[1])
            self.assertEqual(len(list(base.iterdir())), 1)
            for name in ("clip_1700000000000.wav", "mic_test.wav", "unrelated.wav", "clip_12.wav"):
                (base/name).touch()
            temp_audio.prepare(base)
            self.assertEqual({p.name for p in base.iterdir()}, {"unrelated.wav", "clip_12.wav"})

    def test_failed_verification_removes_audio(self):
        from breeze_voice.pipeline import verify
        with tempfile.TemporaryDirectory() as directory:
            worker = Mock()
            worker.recognize.side_effect = RuntimeError()
            base = Path(directory)
            with patch("breeze_voice.audio_recorder.save_wav_16k",
                       side_effect=lambda data,p: p.write_bytes(b"test")):
                with self.assertRaises(RuntimeError):
                    verify(worker, object(), base/"first.wav")
            self.assertEqual(list(base.iterdir()), [])

    def test_reparse_point_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            wav = base/"mic_test.wav"
            wav.touch()
            with patch.object(Path,"lstat",return_value=Mock(st_file_attributes=1024, st_mode=0o40700)):
                with self.assertRaises(OSError):
                    temp_audio.prepare(base)
            self.assertTrue(wav.is_file())

    def test_reject_link(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            dest = base/"real"
            dest.mkdir()
            wav = dest/"mic_test.wav"
            wav.touch()
            try:
                (base/"link").symlink_to(dest, target_is_directory=True)
            except OSError:
                self.skipTest("symlink unavailable")
            with self.assertRaises(OSError):
                temp_audio.prepare(base/"link")
            self.assertTrue(wav.is_file())


class SessionTests(unittest.TestCase):
    def setUp(self):
        import app
        self.voice = v = app.VoiceInputApp.__new__(app.VoiceInputApp)
        v.cfg = app.AppConfig()
        v._capture_lock = threading.RLock()
        v._busy_transcribing = False
        v.recorder = Mock(is_recording=False)
        v.worker = Mock(state="ready", backend="local")
        v.hud = Mock()
        v.polisher = Mock()
        v._refresh_tray = Mock()

    @patch("app.save_config")
    def test_block_backend_and_rewrite_changes_until_idle(self, save):
        v = self.voice
        switch = v._select_llm_backend("openai_compatible","API")
        for recording, processing in ((True,False),(False,True)):
            v.recorder.is_recording = recording
            v._busy_transcribing = processing
            switch()
            v._select_asr_backend("gemini", "API")()
            v._toggle_bool_setting("full_rewrite")()
            self.assertEqual((v.cfg.asr_backend,v.cfg.llm_backend,v.cfg.full_rewrite),
                             ("local","local",False))
        save.assert_not_called()
        v._busy_transcribing = False
        switch()
        self.assertEqual(v.cfg.llm_backend, "openai_compatible")
        save.assert_called_once()

    @patch("app.threading.Thread")
    def test_mic_test_reserves_slot_and_recovers(self, thread):
        v = self.voice
        thread.return_value.start.side_effect = RuntimeError()
        with self.assertRaises(RuntimeError):
            v._test_microphone()
        self.assertFalse(v._busy_transcribing)
        thread.return_value.start.side_effect = None
        v._test_microphone()
        self.assertTrue(v._busy_transcribing)
        v._on_hotkey_press()
        v._on_hotkey_release(1000)
        v.recorder.start.assert_not_called()
        v.recorder.stop.assert_not_called()
