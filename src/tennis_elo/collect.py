"""Match results from the Tennis Database API, turned into what the ratings need."""

from __future__ import annotations

import urllib.parse
from typing import Any, Callable, Optional

from .api import Api, ApiError
from .elo import SURFACES, Match

LEVELS = ("slam", "tour", "challenger")


def _part(row: dict[str, Any], name: str) -> dict[str, Any]:
    part = row.get(name)
    return part if isinstance(part, dict) else {}


def match(row: dict[str, Any]) -> Optional[Match]:
    """One result, or None when it says nothing about who is better: a walkover, or a player not named."""
    winner, loser, event = _part(row, "winner"), _part(row, "loser"), _part(row, "tournament")
    ids = [str(p.get("id") or "") for p in (winner, loser)]
    if not all(ids) or ids[0] == ids[1] or row.get("status") not in ("completed", "retired"):
        return None
    ranks = _part(row, "ranks")
    surface = str(event.get("surface") or "").lower()
    return Match(
        when=str(row.get("start_time") or row.get("date") or ""), winner=ids[0], loser=ids[1],
        surface=next((s for s in SURFACES if s in surface), None),
        winner_rank=ranks.get("winner"), loser_rank=ranks.get("loser"), season=int(event.get("season") or 0),
    )


def names(row: dict[str, Any]) -> dict[str, str]:
    return {str(p["id"]): str(p.get("name") or p["id"]) for p in (row.get("winner"), row.get("loser")) if isinstance(p, dict) and p.get("id")}


def seasons(api: Api, tour: str, first: int, last: int, levels: tuple[str, ...], progress: Callable[[int, int], None]) -> tuple[list[Match], dict[str, str], int]:
    """Every match of those levels and seasons: the matches, the players' names, and how many results were left out."""
    events = [(e, s) for level in levels for e in api.rows("/tournaments", tour=tour, tier=level) if e.get("id")
              for s in range(first, last + 1) if int(e.get("first_season") or 0) <= s <= int(e.get("last_season") or 0)]
    found: dict[str, Match] = {}
    who: dict[str, str] = {}
    left_out = 0
    progress(0, len(events))
    for n, (event, season) in enumerate(events, 1):
        try:
            for row in api.rows(f"/tournaments/{urllib.parse.quote(str(event['id']), safe='')}/{season}"):
                m = match(row)
                if m:
                    found[str(row.get("id") or len(found))] = m
                    who.update(names(row))
                else:
                    left_out += 1
        except ApiError as e:
            # Not held every year: a tournament can miss a season between its first and last.
            if e.status != 404:
                raise
        progress(n, len(events))
    return list(found.values()), who, left_out
