# EchoMind v0.1.0

Record a meeting locally, turn speech into searchable notes and replay the clip behind a decision.

## Highlights

- Record from the browser with local Whisper draft captions, pause and resume, or import an audio file.
- Check timestamped decisions, action items, open questions and answers against the original audio.
- Review speaker suggestions and estimated speaking time. Correct individual segments or rename a group.
- Search the library and track open tasks across meetings.
- Export minutes as PDF, DOCX, Markdown or plain text. Switch between English and Chinese.

## Getting started

Download the source archive, install Python 3.12 and follow the [English guide](https://github.com/Sol-Aurora/EchoMind/blob/v0.1.0/README.md) or [中文指南](https://github.com/Sol-Aurora/EchoMind/blob/v0.1.0/README.zh-CN.md). The sample works without model downloads. Real transcription requires Whisper weights. AI notes and Q&A require local Ollama. Voice grouping uses an optional model.

## Known limits

- This is a single-user local application without authentication. Keep it on loopback and protect recordings and exports.
- Obtain consent before recording. Drafts may lag or skip audio. Save the recording for full transcription. Browser support varies.
- Model output and speaker assignments need review. Overlapping speech can be misattributed.
- This release distributes source code. No installers, trained weights or private recordings are bundled.
