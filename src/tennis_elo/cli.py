"""The tennis-elo command."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
from datetime import date
from typing import Any, Optional

from . import collect
from ._version import __version__
from .api import BASE_URL, Api, ApiError
from .elo import SURFACES, Ratings, chance, check
from .screen import paint, progress, say

FREE_KEY = "https://tennisdatabaseapi.com/documentation/quick-start"
PLANS = "https://tennisdatabaseapi.com/pricing"


class Stop(Exception):
    """Ends the run with a message for the person."""


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="tennis-elo", description="Work out tennis Elo ratings from match results, and check how well they forecast.",
                                epilog=f"Needs a Tennis Database API key: {FREE_KEY}")
    p.add_argument("--version", action="version", version=f"tennis-elo {__version__}")
    p.add_argument("what", nargs="?", choices=["rate", "yesterday"], default="rate",
                   help="rate: whole seasons, on a paid plan. yesterday: yesterday's results, on the free key")
    p.add_argument("-t", "--tour", choices=["men", "women"], default="men")
    p.add_argument("--from", dest="first", type=int, metavar="SEASON", help="first season to count (two before the last)")
    p.add_argument("--to", dest="last", type=int, metavar="SEASON", help="last season to count, and the one checked (this year)")
    p.add_argument("--levels", default="slam,tour", help="slam, tour and challenger, separated by commas (slam,tour)")
    p.add_argument("-s", "--surface", choices=SURFACES, help="order the table by one surface")
    p.add_argument("-n", "--top", type=int, default=20, help="players in the table (20)")
    p.add_argument("--json", action="store_true", help="print the answer as JSON, and never ask anything")
    return p


def connect(quiet: bool) -> Api:
    key = os.environ.get("TENNIS_API_KEY", "").strip()
    if not key and not quiet and sys.stdin.isatty():
        say(f"A Tennis Database API key is needed. Get a free one, with no card: {FREE_KEY}")
        key = getpass.getpass("Paste the key (it stays hidden, and is not kept): ").strip()
    if not key:
        raise Stop(f"No API key. Set TENNIS_API_KEY. A free key: {FREE_KEY}")
    return Api(key, base_url=os.environ.get("TENNIS_BASE_URL", BASE_URL))


def rate(api: Api, args: argparse.Namespace) -> dict[str, Any]:
    last = args.last or date.today().year
    first = args.first or last - 2
    levels = tuple(dict.fromkeys(x.strip() for x in args.levels.split(",") if x.strip()))
    if first > last:
        raise Stop("--from comes after --to.")
    if not levels or set(levels) - set(collect.LEVELS):
        raise Stop(f"--levels is any of {', '.join(collect.LEVELS)}.")
    matches, names, left_out = collect.seasons(api, args.tour, first, last, levels, progress)
    if not matches:
        raise Stop("No finished matches came back for those seasons.")
    ratings = Ratings()
    forecasts = ratings.run(matches)
    newest = max(m.when for m in matches)[:10]
    # Someone who has stopped playing keeps a rating, but has no place in a table of now.
    active = {k: p for k, p in ratings.players.items() if p.matches >= 10 and int(p.last[:4] or 0) >= last - (1 if first < last else 0)
              and (not args.surface or p.played_on.get(args.surface))}
    order = sorted(active, key=lambda k: -(active[k].on[args.surface] if args.surface else active[k].rating))
    return {
        "tour": args.tour, "from": first, "to": last, "levels": list(levels), "matches": len(matches), "left_out": left_out, "newest_match": newest,
        "calls": api.calls, "surface": args.surface or "all",
        "table": [{"position": n, "id": k, "name": names[k], "elo": round(active[k].rating), **{s: round(active[k].on[s]) if s in active[k].on else None for s in SURFACES},
                   "matches": active[k].matches, "last_match": active[k].last} for n, k in enumerate(order[:max(1, args.top)], 1)],
        "check": {"season": last, **check(f for f in forecasts if f.match.season == last)},
    }


def yesterday(api: Api, args: argparse.Namespace) -> dict[str, Any]:
    """The rule at work on the free key: the API's own ratings, moved by yesterday's results."""
    rated = {str(r["player"]["id"]): float(r["elo"]) for r in api.rows("/elo", tour=args.tour, most=6) if isinstance(r.get("player"), dict) and r.get("elo")}
    out, seen = [], 0
    for row in api.rows("/results/yesterday", tour=args.tour, most=6):
        m = collect.match(row)
        seen += bool(m)
        if not m or m.winner not in rated or m.loser not in rated:
            continue
        a, b = rated[m.winner], rated[m.loser]
        who = collect.names(row)
        out.append({"winner": who[m.winner], "loser": who[m.loser], "event": (row.get("tournament") or {}).get("name"), "score": row.get("score"),
                    "winner_elo": round(a), "loser_elo": round(b), "chance": round(100 * chance(a, b))})
    return {"tour": args.tour, "results": seen, "rated": out, "calls": api.calls}


def show_rate(d: dict[str, Any]) -> None:
    say()
    span = str(d["to"]) if d["from"] == d["to"] else f"{d['from']} to {d['to']}"
    print(paint(f"Tennis Elo, {d['tour']}, {span}", "blue") + f"   {d['matches']:,} matches, newest {d['newest_match']}\n")
    print(f"{'':>3}  {'Player':<26} {'Elo':>5} {'Hard':>6} {'Clay':>6} {'Grass':>6} {'Matches':>8}")
    for r in d["table"]:
        print(f"{r['position']:>3}  {r['name'][:26]:<26} {r['elo']:>5} " + " ".join(f"{r[s] if r[s] is not None else '-':>6}" for s in SURFACES) + f" {r['matches']:>8}")
    c = d["check"]
    if not c["matches"]:
        print("\nToo few matches to check the ratings. Count more seasons with --from.")
        return
    print("\n" + paint(f"How well it did in {c['season']}", "blue") + f"   {c['matches']:,} matches, each forecast from earlier results only\n")
    print(f"  The higher rated player won   {c['higher_rated_won']}%")
    if c["ranked_matches"]:
        print(f"  Of {c['ranked_matches']:,} with both ranked   {c['higher_rated_won_when_both_ranked']}% by Elo, {c['higher_ranked_won']}% by the official ranking")
    for s, x in c["by_surface"].items():
        print(f"  On {s:<27} {x['higher_rated_won']}% of {x['matches']:,}")
    print(f"\n  {'Elo gave the favourite':<24} {'Matches':>8} {'Said':>7} {'Won':>7}")
    for b in c["bands"]:
        print(f"  {str(b['from']) + ' to ' + str(b['to']) + '%':<24} {b['matches']:>8,} {b['said']:>6}% {b['won']:>6}%  " + paint("█" * round(b["won"] / 5), "blue"))


def show_yesterday(d: dict[str, Any]) -> None:
    say()
    print(paint(f"Yesterday, {d['tour']}", "blue") + f"   {d['results']} results, {len(d['rated'])} between two of the 300 highest rated players\n")
    for r in d["rated"]:
        print(f"  {r['winner'][:22]:<22} {r['winner_elo']:>5}  beat  {r['loser'][:22]:<22} {r['loser_elo']:>5}   Elo gave {r['chance']:>2}%   {r['score'] or ''}  {r['event'] or ''}".rstrip())
    if d["rated"]:
        print(f"\n  The higher rated player won {sum(r['winner_elo'] > r['loser_elo'] for r in d['rated'])} of {len(d['rated'])}.")
    say(f"\nRatings of your own, over whole seasons: tennis-elo rate, on any paid plan: {PLANS}")


def main(argv: Optional[list[str]] = None) -> int:
    args = parser().parse_args(argv)
    try:
        api = connect(args.json)
        done = rate(api, args) if args.what == "rate" else yesterday(api, args)
    except Stop as e:
        say(f"Stopped: {e}")
        return 1
    except ApiError as e:
        say(f"Stopped: {e}")
        if e.status == 403:
            say(f"Whole seasons need a paid plan: {PLANS}\nOn the free key, try: tennis-elo yesterday")
        return 1
    except KeyboardInterrupt:
        say("\nStopped.")
        return 130
    if args.json:
        print(json.dumps(done, indent=2, ensure_ascii=False))
    else:
        (show_rate if args.what == "rate" else show_yesterday)(done)
    return 0
