"""Optional, per-meeting CPU voice grouping. Embeddings never leave memory."""

import os
from pathlib import Path


def cluster(vectors, count):
    """Deterministic spherical k-means, seeded by the least similar voice."""
    import numpy as np

    if len(vectors) < count:
        return {}
    x = np.asarray(list(vectors.values()), dtype=np.float32)
    x /= np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-8)
    centers = [x[0]]
    for _ in range(count - 1):
        nearest = (x @ np.array(centers).T).max(axis=1)
        if nearest.min() > 0.85:
            return {}
        centers.append(x[nearest.argmin()])
    centers = np.array(centers)
    for _ in range(20):
        labels = (x @ centers.T).argmax(axis=1)
        if len(set(labels)) != count:
            return {}
        updated = np.array([x[labels == i].mean(axis=0) for i in range(count)])
        updated /= np.maximum(np.linalg.norm(updated, axis=1, keepdims=True), 1e-8)
        if np.allclose(centers, updated):
            break
        centers = updated
    scores = x @ centers.T
    margins = np.diff(np.sort(scores, axis=1)[:, -2:], axis=1).ravel()
    return {
        index: f"Voice {int(group) + 1}"
        for index, group, margin in zip(vectors, scores.argmax(axis=1), margins)
        if margin >= 0.08
    }


def clips(audio, rows):
    """Decode in order, retaining only the current eight-second analysis window."""
    import av
    import numpy as np
    from itertools import chain

    with av.open(audio, metadata_errors="ignore") as container:
        resampler = av.AudioResampler(format="flt", layout="mono", rate=16000)
        frames = (chunk.to_ndarray().ravel()
                  for frame in chain(container.decode(audio=0), [None])
                  for chunk in resampler.resample(frame))
        start = 0
        pending = np.empty(0, dtype=np.float32)
        for index, row in enumerate(rows):
            if row.get("speaker") and not row.get("suggested"):
                continue
            left = int(row["start"] * 16000)
            right = min(int(row["end"] * 16000), left + 8 * 16000)
            parts = []
            while start < right:
                if not len(pending):
                    pending = next(frames, None)
                    if pending is None:
                        break
                if start + len(pending) > left:
                    parts.append(pending[max(0, left - start):])
                start += len(pending)
                pending = np.empty(0, dtype=np.float32)
            if parts:
                pending = np.concatenate(parts)
                start = left
                yield index, pending[:right-left]
            elif pending is None:
                return


def suggest(audio, rows, count, progress):
    import numpy as np
    import sherpa_onnx

    model = os.getenv("ECHO_SPEAKER_MODEL", "")
    if not Path(model).is_file():
        raise FileNotFoundError(model)
    extractor = sherpa_onnx.SpeakerEmbeddingExtractor(
        sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=model, num_threads=2)
    )
    vectors = {}
    for index, clip in clips(audio, rows):
        if len(clip) < 16000 or np.max(np.abs(clip)) < 0.005:
            continue
        progress(f"Grouping voices · {index + 1} / {len(rows)}")
        stream = extractor.create_stream()
        stream.accept_waveform(16000, clip)
        stream.input_finished()
        if extractor.is_ready(stream):
            vectors[index] = extractor.compute(stream)
    return cluster(vectors, count)
