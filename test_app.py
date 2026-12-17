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
