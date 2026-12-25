"""The ratings: every player starts level, and each result moves the winner up and the loser down by the same rule."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Optional

START = 1500.0
SURFACES = ("hard", "clay", "grass")


@dataclass(frozen=True)
class Match:
    """One finished match. ``when`` sorts matches in the order they were played."""

    when: str
    winner: str
    loser: str
    surface: Optional[str] = None
    winner_rank: Optional[int] = None
    loser_rank: Optional[int] = None
    season: int = 0


@dataclass(frozen=True)
class Forecast:
    """What the ratings said before a match, from the winner's side."""

    match: Match
    chance: float
    """The chance given to the player who went on to win."""
    seen: int
    """Matches already counted for whichever of the two had fewer."""


@dataclass
class Player:
    rating: float = START
    matches: int = 0
    on: dict[str, float] = field(default_factory=dict)
    played_on: dict[str, int] = field(default_factory=dict)
    last: str = ""


def chance(a: float, b: float) -> float:
    """The chance a player rated ``a`` beats one rated ``b``: 400 points apart is ten to one."""
    return float(1 / (1 + 10 ** ((b - a) / 400)))


def step(matches: int) -> float:
    """How far one result moves a rating. Large for a newcomer, and smaller with every match played."""
    return float(250 / (matches + 5) ** 0.4)


class Ratings:
    """Ratings that grow one match at a time, over all courts and on each surface."""

    def __init__(self) -> None:
        self.players: dict[str, Player] = {}

    def player(self, who: str) -> Player:
        return self.players.setdefault(who, Player())

    def strength(self, who: str, surface: Optional[str] = None) -> float:
        """The rating used for a match: half the overall rating and half the one on its surface."""
        p = self.player(who)
        # A first match on a surface starts from the overall rating, not from nothing.
        return (p.rating + p.on.get(surface, p.rating)) / 2 if surface in SURFACES else p.rating

    def add(self, m: Match) -> Forecast:
        """Counts one match, and gives back what the ratings said before it."""
        w, l = self.player(m.winner), self.player(m.loser)
        before = Forecast(m, chance(self.strength(m.winner, m.surface), self.strength(m.loser, m.surface)), min(w.matches, l.matches))
        if m.surface in SURFACES:
            s = str(m.surface)
            a, b = w.on.get(s, w.rating), l.on.get(s, l.rating)
            missed = 1 - chance(a, b)
            w.on[s], l.on[s] = a + step(w.played_on.get(s, 0)) * missed, b - step(l.played_on.get(s, 0)) * missed
            for p in (w, l):
                p.played_on[s] = p.played_on.get(s, 0) + 1
        missed = 1 - chance(w.rating, l.rating)
        w.rating, l.rating = w.rating + step(w.matches) * missed, l.rating - step(l.matches) * missed
        for p in (w, l):
            p.matches += 1
            p.last = m.when[:10]
        return before

    def run(self, matches: Iterable[Match]) -> list[Forecast]:
        """Counts matches in the order they were played."""
        return [self.add(m) for m in sorted(matches, key=lambda m: m.when)]


def check(forecasts: Iterable[Forecast], *, least: int = 10) -> dict[str, object]:
    """How well the ratings did, over matches where both players already had ``least`` matches counted.

    Each forecast was made before its match, so nothing here has seen the answer.
    """
    used = [f for f in forecasts if f.seen >= least and f.chance != 0.5]
    ranked = [f for f in used if f.match.winner_rank and f.match.loser_rank and f.match.winner_rank != f.match.loser_rank]
    bands = []
    for low in range(50, 100, 10):
        # The favourite's chance is the larger side, whoever won.
        inside = [f for f in used if low <= max(f.chance, 1 - f.chance) * 100 < low + 10 or low == 90 and max(f.chance, 1 - f.chance) == 1]
        if inside:
            bands.append({"from": low, "to": low + 10, "matches": len(inside),
                          "said": round(100 * sum(max(f.chance, 1 - f.chance) for f in inside) / len(inside), 1),
                          "won": round(100 * sum(f.chance > 0.5 for f in inside) / len(inside), 1)})

    def right(fs: list[Forecast]) -> Optional[float]:
        return round(100 * sum(f.chance > 0.5 for f in fs) / len(fs), 1) if fs else None

    return {
        "matches": len(used),
        "higher_rated_won": right(used),
        "ranked_matches": len(ranked),
        "higher_rated_won_when_both_ranked": right(ranked),
        "higher_ranked_won": round(100 * sum((f.match.winner_rank or 0) < (f.match.loser_rank or 0) for f in ranked) / len(ranked), 1) if ranked else None,
        "by_surface": {s: {"matches": len(on), "higher_rated_won": right(on)} for s in SURFACES if (on := [f for f in used if f.match.surface == s])},
        "bands": bands,
    }
