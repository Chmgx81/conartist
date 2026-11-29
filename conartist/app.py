"""HTTP surface for Con Artist.

Standard library only, so the Sprite needs no package install and a cold wake
starts serving in milliseconds.
"""

from __future__ import annotations

import json
import logging
import os
import re
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import coach, drills, grading, model, scheduler, store
from .corpus import ACTIONS, BY_KEY, CATEGORY_LABELS, Drill

PORT = int(os.environ.get("PORT", "8080"))
WEB_ROOT = Path(__file__).resolve().parent.parent / "web"
MAX_BODY = 8 * 1024
NAME_RE = re.compile(r"^[\w .'-]{1,40}$", re.UNICODE)

# Only these files are reachable. A map, not a path join, so a crafted URL
# cannot escape the web directory.
STATIC_FILES: dict[str, tuple[str, str]] = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/mark.svg": ("mark.svg", "image/svg+xml"),
}

# The message the landing page shows before anyone has typed a name. It is a
# real corpus drill, so what a visitor sees is exactly what a drill is.
SAMPLE_KEY = "parcel-2"

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'"
    ),
}

log = logging.getLogger("conartist")


def _json(
    handler: BaseHTTPRequestHandler, status: int, payload: dict[str, object]
) -> None:
    body = json.dumps(payload).encode()
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "no-store")
    for key, value in SECURITY_HEADERS.items():
        handler.send_header(key, value)
    handler.end_headers()
    handler.wfile.write(body)


def _read_json(handler: BaseHTTPRequestHandler) -> dict[str, object]:
    length = int(handler.headers.get("Content-Length") or 0)
    if length <= 0 or length > MAX_BODY:
        raise ValueError("request body missing or too large")
    payload = json.loads(handler.rfile.read(length).decode())
    if not isinstance(payload, dict):
        raise ValueError("request body must be a JSON object")
    return payload


def _summary(conn: sqlite3.Connection, profile: str) -> dict[str, object]:
    """The scoreboard, plus the difficulty the person has reached.

    Level is a selection rule (``drills.level_for``), so it is computed here
    rather than stored twice. The browser only draws it.
    """
    data = store.summary(conn, profile)
    stats = store.category_stats(conn, profile)
    data["levels"] = {
        category: drills.level_for(stat.streak) for category, stat in stats.items()
    }
    return data


def _profile(payload: dict[str, object]) -> str:
    name = str(payload.get("profile", "")).strip()
    if not NAME_RE.match(name):
        raise ValueError("profile name must be 1-40 letters, digits or . _ - '")
    store.ensure_profile(store.thread_conn(), name)
    return name


# People with a drill being written right now. A person can miss two messages
# while the first write is still running, and the pending check in the database
# only sees a drill once it has been saved. The event is how the next drill
# request knows to wait: the miss promised a new message, and handing back an
# unrelated one instead is the promise quietly broken.
_writing: dict[str, threading.Event] = {}
_writing_lock = threading.Lock()

# How long a drill request will wait for that write. The model usually answers
# in a second or two; the ceiling exists so a connector that hangs cannot hold
# the next message hostage.
WRITE_WAIT = 20.0


def _await_write(profile: str, timeout: float | None = None) -> None:
    """Block until a drill being written for this person has landed, or time out."""
    with _writing_lock:
        gate = _writing.get(profile)
    if gate is not None:
        gate.wait(WRITE_WAIT if timeout is None else timeout)


def _maybe_write(drill: Drill, profile: str, outcome: str) -> bool:
    """Start a targeted drill in the background. True when one is on its way.

    Only a miss triggers this. A correct answer needs no new message, and a
    genuine message has no trick to re-word.
    """
    if outcome not in ("harmful", "wrong") or not drill.is_scam:
        return False

    gate = threading.Event()
    with _writing_lock:
        if profile in _writing:
            return False
        # One waiting message per person. Checking here costs a local read; the
        # alternative is a thread and a model call for a drill nobody will see.
        if store.pending_target(store.thread_conn(), profile) is not None:
            return False
        # The slot is taken here, on the request thread, so the line in the UI
        # is only shown when the agent can actually spend it. Reserving inside
        # the thread meant the page promised a drill the quota then refused.
        if not store.reserve_write(
            store.thread_conn(), scheduler.MAX_WRITES_PER_DAY, scheduler.DAY_SECONDS
        ):
            log.info("daily write budget spent, no drill promised for %s", profile)
            return False
        _writing[profile] = gate

    label = CATEGORY_LABELS.get(drill.category, drill.category).lower()
    reason = f"New wording of the {label} trick you just missed."

    def write() -> None:
        try:
            scheduler.targeted(drill, profile, reason, reserved=True)
        finally:
            # The drill is saved before this runs, so anyone woken here finds
            # it in the pending slot.
            with _writing_lock:
                _writing.pop(profile, None)
            gate.set()

    # Nothing on the request path may wait for the model. ``targeted`` asks the
    # connector itself, on its own thread, and gives up quietly if it is not
    # there.
    threading.Thread(target=write, daemon=True).start()
    # The line in the UI is a promise, so it is made only on what is already
    # known: a connector this process has actually reached. This used to be
    # unreliable because a rejected sample wiped the discovery cache, which hid
    # the line on every later miss; model.complete no longer does that.
    return bool(model.cached_name())


