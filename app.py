"""Loopback-only meeting library."""

import json, os, sqlite3
from contextlib import closing, contextmanager
from uuid import uuid4
from functools import lru_cache
from pathlib import Path
from io import BufferedReader, RawIOBase
from shutil import copyfileobj
from urllib.request import build_opener, ProxyHandler, Request, HTTPRedirectHandler
from flask import Flask, request, abort, Response, render_template
import re
import jobs
import minutes
from threading import Lock
from review_api import register
from echo import review, transcribe

ROOT = Path(__file__).parent
app = Flask(__name__)
app.config.update(
    MAX_CONTENT_LENGTH=64 * 1024 * 1024,
    DATABASE=ROOT / "instance" / "library.db",
    TRUSTED_HOSTS=["127.0.0.1", "localhost"],
)
MODEL = os.getenv("ECHO_LLM", "qwen2.5:1.5b")


@contextmanager
def database():
    path = app.config["DATABASE"]
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=30)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        db.execute("""CREATE TABLE IF NOT EXISTS meetings(
        id INTEGER PRIMARY KEY AUTOINCREMENT,title TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP,
        audio BLOB,mime TEXT,rows TEXT,notes TEXT DEFAULT '[]')""")
        db.execute("""CREATE TABLE IF NOT EXISTS imports(
            token TEXT PRIMARY KEY,title TEXT,audio BLOB,mime TEXT)""")
        db.execute("""CREATE TABLE IF NOT EXISTS import_languages(
            token TEXT PRIMARY KEY REFERENCES imports(token) ON DELETE CASCADE,
            language TEXT NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS glossary(
            id INTEGER PRIMARY KEY CHECK(id=1), terms TEXT NOT NULL)""")
        yield db


def query(sql, args=()):
    with database() as db:
        return [dict(r) for r in db.execute(sql, args)]


@app.before_request
def guard():
    if request.method not in ("GET", "HEAD") and (
        request.headers.get("X-Echo") != "1"
        or request.headers.get("Origin", request.host_url.rstrip("/"))
        != request.host_url.rstrip("/")
    ):
        abort(403)


