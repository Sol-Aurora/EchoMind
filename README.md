# EchoMind

[简体中文](README.zh-CN.md) · [v0.2.0 preview](RELEASE-0.2.md) · [v0.1.0 notes](RELEASE.md)

[Windows setup and project handoff](HANDOFF.md) · [Architecture](ARCHITECTURE.md) · [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)

Review a meeting by ear. Search the transcript, generate notes locally and select a note to hear the supporting audio.

![Meeting overview with a decision, a task and timestamped quotes from the synthetic sample](library.png)

The screenshot uses curated notes. Select a timestamp to check the original clip.

![Recording a synthetic meeting, checking the transcript and exporting minutes](walkthrough.gif)

The demo uses a simulated microphone playing synthetic speech and local Whisper inference. Pauses are shortened.

## Start the local app

Use Python 3.12 in a virtual environment. From the repository root run

```sh
python -m pip install -r requirements.txt
python app.py
```

Visit [127.0.0.1:5050](http://127.0.0.1:5050) and choose **Load sample meeting**. Click the decision to hear seconds 4–8. The sample uses synthetic speech and hand-timed text. Choose **Import recording** to transcribe a real file locally with Whisper. Set `ECHO_ASR` before startup to change the default `base` model.

Use **中文** or **English** in the header to switch languages without resetting playback or search. This changes the interface and export labels. Transcript text stays in its original language.

Drag a recording onto the page to review its filename and title before transcription. On small screens, open **Meetings** for the library and unfinished imports.

While generating notes or asking a question, follow the batch counter and elapsed time. Previews show complete items from the current batch with source timestamps. Cancel keeps the previous notes. Retry starts the same request again. If the model is loading, the worker may need to wait for the next response before stopping.

Use the view search box to highlight matching cards. Enter goes forward and Shift+Enter goes back without starting playback.

For transcripts longer than 15 minutes, the timeline shows speech coverage instead of volume to save memory. Drag along the timeline to seek or focus it and use the arrow keys. The curved arrows jump five seconds. Select the speed to cycle through 1×, 1.25×, 1.5×, 2× and 0.75×. Select a quote to play just that clip. Use the moon or sun button to change the theme.

Search meetings by title or filter the current view by text. Open **…** to rename or delete a meeting.

## Find your way around

Select the EchoMind logo to return home. Try the sample to explore playback without installing any models. Open **Local models** in the header to check Whisper files and the configured Ollama model. A named Whisper cache can appear as unverified. The check does not run inference.

After generating notes, use the overview to jump to decisions, track completed tasks or review open questions. The recording panel displays about seven seconds of recent microphone levels. Pausing recording freezes the display.

## Transcription quality

Set `ECHO_ASR` to a final transcription model and optionally set `ECHO_DRAFT_ASR` to a faster model for microphone drafts. Both accept faster-whisper model names or local directories. If the draft setting is empty it inherits the final model. In PowerShell, run

```powershell
$env:ECHO_ASR = "base"
$env:ECHO_DRAFT_ASR = "tiny"
python app.py
```

Check both models under **Local models**. In **Transcript**, select **Check wording** to see segments flagged by Whisper scores and replay them. Flags are heuristic. Unflagged passages can still contain errors. Only new transcriptions receive these markers.

## Correct a transcript

Open **Transcript** and select **Edit transcript** under a clip. Replay the original audio, replace the text and save. Select a vocabulary chip to insert a term at the cursor or replace a selection. Reopen the editor to restore the original wording. Corrections preserve clip times and speaker labels. EchoMind keeps the original wording in the local database until restored or the meeting is deleted.

Saved tasks retain completion status. Older notes citing the edited clip carry a review label in the app and in exports. Regenerate AI notes to refresh them. As before, only unchanged tasks retain completion after regeneration.

Open **Vocabulary** in the sidebar to save up to 24 names or terms, one per line. The list is shared across this local library, including retries. It guides final transcription only. It does not replace past text or guarantee spelling. Clear the list and save to remove all hints. Deleting a meeting does not clear vocabulary.

Long files are decoded in windows of up to three minutes. Speech detection can miss quiet speech and splits can affect words near a boundary. See [the long recording test](RELEASE-0.2.md#long-recording-check).

## Record and review

Choose **Spoken language** before recording or importing. Leave auto-detection on for unknown languages, or select English or Chinese when known. This setting affects transcription independently of the interface language. A pending upload keeps its selection on retry.

Choose **Record**, enter a title, then select **Start recording** and grant microphone access. Get consent first. A browser supporting MediaRecorder can capture audio on localhost. An AudioWorklet streams six-second blocks to local Whisper for a provisional transcript. Partial words and missed blocks are possible. Pause or stop at any time. For important recordings, download a copy before closing the tab.

**Save and transcribe** queues the complete recording and rebuilds timestamps. Until the server accepts the upload, closing the tab can lose the recording. Capture stops automatically around 62 MiB. A disconnected microphone may end recording early. Use the file import option if your browser cannot record.

**All tasks** combines AI action items across meetings. Filter by status, meeting, owner or deadline. Select a task to check the original segment. **Export notes** downloads PDF, Word, Markdown or plain text. Structured exports group decisions, actions, open questions and key points, followed by the transcript. PDF viewers may require CJK font support outside Windows. Exports include private text and exclude the source audio.

## Review speakers and tasks

In **Transcript**, select the pencil beside a segment to name its speaker. Check **Apply to matching segments** to edit every segment in the same group. Save an empty name to remove a label. Click a bar to isolate a voice and click again to clear the filter.

The chart estimates time from transcript intervals, including pauses inside each interval. Overlapping intervals for the same label are counted once. Different voices can overlap. Percentages include unlabeled segments and use the sum of the bars as the denominator.

Search the sidebar for a title, transcript phrase, speaker, note, task owner or due date. A matching excerpt jumps to its source. Mark a task complete in **Tasks** or **AI notes**. Export includes speaker labels and task checkboxes. Regenerating notes preserves completion only for tasks with identical text and source.

### Optional local voice grouping

With permission to analyze the voices, install the optional runtime and download the [WeSpeaker model from sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/wespeaker_zh_cnceleb_resnet34_LM.onnx). Keep the model outside the repository. In PowerShell, with the project environment active and the model in the parent Models folder, run

```powershell
python -m pip install sherpa-onnx==2.0.4
$env:ECHO_SPEAKER_MODEL = "../Models/wespeaker_zh_cnceleb_resnet34_LM.onnx"
if ((Get-FileHash $env:ECHO_SPEAKER_MODEL).Hash -ne "ad912392602573e08dc7a9f53da5b64588413ac135d62490b86ead7eb6e28381") { throw "Model checksum mismatch" }
python app.py
```

Select the expected number of distinct voices (2–6) among the remaining segments and choose **Group voices**. Review each suggestion against the audio. Confirmed names are preserved. The model groups existing transcript segments within one meeting. It cannot identify real people or separate several voices inside a single segment. Short or ambiguous clips may stay unlabeled. An incorrect count can split one speaker or merge several. The bundled sample is for playback. Use a recording with multiple voices to test grouping.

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

If the native app already uses port 5050, set `$env:ECHO_WEB_PORT = "5051"` in PowerShell before starting Compose and open [port 5051](http://127.0.0.1:5051). The web health check only verifies the application endpoint. Check the sidecar separately in **Local models**.

From the repository root with Docker Compose installed, run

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
