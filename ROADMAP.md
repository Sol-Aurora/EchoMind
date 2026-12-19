# Proposed work

## v0.2.0 readiness

Native playback, import recovery, language selection, local AI previews and search have been exercised. See [verification results](RELEASE-0.2.md). Remaining checks include full Compose inference, physical microphones and longer uninterrupted multilingual meetings.

## Earlier milestones

| Priority | Work | Acceptance check |
| --- | --- | --- |
| 1 | Windows and Compose verification | Import the sample, ask a question, replay a citation and reopen the meeting after restart. Record versions and peak memory. |
| 2 | Recovery for long jobs (implemented for web uploads) | Interrupt a transcription, restart, and retry without duplicating a meeting. Remove temporary audio on cancellation. |
| 3 | English and Chinese interface (implemented) | Switch languages without losing playback position. Cover mobile, keyboard navigation, dark mode and error states. |
| 4 | Speaker labels and statistics | Implemented and checked on synthetic voices. Evaluate noisy, overlapping and multilingual conversations with consent before reporting real-world accuracy. |
| 5 | Release preparation | v0.1.0 includes live drafts, grouped notes, task search, document downloads and a recorded demo. Verify microphone compatibility across physical devices before expanding support. |