@app.after_request
def protect(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/")
def home():
    return render_template("index.html")


def asr_model(draft=False):
    final = os.getenv("ECHO_ASR") or "base"
    return (os.getenv("ECHO_DRAFT_ASR") or final) if draft else final


def asr_inventory(model):
    path = Path(model)
    if path.is_dir():
        state = "installed" if all((path / name).is_file() for name in
                                    ("model.bin", "config.json", "tokenizer.json")) else "incomplete"
    else:
        state = "unknown" if path.parent == Path(".") else "incomplete"
    name = path.name.removeprefix("faster-whisper-")
    label = name if name in ("tiny", "tiny.en", "base", "base.en", "small", "small.en",
                             "medium", "large-v2", "large-v3", "turbo") else "custom"
    return state, label


@app.get("/local-models")
def local_models():
    """Check installation without loading weights, downloading or exposing paths."""
    whisper, final = asr_inventory(asr_model())
    draft_state, draft = asr_inventory(asr_model(draft=True))
    ollama = "offline"
    try:
        client = build_opener(ProxyHandler({}), NoRedirect())
        with client.open("http://127.0.0.1:11434/api/tags", timeout=2) as response:
            models = json.load(response)["models"]
        names = {m["name"] for m in models}
        ollama = "installed" if MODEL in names or MODEL + ":latest" in names else "missing"
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return dict(whisper=whisper, final=final, draft=draft, draft_state=draft_state,
                ollama=ollama, model=MODEL)


@app.get("/meetings/glossary")
def glossary():
    result = query("SELECT terms FROM glossary WHERE id=1")
    return {"terms": json.loads(result[0]["terms"]) if result else []}


@app.put("/meetings/glossary")
def save_terms():
    if "terms" not in request.form or "previous" not in request.form:
        abort(400)
    terms = []
    seen = set()
    for line in request.form["terms"].splitlines():
        term = line.strip()
        if not term or term.casefold() in seen:
            continue
        if len(term) > 48 or not term.isprintable():
            return {"error": "Use up to 48 characters per term."}, 400
        terms.append(term)
        seen.add(term.casefold())
    if len(terms) > 24 or len(", ".join(terms)) > 240:
        return {"error": "Use up to 24 terms and 240 characters including separators."}, 400
    with database() as db:
        db.execute("INSERT OR IGNORE INTO glossary VALUES(1,'[]')")
        current = json.loads(db.execute("SELECT terms FROM glossary").fetchone()[0])
        if request.form["previous"] != "\n".join(current):
            return {"error": "Vocabulary changed. Reopen it and retry."}, 409
        db.execute("UPDATE glossary SET terms=? WHERE id=1", (json.dumps(terms),))
    return {"terms": terms}


@app.get("/meetings")
def library():
    return query("SELECT id,title,created FROM meetings ORDER BY id DESC")


def speech_language(value):
    if value not in ("auto", "en", "zh"):
        abort(400)
    return None if value == "auto" else value


preview_lock = Lock()


@app.post("/meetings/preview")
def preview():
    # Accept only bounded, raw 16 kHz mono signed PCM from the capture worklet.
    if request.mimetype != "application/octet-stream":
        abort(415)
    if not 3200 <= (request.content_length or 0) <= 320000 or request.content_length % 2:
        abort(400)
    if not preview_lock.acquire(blocking=False):
        return {"error": "Preview busy"}, 429
    try:
        data = request.get_data()
        language = speech_language(request.args.get("speech", "auto"))
        return jobs.pool.submit(preview_text, data, language).result()
    finally:
        preview_lock.release()


def preview_text(data, language=None):
    import numpy as np
    samples = np.frombuffer(data, dtype="<i2").astype(np.float32) / 32768
    if np.max(np.abs(samples)) < 0.005:
        return {"text": ""}
    try:
        rows = transcribe(samples, asr_model(draft=True), language=language)
        return {"text": " ".join(r["text"].strip() for r in rows)}
    except Exception:
        return {"error": "Preview unavailable"}, 503


@app.get("/meetings/<int:key>/export/<fmt>")
def export_meeting(key, fmt):
    return minutes.export(detail(key), fmt, request.args.get("lang") == "zh")


@app.get("/meetings/tasks")
def task_center():
    tasks = []
    for meeting in query("SELECT id,title,notes FROM meetings ORDER BY id DESC"):
        for index, note in enumerate(json.loads(meeting["notes"])):
            if note.get("kind") == "Task":
                tasks.append(dict(meeting=meeting["id"], title=meeting["title"],
                                  index=index, note=note))
    return tasks


@app.post("/meetings")
def create():
    if request.form.get("demo") == "1":
        data = (ROOT / "demo.wav").read_bytes()
        rows = json.loads((ROOT / "demo.json").read_text(encoding="utf8"))
        title, mime = "Weekly release review", "audio/wav"
    else:
        language = speech_language(request.form.get("speech", "auto"))
        f = request.files.get("audio")
        if not f:
            abort(400)
        ext = Path(f.filename).suffix.lower()
        mime = {
            ".wav": "audio/wav",
            ".mp3": "audio/mpeg",
            ".m4a": "audio/mp4",
            ".ogg": "audio/ogg",
            ".webm": "audio/webm",
        }.get(ext)
        if not mime:
            abort(415)
        title = (request.form.get("title", "").strip() or Path(f.filename).stem)[:120]
        if request.headers.get("Prefer") == "respond-async":
            token = uuid4().hex
            size = f.stream.seek(0, os.SEEK_END)
            f.stream.seek(0)
            with database() as db:
                row = db.execute("INSERT INTO imports VALUES(?,?,zeroblob(?),?)",
                                 (token, title, size, mime))
                with db.blobopen("imports", "audio", row.lastrowid) as dest:
                    copyfileobj(f.stream, dest, length=AUDIO_BLOCK)
                    if dest.tell() != size:
                        raise OSError("Incomplete upload")
                if language:
                    db.execute("INSERT INTO import_languages VALUES(?,?)", (token, language))
            result = retry_import(token)
            if result[1] != 202:
                discard_import(token)
            return result
        return process_audio(title, f.stream, mime, lambda _: None, language=language)
    return store_audio(title, data, mime, rows)


@app.get("/meetings/jobs/<token>")
def job_status(token):
    return jobs.status(token)


@app.delete("/meetings/jobs/<token>")
def cancel_analysis(token):
    return jobs.cancel(token)


@app.get("/meetings/imports")
def pending_imports():
    return query("SELECT token,title FROM imports ORDER BY rowid")


@app.post("/meetings/imports/<token>")
def retry_import(token):
    if not query("SELECT 1 FROM imports WHERE token=?", (token,)):
        abort(404)
    return jobs.dispatch(resume_import, token, token=token)


@app.delete("/meetings/imports/<token>")
def discard_import(token):
    if not query("DELETE FROM imports WHERE token=? RETURNING token", (token,)):
        abort(404)
    return "", 204


AUDIO_BLOCK = 256 * 1024


class Cancelled(Exception):
    pass


class PendingAudio(RawIOBase):
    """Seekable decoder input without a read lock during model inference."""

    def __init__(self, db, token, row):
        self.db, self.token = db, token
        self.rowid, self.size, self.pos = row["rowid"], row["size"], 0

    def readable(self):
        return True

    def seekable(self):
        return True

    def seek(self, offset, whence=os.SEEK_SET):
        base = {os.SEEK_SET: 0, os.SEEK_CUR: self.pos, os.SEEK_END: self.size}
        if whence not in base or base[whence] + offset < 0:
            raise ValueError("Invalid audio offset")
        self.pos = base[whence] + offset
        return self.pos

    def readinto(self, buffer):
        if self.pos >= self.size:
            return 0
        try:
            with self.db.blobopen("imports", "audio", self.rowid, readonly=True) as src:
                # A discarded import's rowid can be reused before the next read.
                if not self.db.execute("SELECT 1 FROM imports WHERE rowid=? AND token=?",
                                       (self.rowid, self.token)).fetchone():
                    raise Cancelled
                src.seek(self.pos)
                data = src.read(min(len(buffer), AUDIO_BLOCK))
        except sqlite3.OperationalError:
            if not self.db.execute("SELECT 1 FROM imports WHERE token=?", (self.token,)).fetchone():
                raise Cancelled
            raise
        buffer[:len(data)] = data
        self.pos += len(data)
        return len(data)


def resume_import(token, progress):
    with database() as db:
        row = db.execute("""SELECT imports.rowid,title,length(audio) AS size,mime,language
                            FROM imports LEFT JOIN import_languages USING(token) WHERE token=?""",
                         (token,)).fetchone()
        if not row:
            return {"error": "Import cancelled."}
        with BufferedReader(PendingAudio(db, token, row), AUDIO_BLOCK) as stream:
            return process_audio(row["title"], stream, row["mime"], progress, token, row["language"])


def process_audio(title, data, mime, progress, token=None, language=None):
    def report(state):
        if token and not query("SELECT 1 FROM imports WHERE token=?", (token,)):
            raise Cancelled
        progress(state)

    try:
        report("Loading Whisper")
        terms = glossary()["terms"]
        rows = transcribe(data, asr_model(), report, language, **({"terms": terms} if terms else {}))
    except Cancelled:
        return {"error": "Import cancelled."}, 409
    except Exception:
        app.logger.exception("Transcription failed")
        return {
            "error": "Cannot transcribe. Check the recording and Whisper model installation."
        }, 422
    return store_audio(title, data, mime, rows, token)


def store_audio(title, data, mime, rows, token=None):
    try:
        segments = review(rows)
    except ValueError:
        return {"error": "No usable speech detected."}, 422
    with database() as db:
        if token:
            # Freeze the source and destination in the same transaction.
            db.execute("BEGIN IMMEDIATE")
            pending = db.execute("SELECT rowid,length(audio) AS size FROM imports WHERE token=?",
                                 (token,)).fetchone()
            if not pending:
                return {"error": "Import cancelled."}, 409
            size = pending["size"]
        elif hasattr(data, "seek"):
            size = data.seek(0, os.SEEK_END)
            data.seek(0)
        else:
            size = len(data)
        cursor = db.execute(
            "INSERT INTO meetings(title,audio,mime,rows) VALUES(?,zeroblob(?),?,?)",
            (title, size, mime, json.dumps(segments)),
        )
        with db.blobopen("meetings", "audio", cursor.lastrowid) as dest:
            if token:
                with db.blobopen("imports", "audio", pending["rowid"], readonly=True) as src:
                    copyfileobj(src, dest, length=AUDIO_BLOCK)
            elif hasattr(data, "read"):
                copyfileobj(data, dest, length=AUDIO_BLOCK)
            else:
                dest.write(data)
            if dest.tell() != size:
                raise OSError("Incomplete audio transfer")
        if token:
            db.execute("DELETE FROM imports WHERE token=?", (token,))
        return {"id": cursor.lastrowid}, 201


@app.get("/meetings/<int:key>")
def detail(key):
    result = query(
        "SELECT id,title,created,rows,notes FROM meetings WHERE id=?", (key,)
    )
    if not result:
        abort(404)
    m = result[0]
    for k in ("rows", "notes"):
        m[k] = json.loads(m[k])
    return m


@app.get("/meetings/<int:key>/audio")
def audio(key):
    result = query("SELECT length(audio) AS size,mime FROM meetings WHERE id=?", (key,))
    if not result:
        abort(404)
    size = result[0]["size"]
    start, end = 0, size
    headers = {"Accept-Ranges": "bytes"}
    if "Range" in request.headers and "If-Range" not in request.headers:
        bounds = request.range.range_for_length(size) if request.range else None
        if not bounds:
            return Response(status=416, headers={"Content-Range": f"bytes */{size}"})
        start, end = bounds
        headers["Content-Range"] = f"bytes {start}-{end-1}/{size}"
    headers["Content-Length"] = str(end - start)

    def chunks():
        with database() as db:
            for offset in range(start, end, AUDIO_BLOCK):
                # Release the read lock before waiting for the audio player.
                try:
                    with db.blobopen("meetings", "audio", key, readonly=True) as blob:
                        blob.seek(offset)
                        data = blob.read(min(AUDIO_BLOCK, end - offset))
                except sqlite3.OperationalError:
                    if not db.execute("SELECT 1 FROM meetings WHERE id=?", (key,)).fetchone():
                        return
                    raise
                yield data

    return Response(chunks(), status=206 if "Content-Range" in headers else 200,
                    headers=headers, mimetype=result[0]["mime"])


@app.delete("/meetings/<int:key>")
def delete(key):
    if not query("DELETE FROM meetings WHERE id=? RETURNING id", (key,)):
        abort(404)
    return "", 204


@app.patch("/meetings/<int:key>")
def rename(key):
    title = request.form.get("title", "").strip()
    if not 0 < len(title) <= 120:
        abort(400)
    query("UPDATE meetings SET title=? WHERE id=?", (title, key))
    return detail(key)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def infer(batch, question=""):
    schema = {
        "type": "object",
        "properties": {
            "notes": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "text": {"type": "string"},
                        "source": {"type": "integer", "enum": list(batch)},
                    },
                    "required": ["text", "source"],
                },
            }
        },
        "required": ["notes"],
    }
    item = schema["properties"]["notes"]["items"]
    if not question:
        item["properties"].update(
            kind={"type": "string", "enum": ["Decision", "Task", "Question", "Note"]},
            owner={"type": "string"},
            due={"type": "string"},
        )
        item["required"] += ["kind", "owner", "due"]
    transcript = "\n".join(f"[{i}] {text}" for i, text in batch.items())
    if question:
        prompt = f"""Read the transcript and answer the question using only the evidence below. Segment numbers are in brackets.
{transcript}
Question: {question}
Return JSON with notes containing one direct answer in text and the supporting number in source. If the answer is absent return {{"notes":[]}}. Use the question language."""
    else:
        prompt = f"""Summarize this transcript in its original language. Separate confirmed decisions, assigned commitments, unanswered questions and key context. Keep one claim per note and omit greetings and repetition.
Transcript:
{transcript}
For each note write text, source (the number in brackets), kind (Decision, Task, Question for unresolved issues, or Note for context), owner and due. For unknown owner or due use an empty string. Output JSON."""
    payload = dict(
        model=MODEL,
        prompt=prompt,
        stream=True,
        keep_alive="1m",
        format=schema,
        options=dict(temperature=0, num_ctx=4096, num_predict=600),
    )
    req = Request(
        "http://127.0.0.1:11434/api/generate",
        json.dumps(payload).encode(),
        {"Content-Type": "application/json"},
    )
    with build_opener(ProxyHandler({}), NoRedirect()).open(req, timeout=180) as res:
        return stream_notes(res, batch, question)


