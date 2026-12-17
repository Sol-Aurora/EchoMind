import unittest
from pathlib import Path
from echo import review, render, classify


class Tests(unittest.TestCase):
    def test_labels(self):
        self.assertEqual(classify("We decided to ship."), "Decision")
        self.assertEqual(classify("I will send it."), "Action")
        self.assertEqual(classify("We decided to ship?"), "Context")
        self.assertEqual(classify("我会发邮件"), "Action")

    def test_bounds(self):
        for end in (0, -1, float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                review([dict(start=0, end=end, text="a")])

    def test_escape(self):
        self.assertNotIn(
            "</script><img",
            render(Path("demo.wav"), [dict(start=0, end=1, text="</script><img>")]),
        )
