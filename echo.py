"""Render a portable, offline audio review page."""

import argparse, base64, json, math, mimetypes, re
from pathlib import Path
from itertools import chain


def classify(text):
    if re.search(r"[?？]|haven't decided|not decided|尚未决定|尚未決定", text, re.I):
        return "Context"
    if re.search(
        r"\b(we decided|we agreed|approved|the decision is)\b|决定|決定|通过了|通過了", text, re.I
    ):
        return "Decision"
    if re.search(
        r"\b(action item|i'll|i will|will send|will update)\b|负责|負責|我会|我會", text, re.I
    ):
        return "Action"
    return "Context"


def review(rows):
    result = []
    for row in rows:
        start, end = float(row["start"]), float(row["end"])
        text = row["text"].strip()
        if not text or not 0 <= start < end or not math.isfinite(end):
            raise ValueError("Expected nonempty text and finite, increasing timestamps")
        item = dict(start=start, end=end, text=text, kind=classify(text))
        if row.get("uncertain"):
            item["uncertain"] = True
        result.append(item)
    if not result:
        raise ValueError("No speech segments found")
    return sorted(result, key=lambda r: r["start"])


def timed_rows(segment):
    """Keep Whisper text intact and split long utterances at timed clause breaks."""
    words = segment.words or []
    def original():
        row = dict(text=segment.text, start=segment.start, end=segment.end)
        if segment.avg_logprob < -1 or segment.temperature > 0:
            row["uncertain"] = True
        return [row]

    if (not words or "".join(w.word for w in words).strip() != segment.text.strip()
            or any(not (segment.start <= w.start <= w.end <= segment.end)
                   for w in words)):
        return original()
    rows = []
    first = 0
    for i, word in enumerate(words):
        last = i == len(words) - 1
        start = segment.start if first == 0 else words[first].start
        if not last:
            gap = words[i+1].start - word.end
            duration = word.end - start
            punct = word.word.rstrip().endswith((".", "!", "?", "。", "！", "？", ",", "，", "；", ";"))
            if (segment.end - words[i+1].start < 0.6 or duration < 1.0
                    or not (gap >= 0.9 or (punct and gap >= 0.2 and duration >= 3.5))):
                continue
        group = words[first:i+1]
        text = "".join(w.word for w in group)
        if not text.strip():
            return original()
        row = dict(text=text, start=float(start), end=float(segment.end if last else word.end))
        # A low score is a replay cue, not an estimate of word error rate.
        spoken = [w for w in group if any(c.isalnum() for c in w.word)]
        weak = sum(w.probability < 0.4 for w in spoken)
        if (segment.avg_logprob < -1 or segment.temperature > 0
                or (spoken and weak * 4 >= len(spoken))):
            row["uncertain"] = True
        rows.append(row)
        first = i + 1
    return rows


def quiet_cut(samples, rate):
    """Choose a quiet 300 ms interval near the end of a full window."""
    import numpy as np
    size = rate * 3 // 10
    span = size * 30
    blocks = samples[-span:].reshape(-1, size)
    power = np.mean(np.square(blocks, dtype=np.float32), axis=1)
    best = len(power) - 1 - int(np.argmin(power[::-1]))
    return len(samples) - span + best * size + size // 2


def audio_windows(source, seconds=180):
    """Decode once, keeping contiguous 16 kHz windows and absolute sample offsets."""
    import av
    import numpy as np

    rate = 16000
    if isinstance(source, np.ndarray):
        yield source, 0, len(source) / rate, False
        return
    buffer = np.empty(seconds * rate, dtype=np.int16)
    offset = used = 0
    resampler = av.AudioResampler(format="s16", layout="mono", rate=rate)
    with av.open(source, mode="r", metadata_errors="ignore") as media:
        duration = (media.duration or 0) / av.time_base
        for frame in chain(media.decode(audio=0), [None]):
            if frame is not None:
                frame.pts = None
            for mono in resampler.resample(frame):
                samples = mono.to_ndarray().reshape(-1)
                while len(samples):
                    count = min(len(buffer) - used, len(samples))
                    buffer[used:used+count] = samples[:count]
                    used += count
                    samples = samples[count:]
                    if used == len(buffer):
                        cut = quiet_cut(buffer, rate)
                        yield buffer[:cut].astype(np.float32) / 32768, offset / rate, duration, True
                        offset += cut
                        used -= cut
                        buffer[:used] = buffer[cut:]
    if used:
        yield buffer[:used].astype(np.float32) / 32768, offset / rate, (offset+used) / rate, bool(offset)


def vocabulary_hint(terms, language):
    if not terms:
        return None
    chinese = language == "zh" or (not language and any(re.search(r"[一-鿿]", t) for t in terms))
    if chinese:
        return "，".join(terms).rstrip("。") + "。"
    return ", ".join(terms).rstrip(".") + "."


def transcribe(audio, model, progress=lambda _: None, language=None, *, terms=()):
    from faster_whisper import WhisperModel

    engine = WhisperModel(model, device="cpu", compute_type="int8")
    source = str(audio) if isinstance(audio, Path) else audio
    rows = []
    for samples, offset, duration, long_audio in audio_windows(source):
        def report(position):
            if duration:
                progress(f"Transcribing · {min(99, int(100*position/duration))}%")
            else:
                progress(f"Transcribing · {int(position)}s")

        report(offset)
        segments, _ = engine.transcribe(samples, word_timestamps=True, language=language,
                                        hotwords=vocabulary_hint(terms, language), vad_filter=long_audio)
        for segment in segments:
            for row in timed_rows(segment):
                row["start"] += offset
                row["end"] += offset
                rows.append(row)
            report(offset + segment.end)
    progress("Transcribing · 100%")
    return rows


def render(audio, rows):
    mime = mimetypes.guess_type(audio.name)[0]
    if mime not in (
        "audio/wav",
        "audio/x-wav",
        "audio/mpeg",
        "audio/ogg",
        "audio/mp4",
        "audio/x-m4a",
        "audio/webm",
    ):
        raise ValueError("Use WAV, MP3, OGG, WebM or M4A audio")
    template = Path(__file__).with_name("review.html").read_text(encoding="utf8")
    return template.replace(
        "@AUDIO@",
        f"data:{mime};base64," + base64.b64encode(audio.read_bytes()).decode(),
    ).replace("@ROWS@", json.dumps(review(rows)).replace("<", "\\u003c"))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("audio", type=Path)
    p.add_argument("--segments", type=Path)
    p.add_argument("--model", default="base")
    p.add_argument("-o", type=Path, default=Path("meeting.html"))
    a = p.parse_args()
    rows = (
        json.loads(a.segments.read_text(encoding="utf8"))
        if a.segments
        else transcribe(a.audio, a.model)
    )
    html = render(a.audio, rows)
    with a.o.open("x", encoding="utf8") as f:
        f.write(html)
    print(a.o.resolve().as_uri())
