"""Online map services, used only by Name the Map Point.

The map background comes from CARTO, and places are looked up with Nominatim,
the search of OpenStreetMap. Both need an internet connection. Nothing here
runs before the game asks for it, so the rest of the app works offline.
Every failure is reported as `GeoServiceError`, never as another exception.
"""

from __future__ import annotations

import http.client
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from functools import lru_cache


# A map without any names on it.
BASEMAP_STYLE = (
    "https://basemaps.cartocdn.com/gl/positron-nolabels-gl-style/style.json"
)
SEARCH_URL = "https://nominatim.openstreetmap.org/search"
# Nominatim asks every application to name itself, and to send at most one
# request per second.
USER_AGENT = "game-night-scoreboard/1.0"
SECONDS_BETWEEN_SEARCHES = 1.0
TIMEOUT_SECONDS = 6
# How long the result of a connection check is kept.
CHECK_SECONDS = 30

_search_lock = threading.Lock()
_last_search = 0.0
_last_check: tuple[float, bool] | None = None


class GeoServiceError(Exception):
    """The map service cannot be reached, or its answer cannot be read."""


@dataclass(frozen=True)
class Place:
    name: str
    lat: float
    lon: float


def is_online() -> bool:
    """Whether the map background can be loaded. Checked at most every
    CHECK_SECONDS, so that an offline game is not slowed down."""
    global _last_check

    now = time.monotonic()

    if _last_check is not None and now - _last_check[0] < CHECK_SECONDS:
        return _last_check[1]

    try:
        _fetch(BASEMAP_STYLE, timeout=3)
        online = True
    except GeoServiceError:
        online = False

    _last_check = (time.monotonic(), online)
    return online


def search_place(
    query: str,
    *,
    language: str = "en",
    bounds: tuple[float, float, float, float] | None = None,
) -> Place | None:
    """Find a place by its name. Places within the bounds (south, west, north,
    east) are preferred. Returns None if nothing is found."""
    query = " ".join(query.split())

    if not query:
        return None

    return _search_place(query, language, bounds)


@lru_cache(maxsize=512)
def _search_place(
    query: str,
    language: str,
    bounds: tuple[float, float, float, float] | None,
) -> Place | None:
    # Failures raise, so they are not cached and can be tried again.
    parameters = {
        "q": query,
        "format": "jsonv2",
        "limit": "1",
        "accept-language": language,
    }

    if bounds is not None:
        south, west, north, east = bounds
        parameters["viewbox"] = f"{west},{north},{east},{south}"

    data = _rate_limited_fetch(f"{SEARCH_URL}?{urllib.parse.urlencode(parameters)}")

    try:
        results = json.loads(data)
        if not results:
            return None

        result = results[0]
        name = str(result.get("name") or result.get("display_name") or query)
        return Place(name, float(result["lat"]), float(result["lon"]))
    except (ValueError, KeyError, TypeError, IndexError, AttributeError) as error:
        raise GeoServiceError(str(error)) from error


def _rate_limited_fetch(url: str) -> bytes:
    global _last_search

    with _search_lock:
        wait = SECONDS_BETWEEN_SEARCHES - (time.monotonic() - _last_search)

        if wait > 0:
            time.sleep(wait)

        try:
            return _fetch(url, timeout=TIMEOUT_SECONDS)
        finally:
            _last_search = time.monotonic()


def _fetch(url: str, *, timeout: float) -> bytes:
    """The only place that goes online. The tests replace it."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read()
    except (
        urllib.error.URLError,
        http.client.HTTPException,
        OSError,
        ValueError,
    ) as error:
        raise GeoServiceError(str(error)) from error


def check_again() -> None:
    """Check the connection again on the next call."""
    global _last_check

    _last_check = None


def forget_checks() -> None:
    """Check the connection again, and forget all searches."""
    check_again()
    _search_place.cache_clear()
