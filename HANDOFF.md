# EchoMind · Windows 11 handoff

Start with native Python on x64 Windows. Use Git for Windows, Python 3.12 x64 with the Python launcher and a modern browser. The CPU path works without CUDA. Docker and Ollama are optional. CI runs on Linux. Windows browser tests ran on Python 3.12.7 with installed Chrome. Set CHROME to the browser executable to reuse a local installation for tests.

## First run in PowerShell

From a writable parent directory, run the following once. If you already have a checkout, enter it and skip cloning.

```powershell
git clone https://github.com/Sol-Aurora/EchoMind.git
Set-Location EchoMind
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:ECHO_ASR = "tiny"
.\.venv\Scripts\python.exe app.py
```

Open [the local library](http://127.0.0.1:5050). Load the sample, select the Friday decision and listen from 4 to 8 seconds. Refresh to check persistence. Import demo.wav separately to test Whisper. The sample itself uses curated text. The first real transcription needs a model download. Keep the app open and use Ctrl+C to stop it. Repeat the last two commands in the repository for later sessions.

## Optional inference

Install [Ollama for Windows](https://ollama.com/download/windows). Leave the app running. In another PowerShell window run `ollama pull qwen2.5:1.5b`. Generate notes on the curated sample and ask “When is the launch?” Check Friday against the clip. If memory is tight, close other applications and test transcription separately. Use Highlights without Ollama if needed.

## Moving between computers

Git carries source, tests and the synthetic sample. Stop the native server before privately copying the entire instance directory to a fresh checkout. Back up any existing destination library first. Verify titles and playback after restarting. Docker stores its own database in the meetings volume. Reinstall dependencies and download models separately. Keep meeting files outside Git.

## Next session

Start with the Windows smoke test above. The web container was tested with a persisted meeting. Full Compose inference with the Ollama sidecar remains unverified. See [architecture](ARCHITECTURE.md), [priorities](ROADMAP.md), [history](CHANGELOG.md), [developer setup](CONTRIBUTING.md) and [agent instructions](AGENTS.md).
