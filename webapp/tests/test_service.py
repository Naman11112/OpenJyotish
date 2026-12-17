"""Service-level tests for the OpenJyotish web edition.

These tests verify the web service against the original upstream engines
(ChartBuilder, VargaChartComputer, VimsottariDasa, monthly_panchanga) and
cover input validation rules.
"""

from __future__ import annotations

import dataclasses
from datetime import date, datetime

import pytest

from jhora.calc.monthly_panchanga import monthly_panchanga
from jhora.charts.chart import ChartBuilder
from jhora.charts.varga import VargaChartComputer
from jhora.dasas.base import DasaOptions
from jhora.dasas.vimsottari import VimsottariDasa
from jhora.types.graha import Graha
from jhora.types.varga import VargaLevel, VargaVariant

from webapp import service

REF_PAYLOAD = dict(service.PLACEHOLDER_EXAMPLE)
AS_OF = date(2026, 12, 17)

# Upstream reference chart: 1970-04-04 23:18:20 IST, Chennai.
# Upstream ChartBuilder expects tz = -5.5 (UTC = local + tz).
REF_BIRTH = dict(
    year=1970, month=4, day=4,
    hour=23 + 18 / 60 + 20 / 3600,
    lat=13.08, lon=80.27,
    tz="-5.5", ayanamsa="lahiri",
)

DILIGENCE = dict(rel=1e-6, abs=1e-4)


def _upstream_nakshatra_label(nakshatra) -> str:
    return str(nakshatra.name).replace("_", " ").title()