def stream_notes(response, batch, question):
    """Only preview complete, validated objects from Ollama's NDJSON stream."""
    output = ""
    cursor = None
    decoder = json.JSONDecoder()
    parsed = 0
    preview = []
    for chunk in response:
        jobs.checkpoint()
        event = json.loads(chunk)
        output += event["response"]
        if cursor is None:
            match = re.match(r'^\s*\{\s*"notes"\s*:\s*\[', output)
            if match:
                cursor = match.end()
        while cursor is not None and parsed < 5:
            start = cursor + len(output[cursor:]) - len(output[cursor:].lstrip(" \n\r\t,"))
            try:
                note, cursor = decoder.raw_decode(output, start)
            except ValueError:
                break
            parsed += 1
            preview.extend(validate_notes([note], batch, question))
            jobs.checkpoint(preview=preview.copy())
        if event.get("done"):
            notes = json.loads(output)["notes"]
            if not isinstance(notes, list):
                raise ValueError("Invalid notes")
            return validate_notes(notes, batch, question)
    raise ValueError("Incomplete generation")


def excerpt_key(text):
    return text.casefold().strip(""" "'“”‘’.,!?。！？""")


def supported_excerpt(text, quote, question):
    """Require verbatim evidence and a topical link when the question has keywords."""
    excerpt = excerpt_key(text)
    line = quote.casefold()
    if not any(c.isalnum() for c in excerpt) or excerpt not in line:
        return False
    generic = set("a an the of to for about in on by at did do does is are was were what "
                  "which when how much many who where why we they it will can please tell "
                  "me meeting discussed decided approved".split())
    words = set(re.findall(r"[a-z]+", question.casefold())) - generic
    cleaned = re.sub(r"星期几|周几|会议|我们|什么|多少|哪天|何时|是否|决定|批准|讨论|负责|谁", " ", question)
    pairs = {run[i:i+2] for run in re.findall(r"[一-鿿]+", cleaned) for i in range(len(run)-1)}
    if words and re.search(r"[a-z]", line):
        if words.intersection(re.findall(r"[a-z]+", line)):
            return True
        if not pairs:
            return False
    if pairs and re.search(r"[一-鿿]", line):
        return any(pair in line for pair in pairs)
    return True


