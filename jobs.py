"""Bounded single-worker queue for local inference."""

from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from time import monotonic
from uuid import uuid4
from flask import abort, request

pool = ThreadPoolExecutor(max_workers=1)
lock = Lock()
jobs = {}


def status(token):
    with lock:
        now = monotonic()
        for key in list(jobs):
            if jobs[key].get("expires", now + 1) < now:
                del jobs[key]
        if token not in jobs:
            abort(404)
        return jobs[token].copy()


def dispatch(fn, *args, token=None):
    if token is None and request.headers.get("Prefer") != "respond-async":
        return fn(*args, progress=lambda _: None)
    token = token or uuid4().hex
    with lock:
        if token in jobs and "expires" not in jobs[token]:
            return {"job": token}, 202
        if sum("expires" not in j for j in jobs.values()) >= 4:
            return {"error": "Queue full. Try again shortly."}, 429
        for key in list(jobs):
            if jobs[key].get("expires", float("inf")) < monotonic():
                del jobs[key]
        jobs[token] = dict(state="Queued")

    def progress(state):
        with lock:
            jobs[token]["state"] = state

    def run():
        try:
            result = fn(*args, progress=progress)
            if isinstance(result, tuple):
                result = result[0]
            done = dict(state="Failed" if "error" in result else "Ready", result=result)
        except Exception:
            done = dict(
                state="Failed",
                result={"error": "Task interrupted. Check the meeting and retry."},
            )
        with lock:
            jobs[token] = dict(done, expires=monotonic() + 600)

    pool.submit(run)
    return {"job": token}, 202