class Handler(BaseHTTPRequestHandler):
    server_version = "ConArtist/1.0"

    def log_message(self, fmt: str, *args: object) -> None:
        log.info("%s %s", self.address_string(), fmt % args)

    # Every request runs on its own thread, so its database connection is
    # opened for that request and closed on the way out. A SQLite connection
    # cannot be shared across threads, and the cache in ``store`` never sees
    # the same thread twice.
    def do_GET(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
        try:
            self._get()
        finally:
            store.close_thread_conn()

    def _get(self) -> None:
        path = urlparse(self.path).path
        if path in STATIC_FILES:
            return self._serve_static(path)
        if path == "/healthz":
            conn = store.thread_conn()
            return _json(
                self,
                200,
                {
                    "ok": True,
                    "profiles": len(store.list_profiles(conn)),
                    "model": model.cached_name(),
                    "generated": store.variant_count(conn),
                },
            )
        if path == "/api/meta":
            return _json(
                self,
                200,
                {
                    "actions": [{"id": k, "label": v} for k, v in ACTIONS.items()],
                    "categories": [
                        {"id": k, "label": v} for k, v in CATEGORY_LABELS.items()
                    ],
                    "model": model.cached_name(),
                },
            )
        if path == "/api/sample":
            return _json(self, 200, {"drill": BY_KEY[SAMPLE_KEY].public()})
        if path == "/api/stats":
            # A scoreboard read, so `scripts/measure.py` can prove a name is
            # cold before it starts. An unknown name reads as all zeros: the
            # script asks before the profile exists.
            name = (parse_qs(urlparse(self.path).query).get("profile") or [""])[0]
            if not NAME_RE.match(name.strip()):
                return _json(self, 400, {"error": "a profile name is required"})
            return _json(self, 200, _summary(store.thread_conn(), name.strip()))
        return _json(self, 404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
        try:
            self._post()
        finally:
            store.close_thread_conn()

    def _post(self) -> None:
        path = urlparse(self.path).path
        try:
            payload = _read_json(self)
        except (ValueError, json.JSONDecodeError):
            return _json(self, 400, {"error": "bad request"})

        conn = store.thread_conn()
        try:
            if path == "/api/profiles":
                return _json(self, 200, {"profile": _profile(payload)})

            if path == "/api/drill":
                name = _profile(payload)
                if payload.get("await_write") is True:
                    _await_write(name)
                exclude = payload.get("exclude")
                drill = drills.choose(
                    conn, name, exclude=exclude if isinstance(exclude, str) else None
                )
                # The standing comes with the drill. Starting a person and
                # fetching the scoreboard were two round trips to the proxy for
                # no reason: one message is one request.
                return _json(
                    self,
                    200,
                    {
                        "drill": drill.public(),
                        "profile": name,
                        "stats": _summary(conn, name),
                    },
                )

            if path == "/api/answer":
                name = _profile(payload)
                drill = drills.drill_by_key(conn, str(payload.get("key", "")))
                verdict = grading.grade(drill, str(payload.get("action", "")))
                action = str(payload.get("action"))
                store.record(conn, name, drill, action, verdict.outcome, verdict.score)

                # The grade is code and takes microseconds, so it goes back
                # immediately. The explanation is the model's job and costs
                # about a second; it is fetched by its own request once the
                # verdict is already on screen.
                #
                # A miss is also a signal about this one person, and the agent
                # acts on it: it writes a fresh wording of the same trick, on a
                # background thread, so nothing waits for it.
                writing = _maybe_write(drill, name, verdict.outcome)

                return _json(
                    self,
                    200,
                    {
                        "verdict": verdict.public(),
                        "stats": _summary(conn, name),
                        "writing": writing,
                    },
                )

            if path == "/api/coach":
                name = _profile(payload)
                drill = drills.drill_by_key(conn, str(payload.get("key", "")))
                action = str(payload.get("action", ""))
                # Only an answer that was actually recorded can be explained.
                # Without this the route is an open proxy to somebody's model.
                if not store.answered(conn, name, drill.key, action):
                    return _json(self, 409, {"coach": None})
                verdict = grading.grade(drill, action)
                return _json(
                    self, 200, {"coach": coach.coach(drill, verdict, action)}
                )
        except KeyError:
            return _json(self, 400, {"error": "unknown drill"})
        except ValueError as exc:
            return _json(self, 400, {"error": str(exc)})

        return _json(self, 404, {"error": "not found"})

    def _serve_static(self, path: str) -> None:
        filename, content_type = STATIC_FILES[path]
        try:
            body = (WEB_ROOT / filename).read_bytes()
        except OSError:
            return _json(self, 500, {"error": "missing ui file"})
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for key, value in SECURITY_HEADERS.items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)


def make_server(port: int = PORT) -> ThreadingHTTPServer:
    """Bind the server. Split out so tests can run it on a spare port."""
    # The Sprite proxy forwards public traffic to the VM interface, so this
    # bind is required; nothing else on the host can reach it.
    return ThreadingHTTPServer(("0.0.0.0", port), Handler)  # noqa: S104


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    # Warm the connector lookup off the request path so the first drill answer
    # does not pay for the gateway round trip.
    threading.Thread(target=model.warm, daemon=True).start()
    threading.Thread(target=scheduler.run_forever, daemon=True).start()

    server = make_server()
    log.info("con artist listening on 0.0.0.0:%s", PORT)
    server.serve_forever()


if __name__ == "__main__":
    main()