def test_reference_chart_matches_upstream_engines():
    result = service.build_chart(dict(REF_PAYLOAD), as_of=AS_OF)

    # Re-run the original upstream engines directly.
    cd = ChartBuilder().build(**REF_BIRTH)
    varga = VargaChartComputer().compute(cd, VargaLevel.D_9, VargaVariant.DEFAULT)
    dasa_opts = DasaOptions(start_variation="moon", sesham_method="moon")
    chart_dict = {
        "planets": {
            g: {"longitude": p.longitude, "speed": p.speed}
            for g, p in cd.planets.items()
        },
        "lagna_lon": cd.ascendant,
        "lat": cd.latitude,
        "lon": cd.longitude,
        "tz": cd.timezone,
    }
    raw_periods = VimsottariDasa(dasa_opts).compute(
        cd.julian_day, chart_dict, dasa_opts
    )
    panchanga_days = monthly_panchanga(
        1970, 4, 13.08, 80.27, 5.5, with_adjuncts=True
    )
    expected_day = next(d for d in panchanga_days if d.date == "1970-04-04")

    # --- Lagna ---
    lagna = result["lagna"]
    assert lagna["sign_index"] == int(cd.lagna.rasi)
    assert lagna["sign"] == cd.lagna.rasi.full_name
    assert lagna["longitude"] == pytest.approx(float(cd.ascendant), abs=1e-4)
    assert lagna["degree"] == pytest.approx(float(cd.lagna.degrees_in_rasi), abs=0.005)
    assert lagna["nakshatra"] == _upstream_nakshatra_label(cd.lagna.nakshatra)
    assert lagna["pada"] == int(cd.lagna.nakshatra_pada)
    assert lagna["lord"] == cd.lagna.rasi.lord

    # --- Planets ---
    assert [p["key"] for p in result["planets"]] == [
        g.full_name.lower() for g in service.GRAHA_ORDER
    ]
    lagna_index = int(cd.lagna.rasi)
    for entry, graha in zip(result["planets"], service.GRAHA_ORDER):
        planet = cd.planets[graha]
        sign_index = int(planet.rasi)
        assert entry["name"] == graha.full_name
        assert entry["short"] == graha.short_name
        assert entry["sign"] == planet.rasi.full_name
        assert entry["sign_index"] == sign_index
        assert entry["longitude"] == pytest.approx(float(planet.longitude), abs=1e-4)
        assert entry["degree"] == pytest.approx(
            float(planet.degrees_in_rasi), abs=0.005
        )
        assert entry["house"] == ((sign_index - lagna_index) % 12) + 1
        assert entry["nakshatra"] == _upstream_nakshatra_label(planet.nakshatra)
        assert entry["pada"] == int(planet.nakshatra_pada)
        assert entry["retrograde"] == bool(planet.is_retrograde)
        assert entry["dignity"] == str(planet.dignity)
        assert entry["speed"] == pytest.approx(float(planet.speed), abs=1e-4)

    # --- Houses ---
    cusps = list(cd.house_cusps)
    assert len(result["houses"]) == 12
    for index, house in enumerate(result["houses"]):
        assert house["house"] == index + 1
        assert house["sign_index"] == (lagna_index + index) % 12
        assert house["cusp_longitude"] == pytest.approx(float(cusps[index]), abs=1e-4)
        assert house["cusp_degree"] == pytest.approx(float(cusps[index]) % 30, abs=0.005)

    # --- Navamsa (D-9) ---
    nav = result["navamsa"]
    assert nav["lagna"]["sign_index"] == int(varga.lagna_position.rasi)
    assert nav["lagna"]["sign"] == varga.lagna_position.rasi.full_name
    assert nav["lagna"]["degree"] == pytest.approx(
        float(varga.lagna_position.degrees_in_rasi), abs=0.005
    )
    for entry, graha in zip(nav["planets"], service.GRAHA_ORDER):
        pos = varga.positions[graha]
        assert entry["key"] == graha.full_name.lower()
        assert entry["sign"] == pos.rasi.full_name
        assert entry["sign_index"] == int(pos.rasi)
        assert entry["degree"] == pytest.approx(float(pos.degrees_in_rasi), abs=0.005)

    # --- Vimshottari Dasha ---
    dasha = result["dasha"]
    assert dasha["system"] == "vimsottari"
    assert dasha["seed"] == "moon"
    assert dasha["total_years"] == 120
    assert len(dasha["mahadashas"]) == len(raw_periods) == 9
    for got, raw in zip(dasha["mahadashas"], raw_periods):
        assert got["lord"] == raw.lord_name
        assert got["start"] == raw.start_date.date().isoformat()
        assert got["end"] == raw.end_date.date().isoformat()
        assert got["years"] == pytest.approx(float(raw.duration_years), abs=0.006)
        assert len(got["sub_periods"]) == len(raw.sub_periods) == 9
        for got_sub, raw_sub in zip(got["sub_periods"], raw.sub_periods):
            assert got_sub["lord"] == raw_sub.lord_name
            assert got_sub["start"] == raw_sub.start_date.date().isoformat()
            assert got_sub["end"] == raw_sub.end_date.date().isoformat()
            assert got_sub["years"] == pytest.approx(
                float(raw_sub.duration_years), abs=0.006
            )
            assert "sub_periods" not in got_sub

    # --- Panchanga ---
    assert result["panchanga"] == dataclasses.asdict(expected_day)

    # --- Meta ---
    meta = result["meta"]
    assert meta["name"] == "Example"
    assert meta["date"] == "1970-04-04"
    assert meta["time"] == "23:18:20"
    assert meta["weekday"] == "Saturday"
    assert meta["timezone"] == "Asia/Kolkata"
    assert meta["tz_offset_hours"] == pytest.approx(5.5)
    assert meta["ayanamsa"] == "lahiri"
    assert meta["ayanamsa_value"] == pytest.approx(float(cd.ayanamsa_value), abs=1e-3)
    assert meta["nodes"] == "mean"
    assert meta["house_system"] == "Placidus"
    assert meta["input_time_seconds"] == 20
    assert meta["place"]["name"] == "Chennai"
    assert meta["ephemeris"]["files_installed"] is True
    assert isinstance(meta["ephemeris"]["swiss_files"], bool)
    assert meta["julian_day"] == pytest.approx(float(cd.julian_day), abs=1e-5)


