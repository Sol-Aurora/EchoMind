from io import BytesIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from app import app


class Workspace(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        config = patch.dict(app.config, DATABASE=Path(tmp.name) / "workspace.db")
        config.start()
        self.addCleanup(config.stop)
        self.client = app.test_client()
        self.headers = {"X-Echo": "1"}

    def test_preview_is_bounded_and_ephemeral(self):
        def post(data):
            return self.client.post("/meetings/preview", data=data,
                                    content_type="application/octet-stream", headers=self.headers)
        self.assertEqual(post(bytes(320002)).status_code, 400)
        self.assertEqual(post(bytes(3201)).status_code, 400)
        self.assertEqual(post(bytes(32000)).json, {"text": ""})
        with patch("app.transcribe", return_value=[{"text": "Draft"}]):
            self.assertEqual(post(b"ab"*16000).json, {"text": "Draft"})
        self.assertEqual(self.client.get("/meetings").json, [])
        self.assertEqual(self.client.get("/meetings/imports").json, [])

    def test_exports_and_tasks(self):
        for i in range(2):
            self.client.post("/meetings", headers=self.headers, data={"demo": "1"})
            with patch("app.infer", return_value=[
                dict(kind="Task", source=2, text="提交 <draft> & notes", owner="林", due="Friday"),
                dict(kind="Decision", source=1, text="Launch on Friday")
            ]):
                self.client.post(f"/meetings/{i+1}/summary", headers=self.headers)
        tasks = self.client.get("/meetings/tasks").json
        self.assertEqual([t["meeting"] for t in tasks], [2, 1])
        self.assertNotIn("audio", tasks[0])
        base = "/meetings/1/export/"
        for fmt in ("docx", "md", "pdf"):
            response = self.client.get(base+fmt+"?lang=zh")
            self.assertEqual(response.status_code, 200)
            self.assertIn("attachment", response.headers["Content-Disposition"])
            data = response.data
            if fmt == "docx":
                xml = ZipFile(BytesIO(data)).read("word/document.xml").decode()
                self.assertIn("会议决策", xml)
                self.assertIn("提交 &lt;draft&gt; &amp; notes", xml)
            elif fmt == "md":
                self.assertIn("## 待办事项", data.decode())
                self.assertNotIn("<draft>", data.decode())
            else:
                self.assertTrue(data.startswith(b"%PDF"))
        self.assertEqual(self.client.get(base+"html").status_code, 404)

    def test_microphone(self):
        server = make_server("127.0.0.1", 0, app, threaded=True)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.getenv("CHROME"), args=[
                "--use-fake-device-for-media-stream",
                "--use-fake-ui-for-media-stream",
                "--use-file-for-fake-audio-capture=" + str(Path("demo.wav").resolve()),
            ])
            page = browser.new_page(viewport={"width": 390, "height": 820})
            page.set_default_timeout(20000)
            page.goto(f"http://127.0.0.1:{server.server_port}")
            page.click("#micStart")
            self.assertTrue(page.is_visible("#begin"))
            page.fill("#recordTitle", "Demo capture")
            page.select_option("#micSpeech", "en")
            with patch("app.transcribe", return_value=[
                dict(text="Welcome to the meeting.", start=0, end=2)
            ]):
                page.click("#begin")
                page.wait_for_selector("#draft p")
                self.assertTrue(page.is_disabled("#micSpeech"))
                page.wait_for_function("Array.from(document.querySelectorAll('#signal i')).some(bar => parseFloat(bar.style.height) > 5)")
                if folder := os.getenv("CAPTURE_DIR"):
                    page.screenshot(path=Path(folder) / "mic.png")
                page.click("#hold")
                self.assertEqual(page.inner_text("#hold"), "Resume")
                page.click("#hold")
                page.click("#finish")
                page.wait_for_selector("#backup")
                self.assertEqual(self.client.get("/meetings").json, [])
                with page.expect_download() as dl:
                    page.click("#backup")
                self.assertGreater(dl.value.path().stat().st_size, 100)
                page.click("#commitAudio")
                page.wait_for_selector("#title")
                self.assertEqual(page.inner_text("#title"), "Demo capture")
                page.wait_for_selector("#wave i")
                self.assertGreater(float(page.get_attribute("#seek", "max")), 4)
                self.assertEqual(len(self.client.get("/meetings").json), 1)
            browser.close()

    def test_separate_draft_and_final_models(self):
        from app import asr_model, preview_text
        with patch.dict(os.environ, ECHO_ASR="base", ECHO_DRAFT_ASR="tiny"):
            with patch("app.transcribe", return_value=[dict(text="draft")]) as model:
                self.assertEqual(preview_text(b"ab" * 16000, "en")["text"], "draft")
                self.assertEqual(model.call_args.args[1], "tiny")
                self.assertEqual(model.call_args.kwargs["language"], "en")
            self.assertEqual(asr_model(), "base")
        with patch.dict(os.environ, ECHO_ASR="base", ECHO_DRAFT_ASR=""):
            self.assertEqual(asr_model(draft=True), "base")
