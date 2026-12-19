# Architecture

The browser loads templates/index.html and local scripts. static/language.js binds interface translations, static/player.js manages playback controls, static/review.js handles speaker and task editing, and static/ui.js coordinates the library. Flask in app.py owns the meeting API and SQLite storage. The native server listens on loopback port 5050. This single-user app has no authentication. Keep it off public networks.

1. Import accepts multipart audio within a 64 MiB request limit. Browser uploads are copied into a pending SQLite BLOB in 256 KiB blocks. A buffered seekable reader checks the token on each BLOB read, releasing the lock between reads. Publication copies blocks to the meeting and removes the pending row in a single transaction. Optional spoken language choices are stored in import_languages and removed by cascade. Synchronous uploads use the multipart file stream directly. The demo bypasses this step.
2. SQLite stores the audio blob, MIME type, transcript rows and AI notes in instance/library.db. Playback reads SQLite BLOB ranges in chunks of up to 256 KiB. Above 15 minutes of transcript time, the browser displays speech coverage in 144 bins and skips the extra waveform download and decode. Whisper still decodes the full audio for transcription. Browser recording also retains compressed chunks until save.
3. The UI requests asynchronous processing with `Prefer: respond-async`. jobs.py admits four outstanding jobs, runs one at a time and exposes progress at `/meetings/jobs/<token>`. Results expire after ten minutes. Restarting loses the queue. The imports table retains pending web recordings. Retrying an active token attaches to its job. On completion a single transaction deletes the pending row and inserts the meeting. Discard deletes the pending row and prevents later publication. Cancellation is cooperative at segment boundaries. Use one server process.
4. Analysis sends sequential batches to local Ollama on port 11434 with a one-minute idle timeout for model residency. Before script conversion, each batch contains up to 32 source rows and 2,400 UTF-8 bytes including labels. Split fragments keep their row number. OpenCC converts traditional Chinese to simplified Chinese for inference only. A unique literal match can repair a misplaced source number within the batch. Source indices refer to original transcript rows. Validation checks indices and applies text heuristics. Semantic accuracy still requires listening. Answers stay temporary. Generated notes persist. Ollama streams NDJSON to the worker. Only complete objects that pass validation appear in the current batch preview. DELETE /meetings/jobs/<token> requests cooperative cancellation of asynchronous summaries and answers. The queue lock serializes cancellation with the last checkpoint before persistence. A complete final response is required for every batch before a summary can replace previous notes.
5. The standalone CLI in echo.py embeds the full recording in review.html output. Treat exported HTML as sensitive.

Docker publishes only the web port on loopback. The Ollama sidecar shares the web network namespace. Native and container storage are independent.


## Meeting review

review_api.py registers search, speaker and task routes. Search scans transcript and note JSON without loading audio blobs. Requests carry search terms in the POST body. Each meeting returns at most one excerpt, preferring transcript matches. Updates compare the stored JSON before writing to prevent a stale analysis job from overwriting a correction.

speakers.py streams mono 16 kHz audio through PyAV and computes local WeSpeaker embeddings from up to eight seconds per eligible segment. Segments under one second and near-silent segments are skipped. Spherical k-means uses the requested group count with deterministic farthest-first seeding. Similarity and margin cutoffs are heuristics. Embeddings are discarded after inference. Only proposed labels and review flags are saved in transcript rows. Manual edits preserve row order, source indices and timestamps.


## Recording and export

static/workspace.js owns the microphone session. MediaRecorder buffers the recording in the browser. static/pcm.js emits signed 16 kHz mono PCM for provisional transcription. The preview endpoint validates the payload length and admits one request at a time through the inference worker. Preview text is transient. The browser keeps only the latest waiting block. Pausing suppresses PCM collection. Stopping releases input tracks. Saving passes compressed audio through the normal recoverable import path.

The microphone draft model defaults to ECHO_ASR unless ECHO_DRAFT_ASR is configured. Word timestamps provide optional clause breaks. For new transcripts, review cues use decoding fallback, average log probability below -1 or at least a quarter of spoken tokens scoring below 0.4. These are playback hints and do not change recognized text or automatically suppress notes.

The task center reads only note and title fields, then updates tasks through the existing version-checked endpoint. minutes.py renders grouped sections to Markdown, Word and PDF in memory. Standalone HTML export remains separate.
