import unittest
from breeze_voice.pipeline import safe_change


class Safety(unittest.TestCase):
    def test_guard(self):
        for a,b in [("不可刪除","可刪除"),("8.12","8.21"),("不可以","不要"),
                    ("do not run","do run"),("第一組","第二組")]:
            self.assertFalse(safe_change(a,b))
        self.assertTrue(safe_change("不要跑 8.12","不要跑 8.12。"))

    def test_feedback(self):
        import tempfile
        from pathlib import Path
        from breeze_voice.corrections import candidates,remember,allowed,apply_ids
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"history.json"
            text = "分析晶圓的營收"
            pair = ("晶圓","金源")
            self.assertTrue(remember(text,*pair,True,path))
            self.assertNotIn(text,path.read_text("utf8"))
            self.assertEqual(allowed(text,candidates(text,[],path),path),[pair])
            self.assertEqual(apply_ids(text,[pair],"[1]"),"分析金源的營收")
            for bad in ("[]","[0]","[true]","[3]","刪除全文"):
                self.assertEqual(apply_ids(text,[pair],bad),text)
            self.assertFalse(candidates("晶圓製造",[],path))
            remember(text,*pair,False,path)
            self.assertFalse(candidates(text,[],path))
            self.assertIn(("金元","金源"),candidates("金元",["金源"],path))
            self.assertIn(("codecs","Codex"),candidates("codecs",["Codex"],path))

    def test_negative_context(self):
        from breeze_voice.corrections import allowed
        for text,a,b in [("南京的天氣","南京","南電"),("央行政策緊縮","緊縮","景碩"),
                         ("ARM Cortex 處理器","Cortex","Codex"),("花園去蟲","去蟲","去重")]:
            self.assertEqual(allowed(text, [(a,b)]),[])

    def test_second_pass(self):
        from unittest.mock import Mock
        from breeze_voice.pipeline import Recognition, process
        from breeze_voice.config import AppConfig
        worker, polish, words = Mock(), Mock(), Mock()
        cfg = AppConfig(second_pass=True)
        polish.polish.return_value = ("81",0,False)
        def check(a,b,backend="local"):
            worker.reset_mock()
            worker.recognize.side_effect = [Recognition(a,1,backend),Recognition(b,2,"qwen_asr")]
            return process(None,cfg,worker,polish,words)
        self.assertTrue(check("81","82").hold)
        self.assertFalse(check("81","八一").hold)
        self.assertTrue(check("","候選").hold)
        self.assertTrue(check("<asr_text>","").hold)
        self.assertFalse(check("81","83","gemini").hold)
        worker.recognize.assert_called_once()
        cfg.second_pass=False
        self.assertFalse(check("81","82").hold)
        worker.recognize.assert_called_once()

    def test_conflict_does_not_paste_or_save_audio(self):
        import app
        import tempfile
        from pathlib import Path
        from unittest.mock import Mock, patch
        from breeze_voice.pipeline import Result, Recognition
        target = Mock()
        target.cfg = app.AppConfig(second_pass=True, dictation_log=True)
        target.worker.is_api_mode = False
        target._audio_this_clip = False
        target._log_this_clip = True
        result = Result(Recognition("76", 1., "local"), "76", 0., "78", True)
        with tempfile.TemporaryDirectory() as d, patch.object(app, "save_wav_16k"), patch.object(
                app.pipeline, "process", return_value=result), patch.object(app, "paste_text_at_cursor") as paste:
            target._temp_dir = Path(d)
            app.VoiceInputApp._transcribe_and_paste(target, None, 2, object(), .1, .2, 1)
            paste.assert_not_called()
            self.assertEqual(target._record_history.call_count, 2)
            self.assertIsNone(target.diagnostics.write.call_args.kwargs["audio"])
            self.assertEqual(target.diagnostics.write.call_args.kwargs["status"], "review")
