# Contributing

Follow [Windows setup](HANDOFF.md), stop the server and run these commands from the repository root.

```powershell
.\.venv\Scripts\python.exe -m pip install playwright
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m unittest
```

test_echo.py checks labels and rendering. test_ui.py checks standalone playback. test_app.py checks the library, background work and cited answers. Automated tests use synthetic data and stub inference. For model changes report the exact models and separately verify one supported and one absent answer. Include a regression test for the changed behavior and inspect staged files for private data.
