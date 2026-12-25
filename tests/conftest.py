from __future__ import annotations

import json
import random
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest

EVENTS = [{"id": f"tn_{s}{n}", "name": f"{s.title()} Open {n}", "tier": "slam" if n == 0 else "tour", "surface": s, "first_season": 2020, "last_season": 2026}
          for s in ("hard", "clay", "grass") for n in range(3)]


def results(event: dict[str, Any], season: int) -> list[dict[str, Any]]:
    """Made-up matches between forty players, where player 0 is the strongest and each is a little weaker than the last."""
    luck = random.Random(f"{event['id']}{season}")
    month = 1 + EVENTS.index(event)
    rows = []
    for n in range(120):
        a, b = luck.sample(range(40), 2)
        if luck.random() > 1 / (1 + 10 ** ((a - b) * 20 / 400)):
            a, b = b, a
        rows.append({"id": f"mt_{event['id']}{season}{n}", "date": f"{season}-{month:02}-{1 + n // 10:02}", "start_time": f"{season}-{month:02}-{1 + n // 10:02}T{10 + n % 10}:00:00Z",
                     "tour": "men", "tournament": {**event, "season": season}, "winner": {"id": f"pl_{a}", "name": f"Player {a}"}, "loser": {"id": f"pl_{b}", "name": f"Player {b}"},
                     "score": "6-4 6-4", "status": "completed", "ranks": {"winner": a + 1, "loser": b + 1} if n % 2 else None})
    rows[0]["status"] = "walkover"
    rows[1]["loser"] = None
    return rows


class Server:
    """A small tennis API with made-up players, so the tests need no network and no key."""

    def __init__(self) -> None:
        self.asked: list[tuple[str, dict[str, str]]] = []
        self.fail: list[tuple[int, dict[str, Any], dict[str, str]]] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                u = urlsplit(self.path)
                q = {k: v[0] for k, v in parse_qs(u.query).items()}
                outer.asked.append((u.path, q))
                status, body, headers = outer.fail.pop(0) if outer.fail else outer.answer(u.path.replace("/v1", "", 1), q)
                raw = json.dumps(body).encode()
                self.send_response(status)
                for k, v in {**headers, "Content-Length": str(len(raw))}.items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, *args: Any) -> None:
                pass

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}/v1"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def answer(self, path: str, q: dict[str, str]) -> tuple[int, dict[str, Any], dict[str, str]]:
        parts = path.strip("/").split("/")
        if path == "/tournaments":
            rows = [e for e in EVENTS if e["tier"] == q["tier"]]
        elif parts[0] == "tournaments" and len(parts) == 3:
            event = next(e for e in EVENTS if e["id"] == parts[1])
            if parts[1] == "tn_clay2" and parts[2] == "2025":
                return 404, {"error": {"code": "not_found", "message": "Not held."}}, {}
            rows = results(event, int(parts[2]))
        elif path == "/elo":
            rows = [{"position": n + 1, "player": {"id": f"pl_{n}", "name": f"Player {n}"}, "elo": 2000 - 20 * n} for n in range(30)]
        elif path == "/results/yesterday":
            rows = results(EVENTS[0], 2026)[:60]
        else:
            return 404, {"error": {"code": "not_found", "message": "No such endpoint."}}, {}
        at, size = int(q.get("cursor", "0")), int(q["limit"])
        return 200, {"data": rows[at:at + size], "meta": {"next_cursor": str(at + size) if at + size < len(rows) else None}}, {}


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch) -> Any:
    s = Server()
    monkeypatch.setenv("TENNIS_API_KEY", "test")
    monkeypatch.setenv("TENNIS_BASE_URL", s.url)
    monkeypatch.setattr("tennis_elo.api.time.sleep", lambda seconds: None)
    yield s
    s.http.shutdown()
