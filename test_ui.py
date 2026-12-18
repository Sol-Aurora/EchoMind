from pathlib import Path
import unittest, tempfile, json
from playwright.sync_api import sync_playwright
from echo import render


class Player(unittest.TestCase):
    def test_clip(self):
        with tempfile.TemporaryDirectory() as d, sync_playwright() as p:
            html = Path(d) / "review.html"
            html.write_text(
                render(Path("demo.wav"), json.loads(Path("demo.json").read_text())),
                encoding="utf8",
            )
            import os

            browser = p.chromium.launch(executable_path=os.getenv("CHROME"))
            page = browser.new_page(viewport={"width": 990, "height": 740})
            page.set_content(html.read_text(encoding="utf8"))
            page.set_default_timeout(12000)
            if os.getenv("SCREENSHOT"):
                page.screenshot(path="preview.png")
            buttons = page.locator("article button")
            self.assertEqual(buttons.count(), 2)
            buttons.first.click()
            page.wait_for_function(
                "player.currentTime>=4 && player.currentTime<6 && !player.paused"
            )
            page.wait_for_function(
                "player.paused && player.currentTime>=8 && player.currentTime<8.3"
            )
            page.get_by_text("Transcript", exact=True).click()
            self.assertEqual(buttons.count(), 3)
            page.locator("input").fill("welcome")
            self.assertEqual(buttons.count(), 1)
            browser.close()
