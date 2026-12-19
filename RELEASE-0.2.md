# EchoMind v0.2.0 preview

This is an unreleased development build. The [Windows setup](HANDOFF.md) and [Chinese guide](README.zh-CN.md) describe local installation. Before upgrading, stop the app, back up the instance directory privately and install the updated requirements.

## Changes since v0.1.0

- Start from the guided home page and check local model installation without loading weights.
- Choose automatic, English or Chinese speech recognition. Review traditional Chinese transcripts with simplified Chinese AI queries.
- Preview validated notes with timestamps, cancel before publication or retry a failed analysis. Search hits support Enter and Shift+Enter.
- Navigate decisions, task progress and open questions from the meeting overview. Long transcripts use a speech coverage timeline.
- Transfer pending recordings in blocks and recover failed imports. Keep recordings and exports on a trusted device.

## Native verification

A small field check used the eight longest segments in the first 100 training rows of the [Edinburgh CSTR AMI single distant microphone dataset](https://huggingface.co/datasets/edinburghcstr/ami/viewer/sdm/train). The [AMI Meeting Corpus](https://groups.inf.ed.ac.uk/ami/download/) is published under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). These were non-contiguous excerpts of [non-scenario session EN2001a](https://groups.inf.ed.ac.uk/ami/corpus/signals.shtml), with two reference speaker IDs and 78.19 seconds of audio. Zero-based row indices were 95, 15, 97, 34, 6, 47, 30 and 73. No corpus audio or transcripts are included in this repository.

All eight audio files survived import and playback byte-for-byte. With Whisper Tiny CPU int8, auto-detection produced 87 word edits across 214 reference words (40.7% WER). Selecting English produced 67 edits (31.3%). One clip accounted for the difference. Scores sum per-clip word edit distances after lowercasing, deleting apostrophes and extracting ASCII alphanumeric words. These clips are too few to establish typical accuracy. Check names, dates and tasks against the recording.

A separate synthetic 60-second recording transcribed in 22 seconds. In a transfer-only test with stub transcription, the same 16,512,044-byte WAV reduced peak Python allocations from 16,767,017 to 927,448 bytes, measured with tracemalloc from multipart submission to worker completion. Elapsed time increased from 0.41 to 0.83 seconds. A 66,048,044-byte synthetic WAV also round-tripped unchanged. These measurements exclude native allocations and model memory. Long recordings can still exceed RAM during decoding.

## Outstanding checks

- Docker Compose configuration was validated with default port 5050 and alternate port 5051. Runtime startup, persistence and sidecar inference still need an engine test on this build.
- Browser capture was exercised with simulated input. Validate physical microphones, background noise and long, continuous meetings before relying on results.
- The native app has no authentication. Keep the service bound to loopback. Obtain consent before recording and review AI-generated content.