def validate_notes(notes, batch, question):
    valid = []
    for n in notes[:5]:
        if not isinstance(n, dict):
            continue
        source = n.get("source")
        text = n.get("text")
        if type(source) != int or source not in batch or not isinstance(text, str):
            continue
        text = text.strip()
        if not text or (not question and text.isdecimal()):
            continue
        if question and re.search(
            r"none of|not (?:mentioned|provided|specified|discussed|contain)|no information|未提及|没有提到|未提供",
            text,
            re.I,
        ):
            continue
        fragment = excerpt_key(text)
        if fragment and fragment not in batch[source].casefold():
            matches = [i for i, line in batch.items() if fragment in line.casefold()]
            if len(matches) == 1:
                source = matches[0]
            elif matches:
                continue
        quote = batch[source]
        if question and not supported_excerpt(text, quote, question):
            continue
        kind = n.get("kind", "Note")
        if kind not in ("Task", "Question", "Decision", "Note") or question:
            kind = "Note"
        owner = due = ""
        if kind == "Task":
            for field in ("owner", "due"):
                value = n.get(field, "")
                if (
                    isinstance(value, str)
                    and value
                    and value.casefold() in quote.casefold()
                ):
                    if field == "owner":
                        owner = value
                    else:
                        due = value
            person = re.match(r"([A-Z][a-z]+) will ", quote)
            if person and person[1] not in ("We", "They", "You", "He", "She", "It"):
                owner = owner or person[1]
            date = re.search(
                r"\b(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday|tomorrow|today)\b",
                quote,
                re.I,
            )
            if date:
                due = due or date[0]
            assignee = re.match(r"^(?:由)?([一-鿿]{2,4})负责", quote)
            if assignee and assignee[1] not in ("我们", "大家", "他们", "你们", "有人"):
                owner = owner or assignee[1]
            dates = re.findall(
                r"(?:本|下|这)?(?:周|星期)[一二三四五六日天]|今天|明天|后天|(?:\d{1,2}月)?\d{1,2}[日号]",
                quote,
            )
            if len(dates) == 1:
                due = due or dates[0]
        valid.append(dict(source=source, text=text, kind=kind, owner=owner, due=due))
    return valid