def test_reference_chart_golden_values():
    """Stable reference values for the upstream example chart."""
    result = service.build_chart(dict(REF_PAYLOAD), as_of=AS_OF)

    lagna = result["lagna"]
    assert (lagna["sign"], lagna["degree_dms"], lagna["house"] if "house" in lagna else 1) == (
        "Sagittarius", "1°15′28″", 1,
    )
    assert lagna["nakshatra"] == "Mula" and lagna["pada"] == 1

    planets = {p["key"]: p for p in result["planets"]}
    assert (planets["sun"]["sign"], planets["sun"]["degree_dms"], planets["sun"]["house"]) == (
        "Pisces", "21°05′47″", 4,
    )
    assert (planets["moon"]["sign"], planets["moon"]["degree_dms"], planets["moon"]["house"]) == (
        "Pisces", "1°53′43″", 4,
    )
    assert planets["moon"]["nakshatra"] == "Purva Bhadrapada"
    assert planets["moon"]["pada"] == 4
    assert (planets["mars"]["sign"], planets["mars"]["house"], planets["mars"]["dignity"]) == (
        "Aries", 5, "own",
    )
    assert (planets["jupiter"]["sign"], planets["jupiter"]["house"], planets["jupiter"]["retrograde"]) == (
        "Libra", 11, True,
    )
    assert (planets["saturn"]["sign"], planets["saturn"]["house"], planets["saturn"]["dignity"]) == (
        "Aries", 5, "debilitated",
    )
    assert (planets["rahu"]["sign"], planets["rahu"]["house"]) == ("Aquarius", 3)
    assert (planets["ketu"]["sign"], planets["ketu"]["house"]) == ("Leo", 9)

    nav = result["navamsa"]
    assert nav["lagna"]["sign"] == "Aries"
    nav_signs = {p["key"]: p["sign"] for p in nav["planets"]}
    assert nav_signs == {
        "sun": "Capricorn", "moon": "Cancer", "mars": "Sagittarius",
        "mercury": "Taurus", "jupiter": "Sagittarius", "venus": "Gemini",
        "saturn": "Leo", "rahu": "Pisces", "ketu": "Virgo",
    }

    current = result["dasha"]["current"]
    assert current["as_of"] == "2026-12-17"
    assert current["mahadasha"] == {
        "lord": "Venus", "start": "2014-12-25", "end": "2034-12-25", "years": 20.0,
    }
    assert current["antardasha"] == {
        "lord": "Jupiter", "start": "2025-02-23", "end": "2027-10-25", "years": 2.67,
    }

    panchanga = result["panchanga"]
    assert panchanga["date"] == "1970-04-04"
    assert panchanga["weekday"] == "Sat"
    assert panchanga["tithi"] == "Trayodashi"
    assert panchanga["paksha"] == "Krishna"
    assert panchanga["nakshatra"] == "Purva Bhadrapada"
    assert panchanga["yoga"] == "Shukla"
    assert panchanga["karana"] == "Vanija"
    assert panchanga["sunrise"] == "06:03"
    assert panchanga["sunset"] == "18:20"
    assert panchanga["moon_sign"] == "Aq"
    assert panchanga["rahu_kalam"] == "09:07-10:39"
    assert panchanga["gulika_kalam"] == "06:03-07:35"
    assert panchanga["yama_gandam"] == "13:44-15:16"
    assert panchanga["varjya1"] == "09:32-11:00"
    assert panchanga["varjya2"] == "—"
    assert panchanga["durmuhurta1"] == "06:03-06:52"
    assert panchanga["durmuhurta2"] == "18:20-19:07"


