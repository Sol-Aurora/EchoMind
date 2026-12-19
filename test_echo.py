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

    def test_timed_clauses_and_review_flags(self):
        from types import SimpleNamespace
        from echo import timed_rows

        words = [SimpleNamespace(word="We decided to launch.", start=1, end=5, probability=.95),
                 SimpleNamespace(word=" I will send notes.", start=5.5, end=9, probability=.2)]
        segment = SimpleNamespace(text="We decided to launch. I will send notes.", words=words,
                                  start=1, end=9, temperature=0, avg_logprob=-.3)
        raw = timed_rows(segment)
        self.assertEqual("".join(x["text"] for x in raw), segment.text)
        rows = review(raw)
        self.assertEqual([(x["kind"], x["start"], x["end"]) for x in rows],
                         [("Decision", 1, 5), ("Action", 5.5, 9)])
        self.assertNotIn("uncertain", rows[0])
        self.assertTrue(rows[1]["uncertain"])
        segment.words = []
        segment.temperature = .4
        self.assertEqual(timed_rows(segment), [dict(text=segment.text, start=1, end=9, uncertain=True)])
        segment.words = words[:1]
        self.assertEqual(timed_rows(segment)[0]["text"], segment.text)

    def test_window_continuity(self):
        from echo import audio_windows
        import numpy as np
        import wave

        with wave.open("demo.wav") as audio:
            original = np.frombuffer(audio.readframes(audio.getnframes()), dtype="<i2")
        windows = list(audio_windows("demo.wav", seconds=10))
        self.assertGreater(len(windows), 1)
        position = 0
        for samples, start, duration, long_audio in windows:
            self.assertTrue(long_audio)
            self.assertAlmostEqual(start, position / 16000)
            position += len(samples)
        self.assertTrue(np.array_equal(np.concatenate([w[0] for w in windows])*32768, original))

    def test_vocabulary_hint(self):
        from echo import vocabulary_hint
        self.assertIsNone(vocabulary_hint([], "zh"))
        self.assertEqual(vocabulary_hint(["EchoMind", "小林"], None), "EchoMind，小林。")
        self.assertEqual(vocabulary_hint(["release notes"], "en"), "release notes.")
