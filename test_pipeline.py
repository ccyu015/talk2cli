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
