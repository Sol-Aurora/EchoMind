# EchoMind

[Windows setup and project handoff](HANDOFF.md) · [Architecture](ARCHITECTURE.md) · [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)

Review a meeting by ear. Search the transcript, generate notes locally and select a note to hear the supporting audio.

![Meeting library with a waveform and two playable excerpts](library.png)

## Start the local app

Use Python 3.12 in a virtual environment. From the repository root run

```sh
python -m pip install -r requirements.txt
python app.py
```

Visit [127.0.0.1:5050](http://127.0.0.1:5050) and choose **Load sample meeting**. Click the decision to hear seconds 4–8. The sample uses synthetic speech and hand-timed text. Choose **Import recording** to transcribe a real file locally with Whisper. Set `ECHO_ASR` before startup to change the default `base` model.

Use **中文** or **English** in the header to switch languages without resetting playback or search. This changes the interface and export labels. Transcript text stays in its original language.

Drag a recording onto the page to review its filename and title before transcription. On small screens, open **Meetings** for the library and unfinished imports.

Drag along the waveform to seek or focus it and use the arrow keys. The curved arrows jump five seconds. Select the speed to cycle through 1×, 1.25×, 1.5×, 2× and 0.75×. Select a quote to play just that clip. Use the moon or sun button to change the theme.

Search meetings by title or filter the current view by text. Open **…** to rename or delete a meeting. **Export notes** saves the transcript and generated notes with timestamps as plain text.

## Optional AI notes

Install [Ollama](https://ollama.com), start the local service and run

```sh
ollama pull qwen2.5:1.5b
```

Choose **Generate AI notes**. EchoMind submits transcript chunks to the Ollama API on 127.0.0.1:11434. Use a local model only. Set `ECHO_LLM` to another installed model with structured output support if needed. Each note shows its cited transcript segment. A valid segment number does not guarantee the quote supports the claim. Check the audio, especially names and dates.

**Highlights** uses phrase rules and works without Ollama. AI notes are generated in batches of about 2,200 characters, so long meetings may have repeated points. Keep the tab open to see progress. You can browse other meetings while waiting. Start with a short WAV file under 63 MB.

## Ask a meeting and review tasks

Open **Ask**, enter “When is the launch?” on the sample, and choose **Ask AI**. Each answer links to the model’s suggested source. Answers are temporary and clear when you switch meetings. Long transcripts may return several answers, one per batch. Models can miss evidence or cite unrelated segments.

Choose **Generate AI notes** and open **Tasks** to review commitments, owners and deadlines. Regenerate older notes to populate these fields. Missing details are marked Unassigned or No deadline. Dates stay in the original wording. Check the recording before relying on any assignment. Export includes these fields.

The web client requests asynchronous inference. One in-process worker processes up to four outstanding jobs in order. Progress reflects segment timestamps or batches processed. Restarting the service clears active jobs. Web uploads stay in the local database until imported or discarded. Under **Unfinished imports**, select **Retry / track** to reconnect or restart transcription from the beginning. Select **Discard** to remove a pending recording. An active model call may take time to stop. Restart interrupted AI requests manually. Results remain available to the polling client for ten minutes. Run a single server process.

## Docker Compose

From the repository root with Docker Compose v2 installed, run

```sh
docker compose up -d --build
docker compose exec ollama ollama pull qwen2.5:1.5b
```

Open [the library](http://127.0.0.1:5050). The Ollama service shares the web container’s network namespace. Only the web port is published on the host loopback address. For transcription without AI notes, use `docker compose up -d --build web` alone. Run `docker compose down` to stop the services while retaining the named volumes. Docker and native installations use separate libraries.

## Data and limits

This single-user development server has no sign-in. Keep it on loopback on a trusted computer. Recordings, transcripts and notes persist unencrypted in `instance/library.db`. Deleting a meeting removes its database row. It does not securely erase disk blocks or remove exports. Model downloads require internet access. Use cached weights and local inference for offline work.

## Standalone HTML export

![Review of the included synthetic recording with a curated transcript](preview.png)

## Try the 12-second demo

Run from this directory with Python 3.12. No packages or network needed for this example.

```sh
python echo.py demo.wav --segments demo.json
```

Open the printed file URL in a browser. Select **We decided to launch on Friday** to play seconds 4–8. The demo pairs a synthetic Flite recording with a hand-timed transcript. Supply your own JSON array of objects with numeric `start` and `end` in seconds and a `text` string to reuse existing transcripts.

## Transcribe locally

In a virtual environment, run

```sh
python -m pip install -r requirements.txt
python echo.py demo.wav --model tiny.en -o automatic.html
python echo.py recording.wav --model base -o review-local.html
```

[faster-whisper](https://github.com/SYSTRAN/faster-whisper) runs on CPU with int8 weights. Named models download on first use. For offline inference pass a local CTranslate2 model directory to `--model`. Use WAV for broad browser support. Choose a new output filename each time.

Highlights are transcript excerpts selected by English and Chinese phrase rules. The labels are suggestions. Speech recognition can mishear words and segment boundaries can drift. Check the audio before acting on a decision.

**Privacy** — Use recordings you have permission to process. The HTML contains the complete recording and transcript. Keep it private. Short recordings work best because the audio is embedded in memory as base64.

## Test

```sh
python -m pip install playwright
python -m playwright install chromium
python -m unittest
```

Tests exercise labels, invalid timestamps, safe transcript rendering, playback boundaries and search. They use the curated transcript so they can run without downloading speech weights.
