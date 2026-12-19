"""Meeting review endpoints. Updates guard against stale browser state."""

import json
from io import BytesIO

from flask import abort, request

import jobs
from speakers import suggest
from echo import classify


def register(app, query):
    @app.post("/meetings/search")
    def search():
        term = request.form.get("q", "").strip().casefold()
        if not 1 <= len(term) <= 200:
            abort(400)
        hits = []
        for meeting in query("SELECT id,title,rows,notes FROM meetings ORDER BY id DESC"):
            rows = json.loads(meeting["rows"])
            notes = json.loads(meeting["notes"])
            for i, row in enumerate(rows):
                if any(term in row.get(field, "").casefold() for field in ("text", "speaker")):
                    hits.append(dict(id=meeting["id"], source=i, text=row["text"]))
                    break
            else:
                for note in notes:
                    if any(term in note.get(k, "").casefold() for k in ("text", "owner", "due")):
                        hits.append(dict(id=meeting["id"], source=note["source"], text=note["text"]))
                        break
        return hits

    def update(key, field, original, value):
        # field is a constant chosen by the route, never a request parameter.
        changed = query(
            f"UPDATE meetings SET {field}=? WHERE id=? AND {field}=? RETURNING id",
            (json.dumps(value), key, original),
        )
        if not changed:
            return {"error": "Meeting changed. Reopen it and retry."}, 409
        return {"id": key, field: value}

    @app.patch("/meetings/<int:key>/transcript")
    def correct(key):
        source = request.form.get("source", type=int)
        result = query("SELECT rows,notes FROM meetings WHERE id=?", (key,))
        if not result:
            abort(404)
        raw = result[0]
        rows, notes = json.loads(raw["rows"]), json.loads(raw["notes"])
        if source is None or not 0 <= source < len(rows):
            abort(400)
        row = rows[source]
        conflict = {"error": "Meeting changed. Reopen it and retry."}, 409
        if request.form.get("previous") != row["text"]:
            return conflict
        text = request.form.get("text", "").strip()
        if not text or len(text) > 4000 or not text.isprintable():
            return {"error": "Enter one line of up to 4000 characters."}, 400
        if text == row["text"]:
            return dict(id=key, rows=rows, notes=notes)
        if text == row.get("original"):
            row.pop("original")
            if row.pop("was_uncertain", False):
                row["uncertain"] = True
        else:
            row.setdefault("original", row["text"])
            if row.pop("uncertain", False):
                row["was_uncertain"] = True
        row.update(text=text, kind=classify(text))
        for note in notes:
            if note["source"] == source:
                note["stale"] = True
        if not query("""UPDATE meetings SET rows=?,notes=?
                        WHERE id=? AND rows=? AND notes=? RETURNING id""",
                     (json.dumps(rows), json.dumps(notes), key, raw["rows"], raw["notes"])):
            return conflict
        return dict(id=key, rows=rows, notes=notes)

    @app.patch("/meetings/<int:key>/speakers")
    def edit(key):
        source = request.form.get("source", type=int)
        name = request.form.get("name", "").strip()
        if "name" not in request.form or len(name) > 48 or not name.isprintable():
            abort(400)
        original = query("SELECT rows FROM meetings WHERE id=?", (key,))
        if not original:
            abort(404)
        raw = original[0]["rows"]
        rows = json.loads(raw)
        if source is None or not 0 <= source < len(rows):
            abort(400)
        old = rows[source].get("speaker", "")
        proposed = rows[source].get("suggested", False)
        if old != request.form.get("previous", "") or proposed != (request.form.get("draft") == "1"):
            return {"error": "Meeting changed. Reopen it and retry."}, 409
        group = request.form.get("group") == "1" and old
        for i, row in enumerate(rows):
            if i == source or (group and row.get("speaker") == old
                               and row.get("suggested", False) == proposed):
                row.pop("suggested", None)
                if name:
                    row["speaker"] = name
                else:
                    row.pop("speaker", None)
        return update(key, "rows", raw, rows)

    @app.post("/meetings/<int:key>/speakers")
    def group(key):
        count = request.form.get("count", type=int)
        if count not in range(2, 7):
            abort(400)
        return jobs.dispatch(group_job, key, count)

    def group_job(key, count, progress):
        result = query("SELECT rows,audio FROM meetings WHERE id=?", (key,))
        if not result:
            abort(404)
        raw = result[0]["rows"]
        rows = json.loads(raw)
        try:
            labels = suggest(BytesIO(result[0]["audio"]), rows, count, progress)
        except (ImportError, FileNotFoundError):
            return {"error": "Install speaker support or label segments manually."}, 503
        except Exception:
            app.logger.exception("Speaker analysis failed")
            return {"error": "Cannot group voices. Check audio and model."}, 422
        if not labels:
            return {"error": "Too few distinct clips. Label segments manually."}, 422
        for i, row in enumerate(rows):
            if row.pop("suggested", False):
                row.pop("speaker", None)
            if i in labels and "speaker" not in row:
                row.update(speaker=labels[i], suggested=True)
        return update(key, "rows", raw, rows)

    @app.patch("/meetings/<int:key>/tasks")
    def task(key):
        result = query("SELECT notes FROM meetings WHERE id=?", (key,))
        if not result:
            abort(404)
        raw = result[0]["notes"]
        notes = json.loads(raw)
        index = request.form.get("index", type=int)
        done = request.form.get("done")
        if index is None or not 0 <= index < len(notes) or done not in ("0", "1"):
            abort(400)
        note = notes[index]
        if note.get("kind") != "Task" or note.get("source") != request.form.get("source", type=int) or note["text"] != request.form.get("text"):
            return {"error": "Meeting changed. Reopen it and retry."}, 409
        note["done"] = done == "1"
        return update(key, "notes", raw, notes)
