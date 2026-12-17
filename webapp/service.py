"""Calculation service for the OpenJyotish mobile web edition.

Every astrological number comes from the existing ``jhora`` engines through
``ChartBuilder``, ``VargaChartComputer``, ``VimsottariDasa`` and
``monthly_panchanga``. This module only validates/normalises request-level
concerns (timezones, place lookup) and serialises the results as
JSON-friendly dictionaries. Nothing here re-implements astrology.

Swiss Ephemeris keeps process-global state (ephemeris path, sidereal mode),
so all engine calls are serialised through ``_COMPUTE_LOCK``. FastAPI runs
sync endpoints in a thread pool; the lock keeps concurrent requests from
swapping each other's ayanamsa.
"""

from __future__ import annotations

import dataclasses
import logging
import re
import sqlite3
import threading
from functools import lru_cache
from datetime import date, datetime
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

import swisseph as swe

from jhora.calc.monthly_panchanga import monthly_panchanga
from jhora.charts.chart import ChartBuilder
from jhora.charts.varga import VargaChartComputer
from jhora.dasas.base import DasaOptions
from jhora.dasas.vimsottari import VimsottariDasa
from jhora.ephemeris.swe import SIDMODE_MAP
from jhora.io.atlas import AtlasReader
from jhora.paths import ephe_available
from jhora.types.graha import Graha
from jhora.types.rasi import Rasi
from jhora.types.varga import VargaLevel, VargaVariant

logger = logging.getLogger("webapp.service")

YEAR_MIN = 1800
YEAR_MAX = 2399

#: Fixed display order used throughout the web edition.
GRAHA_ORDER = (
    Graha.SUN, Graha.MOON, Graha.MARS, Graha.MERCURY,
    Graha.JUPITER, Graha.VENUS, Graha.SATURN, Graha.RAHU, Graha.KETU,
)

#: Ayanamsas offered in the UI. Each key is accepted by ``SweEngine``
#: (``SIDMODE_MAP``); validated below at import time.
AYANAMSAS = (
    ("lahiri", "Lahiri (Chitrapaksha)"),
    ("raman", "B. V. Raman"),
    ("krishnamurti", "Krishnamurti (KP)"),
    ("yukteshwar", "Yukteshwar"),
    ("jn_bhasin", "J. N. Bhasin"),
    ("fagan", "Fagan-Bradley"),
    ("de_luce", "De Luce"),
    ("usha_shashi", "Usha Shashi"),
    ("true_citra", "True Chitra"),
    ("true_pushya", "True Pushya"),
    ("aldebaran", "Aldebaran (15° Taurus)"),
    ("surya_siddhanta", "Surya Siddhanta"),
    ("aryabhata", "Aryabhata"),
    ("hipparchos", "Hipparchos"),
    ("sassanian", "Sassanian"),
    ("tropical", "Tropical (no ayanamsa)"),
)
assert all(key in SIDMODE_MAP for key, _ in AYANAMSAS)

