"""Tennis Elo ratings from match results. The rating itself is in :mod:`tennis_elo.elo` and needs no API."""

from ._version import __version__
from .elo import Forecast, Match, Ratings, check, chance

__all__ = ["Forecast", "Match", "Ratings", "chance", "check", "__version__"]
