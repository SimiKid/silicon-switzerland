"""Backend of the live class poll. Python standard library only.

It keeps aggregate counters and nothing else: how many classmates answered per
age|region|leaning cell, and the yes and no count per proposal. The two are never linked, no
single answer is stored, and no IP address, user agent or request is logged.
Endpoints, file formats and privacy rules: docs/frontend.md, section "Live class poll".

Local run, with the web pages on the same origin:
    PRESENTER_KEY=... uv run python api/server.py --port 8770 --static web
"""
from __future__ import annotations

import argparse
import hmac
import json
import math
import os
import secrets
import signal
import sys
import threading
import traceback
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent

# Coarse categories only. The age bands are those of the personas.
AGES = ("18-29", "30-44", "45-64", "65+")
REGIONS = ("german", "french", "italian", "abroad")
LEANINGS = ("left", "centre", "right", "none")
CELLS = tuple(f"{a}|{r}|{l}" for a in AGES for r in REGIONS for l in LEANINGS)
CHOICES = ("yes", "no")
MIN_COUNT = 5     # below this the summary holds the total count and nothing else
MAX_BODY = 2048   # bytes, an answer is about 150


class BadRequest(ValueError):
    """The body is not a valid answer. The message never repeats the input."""


def proposal_ids(web_data: Path) -> tuple[str, ...]:
    """The proposals the poll asks, in the order of proposals.json.

    All proposals of proposals.json, unless poll_proposals.json next to it names a subset
    ({"proposals": ["fireworks"]}). The phone page and the presenter page read the same file.

    Raises:
        ValueError: If an id is listed twice, or the subset is empty or names an unknown proposal.
    """
    data = json.loads((web_data / "proposals.json").read_text(encoding="utf-8"))
    ids = tuple(p["id"] for p in data["proposals"])
    if not ids or len(set(ids)) != len(ids):
        raise ValueError("proposals.json must list distinct proposal ids")
    subset_file = web_data / "poll_proposals.json"
    if not subset_file.exists():
        return ids
    subset = json.loads(subset_file.read_text(encoding="utf-8")).get("proposals")
    if not isinstance(subset, list) or not subset or not set(subset) <= set(ids):
        raise ValueError("poll_proposals.json must name at least one proposal of proposals.json")
    return tuple(p for p in ids if p in subset)


def parse_answer(body: bytes, proposals: tuple[str, ...]) -> tuple[str, dict[str, str]]:
    """Check an answer against the allowed categories and return its cell and votes."""
    try:
        data = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise BadRequest("body is not JSON") from None
    if not isinstance(data, dict) or set(data) != {"age", "region", "leaning", "votes"}:
        raise BadRequest("expected exactly age, region, leaning and votes")
    for key, allowed in (("age", AGES), ("region", REGIONS), ("leaning", LEANINGS)):
        if not isinstance(data[key], str) or data[key] not in allowed:
            raise BadRequest(f"{key} is not one of the categories")
    votes = data["votes"]
    if not isinstance(votes, dict) or set(votes) != set(proposals):
        raise BadRequest("votes must hold every proposal exactly once")
    if any(not isinstance(v, str) or v not in CHOICES for v in votes.values()):
        raise BadRequest("every vote must be yes or no")
    return f"{data['age']}|{data['region']}|{data['leaning']}", {p: votes[p] for p in proposals}


def _is_share(value) -> bool:
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value) and 0 <= value <= 100)


