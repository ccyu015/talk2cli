import unittest
from breeze_voice.pipeline import safe_change


class Safety(unittest.TestCase):
    def test_guard(self):
        for a,b in [("不可刪除","可刪除"),("8.12","8.21"),("不可以","不要"),
                    ("do not run","do run"),("第一組","第二組")]:
            self.assertFalse(safe_change(a,b))
        self.assertTrue(safe_change("不要跑 8.12","不要跑 8.12。"))
