"""Bounded single-worker queue for local inference."""

from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from contextvars import ContextVar
from time import monotonic
from uuid import uuid4
from flask import abort, request

pool = ThreadPoolExecutor(max_workers=1)
lock = Lock()
jobs = {}
active = ContextVar("analysis", default=None)


class Cancelled(Exception):
    pass


def cancel(token):
    with lock:
        job = jobs.get(token)
        if not job:
            abort(404)
        if not job.get("cancellable"):
            return {"error": "This task cannot be cancelled."}, 409
        job.update(cancelled=True, state="Stopping…", preview=[])
    return {"cancelled": True}, 202


def checkpoint(**updates):
    job = active.get()
    if job is not None:
        with lock:
            if job.get("cancelled"):
                raise Cancelled
            job.update(updates)


def status(token):
    with lock:
        now = monotonic()
        for key in list(jobs):
            if jobs[key].get("expires", now + 1) < now:
                del jobs[key]
        if token not in jobs:
            abort(404)
        return jobs[token].copy()


def dispatch(fn, *args, token=None, cancellable=False):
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
        jobs[token] = dict(state="Queued", cancellable=cancellable)

    def progress(state):
        with lock:
            if jobs[token].get("cancelled"):
                raise Cancelled
            jobs[token]["state"] = state

    def run():
        context = active.set(jobs[token] if cancellable else None)
        try:
            checkpoint()
            result = fn(*args, progress=progress)
            if isinstance(result, tuple):
                result = result[0]
            done = dict(state="Failed" if "error" in result else "Ready", result=result)
        except Cancelled:
            done = {}
        except Exception:
            done = dict(
                state="Failed",
                result={"error": "Task interrupted. Check the meeting and retry."},
            )
        finally:
            active.reset(context)
        with lock:
            if jobs[token].get("cancelled"):
                done = dict(state="Cancelled", result={"cancelled": True})
            jobs[token] = dict(done, expires=monotonic() + 600)

    pool.submit(run)
    return {"job": token}, 202