def test_current_period_none_outside_dasha_span():
    rasi = service.build_chart(dict(REF_PAYLOAD), as_of=date(1960, 1, 1))
    assert rasi["dasha"]["current"] is None
    later = service.build_chart(dict(REF_PAYLOAD), as_of=date(2090, 1, 1))
    assert later["dasha"]["current"] is None


def test_time_mm_ss_and_seconds_are_preserved():
    payload = dict(REF_PAYLOAD, time="23:18")
    result = service.build_chart(payload, as_of=AS_OF)
    assert result["meta"]["time"] == "23:18"
    assert result["meta"]["input_time_seconds"] == 0
    # Same instant as 23:18:00 (not 23:18:20).
    assert result["meta"]["julian_day"] != pytest.approx(
        service.build_chart(dict(REF_PAYLOAD), as_of=AS_OF)["meta"]["julian_day"],
        abs=1e-6,
    )


# ---------------------------------------------------------------------------
# Validation helper tests
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Asia/Kolkata", "Asia/Kolkata"),
        ("  Asia/Kolkata  ", "Asia/Kolkata"),
        ("America/New_York", "America/New_York"),
        ("UTC", "UTC"),
        ("Z", "UTC"),
        ("GMT", "UTC"),
        ("+05:30", "+05:30"),
        ("+0530", "+05:30"),
        ("+5", "+05:00"),
        ("-05:00", "-05:00"),
        ("-0500", "-05:00"),
        ("+00:00", "+00:00"),
        ("+14:00", "+14:00"),
        ("-14:00", "-14:00"),
        ("+5:45", "+05:45"),
    ],
)
def test_normalize_timezone_valid(raw, expected):
    assert service.normalize_timezone(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "", "   ", "IST", "Mars/Olympus", "-5.5", "5.5", "+15:00",
        "+14:30", "+05:60", "+5:3", "05:30", "UTC+5", "Asia/Kolkata/",
    ],
)
def test_normalize_timezone_invalid(raw):
    with pytest.raises(ValueError):
        service.normalize_timezone(raw)


@pytest.mark.parametrize(
    "hours, expected",
    [
        (5.5, "+05:30"), (-5.0, "-05:00"), (0.0, "+00:00"),
        (-0.0, "+00:00"), (5.75, "+05:45"), (14.0, "+14:00"), (-14.0, "-14:00"),
    ],
)
def test_offset_to_tz_string(hours, expected):
    assert service.offset_to_tz_string(hours) == expected


def test_east_offset_hours_handles_dst_and_iso_offsets():
    summer = datetime(1990, 7, 4, 12, 0)
    winter = datetime(1990, 1, 4, 12, 0)
    assert service.east_offset_hours("America/New_York", summer) == -4.0
    assert service.east_offset_hours("America/New_York", winter) == -5.0
    assert service.east_offset_hours("+05:30", summer) == 5.5
    assert service.east_offset_hours("-05:00", summer) == -5.0
    assert service.east_offset_hours("Asia/Kolkata", summer) == 5.5


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("1970-04-04", date(1970, 4, 4)),
        ("2000-02-29", date(2000, 2, 29)),
        ("1800-01-01", date(1800, 1, 1)),
        ("2399-12-31", date(2399, 12, 31)),
    ],
)
def test_parse_date_valid(raw, expected):
    assert service.parse_date(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["", "1970-4-4", "1970-02-30", "1900-02-29", "1799-12-31", "2400-01-01",
     "04-04-1970", "1970/04/04", None],
)
def test_parse_date_invalid(raw):
    with pytest.raises(ValueError):
        service.parse_date(raw)


@pytest.mark.parametrize(
    "raw, expected_hms, label",
    [
        ("00:00", (0, 0, 0), "00:00"),
        ("23:18", (23, 18, 0), "23:18"),
        ("23:18:20", (23, 18, 20), "23:18:20"),
        ("9:05", (9, 5, 0), "09:05"),
        ("23:59:59", (23, 59, 59), "23:59:59"),
    ],
)
def test_parse_time_valid(raw, expected_hms, label):
    h, m, s, _hour, got_label = service.parse_time(raw)
    assert (h, m, s) == expected_hms
    assert got_label == label


