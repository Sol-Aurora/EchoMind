# EchoMind

Select a decision or action item to hear the original audio. Search the full transcript for context. Everything plays in a standalone HTML file.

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
