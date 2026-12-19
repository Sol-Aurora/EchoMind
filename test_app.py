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
            page.emulate_media(reduced_motion="reduce", color_scheme="light")
            page.goto("http://127.0.0.1:" + str(server.server_port))
            page.wait_for_selector("#empty")
            if capture_dir := os.getenv("CAPTURE_DIR"):
                page.screenshot(path=Path(capture_dir) / "welcome.png")
            for width in (320, 390, 768, 1024):
                page.set_viewport_size({"width":width, "height":800})
                self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
            page.set_viewport_size({"width":1200, "height":820})
            page.click("#health")
            page.wait_for_selector("#models[open]")
            page.wait_for_selector("#recheck:enabled")
            self.assertTrue(page.inner_text("#llmState"))
            page.click("#closeModels")
            page.click("#language")
            self.assertEqual(page.inner_text("#home"), "EchoMind")
            if capture_dir:
                page.screenshot(path=Path(capture_dir) / "welcome-zh.png")
            page.click("#language")
            page.click("#start")
            page.set_input_files("input[type=file]", {"name":"invalid.txt","mimeType":"text/plain","buffer":b"x"})
            page.click("#submit")
            self.assertTrue(page.is_visible("#fileError"))
            page.click("#cancel")
            page.click("#try")
            page.wait_for_selector("#wave i")
            if os.getenv("CAPTURE"):
                page.screenshot(path="library.png")
            page.click("#home")
            page.wait_for_selector("#empty")
            page.locator("#library button").first.click()
            page.wait_for_selector("#wave i")
            page.click("#all")
            page.click("#vocabulary")
            page.fill("#terms", "EchoMind\nEchoMind\n林晓")
            page.click("#saveTerms")
            page.wait_for_selector("#termsDialog", state="hidden")
            page.locator(".correctText").first.click()
            page.fill("#wording", "Review ")
            page.locator("#termChips button").first.click()
            self.assertEqual(page.input_value("#wording"), "Review EchoMind")
            page.click("#saveCorrection")
            page.get_by_text("Review EchoMind", exact=True).wait_for()
            page.locator(".correctText").first.click()
            page.click("#restoreText")
            page.click("#saveCorrection")
            page.wait_for_selector("#correction", state="hidden")
            page.fill("#query", "release")
            self.assertEqual(page.locator("#cards mark").count(), 2)
            page.press("#query", "Enter")
            self.assertEqual(page.inner_text("#matchCount"), "1 / 2")
            page.press("#query", "Shift+Enter")
            self.assertEqual(page.locator("#cards .activeMatch").get_attribute("data-source"), "2")
            page.fill("#query", "[")
            self.assertTrue(page.is_hidden("#matches"))
            page.fill("#query", "")
            with patch("review_api.suggest", return_value={0:"Voice 1",1:"Voice 2",2:"Voice 1"}):
                page.click("#group")
                page.locator("#shares button").first.get_by_text("Voice 1 · Review").wait_for()
            page.locator("#cards .edit").first.click()
            page.fill("#person", "Maya")
            page.check("#together")
            page.click("#apply")
            page.locator("#shares").get_by_text("Maya").wait_for()
            self.assertIn("67%", page.inner_text("#shares"))
            page.locator("#shares button").first.click()
            self.assertEqual(page.locator("#cards [data-source]").count(), 2)
            page.locator("#shares button").first.click()
            page.locator("#cards .edit").nth(1).click()
            page.fill("#person", "Alex")
            page.click("#apply")
            page.locator("#shares").get_by_text("Alex").wait_for()
            if capture_dir:
                page.evaluate("window.scrollTo(0, 0)")
                page.screenshot(path=Path(capture_dir) / "speakers.png",full_page=True)
            page.fill("#filter", "Alex")
            page.wait_for_selector("#library small")
            page.click("#library button")
            self.assertTrue(page.locator('[data-source="1"]').evaluate("b => document.activeElement===b"))
            page.fill("#filter", "")
            page.click("#high")
            page.click("#play")
            page.wait_for_function("!audio.paused")
            page.click("#forward")
            page.click("#play")
            self.assertGreaterEqual(page.evaluate("audio.currentTime"), 5)
            page.click("#back")
            page.click("#speed")
            self.assertEqual(page.evaluate("audio.playbackRate"), 1.25)
            page.click("#mute")
            self.assertTrue(page.evaluate("audio.muted"))
            page.evaluate("audio.currentTime = 0.0004; syncPlayer()")
            page.evaluate("() => audio.seeking ? new Promise(resolve => audio.addEventListener('seeked', () => resolve(), {once:true})) : null")
            page.focus("#seek")
            page.keyboard.press("Home")
            page.evaluate("() => audio.seeking ? new Promise(resolve => audio.addEventListener('seeked', () => resolve(), {once:true})) : null")
            self.assertEqual(page.evaluate("audio.currentTime"), 0)
            page.locator("#cards button").first.click()
            page.wait_for_function("audio.currentTime>=4 && !audio.paused")
            with patch(
                "app.infer", return_value=[dict(text="Friday release", source=1), dict(text="Send notes", kind="Task", source=2)]
            ):
                page.click("#generate")
                page.get_by_text("Friday release").wait_for()
            page.wait_for_selector("#overview")
            self.assertEqual(page.inner_text("#overview [data-section=Task] strong"), "0 / 1")
            page.click("#overview [data-section=Task]")
            self.assertEqual(page.get_attribute("#tasks", "aria-pressed"), "true")
            if capture_dir:
                page.screenshot(path=Path(capture_dir) / "task-view.png")
            page.click("#inbox")
            page.fill("#taskQuery", "Send")
            page.check("#taskRows input")
            page.wait_for_selector("#taskRows input:checked")
            page.wait_for_selector("#taskCount:has-text('1 Completed')")
            page.click("#taskRows button")
            page.click("#tasks")
            page.wait_for_selector("#cards .done")
            self.assertEqual(page.inner_text("#overview [data-section=Task] strong"), "1 / 1")
            page.click("#cards .edit")
            page.wait_for_selector("#cards .editable:not(.done)")
            page.click("#cards .edit")
            page.wait_for_selector("#cards .done")
            with page.expect_download() as download:
                page.click("#save")
                page.click('[data-fmt="txt"]')
            exported = download.value.path().read_text(encoding="utf8")
            self.assertIn("[x]", exported)
            self.assertIn("Maya", exported)
            page.reload()
            page.click("#tasks")
            page.wait_for_selector("#cards .done")
            page.click("#notes")
            page.get_by_text("Friday release").wait_for()
            from threading import Event
            import jobs
            release = Event()

            def delayed(batch, question):
                jobs.checkpoint(preview=[dict(source=1, text="<b>Preview</b>")])
                release.wait(8)
                return [dict(source=1, text="obsolete")]

            with patch("app.infer", side_effect=delayed):
                page.click("#answers")
                page.fill("#question", "When?")
                page.click("#ask")
                page.get_by_text("<b>Preview</b>", exact=True).wait_for()
                self.assertEqual(page.locator("#previewAI b").count(), 0)
                page.click("#stopAI")
                page.wait_for_selector("#status:has-text('Cancelled')")
                release.set()
            with patch("app.infer", side_effect=[OSError(), [dict(source=1, text="On Friday")]]) as model:
                page.click("#ask")
                page.wait_for_selector("#retryAI")
                page.fill("#question", "Different")
                page.click("#retryAI")
                page.get_by_text("On Friday", exact=True).wait_for()
                self.assertEqual(model.call_args.args[1], "When?")
                page.locator("#cards button").first.click()
                page.wait_for_function("audio.currentTime>=4 && !audio.paused")
            page.evaluate("audio.pause(); audio.currentTime = 5")
            page.fill("#query", "Fri")
            page.focus("#language")
            page.keyboard.press("Enter")
            self.assertEqual(page.inner_text("#all"), "转写全文")
            self.assertEqual(page.input_value("#query"), "Fri")
            self.assertAlmostEqual(page.evaluate("audio.currentTime"), 5, places=1)
            self.assertNotIn("interrupted", page.inner_text("#status"))
            page.click("#theme")
            page.click("#high")
            page.set_viewport_size({"width": 375, "height": 800})
            self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=375"))
            if capture_dir:
                page.screenshot(path=Path(capture_dir) / "mobile.png", full_page=True)
            for width in [320, 360, 390, 768, 1024]:
                page.set_viewport_size({"width": width, "height": 800})
                self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width)
            page.set_viewport_size({"width": 375, "height": 800})
            page.click("#menu")
            page.fill("#filter", "missing")
            self.assertEqual(page.inner_text("#library"), "没有匹配的会议")
            page.keyboard.press("Escape")
            self.assertFalse(page.is_visible("#shelf"))
            page.reload()
            page.wait_for_selector("#wave i")
            self.assertEqual(page.get_attribute("html", "lang"), "zh-CN")
            self.assertEqual(page.get_attribute("html", "data-theme"), "dark")
            with patch("app.transcribe", return_value=[
                dict(start=30, end=31, text="Another sentence"),
                dict(start=960, end=963, text="<b>literal</b>", uncertain=True)
            ]):
                page.evaluate("""() => {
                    const dataTransfer = new DataTransfer();
                    dataTransfer.items.add(new File(["audio"], "test.wav"));
                    document.dispatchEvent(new DragEvent("drop", {dataTransfer}));
                }""")
                self.assertEqual(page.inner_text("#fileName"), "test.wav")
                page.click("#submit")
                page.get_by_text("<b>literal</b>", exact=True).wait_for()
                page.click("#reviewSpeech")
                self.assertEqual(page.locator("#cards button[data-source]").count(), 1)
                self.assertEqual(page.get_attribute("#cards button[data-source]", "data-from"), "960")
                self.assertEqual(page.get_attribute("#reviewSpeech", "aria-pressed"), "true")
                page.click("#reviewSpeech")
                self.assertEqual(page.locator("#cards button[data-source]").count(), 2)
                self.assertEqual(page.locator("#wave i").count(), 144)
                self.assertEqual(page.locator("#wave i").first.evaluate("bar => bar.style.height"), "5%")
                self.assertGreater(float(page.locator("#wave i").last.evaluate("bar => parseFloat(bar.style.height)")), 5)
                self.assertEqual(page.get_attribute("#all", "aria-pressed"), "true")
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
                    "/meetings", data={"audio": audio, "speech":"en"},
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
            def inspect_stream(stream, *args):
                self.assertEqual(stream.read(4), b"RIFF")
                stream.seek(-8, 2)
                self.assertEqual(stream.read(), Path("demo.wav").read_bytes()[-8:])
                return [dict(start=4, end=8, text="We agreed.")]
            model.side_effect = inspect_stream
            self.c.post(path, headers=self.h)
            pool.submit(lambda: None).result(timeout=5)
            self.assertTrue(model.call_args.args[0].closed)
            self.assertEqual(model.call_args.args[-1], "en")
            from app import query
            self.assertFalse(query("SELECT * FROM import_languages"))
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


    def test_voice_corrections(self):
        self.c.post("/meetings", data={"demo": "1"}, headers=self.h)
        path = "/meetings/1/speakers"
        rows = self.c.get("/meetings/1").json["rows"]
        self.assertEqual(self.c.post(path, data={"count": 9}, headers=self.h).status_code, 400)
        with patch("review_api.suggest", return_value={0:"Voice 1", 1:"Voice 2"}):
            grouped = self.c.post(path, data={"count": 2}, headers=self.h).json["rows"]
            self.assertTrue(grouped[0]["suggested"])
            self.assertNotIn("speaker", grouped[2])
            edit = dict(source=0, previous="Voice 1", draft="1", name="陈曦")
            self.assertEqual(self.c.patch(path, data=edit, headers=self.h).status_code, 200)
            self.assertEqual(self.c.patch(path, data=edit, headers=self.h).status_code, 409)
            updated = self.c.post(path, data={"count": 2}, headers=self.h).json["rows"]
            self.assertEqual(updated[0], dict(rows[0], speaker="陈曦"))
        self.assertEqual(self.c.patch(path, data={"source": 0, "name": "a\nb"}, headers=self.h).status_code, 400)
        search = self.c.post("/meetings/search", data={"q":"陈曦"}, headers=self.h)
        self.assertEqual(search.json, [dict(id=1,source=0,text=rows[0]["text"])])
        cleared = self.c.patch(path, data=dict(source=0,previous="陈曦",name=""),headers=self.h)
        self.assertEqual(cleared.json["rows"][0], rows[0])

    def test_voice_windows(self):
        from speakers import clips, cluster
        import numpy as np

        rows = [dict(start=0,end=2),dict(start=1,end=4),dict(start=8,end=11)]
        with open("demo.wav","rb") as audio:
            windows = dict(clips(audio,rows))
        self.assertEqual(len(windows[2]),48000)
        np.testing.assert_array_equal(windows[0][16000:], windows[1][:16000])
        self.assertEqual(cluster({0:[1,0],1:[1,0]},2), {})
        self.assertEqual(cluster({0:[1,0],1:[0,1],2:[1,0]},2),
                         {0:"Voice 1",1:"Voice 2",2:"Voice 1"})

    def test_tasks_and_search(self):
        for _ in range(2):
            self.c.post("/meetings", data={"demo":"1"}, headers=self.h)
        results = self.c.post("/meetings/search",data={"q":"FRIDAY"},headers=self.h)
        self.assertEqual([r["id"] for r in results.json], [2,1])
        note = dict(kind="Task",source=2,text="Send notes",owner="Sam",due="")
        with patch("app.infer",return_value=[note]):
            self.c.post("/meetings/1/summary",headers=self.h)
            data = dict(index=0,source=2,text="Send notes",done="1")
            self.c.patch("/meetings/1/tasks",data=data,headers=self.h)
            summary = self.c.post("/meetings/1/summary",headers=self.h)
            self.assertTrue(summary.json["notes"][0]["done"])
        data["text"] = "Stale"
        self.assertEqual(self.c.patch("/meetings/1/tasks",data=data,headers=self.h).status_code,409)
        owner = self.c.post("/meetings/search",data={"q":"sam"},headers=self.h).json
        self.assertEqual(owner,[dict(id=1,source=2,text="Send notes")])

    def test_extractive_qa(self):
        from app import validate_notes

        batch = {0: "We decided to launch on Friday.", 1: "小林负责在周四发送发布说明。"}
        def answer(text, question, source=0):
            return validate_notes([dict(source=source, text=text)], batch, question)

        self.assertEqual(answer("Friday", "When is the launch?")[0]["source"], 0)
        self.assertEqual(answer("Friday", "When is the budget due?"), [])
        self.assertEqual(answer("I will send notes tomorrow.", "What budget was approved?"), [])
        self.assertEqual(answer("{", "会议批准了多少预算？", 1), [])
        self.assertEqual(answer("周四", "会议批准了多少预算？", 1), [])
        self.assertEqual(answer("周四", "哪天发送发布说明？", 1)[0]["source"], 1)
        self.assertEqual(answer("Wednesday", "When is the launch?"), [])

    def test_chinese_task_fields(self):
        from app import validate_notes

        def task(quote):
            return validate_notes([dict(source=0, text="发布说明", kind="Task")], {0:quote}, "")[0]

        assigned = task("小林负责在周四发送发布说明。")
        self.assertEqual((assigned["owner"], assigned["due"]), ("小林", "周四"))
        unknown = task("我们负责在周三或周四发送发布说明。")
        self.assertEqual((unknown["owner"], unknown["due"]), ("", ""))

    def test_bounded_batches(self):
        from app import transcript_batches

        rows = [{"text": "討論👋。新產品發布！" * 600}] + [{"text": "short"}] * 70
        recovered = [""] * len(rows)
        for batch in transcript_batches(rows):
            self.assertLessEqual(len(batch), 32)
            self.assertLessEqual(len("".join(f"[{i}] {s}\n" for i, s in batch.items()).encode()), 2400)
            for source, piece in batch.items():
                recovered[source] += piece
        self.assertEqual(recovered, [row["text"] for row in rows])

    def test_long_meeting_retry_and_citations(self):
        from app import store_audio

        rows = [dict(start=i*60, end=i*60+10, text="更新") for i in range(65)]
        rows[-1]["text"] = "我們決定星期五發布新產品。"
        store_audio("Long", b"data", "audio/wav", rows)
        path = "/meetings/1/summary"
        with patch("app.infer", side_effect=[[dict(source=0, text="partial")], OSError()]):
            self.assertEqual(self.c.post(path, headers=self.h).status_code, 503)
        self.assertEqual(self.c.get("/meetings/1").json["notes"], [])
        with patch("app.infer", side_effect=[[], [], [dict(source=64, text="星期五")]]) as model:
            self.assertEqual(self.c.post(path, headers=self.h).status_code, 200)
            self.assertEqual(model.call_args.args[0], {64: "我们决定星期五发布新产品。"})
        meeting = self.c.get("/meetings/1").json
        row = meeting["rows"][meeting["notes"][0]["source"]]
        self.assertEqual((row["text"], row["start"], row["kind"]), (rows[-1]["text"], 3840, "Decision"))

    def test_audio_stream_ranges(self):
        from app import store_audio

        data = bytes(range(256)) * 3000
        store_audio("Audio", data, "audio/wav", [dict(start=0, end=1, text="Test")])
        url = "/meetings/1/audio"
        self.assertEqual(self.c.head(url).content_length, len(data))
        response = self.c.get(url, buffered=False)
        chunks = list(response.response)
        self.assertLessEqual(max(map(len, chunks)), 256 * 1024)
        self.assertEqual(b"".join(chunks), data)
        for spec, expected in [("5-300005", data[5:300006]), ("-7", data[-7:]), ("767998-", data[-2:])]:
            res = self.c.get(url, headers={"Range": "bytes=" + spec})
            self.assertEqual((res.status_code, res.content_length, res.data), (206, len(expected), expected))
        res = self.c.get(url, headers={"Range": "bytes=768000-"})
        self.assertEqual((res.status_code, res.headers["Content-Range"]), (416, "bytes */768000"))

    def test_recover_unique_citation_and_ignore_generic_weekday(self):
        from app import validate_notes

        rows = {5: "谢谢。", 31: "我们决定星期五发布新产品。", 32: "小林负责在星期四发送会议记录。"}
        wrong = dict(source=5, text="星期五发布新产品")
        other = dict(source=32, text=rows[32])
        answers = validate_notes([wrong, other], rows, "星期几发布新产品？")
        self.assertEqual([n["source"] for n in answers], [31])
        self.assertEqual(validate_notes([wrong], rows, "")[0]["source"], 31)
        rows[30] = rows[31]
        self.assertEqual(validate_notes([wrong], rows, ""), [])

    def test_cancel_summary_before_commit(self):
        from threading import Event
        import jobs

        self.c.post("/meetings", data={"demo": "1"}, headers=self.h)
        old = [dict(source=0, text="Existing")]
        with patch("app.infer", return_value=old):
            self.c.post("/meetings/1/summary", headers=self.h)
        started, release = Event(), Event()

        def delayed(batch):
            started.set()
            release.wait(5)
            return [dict(source=1, text="Replace")]

        with patch("app.infer", side_effect=delayed):
            job = self.c.post("/meetings/1/summary", headers={**self.h, "Prefer":"respond-async"})
            path = "/meetings/jobs/" + job.json["job"]
            self.assertTrue(started.wait(3))
            self.assertEqual(self.c.delete(path).status_code, 403)
            self.assertEqual(self.c.delete(path, headers=self.h).status_code, 202)
            release.set()
            jobs.pool.submit(lambda: None).result(timeout=5)
        self.assertTrue(self.c.get(path).json["result"]["cancelled"])
        self.assertEqual(self.c.get("/meetings/1").json["notes"], old)
        self.assertEqual(self.c.delete(path, headers=self.h).status_code, 409)

    def test_stream_checks_complete_objects(self):
        import json
        from app import stream_notes

        def event(text, done=False):
            return json.dumps(dict(response=text, done=done)).encode()

        with patch("jobs.checkpoint") as report:
            def chunks():
                yield event('{"notes":[{"source":0,"text":"Fri')
                self.assertFalse(any(c.kwargs for c in report.call_args_list))
                yield event('day"},{"source":8,"text":"Wrong"}')
                self.assertEqual(report.call_args.kwargs["preview"], [dict(
                    source=0, kind="Note", text="Friday", due="", owner="")])
                yield event("]}", True)

            result = stream_notes(chunks(), {0:"Friday"}, "When?")
            self.assertEqual(len(result), 1)
        with self.assertRaises(ValueError):
            stream_notes([event('{"notes":[]}')], {}, "")

    def test_model_inventory_without_loading_weights(self):
        from app import MODEL
        from io import BytesIO
        import json

        root = Path(self.tmp.name)
        with patch.dict(os.environ, ECHO_ASR=str(root)), patch("app.build_opener") as opener:
            client = opener.return_value
            client.open.side_effect = OSError()
            result = self.c.get("/local-models").json
            self.assertEqual((result["whisper"], result["ollama"]), ("incomplete", "offline"))
            self.assertNotIn(str(root), str(result))
            for name in ("config.json", "tokenizer.json", "model.bin"):
                (root / name).touch()
            client.open.side_effect = [BytesIO(b'{"models":[]}'),
                BytesIO(json.dumps({"models":[{"name":MODEL}]}).encode())]
            self.assertEqual(self.c.get("/local-models").json["ollama"], "missing")
            result = self.c.get("/local-models").json
            self.assertEqual((result["whisper"], result["ollama"]), ("installed", "installed"))
            client.open.assert_called_with("http://127.0.0.1:11434/api/tags", timeout=2)

    def test_discarded_stream_cannot_read_reused_row(self):
        from app import database, PendingAudio, Cancelled

        with database() as db:
            db.execute("INSERT INTO imports VALUES('old','a',X'010203','audio/wav')")
            row = db.execute("SELECT rowid,length(audio) AS size FROM imports").fetchone()
            reader = PendingAudio(db, 'old', row)
            self.assertEqual(reader.read(1), b'\x01')
            db.execute("DELETE FROM imports")
            db.execute("INSERT INTO imports VALUES('new','b',X'040506','audio/wav')")
            with self.assertRaises(Cancelled):
                reader.read(2)

    def test_atomic_audio_copy_and_retry(self):
        from app import query, resume_import, AUDIO_BLOCK

        payload = b"a" * AUDIO_BLOCK + b"end"
        query("INSERT INTO imports VALUES(?,?,?,?)", ("retry", "Demo", payload, "audio/wav"))
        rows = [dict(start=0, end=1, text="Hello")]
        with patch("app.transcribe", return_value=rows):
            with patch("app.copyfileobj", side_effect=OSError("Write failed")):
                with self.assertRaises(OSError):
                    resume_import("retry", lambda _: None)
            self.assertEqual(self.c.get("/meetings").json, [])
            self.assertEqual(self.c.get("/meetings/imports").json[0]["token"], "retry")
            self.assertEqual(resume_import("retry", lambda _: None)[1], 201)
        self.assertEqual(self.c.get("/meetings/1/audio").data, payload)
        self.assertEqual(self.c.get("/meetings/imports").json, [])

    def test_spoken_language(self):
        from io import BytesIO

        with patch("app.transcribe", return_value=[dict(start=0, end=1, text="Test")]) as model:
            for choice, expected in [("en", "en"), ("zh", "zh"), ("auto", None), ("bad", None)]:
                res = self.c.post("/meetings", data={"speech":choice, "audio":(BytesIO(b"data"), "a.wav")}, headers=self.h)
                if choice == "bad":
                    self.assertEqual(res.status_code, 400)
                else:
                    self.assertEqual(res.status_code, 201)
                    self.assertEqual(model.call_args.args[-1], expected)
            self.assertEqual(model.call_count, 3)

    def test_glossary_hints_and_conflicts(self):
        from io import BytesIO
        url = "/meetings/glossary"
        data = dict(terms=" EchoMind\nECHOMIND\n林晓 ", previous="")
        self.assertEqual(self.c.put(url, data=data, headers=self.h).json["terms"], ["EchoMind", "林晓"])
        self.assertEqual(self.c.put(url, data=data, headers=self.h).status_code, 409)
        self.assertEqual(self.c.put(url, data=dict(terms="a"*49, previous=""), headers=self.h).status_code, 400)
        with patch("app.transcribe", return_value=[dict(text="Test", start=0, end=1)]) as model:
            self.c.post("/meetings", data={"audio":(BytesIO(b"test"),"test.wav")}, headers=self.h)
            self.assertEqual(model.call_args.kwargs["terms"], ["EchoMind", "林晓"])
        result = self.c.put(url, data=dict(terms="", previous="EchoMind\n林晓"), headers=self.h)
        self.assertEqual(result.json, {"terms":[]})

    def test_correction_preserves_completed_task_and_marks_export(self):
        self.c.post("/meetings", data={"demo":"1"}, headers=self.h)
        url = "/meetings/1"
        self.c.patch(url+"/speakers", data={"source":2, "name":"Maya"}, headers=self.h)
        old = self.c.get(url).json["rows"][2]
        with patch("app.infer", return_value=[dict(source=2, kind="Task", text="Send notes", done=True)]):
            self.c.post(url+"/summary", headers=self.h)
        data = dict(source=2, previous=old["text"], text="We decided to postpone <test>.")
        result = self.c.patch(url+"/transcript", data=data, headers=self.h).json
        row = result["rows"][2]
        self.assertEqual((row["start"],row["end"],row["speaker"],row["kind"]),
                         (old["start"],old["end"],"Maya","Decision"))
        self.assertTrue(result["notes"][0]["stale"] and result["notes"][0]["done"])
        self.assertEqual(self.c.patch(url+"/transcript", data=data, headers=self.h).status_code,409)
        self.assertIn(b"Source edited",self.c.get(url+"/export/md").data)
        restored = self.c.patch(url+"/transcript",data=dict(source=2,previous=row["text"],text=row["original"]),headers=self.h)
        self.assertEqual(restored.json["rows"][2],old)

    def test_correction_during_analysis(self):
        from app import analyze
        self.c.post("/meetings", data={"demo":"1"}, headers=self.h)
        def change(batch):
            data = dict(source=1, previous=batch[1], text="Launch on Monday")
            self.c.patch("/meetings/1/transcript", data=data, headers=self.h)
            return [dict(source=1, text="Friday")]
        with patch("app.infer",side_effect=change):
            self.assertEqual(analyze(1,"",lambda _:None)[1],409)
        self.assertEqual(self.c.get("/meetings/1").json["notes"],[])