def load_lookup(path: Path, proposals: tuple[str, ...]) -> tuple[str, dict[str, dict[str, float]]]:
    """Read the precomputed class lookup table.

    Returns a status (ok, incomplete, missing, invalid) and the tables of the proposals that have
    a yes share for every one of the 64 cells. A proposal with a gap gets no prediction at all, so
    the prediction never depends on which cells happen to be covered.
    """
    if not path.exists():
        return "missing", {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return "invalid", {}
    table = data.get("proposals") if isinstance(data, dict) else None
    if not isinstance(table, dict):
        return "invalid", {}
    complete = {}
    for pid in proposals:
        cells = table.get(pid)
        if isinstance(cells, dict) and all(_is_share(cells.get(c)) for c in CELLS):
            complete[pid] = {c: float(cells[c]) for c in CELLS}
    return ("ok" if len(complete) == len(proposals) else "incomplete"), complete


class PollStore:
    """Aggregate counters, kept in memory and written to one JSON file after every answer."""

    def __init__(self, path: Path, proposals: tuple[str, ...]):
        self.path = path
        self.proposals = proposals
        self.lock = threading.Lock()
        self.state = self._load()

    def _empty(self) -> dict:
        # The round changes at every reset, so phones that answered before a reset may answer again.
        return {"round": secrets.token_hex(4), "cells": {},
                "votes": {p: {"yes": 0, "no": 0} for p in self.proposals}}

    def _load(self) -> dict:
        if not self.path.exists():
            return self._empty()
        data = json.loads(self.path.read_text(encoding="utf-8"))
        state = self._empty()
        state["round"] = str(data["round"])
        for cell, n in data["cells"].items():
            if cell not in CELLS or not isinstance(n, int) or n < 0:
                raise ValueError(f"{self.path}: bad cell entry")
            state["cells"][cell] = n
        for pid, counts in data["votes"].items():
            if pid in state["votes"]:
                state["votes"][pid] = {c: int(counts[c]) for c in CHOICES}
        return state

    def _save(self, state: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(state, f, sort_keys=True)
        os.replace(tmp, self.path)  # atomic, a crash leaves the old file or the new one

    def add(self, cell: str, votes: dict[str, str]) -> str:
        with self.lock:
            state = json.loads(json.dumps(self.state))
            state["cells"][cell] = state["cells"].get(cell, 0) + 1
            for pid, choice in votes.items():
                state["votes"][pid][choice] += 1
            self._save(state)
            self.state = state
            return state["round"]

    def reset(self) -> None:
        with self.lock:
            for p in (self.path, self.path.with_name(self.path.name + ".tmp")):
                p.unlink(missing_ok=True)
            self.state = self._empty()

    @property
    def round(self) -> str:
        return self.state["round"]

    def summary(self, lookup_path: Path) -> dict:
        with self.lock:
            cells = dict(self.state["cells"])
            votes = {p: dict(c) for p, c in self.state["votes"].items()}
        count = sum(cells.values())
        if count < MIN_COUNT:
            return {"count": count}
        status, tables = load_lookup(lookup_path, self.proposals)
        out = {}
        for pid in self.proposals:
            predicted = None
            if pid in tables:
                # Weighted by how many classmates are in each cell. Whole percent only, so that two
                # summaries a moment apart reveal as little as possible about the newest answer.
                predicted = round(sum(n * tables[pid][c] for c, n in cells.items()) / count)
            out[pid] = {"yes": votes[pid]["yes"], "no": votes[pid]["no"], "predicted_yes": predicted}
        return {"count": count, "prediction": status, "proposals": out}


class PollServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, store: PollStore, lookup_path: Path, presenter_key: str,
                 static_dir: Path | None):
        self.store = store
        self.lookup_path = lookup_path
        self.presenter_key = presenter_key
        self.static_dir = static_dir
        handler = partial(Handler, directory=str(static_dir) if static_dir else None)
        super().__init__(address, handler)

    def handle_error(self, request, client_address):
        traceback.print_exc()  # the default also prints the client address


class Handler(SimpleHTTPRequestHandler):
    server: PollServer
    server_version = "poll"
    sys_version = ""
    ROUTES = {"/api/poll/health": "GET", "/api/poll/summary": "GET",
              "/api/poll/answer": "POST", "/api/poll/reset": "POST"}

    def log_message(self, format, *args):
        pass  # no request log: it would hold IP addresses and user agents

    def _json(self, status: int, payload: dict, extra: dict | None = None) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _route(self) -> str | None:
        path = urlsplit(self.path).path
        if not path.startswith("/api/"):
            return None
        method = self.ROUTES.get(path)
        if method is None:
            self._json(404, {"error": "not found"})
        elif method != ("GET" if self.command == "HEAD" else self.command):
            self._json(405, {"error": "method not allowed"}, {"Allow": method})
        else:
            return path
        return ""

    def _body(self) -> bytes | None:
        length = self.headers.get("Content-Length")
        if length is None or not length.isdigit():
            self._json(411, {"error": "Content-Length required"})
            return None
        if int(length) > MAX_BODY:
            self.close_connection = True
            self._json(413, {"error": "body too large"})
            return None
        return self.rfile.read(int(length))

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        path = self._route()
        if path is None:
            if self.server.static_dir:
                return super().do_GET() if self.command == "GET" else super().do_HEAD()
            return self._json(404, {"error": "not found"})
        if path == "/api/poll/health":
            self._json(200, {"ok": True, "round": self.server.store.round})
        elif path == "/api/poll/summary":
            self._json(200, self.server.store.summary(self.server.lookup_path))

    def do_POST(self):
        path = self._route()
        if path is None:
            return self._json(405, {"error": "method not allowed"})
        if not path:
            return
        body = self._body()
        if body is None:
            return
        if path == "/api/poll/answer":
            if self.headers.get_content_type() != "application/json":
                return self._json(415, {"error": "send application/json"})
            try:
                cell, votes = parse_answer(body, self.server.store.proposals)
            except BadRequest as err:
                return self._json(400, {"error": str(err)})
            round_id = self.server.store.add(cell, votes)
            self._json(201, {"ok": True, "round": round_id})
        elif path == "/api/poll/reset":
            key = self.server.presenter_key
            if not key:
                return self._json(503, {"error": "reset is off, PRESENTER_KEY is not set"})
            given = self.headers.get("X-Presenter-Key", "")
            if not hmac.compare_digest(given.encode("utf-8"), key.encode("utf-8")):
                return self._json(403, {"error": "wrong presenter key"})
            self.server.store.reset()
            self._json(200, {"ok": True, "count": 0})


def make_server(host: str, port: int, data_file: Path, web_data: Path, presenter_key: str,
                static_dir: Path | None = None) -> PollServer:
    store = PollStore(data_file, proposal_ids(web_data))
    return PollServer((host, port), store, web_data / "class_lookup.json", presenter_key, static_dir)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Class poll backend (aggregate counters only)")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--data", type=Path, default=ROOT / "api" / "data" / "poll.json",
                    help="counter file, deleted by a reset")
    ap.add_argument("--web-data", type=Path, default=ROOT / "web" / "data",
                    help="folder with proposals.json and class_lookup.json")
    ap.add_argument("--static", type=Path, default=None,
                    help="also serve this folder at / (local preview only, nginx does this in production)")
    args = ap.parse_args(argv)
    server = make_server(args.host, args.port, args.data, args.web_data,
                         os.environ.get("PRESENTER_KEY", ""), args.static)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))  # PID 1 in a container ignores SIGTERM otherwise
    reset = "on" if server.presenter_key else "off (PRESENTER_KEY not set)"
    print(f"class poll on http://{args.host}:{server.server_port}, reset {reset}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
