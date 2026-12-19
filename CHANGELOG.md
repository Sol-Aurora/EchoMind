# Development history

## Unreleased

- Edit and restore individual transcript clips. Preserve speakers, timestamps and completed tasks. Mark affected notes and exports for review.
- Maintain local vocabulary for final recognition and manual corrections. Decode long audio in bounded windows with speech detection.


- Allow a separate Whisper model for microphone drafts. Split long utterances at timed pauses and flag uncertain passages for playback. Existing transcripts remain unchanged.

- Added English and Chinese speech selection for import, microphone drafts and final transcription. Retried imports keep the original selection.
- Stream pending uploads and publication in 256 KiB blocks. Roll back incomplete transfers and verify the pending token on each read.
- Added a web health check and an optional ECHO_WEB_PORT for Compose. See [v0.2.0 verification](RELEASE-0.2.md).

- Added a guided home screen, meeting overview shortcuts, recent microphone levels and a bilingual local model installation check.
- Suppressed expected playback interruptions when pausing or changing clips during startup.


- Preview validated notes as they arrive, track elapsed time and batch progress, cancel analysis and retry failed requests.
- Highlight matches and move through results using Enter and Shift+Enter.
- On a synthetic Mandarin clip, Qwen2.5 1.5B returned the first preview after 10.00 seconds and finished after 15.97 seconds. A separate local cancellation test preserved prior notes and released the worker after the first preview.


- Bound transcript batches by byte size and source count. Keep source IDs across splits and correct misplaced citations when an excerpt matches exactly one row.
- Stream playback from SQLite and use a speech timeline for long transcripts. Upload and transcription memory limits still apply.
- Recognize traditional Chinese decisions and tasks. Install updated requirements for OpenCC before running analysis.

### Chinese audio and long meeting checks

Whisper Tiny transcribed a short synthetic Mandarin recording in traditional Chinese. Qwen2.5 1.5B identified the Friday launch, Thursday task and owner, and returned no answer for an absent budget. A separate 33-row synthetic transcript verified citations across two batches. This did not test prolonged microphone capture or overlapping speakers.


- Check meeting answers against the cited excerpt and question keywords. This conservative filter can miss paraphrases.
- Recover explicit Chinese task owners and single dates from the cited line when the model omits them.

### Native CPU smoke test

With Ollama qwen2.5:1.5b (Q4_K_M), the same seven checks improved from four passes to seven. The English fixture used Whisper Tiny on synthetic audio. The Chinese fixture used text only. Both returned Friday for launch and no answer for an unspecified budget. The Chinese task retained its owner and Thursday deadline. These short development fixtures do not measure general accuracy.

The final run took 21.08 seconds for the cold English summary, 11.50 seconds for the warm Chinese summary and 2.22 to 3.22 seconds per warm question. Ollama reported 1,118 MiB loaded. System memory was tight. Run requests sequentially on low-memory machines.

## v0.1.0 release candidate

- Added browser recording, local draft transcription, grouped notes, a task center and Markdown, DOCX and PDF exports. See [release notes](RELEASE.md).

## Earlier milestones

- Added optional local voice grouping, speaker corrections, estimated speaking time, cross-meeting search and persistent task completion.
- Redesigned the meeting library with a seekable waveform, variable playback speed, file drop, mobile navigation and saved theme preference.
- Added English and Chinese interface switching, persistent pending imports, retry and discard controls, and playback boundary corrections. Existing meetings need no conversion.
- [46093d1](https://github.com/Sol-Aurora/EchoMind/commit/46093d1) added background inference, source-linked questions, task fields, dark mode and Compose. [CI](https://github.com/Sol-Aurora/EchoMind/actions/runs/50101763121) passed with ten tests.
- [cb03963](https://github.com/Sol-Aurora/EchoMind/commit/cb03963) introduced the local library, waveform, SQLite and optional Ollama notes.
- [005edff](https://github.com/Sol-Aurora/EchoMind/commit/005edff) introduced the offline player, timed sample and local speech recognition.
