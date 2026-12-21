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

    # Known to be offline for a while: no waiting for every search.
    with pytest.raises(geo.GeoServiceError):
        geo.search_place("Köln")
    assert calls == []

    geo.check_again()

    assert geo.search_place("Köln") is None
    assert len(calls) == 1


@pytest.mark.parametrize(
    "answer",
    [b"<html>", b'[{"lat": "nan", "lon": "7"}]', b'[{"lat": "95", "lon": "7"}]'],
)
def test_an_unreadable_answer_is_refused(monkeypatch, answer) -> None:
    monkeypatch.setattr(geo, "_fetch", lambda url, *, timeout: answer)

    with pytest.raises(geo.GeoServiceError) as error:
        geo.search_place("Köln")

    assert error.value.kind == geo.REFUSED
    # The connection is fine.
    assert not geo._known_offline()


def test_a_refused_request_is_not_taken_for_offline(monkeypatch) -> None:
    def fetch(url: str, *, timeout: float) -> bytes:
        raise geo.GeoServiceError("429 Too Many Requests", geo.REFUSED)

    monkeypatch.setattr(geo, "_fetch", fetch)

    with pytest.raises(geo.GeoServiceError) as error:
        geo.search_place("Köln")

    assert error.value.kind == geo.REFUSED
    assert not geo._known_offline()


def test_a_very_long_answer_is_not_searched(requests) -> None:
    assert geo.search_place("x" * 500) is None
    assert requests == []


def test_connection_check_is_kept_for_a_while(requests) -> None:
    assert geo.is_online()
    assert geo.is_online()
    assert requests == [geo.BASEMAP_STYLE]


def test_offline_is_reported() -> None:
    assert not geo.is_online()


def test_a_refused_map_background_still_counts_as_online(monkeypatch) -> None:
    def fetch(url: str, *, timeout: float) -> bytes:
        raise geo.GeoServiceError("403 Forbidden", geo.REFUSED)

    monkeypatch.setattr(geo, "_fetch", fetch)

    assert geo.is_online()