@app.post("/meetings/<int:key>/summary")
def summarize(key):
    return jobs.dispatch(analyze, key, "", cancellable=True)


@app.post("/meetings/<int:key>/ask")
def ask(key):
    q = request.form.get("question", "").strip()
    if not 1 <= len(q) <= 300:
        abort(400)
    return jobs.dispatch(analyze, key, q, cancellable=True)


@lru_cache(maxsize=1)
def chinese_converter():
    from opencc import OpenCC
    return OpenCC("t2s")


def simplified(text):
    if re.search(r"[一-鿿]", text):
        return chinese_converter().convert(text)
    return text


def transcript_batches(rows, limit=2400):
    """Bound UTF-8 input including labels, keeping original citation indices."""
    batch, used = {}, 0
    for i, row in enumerate(rows):
        label = len(f"[{i}] ") + 1
        raw = row["text"].encode()
        offset = 0
        while offset < len(raw):
            piece = raw[offset:offset + limit - label].decode(errors="ignore")
            if not piece:
                raise ValueError("Transcript budget too small")
            if offset + len(piece.encode()) < len(raw):
                boundary = max(piece.rfind(c) for c in "。！？.!? \n")
                if boundary >= len(piece) // 2:
                    piece = piece[:boundary + 1]
            size = len(piece.encode())
            if batch and (i in batch or used + size + label > limit or len(batch) >= 32):
                yield batch
                batch, used = {}, 0
            batch[i] = piece
            used += size + label
            offset += size
    if batch:
        yield batch


