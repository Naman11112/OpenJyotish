"""HTTP/API tests for the OpenJyotish FastAPI web edition."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from jhora import __version__ as JHORA_VERSION
from webapp import service
from webapp.app import app

REF = {
    "name": "Example",
    "date": "1970-04-04",
    "time": "23:18:20",
    "place": "Chennai",
    "ayanamsa": "lahiri",
    "nodes": "mean",
}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


# ---------------------------------------------------------------------------
# Meta endpoints
# ---------------------------------------------------------------------------

def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "openjyotish-web"
    assert body["version"] == JHORA_VERSION
    assert isinstance(body["ephemeris_files"], bool)
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"


def test_options(client):
    response = client.get("/api/options")
    assert response.status_code == 200
    body = response.json()
    assert body["default_ayanamsa"] == "lahiri"
    assert body["default_nodes"] == "mean"
    assert body["year_range"] == [1800, 2399]
    assert isinstance(body["ephemeris_files"], bool)
    keys = [item["key"] for item in body["ayanamsas"]]
    assert keys[0] == "lahiri"
    assert "raman" in keys
    assert body["nodes"] == [
        {"key": "mean", "label": "Mean node"},
        {"key": "true", "label": "True node"},
    ]
    assert body["defaults"]["place"] == "Chennai"


def test_places_search(client):
    response = client.get("/api/places", params={"q": "Chennai"})
    assert response.status_code == 200
    results = response.json()["results"]
    assert results and results[0]["name"] == "Chennai"
    assert results[0]["country"] == "IN"
    assert results[0]["timezone"] == "+05:30"
    assert results[0]["latitude"] == pytest.approx(13.08784, abs=1e-4)
    assert results[0]["longitude"] == pytest.approx(80.27847, abs=1e-4)


def test_places_limit(client):
    response = client.get("/api/places", params={"q": "San", "limit": 2})
    assert response.status_code == 200
    assert len(response.json()["results"]) <= 2


def test_places_no_match_returns_empty(client):
    response = client.get("/api/places", params={"q": "Zzzzznotacity"})
    assert response.status_code == 200
    assert response.json() == {"results": []}


@pytest.mark.parametrize(
    "params",
    [
        {},
        {"q": "a"},
        {"q": "x" * 61},
        {"q": "Chennai", "limit": 0},
        {"q": "Chennai", "limit": 21},
        {"q": "Chennai", "limit": "many"},
    ],
)
def test_places_validation(client, params):
    response = client.get("/api/places", params=params)
    assert response.status_code == 422


# ---------------------------------------------------------------------------
# Chart endpoint
# ---------------------------------------------------------------------------

def test_chart_reference_place_only(client):
    response = client.post("/api/chart", json=REF)
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {
        "meta", "lagna", "planets", "houses", "navamsa", "dasha", "panchanga",
    }
    meta = body["meta"]
    assert meta["name"] == "Example"
    assert meta["date"] == "1970-04-04"
    assert meta["time"] == "23:18:20"
    assert meta["weekday"] == "Saturday"
    assert meta["timezone"] == "+05:30"
    assert meta["tz_offset_hours"] == pytest.approx(5.5)
    assert meta["place"]["name"] == "Chennai"
    assert meta["ayanamsa"] == "lahiri"
    assert meta["nodes"] == "mean"

    assert body["lagna"]["sign"] == "Sagittarius"
    # Atlas coordinates for Chennai (13.08784, 80.27847), slightly different
    # from the 13.08 / 80.27 manual example in service tests.
    assert body["lagna"]["degree_dms"] == "1°15′44″"

    planets = {p["key"]: p for p in body["planets"]}
    assert list(planets) == [
        "sun", "moon", "mars", "mercury", "jupiter", "venus", "saturn", "rahu", "ketu",
    ]
    assert planets["sun"]["sign"] == "Pisces"
    assert planets["sun"]["house"] == 4
    assert planets["moon"]["nakshatra"] == "Purva Bhadrapada"
    assert planets["jupiter"]["retrograde"] is True
    assert planets["saturn"]["dignity"] == "debilitated"
    assert planets["rahu"]["sign"] == "Aquarius"
    assert planets["ketu"]["sign"] == "Leo"

    houses = body["houses"]
    assert [h["house"] for h in houses] == list(range(1, 13))
    assert [h["sign"] for h in houses][:3] == ["Sagittarius", "Capricorn", "Aquarius"]
    assert houses[0]["lord"] == "Jupiter"

    nav = body["navamsa"]
    assert nav["lagna"]["sign"] == "Aries"
    nav_signs = {p["key"]: p["sign"] for p in nav["planets"]}
    assert nav_signs["sun"] == "Capricorn"
    assert nav_signs["rahu"] == "Pisces"
    assert nav_signs["ketu"] == "Virgo"

    dasha = body["dasha"]
    assert dasha["system"] == "vimsottari"
    assert dasha["total_years"] == 120
    assert len(dasha["mahadashas"]) == 9
    assert all(len(md["sub_periods"]) == 9 for md in dasha["mahadashas"])
    current = dasha["current"]
    assert current is not None
    assert set(current) == {"as_of", "mahadasha", "antardasha"}
    assert set(current["mahadasha"]) == {"lord", "start", "end", "years"}
    assert current["as_of"] >= current["mahadasha"]["start"]
    assert current["as_of"] <= current["mahadasha"]["end"]
    if current["antardasha"] is not None:
        assert set(current["antardasha"]) == {"lord", "start", "end", "years"}

    panchanga = body["panchanga"]
    assert panchanga["date"] == "1970-04-04"
    assert panchanga["tithi"] == "Trayodashi"
    assert panchanga["paksha"] == "Krishna"
    assert panchanga["nakshatra"] == "Purva Bhadrapada"
    assert panchanga["moon_sign"] == "Aq"
    assert panchanga["sunrise"] == "06:03"


def test_chart_matches_service_directly(client):
    response = client.post("/api/chart", json=REF)
    assert response.status_code == 200
    # Both calls use date.today(); a midnight boundary is vanishingly unlikely,
    # so compare payloads directly (ignore current.as_of if day flips).
    direct = service.build_chart(REF)
    api_body = response.json()
    for key in ("lagna", "planets", "houses", "navamsa", "panchanga"):
        assert api_body[key] == direct[key]
    assert api_body["meta"] == direct["meta"]
    assert api_body["dasha"]["mahadashas"] == direct["dasha"]["mahadashas"]


def test_chart_manual_coordinates_with_iana_and_offset(client):
    base = {
        "date": "1970-04-04",
        "time": "23:18:20",
        "latitude": 13.08,
        "longitude": 80.27,
        "ayanamsa": "lahiri",
        "nodes": "mean",
    }
    iana = client.post(
        "/api/chart", json=dict(base, timezone="Asia/Kolkata", name="IANA")
    )
    offset = client.post(
        "/api/chart", json=dict(base, timezone="+05:30", name="Offset")
    )
    assert iana.status_code == 200
    assert offset.status_code == 200
    a, b = iana.json(), offset.json()
    assert a["meta"]["timezone"] == "Asia/Kolkata"
    assert b["meta"]["timezone"] == "+05:30"
    assert a["meta"]["place"] is None and b["meta"]["place"] is None
    assert a["meta"]["tz_offset_hours"] == b["meta"]["tz_offset_hours"] == 5.5
    assert a["lagna"] == b["lagna"]
    assert a["planets"] == b["planets"]
    assert a["houses"] == b["houses"]
    assert a["navamsa"] == b["navamsa"]
    assert a["dasha"] == b["dasha"]
    assert a["panchanga"] == b["panchanga"]


def test_chart_ayanamsa_and_nodes_options(client):
    raman = client.post("/api/chart", json=dict(REF, ayanamsa="raman", nodes="true"))
    assert raman.status_code == 200
    body = raman.json()
    assert body["meta"]["ayanamsa"] == "raman"
    assert body["meta"]["nodes"] == "true"


def test_chart_custom_name_and_whitespace(client):
    response = client.post(
        "/api/chart",
        json=dict(REF, name="  आरव  ", place="  Chennai  "),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["meta"]["name"] == "आरव"
    assert body["meta"]["place"]["name"] == "Chennai"


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"date": "1970-04-04"},
        {"time": "23:18:20"},
        {"date": "1970-04-04", "time": "23:18:20"},
        {"date": "1970-02-30", "time": "23:18:20", "place": "Chennai"},
        {"date": "1799-12-31", "time": "23:18:20", "place": "Chennai"},
        {"date": "2400-01-01", "time": "23:18:20", "place": "Chennai"},
        {"date": "1970-4-4", "time": "23:18:20", "place": "Chennai"},
        {"date": "1970-04-04", "time": "24:00", "place": "Chennai"},
        {"date": "1970-04-04", "time": "23:60", "place": "Chennai"},
        {"date": "1970-04-04", "time": "23:18:60", "place": "Chennai"},
        {"date": "1970-04-04", "time": "11:18 PM", "place": "Chennai"},
        {"date": "1970-04-04", "time": "23:18:20", "place": "Zzzzznotacity"},
        {"date": "1970-04-04", "time": "23:18:20",
         "latitude": 13.08, "longitude": 80.27},
        {"date": "1970-04-04", "time": "23:18:20", "latitude": 13.08},
        {"date": "1970-04-04", "time": "23:18:20",
         "latitude": 13.08, "longitude": 80.27, "timezone": "Mars/Olympus"},
        {"date": "1970-04-04", "time": "23:18:20",
         "latitude": 13.08, "longitude": 80.27, "timezone": "-5.5"},
        {"date": "1970-04-04", "time": "23:18:20",
         "latitude": 91, "longitude": 80.27, "timezone": "+05:30"},
        {"date": "1970-04-04", "time": "23:18:20",
         "latitude": 13.08, "longitude": -181, "timezone": "+05:30"},
        {"date": "1970-04-04", "time": "23:18:20",
         "latitude": "north", "longitude": 80.27, "timezone": "+05:30"},
        {"date": "1970-04-04", "time": "23:18:20", "place": "Chennai",
         "ayanamsa": "unknown"},
        {"date": "1970-04-04", "time": "23:18:20", "place": "Chennai",
         "nodes": "banana"},
        {"date": "1970-04-04", "time": "23:18:20", "place": "Chennai",
         "unexpected": "field"},
        {"date": "1970-04-04", "time": "23:18:20", "place": "Chennai",
         "name": "x" * 81},
        {"date": "1970-04-04", "time": "23:18:20", "place": "x" * 121},
    ],
)
def test_chart_validation_errors(client, payload):
    response = client.post("/api/chart", json=payload)
    assert response.status_code == 422
    body = response.json()
    assert "detail" in body


def test_chart_error_details_are_specific(client):
    place = client.post(
        "/api/chart",
        json={"date": "1970-04-04", "time": "23:18:20", "place": "Zzzzznotacity"},
    )
    assert place.status_code == 422
    assert "place not found" in place.json()["detail"]

    tz = client.post(
        "/api/chart",
        json={"date": "1970-04-04", "time": "23:18:20", "latitude": 13.08,
              "longitude": 80.27, "timezone": "Mars/Olympus"},
    )
    assert tz.status_code == 422
    assert "timezone" in tz.json()["detail"]

    ayanamsa = client.post(
        "/api/chart",
        json=dict(REF, ayanamsa="unknown"),
    )
    assert ayanamsa.status_code == 422
    assert "unknown ayanamsa" in ayanamsa.json()["detail"]


def test_chart_invalid_json_body(client):
    response = client.post(
        "/api/chart",
        content="{not json",
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 422


def test_chart_unexpected_error_is_generic_500(client, monkeypatch):
    def boom(payload, as_of=None):
        raise RuntimeError("secret internal details")

    monkeypatch.setattr(service, "build_chart", boom)
    response = client.post("/api/chart", json=REF)
    assert response.status_code == 500
    assert response.json() == {"detail": "Chart calculation failed"}
    assert "secret internal details" not in response.text
    assert "Traceback" not in response.text


def test_wrong_method_returns_405(client):
    assert client.get("/api/chart").status_code == 405
    assert client.post("/api/options").status_code == 405


def test_unknown_api_route_returns_404(client):
    response = client.get("/api/does-not-exist")
    assert response.status_code == 404


# ---------------------------------------------------------------------------
# Static frontend, headers and file safety
# ---------------------------------------------------------------------------

def test_index_served_with_security_headers(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    csp = response.headers["content-security-policy"]
    for directive in (
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self'",
        "img-src 'self' data:",
        "connect-src 'self'",
        "frame-ancestors 'none'",
        "base-uri 'none'",
        "form-action 'self'",
    ):
        assert directive in csp
    assert "unsafe-inline" not in csp
    assert "unsafe-eval" not in csp
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"

    html = response.text
    assert "<title>OpenJyotish" in html
    for asset in ("/i18n.js", "/charts.js", "/render.js", "/app.js"):
        assert f'src="{asset}" defer' in html
    assert html.index("/i18n.js") < html.index("/charts.js") < html.index("/render.js") < html.index("/app.js")
    assert 'rel="stylesheet" href="/styles.css"' in html
    assert 'id="chart-rasi"' in html and 'id="chart-navamsa"' in html
    assert 'id="loading-panel"' in html
    assert " style=" not in html
    assert "onclick=" not in html.lower()


@pytest.mark.parametrize(
    "path, content_type_prefix",
    [
        ("/styles.css", "text/css"),
        ("/i18n.js", "text/javascript"),
        ("/charts.js", "text/javascript"),
        ("/render.js", "text/javascript"),
        ("/app.js", "text/javascript"),
        ("/favicon.svg", "image/svg+xml"),
    ],
)
def test_static_assets_served(client, path, content_type_prefix):
    response = client.get(path)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith(content_type_prefix)
    assert response.headers["x-content-type-options"] == "nosniff"
    assert len(response.content) > 100


def test_static_assets_have_no_inline_styles(client):
    scripts = "\n".join(
        client.get(path).text
        for path in ("/i18n.js", "/charts.js", "/render.js", "/app.js")
    )
    assert "style=" not in scripts
    assert "eval(" not in scripts
    assert "document.write" not in scripts


@pytest.mark.parametrize(
    "path",
    [
        "/../webapp/app.py",
        "/%2e%2e/webapp/app.py",
        "/..%2fwebapp%2fapp.py",
        "/../../pyproject.toml",
        "/webapp/app.py",
    ],
)
def test_path_traversal_and_source_files_not_exposed(client, path):
    response = client.get(path)
    assert response.status_code == 404
    assert "FastAPI" not in response.text
    assert "[project]" not in response.text


def test_openapi_docs_available(client):
    spec = client.get("/api/openapi.json")
    assert spec.status_code == 200
    paths = spec.json()["paths"]
    assert "/api/chart" in paths and "/api/places" in paths and "/api/options" in paths
    docs = client.get("/api/docs")
    assert docs.status_code == 200
    # Docs page is exempt from the strict app CSP (Swagger assets load from CDN).
    assert "content-security-policy" not in docs.headers
