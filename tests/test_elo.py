import math

from tennis_elo import Match, Ratings, chance, check


def test_chance() -> None:
    assert chance(1500, 1500) == 0.5
    assert math.isclose(chance(1900, 1500), 10 / 11)
    assert math.isclose(chance(1700, 1500) + chance(1500, 1700), 1)


def test_a_win_moves_both_players_and_the_forecast_comes_first() -> None:
    r = Ratings()
    f = r.add(Match("2026-01-01", "a", "b", "clay"))
    assert (f.chance, f.seen) == (0.5, 0)
    a, b = r.players["a"], r.players["b"]
    assert math.isclose(a.rating - 1500, 1500 - b.rating) and a.rating > 1500
    assert a.on.keys() == {"clay"} and a.matches == 1 and a.last == "2026-01-01"


def test_an_upset_moves_ratings_further_than_an_expected_win() -> None:
    r = Ratings()
    for n in range(20):
        r.add(Match(f"2026-01-{n + 1:02}", "a", "b"))
    before = r.players["a"].rating
    r.add(Match("2026-02-01", "a", "b"))
    up = r.players["a"].rating - before
    before = r.players["a"].rating
    r.add(Match("2026-02-02", "b", "a"))
    assert before - r.players["a"].rating > 5 * up


def test_a_surface_counts_only_its_own_matches() -> None:
    r = Ratings()
    for n in range(10):
        r.add(Match(f"2026-01-{n + 1:02}", "a", "b", "clay"))
        r.add(Match(f"2026-02-{n + 1:02}", "b", "a", "grass"))
    assert r.strength("a", "clay") > r.strength("b", "clay") and r.strength("a", "grass") < r.strength("b", "grass")
    assert r.strength("a", "carpet") == r.players["a"].rating


def test_order_does_not_depend_on_how_matches_arrive() -> None:
    ms = [Match("2026-01-03", "a", "b"), Match("2026-01-01", "b", "c"), Match("2026-01-02", "c", "a")]
    x, y = Ratings(), Ratings()
    x.run(ms)
    y.run(reversed(ms))
    assert {k: p.rating for k, p in x.players.items()} == {k: p.rating for k, p in y.players.items()}


def test_check_of_nothing() -> None:
    c = check([])
    assert c["matches"] == 0 and c["higher_rated_won"] is None and c["bands"] == []
