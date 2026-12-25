# Tennis Elo ratings in Python

Work out Elo ratings for every ATP and WTA player yourself, from match results up to yesterday: one rating over all courts, and one each for hard, clay and grass. Then see how often the higher rated player really won.

The results come from the [Tennis Database API](https://tennisdatabaseapi.com), which holds men's and women's tennis back to 1877. The rating is about a hundred lines of plain Python with nothing to install beside it, and works on your own data too.

[Website](https://tennisdatabaseapi.com) · [Documentation](https://tennisdatabaseapi.com/documentation) · [Get a free key](https://tennisdatabaseapi.com/documentation/quick-start) · [Plans](https://tennisdatabaseapi.com/pricing) · [Support](https://tennisdatabaseapi.com/support)

```bash
pip install git+https://github.com/TennisDatabaseAPI/tennis-elo
tennis-elo rate --tour women
```

## Contents

- [Quick start](#quick-start)
- [What it prints](#what-it-prints)
- [Choices](#choices)
- [How the ratings work](#how-the-ratings-work)
- [How they are checked](#how-they-are-checked)
- [Use the ratings in your own code](#use-the-ratings-in-your-own-code)
- [The API calls it makes](#the-api-calls-it-makes)
- [Questions](#questions)

## Quick start

1. Get a [free key](https://tennisdatabaseapi.com/documentation/quick-start). No card is needed.
2. Set it as `TENNIS_API_KEY`, or paste it when asked. It is not kept.
3. See the rule at work on yesterday's results, on the free key:

```bash
tennis-elo yesterday --tour men
```

4. Build ratings from whole seasons, on any [paid plan](https://tennisdatabaseapi.com/pricing):

```bash
tennis-elo rate --tour men --from 2023
```

Python 3.9 or newer.

## What it prints

- **A table** of the highest rated players still playing: overall, on hard, on clay and on grass, with the matches counted.
- **How well it did** in the last season counted: how often the higher rated player won, beside how often the higher ranked player won, and the same on each surface.
- **Said against won**: when Elo gave the favourite 70 to 80%, how often did the favourite win?

### What it found for 2026

Run on 24 December 2026 for the men, counting every Grand Slam and tour match since 2023 (15,867 of them) and checking the 3,322 played in 2026:

- **The higher rated player won 64.0%.** The higher ranked player won 63.0%, so Elo was a little better than the rankings, not a lot.
- **By surface:** 65.0% on clay, 64.1% on hard and 61.2% on grass.
- **It was a little too sure of favourites.** Where it gave them 60 to 70%, they won less often than it said:

| Elo gave the favourite | Matches | On average it said | They won |
|---|---|---|---|
| 50 to 60% | 1,146 | 55.0% | 54.6% |
| 60 to 70% | 1,023 | 64.9% | 60.6% |
| 70 to 80% | 708 | 74.6% | 72.5% |
| 80 to 90% | 350 | 84.3% | 80.0% |
| 90 to 100% | 95 | 93.7% | 91.6% |

The top five were Sinner (2325), Alcaraz (2270), Zverev (2076), Djokovic (1999) and Fritz (1982). To run it yourself: `tennis-elo rate --tour men --from 2023 --to 2026`, which takes about 425 calls.

## Choices

| Choice | What it does |
|---|---|
| `--tour men` or `women` | Whose matches. Men when left out |
| `--from 2020` | The first season to count. Two before the last when left out |
| `--to 2025` | The last season to count, and the one checked. This year when left out |
| `--levels slam,tour` | Which events: `slam`, `tour` and `challenger` |
| `--surface clay` | Order the table by one surface |
| `--top 50` | How many players in the table. 20 when left out |
| `--json` | The whole answer as JSON |

Count at least one season before the one you check, so the ratings have something to go on.

## How the ratings work

Every player starts at 1500. After each match the winner goes up and the loser goes down, by more when the result was a surprise:

```
chance = 1 / (1 + 10 ^ ((loser - winner) / 400))
change = 250 / (matches played + 5) ^ 0.4 × (1 - chance)
```

- **400 points apart is ten to one.** 100 points is 64%, 200 points is 76%.
- **Newcomers move fast, regulars slowly.** The first match moves a rating by up to 131 points, the hundredth by up to 39.
- **Surfaces are kept apart.** Each has its own rating from its own matches. A match on clay is forecast from half the overall rating and half the clay one.
- **Every completed match counts**, qualifying included, and matches ended by retirement. Walkovers do not: nobody played.

It is all in [`elo.py`](src/tennis_elo/elo.py). Change a number and run it again to see whether the check gets better or worse.

## How they are checked

Each match is forecast before it is counted, so a forecast never knows its own result. The check covers the last season, and only matches where both players had at least ten behind them. The ranking comparison uses each player's official ranking on the day.

## Use the ratings in your own code

```python
from tennis_elo import Match, Ratings, chance

ratings = Ratings()
ratings.run([
    Match("2026-06-01", winner="Ana", loser="Bea", surface="clay"),
    Match("2026-06-03", winner="Ana", loser="Cat", surface="clay"),
    Match("2026-06-20", winner="Bea", loser="Ana", surface="grass"),
])

ratings.player("Ana").rating                                     # overall
ratings.strength("Ana", "grass")                                 # as used for a match on grass
chance(ratings.strength("Ana", "clay"), ratings.strength("Bea", "clay"))
```

`run` gives back what the ratings said before each match, and `check` marks those forecasts.

For anything else in the API, such as rankings, statistics or point by point, use the [Python client](https://github.com/TennisDatabaseAPI/python-sdk).

## The API calls it makes

| Endpoint | For | Plan |
|---|---|---|
| [`GET /v1/tournaments`](https://tennisdatabaseapi.com/documentation/endpoints/tournaments) | The events of a tour and level | Free |
| [`GET /v1/tournaments/{id}/{season}`](https://tennisdatabaseapi.com/documentation/endpoints/tournament-season) | Every match of one event | Paid |
| [`GET /v1/elo`](https://tennisdatabaseapi.com/documentation/endpoints/elo) | The API's own ratings, for `yesterday` | Free |
| [`GET /v1/results/yesterday`](https://tennisdatabaseapi.com/documentation/endpoints/results-yesterday) | Yesterday's results | Free |

`yesterday` makes up to 12 calls. `rate` makes one or more for each event in each season, and says how many when you ask for `--json`. Over the minute's limit it waits as long as the API asks.

## Questions

**Are these the official rankings?** No. The ATP and WTA rankings add up points from the last year. Elo looks at who beat whom, so it reacts to the strength of the opponent.

**Why is my number different from another Elo site?** Every site chooses its own starting year, events and step size. Compare the order and the gaps, not the figure itself.

**Can I count older seasons?** Yes, as far back as the results go. More seasons take more calls.

**Does the API have Elo ready made?** Yes: [ratings now](https://tennisdatabaseapi.com/documentation/endpoints/elo) for every active player, and before every match. This project shows how such a rating is made, and lets you change it.

**Something is wrong or missing.** For the data or your account, use the [support page](https://tennisdatabaseapi.com/support). For this tool, open an [issue](https://github.com/TennisDatabaseAPI/tennis-elo/issues).

## Licence

The code is MIT licensed, see [LICENSE](LICENSE). The data is under the [API's terms](https://tennisdatabaseapi.com/terms).