_COMPUTE_LOCK = threading.Lock()
_OFFSET_RE = re.compile(r"^(?P<sign>[+-])(?P<h>\d{1,2})(?::?(?P<m>\d{2}))?$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_TIME_RE = re.compile(r"^(?P<h>\d{1,2}):(?P<m>\d{2})(?::(?P<s>\d{2}))?$")

PLACEHOLDER_EXAMPLE = {
    "name": "Example",
    "date": "1970-04-04",
    "time": "23:18:20",
    "place": "Chennai",
    "latitude": 13.08,
    "longitude": 80.27,
    "timezone": "Asia/Kolkata",
    "ayanamsa": "lahiri",
    "nodes": "mean",
}


# ---------------------------------------------------------------------------
# Small formatting helpers
# ---------------------------------------------------------------------------

def _dms(value: float) -> str:
    """Format degrees as ``D°MM′SS″`` clamped to the containing sign."""
    total_sec = int(round(max(0.0, float(value)) * 3600.0))
    if total_sec >= 30 * 3600:
        total_sec = 30 * 3600 - 1
    degrees, rem = divmod(total_sec, 3600)
    minutes, seconds = divmod(rem, 60)
    return f"{degrees}°{minutes:02d}′{seconds:02d}″"


def _nakshatra_label(nakshatra: Any) -> str:
    """Same label convention the upstream JSON export uses."""
    return str(nakshatra.name).replace("_", " ").title()


# ---------------------------------------------------------------------------
# Timezone + place resolution
# ---------------------------------------------------------------------------

def normalize_timezone(value: str) -> str:
    """Validate a timezone and return the form accepted by ``ChartBuilder``.

    Accepts IANA names (``Asia/Kolkata``) and ISO-8601 offsets (``+05:30``,
    ``-0500``, ``+5``). The legacy decimal JHD form (``-5.5``) is rejected on
    purpose: its sign convention is inverted relative to ISO offsets, which
    would be a trap for API callers.
    """
    if not isinstance(value, str):
        raise ValueError("timezone must be a string")
    tz = value.strip()
    if not tz:
        raise ValueError("timezone is required")
    if tz.upper() in ("Z", "UTC", "GMT"):
        return "UTC"
    if "/" in tz:
        try:
            ZoneInfo(tz)
        except Exception:
            raise ValueError(
                f"unknown IANA timezone {tz!r}; use e.g. Asia/Kolkata or an offset like +05:30"
            ) from None
        return tz
    match = _OFFSET_RE.match(tz)
    if not match:
        raise ValueError(
            f"invalid timezone {value!r}; use an IANA name like Asia/Kolkata or an offset like +05:30"
        )
    hours = int(match.group("h"))
    minutes = int(match.group("m") or 0)
    if minutes > 59 or hours > 14 or (hours == 14 and minutes > 0):
        raise ValueError("timezone offset must be between -14:00 and +14:00")
    return f"{match.group('sign')}{hours:02d}:{minutes:02d}"


def offset_to_tz_string(hours_east: float) -> str:
    """Convert signed hours east of UTC to an ISO offset string."""
    total_minutes = int(round(float(hours_east) * 60))
    sign = "+" if total_minutes >= 0 else "-"
    total_minutes = abs(total_minutes)
    h, m = divmod(total_minutes, 60)
    return f"{sign}{h:02d}:{m:02d}"


def east_offset_hours(tz: str, reference: datetime) -> float:
    """Signed hours EAST of UTC for a validated timezone at ``reference`` wall time."""
    return round(-ChartBuilder._parse_tz(tz, reference), 4)


def _fts_query(text: str) -> str:
    """Turn free text into a safe FTS5 prefix query (tokens quoted)."""
    tokens = re.findall(r"[^\W_]+", text, flags=re.UNICODE)[:6]
    return " ".join(f'"{token}"*' for token in tokens)


def search_places(query: str, limit: int = 8) -> List[Dict[str, Any]]:
    """Search the bundled GeoNames city atlas (SQLite FTS5)."""
    if not query or len(query.strip()) < 2:
        return []
    limit = max(1, min(int(limit), 20))
    fts = _fts_query(query)
    if not fts:
        return []
    try:
        cities = AtlasReader().search(fts, max_results=limit)
    except sqlite3.Error:
        logger.exception("city atlas search failed")
        return []
    return [
        {
            "name": c.name,
            "country": c.country,
            "latitude": round(c.latitude, 6),
            "longitude": round(c.longitude, 6),
            "tz_offset": round(c.tz_offset, 2),
            "timezone": offset_to_tz_string(c.tz_offset),
        }
        for c in cities
    ]


def get_options() -> Dict[str, Any]:
    """Metadata for the frontend: supported ayanamsas, nodes and ephemeris state."""
    return {
        "ayanamsas": [{"key": key, "label": label} for key, label in AYANAMSAS],
        "default_ayanamsa": "lahiri",
        "nodes": [
            {"key": "mean", "label": "Mean node"},
            {"key": "true", "label": "True node"},
        ],
        "default_nodes": "mean",
        "year_range": [YEAR_MIN, YEAR_MAX],
        "ephemeris_files": ephe_available() is not None,
        "defaults": dict(PLACEHOLDER_EXAMPLE),
    }


def ephemeris_files_installed() -> bool:
    return ephe_available() is not None


@lru_cache(maxsize=32)
def _panchanga_month(
    year: int, month: int, latitude: float, longitude: float, tz_east: float
) -> tuple:
    """Cached monthly panchanga table (the upstream engine computes all days)."""
    return tuple(
        monthly_panchanga(
            year, month, latitude, longitude, tz_east, with_adjuncts=True
        )
    )


# ---------------------------------------------------------------------------
# Request parsing
# ---------------------------------------------------------------------------

def parse_date(value: str) -> date:
    if not isinstance(value, str) or not _DATE_RE.match(value):
        raise ValueError("date must be in YYYY-MM-DD format")
    try:
        parsed = datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        raise ValueError("date must be a valid YYYY-MM-DD date") from None
    if not (YEAR_MIN <= parsed.year <= YEAR_MAX):
        raise ValueError(f"date year must be between {YEAR_MIN} and {YEAR_MAX}")
    return parsed


def parse_time(value: str) -> tuple:
    match = _TIME_RE.match(value) if isinstance(value, str) else None
    if not match:
        raise ValueError("time must be in 24-hour HH:MM or HH:MM:SS format")
    h = int(match.group("h"))
    m = int(match.group("m"))
    s = int(match.group("s") or 0)
    if not (0 <= h <= 23 and 0 <= m <= 59 and 0 <= s <= 59):
        raise ValueError("time must be between 00:00:00 and 23:59:59")
    label = f"{h:02d}:{m:02d}" + (f":{s:02d}" if match.group("s") is not None else "")
    return h, m, s, h + m / 60.0 + s / 3600.0, label


# ---------------------------------------------------------------------------
# Serialisers
# ---------------------------------------------------------------------------

def _planet_entry(graha: Graha, planet: Any, lagna_sign_index: int) -> Dict[str, Any]:
    sign_index = int(planet.rasi)
    return {
        "key": graha.full_name.lower(),
        "name": graha.full_name,
        "short": graha.short_name,
        "longitude": round(float(planet.longitude), 4),
        "sign": planet.rasi.full_name,
        "sign_index": sign_index,
        "degree": round(float(planet.degrees_in_rasi), 2),
        "degree_dms": _dms(planet.degrees_in_rasi),
        "house": ((sign_index - lagna_sign_index) % 12) + 1,
        "nakshatra": _nakshatra_label(planet.nakshatra),
        "pada": int(planet.nakshatra_pada),
        "retrograde": bool(planet.is_retrograde),
        "dignity": str(planet.dignity),
        "speed": round(float(planet.speed), 4),
    }


def _varga_entry(graha: Graha, position: Any) -> Dict[str, Any]:
    return {
        "key": graha.full_name.lower(),
        "name": graha.full_name,
        "short": graha.short_name,
        "sign": position.rasi.full_name,
        "sign_index": int(position.rasi),
        "degree": round(float(position.degrees_in_rasi), 2),
        "degree_dms": _dms(position.degrees_in_rasi),
    }


def _dasha_period(period: Any, include_sub: bool) -> Dict[str, Any]:
    entry: Dict[str, Any] = {
        "lord": period.lord_name,
        "start": period.start_date.date().isoformat(),
        "end": period.end_date.date().isoformat(),
        "years": round(float(period.duration_years), 2),
    }
    if include_sub and period.sub_periods:
        entry["sub_periods"] = [
            _dasha_period(sub, include_sub=False) for sub in period.sub_periods
        ]
    return entry


def _current_period(mahadashas: List[Dict[str, Any]], as_of: date) -> Optional[Dict[str, Any]]:
    iso = as_of.isoformat()
    for md in mahadashas:
        if md["start"] <= iso <= md["end"]:
            current = {
                "as_of": iso,
                "mahadasha": {k: md[k] for k in ("lord", "start", "end", "years")},
                "antardasha": None,
            }
            for ad in md.get("sub_periods", []):
                if ad["start"] <= iso <= ad["end"]:
                    current["antardasha"] = {k: ad[k] for k in ("lord", "start", "end", "years")}
                    break
            return current
    return None


# ---------------------------------------------------------------------------
# Main calculation entry point
# ---------------------------------------------------------------------------

def resolve_birth_place(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Work out latitude, longitude, timezone and display place for a request."""
    latitude = payload.get("latitude")
    longitude = payload.get("longitude")
    raw_place = payload.get("place")
    place_text = raw_place.strip() if isinstance(raw_place, str) else ""
    timezone = payload.get("timezone")

    if (latitude is None) != (longitude is None):
        raise ValueError("provide both latitude and longitude, or a place name")

    if latitude is not None and longitude is not None:
        try:
            latitude = float(latitude)
            longitude = float(longitude)
        except (TypeError, ValueError):
            raise ValueError("latitude and longitude must be numbers") from None
        if not (-90.0 <= latitude <= 90.0):
            raise ValueError("latitude must be between -90 and 90")
        if not (-180.0 <= longitude <= 180.0):
            raise ValueError("longitude must be between -180 and 180")
        if timezone is None or (isinstance(timezone, str) and not timezone.strip()):
            raise ValueError("timezone is required when latitude and longitude are supplied")
        tz = normalize_timezone(timezone)
        place_info = (
            {"name": place_text, "country": "", "latitude": latitude,
             "longitude": longitude, "timezone": tz}
            if place_text else None
        )
        return {"latitude": latitude, "longitude": longitude,
                "timezone": tz, "place": place_info}

    if place_text:
        matches = search_places(place_text, limit=1)
        if not matches:
            raise ValueError(f"place not found in the city atlas: {place_text!r}")
        match = matches[0]
        tz = normalize_timezone(timezone) if timezone else match["timezone"]
        place_info = {
            "name": match["name"],
            "country": match["country"],
            "latitude": match["latitude"],
            "longitude": match["longitude"],
            "timezone": tz,
        }
        return {"latitude": match["latitude"], "longitude": match["longitude"],
                "timezone": tz, "place": place_info}

    raise ValueError("provide a birth place or both latitude and longitude")


def build_chart(payload: Dict[str, Any], as_of: Optional[date] = None) -> Dict[str, Any]:
    """Compute the complete web-edition bundle for validated birth details."""
    ayanamsa = str(payload.get("ayanamsa", "lahiri") or "lahiri").strip().lower()
    if ayanamsa not in SIDMODE_MAP:
        raise ValueError(
            "unknown ayanamsa; supported: " + ", ".join(key for key, _ in AYANAMSAS)
        )
    nodes = str(payload.get("nodes", "mean") or "mean").strip().lower()
    if nodes not in ("mean", "true"):
        raise ValueError("nodes must be 'mean' or 'true'")

    birth_date = parse_date(payload.get("date", ""))
    hh, mm, ss, hour, time_label = parse_time(payload.get("time", ""))
    location = resolve_birth_place(payload)
    latitude = location["latitude"]
    longitude = location["longitude"]
    tz = location["timezone"]
    place_info = location["place"]

    year, month, day = birth_date.year, birth_date.month, birth_date.day
    ref_dt = datetime(year, month, day, hh, mm)
    tz_east = east_offset_hours(tz, ref_dt)

    with _COMPUTE_LOCK:
        builder = ChartBuilder()
        cd = builder.build(
            year=year, month=month, day=day, hour=hour,
            lat=latitude, lon=longitude, tz=tz,
            ayanamsa=ayanamsa, nodes=nodes,
        )

        lagna_sign_index = int(cd.lagna.rasi)
        lagna = {
            "longitude": round(float(cd.ascendant), 4),
            "sign": cd.lagna.rasi.full_name,
            "sign_index": lagna_sign_index,
            "degree": round(float(cd.lagna.degrees_in_rasi), 2),
            "degree_dms": _dms(cd.lagna.degrees_in_rasi),
            "nakshatra": _nakshatra_label(cd.lagna.nakshatra),
            "pada": int(cd.lagna.nakshatra_pada),
            "lord": cd.lagna.rasi.lord,
        }

        planets = [
            _planet_entry(graha, cd.planets[graha], lagna_sign_index)
            for graha in GRAHA_ORDER
        ]

        cusps = list(cd.house_cusps)
        houses = []
        for index in range(12):
            sign_index = (lagna_sign_index + index) % 12
            rasi = Rasi(sign_index)
            cusp = float(cusps[index]) if index < len(cusps) else None
            houses.append({
                "house": index + 1,
                "sign": rasi.full_name,
                "sign_index": sign_index,
                "sign_short": rasi.short_name,
                "lord": rasi.lord,
                "cusp_longitude": round(cusp, 4) if cusp is not None else None,
                "cusp_degree": round(cusp % 30, 2) if cusp is not None else None,
                "cusp_sign": Rasi.from_longitude(cusp).full_name if cusp is not None else None,
            })

        # Navamsa (D-9) — same computer the CLI `navamsa` / `varga` commands use.
        varga = VargaChartComputer().compute(cd, VargaLevel.D_9, VargaVariant.DEFAULT)
        navamsa = {
            "lagna": {
                "sign": varga.lagna_position.rasi.full_name,
                "sign_index": int(varga.lagna_position.rasi),
                "degree": round(float(varga.lagna_position.degrees_in_rasi), 2),
                "degree_dms": _dms(varga.lagna_position.degrees_in_rasi),
            },
            "planets": [
                _varga_entry(graha, varga.positions[graha]) for graha in GRAHA_ORDER
            ],
        }

        # Vimshottari dasha — default Moon seed, same options the CLI defaults to.
        dasa_opts = DasaOptions(start_variation="moon", sesham_method="moon")
        chart_dict = {
            "planets": {
                graha: {"longitude": p.longitude, "speed": p.speed}
                for graha, p in cd.planets.items()
            },
            "lagna_lon": cd.ascendant,
            "lat": cd.latitude,
            "lon": cd.longitude,
            "tz": cd.timezone,
        }
        raw_periods = VimsottariDasa(dasa_opts).compute(cd.julian_day, chart_dict, dasa_opts)
        mahadashas = [_dasha_period(period, include_sub=True) for period in raw_periods]
        dasha = {
            "system": "vimsottari",
            "seed": "moon",
            "total_years": 120,
            "current": _current_period(mahadashas, as_of or date.today()),
            "mahadashas": mahadashas,
        }

        # Panchanga for the civil birth day (monthly table sliced to that date).
        panchanga = None
        try:
            days = _panchanga_month(
                year, month, float(latitude), float(longitude), float(tz_east)
            )
            target = birth_date.isoformat()
            day_entry = next((d for d in days if d.date == target), None)
            if day_entry is not None:
                panchanga = dataclasses.asdict(day_entry)
        except Exception:
            logger.exception("panchanga calculation failed for %s", birth_date.isoformat())

        # Which ephemeris actually answered: Swiss .se1 files or Moshier fallback?
        swiss_used = False
        try:
            result = swe.calc_ut(
                cd.julian_day, swe.SUN, swe.FLG_SWIEPH | swe.FLG_SPEED | swe.FLG_SIDEREAL
            )
            swiss_used = bool(result[1] & swe.FLG_SWIEPH)
        except Exception:
            logger.exception("ephemeris source probe failed")

        meta = {
            "name": str(payload.get("name", "") or "").strip(),
            "date": birth_date.isoformat(),
            "time": time_label,
            "weekday": cd.birth_date.strftime("%A"),
            "latitude": round(latitude, 6),
            "longitude": round(longitude, 6),
            "timezone": tz,
            "tz_offset_hours": tz_east,
            "ayanamsa": ayanamsa,
            "ayanamsa_value": round(float(cd.ayanamsa_value), 4),
            "nodes": nodes,
            "julian_day": round(float(cd.julian_day), 6),
            "house_system": "Placidus",
            "ephemeris": {
                "swiss_files": swiss_used,
                "files_installed": ephe_available() is not None,
            },
            "place": place_info,
            "input_time_seconds": ss,
        }

    return {
        "meta": meta,
        "lagna": lagna,
        "planets": planets,
        "houses": houses,
        "navamsa": navamsa,
        "dasha": dasha,
        "panchanga": panchanga,
    }