@pytest.mark.parametrize(
    "raw",
    ["", "24:00", "12:60", "12:00:60", "12", "12:0", "ab:cd", "12:00:00:00",
     "1:2:3:4", None, "-01:00"],
)
def test_parse_time_invalid(raw):
    with pytest.raises(ValueError):
        service.parse_time(raw)


def test_resolve_birth_place_errors():
    with pytest.raises(ValueError, match="provide a birth place"):
        service.resolve_birth_place({})
    with pytest.raises(ValueError, match="provide both latitude and longitude"):
        service.resolve_birth_place({"latitude": 13.08})
    with pytest.raises(ValueError, match="provide both latitude and longitude"):
        service.resolve_birth_place({"longitude": 80.27})
    with pytest.raises(ValueError, match="timezone is required"):
        service.resolve_birth_place({"latitude": 13.08, "longitude": 80.27})
    with pytest.raises(ValueError, match="place not found"):
        service.resolve_birth_place({"place": "Zzzzznotacity"})


def test_resolve_birth_place_manual_coordinates():
    loc = service.resolve_birth_place(
        {"place": "Somewhere", "latitude": 13.08, "longitude": 80.27,
         "timezone": "+05:30"}
    )
    assert loc == {
        "latitude": 13.08, "longitude": 80.27, "timezone": "+05:30",
        "place": {
            "name": "Somewhere", "country": "", "latitude": 13.08,
            "longitude": 80.27, "timezone": "+05:30",
        },
    }
    no_place = service.resolve_birth_place(
        {"latitude": -33.86, "longitude": 151.21, "timezone": "Australia/Sydney"}
    )
    assert no_place["place"] is None
    assert no_place["timezone"] == "Australia/Sydney"


def test_resolve_birth_place_from_atlas():
    loc = service.resolve_birth_place({"place": "Chennai"})
    assert loc["place"]["name"] == "Chennai"
    assert loc["place"]["country"] == "IN"
    assert loc["latitude"] == pytest.approx(13.08784, abs=1e-4)
    assert loc["longitude"] == pytest.approx(80.27847, abs=1e-4)
    assert loc["timezone"] == "+05:30"


# ---------------------------------------------------------------------------
# Service error cases
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "patch",
    [
        {"ayanamsa": "not_an_ayanamsa"},
        {"nodes": "banana"},
        {"date": "1970-02-30"},
        {"date": "1700-01-01"},
        {"time": "25:00"},
        {"latitude": 13.08, "longitude": 80.27, "timezone": "Mars/Olympus"},
        {"latitude": 13.08, "longitude": 80.27, "timezone": None},
        {"place": "Zzzzznotacity", "latitude": None, "longitude": None},
        {"latitude": 91.0, "longitude": 80.27, "timezone": "+05:30"},
        {"latitude": 13.08, "longitude": 181.0, "timezone": "+05:30"},
    ],
)
def test_build_chart_rejects_invalid_payloads(patch):
    payload = dict(REF_PAYLOAD)
    payload.update(patch)
    with pytest.raises(ValueError):
        service.build_chart(payload, as_of=AS_OF)


