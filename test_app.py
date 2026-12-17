from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest import TestCase
from unittest.mock import patch
from werkzeug.serving import make_server
from playwright.sync_api import sync_playwright
import os
from app import app


class Library(TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        config = patch.dict(app.config, DATABASE=Path(self.tmp.name) / "test.db")
        config.start()
        self.addCleanup(config.stop)
        self.c = app.test_client()
        self.h = {"X-Echo": "1"}

    def test_bounds(self):
        self.assertEqual(self.c.post("/meetings").status_code, 403)
        self.assertEqual(
            self.c.get("/meetings", headers={"Host": "evil.invalid"}).status_code, 400
        )
        self.assertEqual(
            self.c.post(
                "/meetings", headers={**self.h, "Origin": "https://evil.invalid"}
            ).status_code,
            403,
        )
        self.assertEqual(self.c.get("/meetings/99").status_code, 404)

    def test_library(self):
        self.c.post("/meetings", data={"demo": "1"}, headers=self.h)
        self.assertEqual(
            self.c.get("/meetings/1/audio", headers={"Range": "bytes=0-3"}).data,
            b"RIFF",
        )
        self.assertEqual(
            self.c.patch("/meetings/1", headers=self.h, data={"title": "Plan"}).json[
                "title"
            ],
            "Plan",
        )
        with patch("app.infer", side_effect=OSError):
            self.assertEqual(
                self.c.post("/meetings/1/summary", headers=self.h).status_code, 503
            )
        self.assertEqual(self.c.delete("/meetings/1", headers=self.h).status_code, 204)
        self.assertEqual(self.c.get("/meetings").json, [])

    def test_ui(self):
        server = make_server("127.0.0.1", 0, app, threaded=True)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as p:
            b = p.chromium.launch(executable_path=os.getenv("CHROME"))
            page = b.new_page(viewport={"width": 1200, "height": 820})
            page.set_default_timeout(10000)
            page.goto("http://127.0.0.1:" + str(server.server_port))
            page.click("#demo")
            page.wait_for_selector("#wave i")
            if os.getenv("CAPTURE"):
                page.screenshot(path="library.png")
            page.locator("#cards button").first.click()
            page.wait_for_function("audio.currentTime>=4 && !audio.paused")
            with patch(
                "app.infer", return_value=[dict(text="Friday release", source=1)]
            ):
                page.click("#generate")
                page.get_by_text("Friday release").wait_for()
            page.reload()
            page.click("#notes")
            page.get_by_text("Friday release").wait_for()
            with patch("app.infer", return_value=[dict(source=1, text="On Friday")]):
                page.click("#answers")
                page.fill("#question", "When?")
                page.click("#ask")
                page.get_by_text("On Friday", exact=True).wait_for()
                page.locator("#cards button").first.click()
                page.wait_for_function("audio.currentTime>=4 && !audio.paused")
            page.evaluate("audio.pause(); audio.currentTime = 5")
            page.fill("#query", "Fri")
            page.focus("#language")
            page.keyboard.press("Enter")
            self.assertEqual(page.inner_text("#all"), "转写全文")
            self.assertEqual(page.input_value("#query"), "Fri")
            self.assertAlmostEqual(page.evaluate("audio.currentTime"), 5, places=1)
            page.emulate_media(color_scheme="dark")
            page.set_viewport_size({"width": 375, "height": 800})
            self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=375"))
            b.close()

    def test_upload(self):
        with patch(
            "app.transcribe", return_value=[dict(start=0, end=1, text="We agreed.")]
        ):
            with open("demo.wav", "rb") as audio:
                r = self.c.post(
                    "/meetings",
                    data={"audio": audio, "title": "Review"},
                    headers=self.h,
                )
        self.assertEqual(r.status_code, 201)
        self.assertEqual(self.c.get("/meetings/1").json["rows"][0]["kind"], "Decision")

    def test_sources(self):
        from app import validate_notes

        batch = {1: "Alice will send notes by Friday."}
        notes = [
            dict(source=1, text="Send notes", kind="Task", owner="Bob", due="June"),
            dict(source=0, text="Other"),
            dict(source=True, text="Wrong"),
            dict(source=1, text="1"),
        ]
        valid = validate_notes(notes, batch, "")
        self.assertEqual(len(valid), 1)
        self.assertEqual((valid[0]["owner"], valid[0]["due"]), ("Alice", "Friday"))
        self.assertEqual(
            validate_notes(
                [dict(source=1, text="No information available")], batch, "Budget?"
            ),
            [],
        )

    def test_async(self):
        from threading import Event
        import time

        self.c.post("/meetings", data={"demo": "1"}, headers=self.h)
        done = Event()

        def answer(batch, question):
            done.wait(3)
            return [dict(source=1, text="Friday")]

        with patch("app.infer", side_effect=answer):
            response = self.c.post(
                "/meetings/1/ask",
                headers={**self.h, "Prefer": "respond-async"},
                data={"question": "When?"},
            )
            self.assertEqual(response.status_code, 202)
            path = "/meetings/jobs/" + response.json["job"]
            self.assertNotIn("result", self.c.get(path).json)
            self.assertEqual(len(self.c.get("/meetings").json), 1)
            done.set()
            for _ in range(100):
                job = self.c.get(path).json
                if "result" in job:
                    break
                time.sleep(0.02)
            self.assertEqual(job["result"]["answers"][0]["text"], "Friday")

    def test_recover_import(self):
        from jobs import pool

        # Simulate a service exit immediately after the upload was accepted.
        with patch.object(pool, "submit"), patch("jobs.jobs", {}):
            with open("demo.wav", "rb") as audio:
                response = self.c.post(
                    "/meetings", data={"audio": audio},
                    headers={**self.h, "Prefer": "respond-async"},
                )
            token = response.json["job"]
        path = "/meetings/imports/" + token
        self.assertEqual(self.c.get("/meetings/imports").json, [
            {"title": "demo", "token": token}
        ])
        with patch("app.transcribe", return_value=[]) as model:
            self.c.post(path, headers=self.h)
            pool.submit(lambda: None).result(timeout=5)
            self.assertEqual(self.c.get("/meetings").json, [])
            model.return_value = [dict(start=4, end=8, text="We agreed.")]
            self.c.post(path, headers=self.h)
            pool.submit(lambda: None).result(timeout=5)
            self.assertEqual(model.call_args.args[0].read(4), b"RIFF")
        self.assertEqual(self.c.post(path, headers=self.h).status_code, 404)
        self.assertEqual(self.c.get("/meetings/imports").json, [])
        self.assertEqual(len(self.c.get("/meetings").json), 1)
        self.assertEqual(self.c.get("/meetings/1").json["rows"][0]["start"], 4)

    def test_cancel_running_import(self):
        from threading import Event
        from jobs import pool

        started, release = Event(), Event()

        def transcribe(*args):
            started.set()
            release.wait(5)
            return [dict(start=0, end=1, text="We agreed.")]

        with patch("app.transcribe", side_effect=transcribe) as model:
            with open("demo.wav", "rb") as audio:
                response = self.c.post(
                    "/meetings", data={"audio": audio},
                    headers={**self.h, "Prefer": "respond-async"},
                )
            token = response.json["job"]
            path = "/meetings/imports/" + token
            try:
                self.assertTrue(started.wait(3))
                self.assertEqual(self.c.post(path, headers=self.h).json["job"], token)
                self.assertEqual(self.c.delete(path, headers=self.h).status_code, 204)
            finally:
                release.set()
                pool.submit(lambda: None).result(timeout=5)
            model.assert_called_once()
        self.assertEqual(self.c.get("/meetings/imports").json, [])
        self.assertEqual(self.c.get("/meetings").json, [])