def analyze(key, question, progress):
    snapshot = query("SELECT rows FROM meetings WHERE id=?", (key,))
    if not snapshot:
        abort(404)
    original_rows = snapshot[0]["rows"]
    rows = json.loads(original_rows)
    notes = []
    total = sum(1 for _ in transcript_batches(rows))
    try:
        prompt_question = simplified(question)
        for index, batch in enumerate(transcript_batches(rows), 1):
            jobs.checkpoint(part=index, total=total, preview=[], completed=len(notes))
            progress(f"Reading transcript · {index} / {total}")
            # Normalize only the model input. Preserve the recorded transcript.
            model_rows = {i: simplified(text) for i, text in batch.items()}
            notes.extend(infer(model_rows, prompt_question) if question else infer(model_rows))
    except (OSError, ValueError, KeyError, TypeError):
        return {
            "error": f"Check local Ollama and run ollama pull {MODEL}, then retry."
        }, 503
    notes = list({(n["source"], n.get("kind"), n["text"]): n for n in notes}.values())
    jobs.checkpoint(cancellable=False)
    if question:
        if not query("SELECT 1 FROM meetings WHERE id=? AND rows=?", (key, original_rows)):
            return {"error": "Meeting changed. Reopen it and retry."}, 409
        return dict(id=key, answers=notes, question=question)
    if not notes:
        return {"error": "No supported notes returned. Review the transcript."}, 422
    previous = query("SELECT notes FROM meetings WHERE id=?", (key,))
    if not previous:
        abort(404)
    raw = previous[0]["notes"]
    completed = {(n["source"], n["text"]) for n in json.loads(raw) if n.get("done")}
    for n in notes:
        if n.get("kind") == "Task" and (n["source"], n["text"]) in completed:
            n["done"] = True
    if not query("UPDATE meetings SET notes=? WHERE id=? AND notes=? AND rows=? RETURNING id",
                 (json.dumps(notes), key, raw, original_rows)):
        return {"error": "Meeting changed. Reopen it and retry."}, 409
    return dict(id=key, notes=notes)


register(app, query)


if __name__ == "__main__":
    app.run("127.0.0.1", port=5050)
