import json
import urllib.parse

import pytest

from game_night import geo


@pytest.fixture
def requests(monkeypatch) -> list[str]:
    """Answer searches for Köln, and nothing else."""
    seen = []

    def fetch(url: str, *, timeout: float) -> bytes:
        seen.append(url)

        if url == geo.BASEMAP_STYLE:
            return b"{}"

        query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["q"][0]

        if query == "Köln":
            return json.dumps([{"name": "Köln", "lat": "50.94", "lon": "6.96"}]).encode()

        return b"[]"

    monkeypatch.setattr(geo, "_fetch", fetch)
    return seen


def test_a_place_is_found(requests) -> None:
    place = geo.search_place("  Köln ", language="de", bounds=(47, 5, 55, 15))

    assert place == geo.Place("Köln", 50.94, 6.96)
    parameters = urllib.parse.parse_qs(urllib.parse.urlsplit(requests[0]).query)
    assert parameters["accept-language"] == ["de"]
    assert parameters["viewbox"] == ["5,55,15,47"]


def test_an_unknown_place_is_none(requests) -> None:
    assert geo.search_place("Atlantis") is None
    assert geo.search_place("   ") is None
    assert len(requests) == 1


def test_a_search_is_only_sent_once(requests) -> None:
    geo.search_place("Köln")
    geo.search_place("Köln")

    assert len(requests) == 1


def test_offline_search_raises_and_is_tried_again(monkeypatch) -> None:
    with pytest.raises(geo.GeoServiceError):
        geo.search_place("Köln")

    calls = []

    def fetch(url: str, *, timeout: float) -> bytes:
        calls.append(url)
        return b"[]"

    monkeypatch.setattr(geo, "_fetch", fetch)

    assert geo.search_place("Köln") is None
    assert len(calls) == 1


def test_an_unreadable_answer_raises(monkeypatch) -> None:
    monkeypatch.setattr(geo, "_fetch", lambda url, *, timeout: b"<html>")

    with pytest.raises(geo.GeoServiceError):
        geo.search_place("Köln")


def test_connection_check_is_kept_for_a_while(requests) -> None:
    assert geo.is_online()
    assert geo.is_online()
    assert requests == [geo.BASEMAP_STYLE]


def test_offline_is_reported() -> None:
    assert not geo.is_online()