def test_build_chart_manual_coords_and_iana_timezone():
    base = dict(REF_PAYLOAD)
    for key in ("place", "latitude", "longitude", "timezone"):
        base.pop(key, None)
    payload = dict(base, latitude=13.08, longitude=80.27, timezone="Asia/Kolkata")
    result = service.build_chart(payload, as_of=AS_OF)
    assert result["meta"]["timezone"] == "Asia/Kolkata"
    assert result["meta"]["tz_offset_hours"] == pytest.approx(5.5)
    assert result["meta"]["place"] is None
    assert result["lagna"]["sign"] == "Sagittarius"
    assert result["planets"][0]["sign"] == "Pisces"

    offset = service.build_chart(
        dict(base, latitude=13.08, longitude=80.27, timezone="+05:30"), as_of=AS_OF
    )
    assert offset["meta"]["timezone"] == "+05:30"
    assert offset["meta"]["tz_offset_hours"] == pytest.approx(5.5)
    assert offset["planets"] == result["planets"]
    assert offset["lagna"] == result["lagna"]
    assert offset["navamsa"] == result["navamsa"]
    assert offset["dasha"] == result["dasha"]
    assert offset["panchanga"] == result["panchanga"]


def test_build_chart_place_only_uses_atlas_timezone():
    payload = {
        "date": "1970-04-04", "time": "23:18:20", "place": "Chennai",
        "ayanamsa": "lahiri", "nodes": "mean",
    }
    result = service.build_chart(payload, as_of=AS_OF)
    assert result["meta"]["timezone"] == "+05:30"
    assert result["meta"]["place"]["name"] == "Chennai"
    assert result["meta"]["place"]["country"] == "IN"
    assert result["lagna"]["sign"] == "Sagittarius"


def test_build_chart_nodes_true_and_alternate_ayanamsa():
    mean = service.build_chart(dict(REF_PAYLOAD), as_of=AS_OF)
    true_nodes = service.build_chart(dict(REF_PAYLOAD, nodes="true"), as_of=AS_OF)
    assert true_nodes["meta"]["nodes"] == "true"
    rahu_mean = next(p for p in mean["planets"] if p["key"] == "rahu")
    rahu_true = next(p for p in true_nodes["planets"] if p["key"] == "rahu")
    assert rahu_mean["longitude"] != rahu_true["longitude"]

    raman = service.build_chart(dict(REF_PAYLOAD, ayanamsa="raman"), as_of=AS_OF)
    assert raman["meta"]["ayanamsa"] == "raman"
    assert raman["meta"]["ayanamsa_value"] != pytest.approx(
        mean["meta"]["ayanamsa_value"], abs=1e-3
    )
    assert raman["planets"] != mean["planets"]


def test_build_chart_other_date_with_dst_timezone():
    payload = {
        "name": "Summer",
        "date": "1990-07-04",
        "time": "12:00",
        "latitude": 40.7128,
        "longitude": -74.0060,
        "timezone": "America/New_York",
        "ayanamsa": "lahiri",
        "nodes": "mean",
    }
    result = service.build_chart(payload, as_of=date(1990, 7, 4))
    assert result["meta"]["weekday"] == "Wednesday"
    assert result["meta"]["tz_offset_hours"] == pytest.approx(-4.0)
    assert len(result["planets"]) == 9
    assert len(result["houses"]) == 12
    assert result["dasha"]["current"] is not None
    assert result["panchanga"] is not None
    assert result["panchanga"]["date"] == "1990-07-04"


def test_options_and_places_payloads():
    options = service.get_options()
    assert options["default_ayanamsa"] == "lahiri"
    assert options["default_nodes"] == "mean"
    assert options["year_range"] == [1800, 2399]
    keys = [item["key"] for item in options["ayanamsas"]]
    assert keys[0] == "lahiri"
    assert "raman" in keys and "tropical" in keys
    assert len(keys) == len(set(keys))
    assert [item["key"] for item in options["nodes"]] == ["mean", "true"]
    assert options["defaults"]["place"] == "Chennai"

    places = service.search_places("Chennai", 8)
    assert places and places[0]["name"] == "Chennai"
    assert set(places[0]) == {"name", "country", "latitude", "longitude", "tz_offset", "timezone"}
    assert places[0]["timezone"] == "+05:30"
    assert service.search_places("a", 8) == []
    assert service.search_places("   ", 8) == []
    assert len(service.search_places("San", 2)) <= 2
