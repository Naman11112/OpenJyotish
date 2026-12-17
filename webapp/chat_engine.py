"""Deterministic, rule-based Vedic astrology assistant for the chat edition.

The assistant never invents planetary positions.  Every number it reports comes
from :func:`webapp.service.build_chart`, which wraps the existing jhora engines
and Swiss Ephemeris.  When birth details are missing it asks for them instead of
guessing.  Traditional interpretation is clearly separated from calculated
astronomy.

An optional LLM provider may be registered through :mod:`webapp.llm`, but this
module deliberately works without one.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from webapp import llm, service

REFERENCE_PROFILE = {
    "name": "Example",
    "date": "1970-04-04",
    "time": "23:18:20",
    "place": "Chennai",
    "ayanamsa": "lahiri",
    "nodes": "mean",
}

MAX_MESSAGE_CHARS = 4000

DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
TIME_RE = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)(?::([0-5]\d))?\b")
PLACE_RE = re.compile(
    r"(?:\bin\b|\bat\b|\bfrom\b|\bborn\s+in\b|में|जन्मस्थान|स्थान)\s+"
    r"([A-Za-z\u0900-\u097F][A-Za-z\u0900-\u097F .'\-]{1,60})",
    re.IGNORECASE,
)

PLANET_HI = {
    "sun": "सूर्य", "moon": "चंद्र", "mars": "मंगल", "mercury": "बुध",
    "jupiter": "गुरु", "venus": "शुक्र", "saturn": "शनि", "rahu": "राहु",
    "ketu": "केतु",
}
SIGN_HI = {
    "Aries": "मेष", "Taurus": "वृषभ", "Gemini": "मिथुन", "Cancer": "कर्क",
    "Leo": "सिंह", "Virgo": "कन्या", "Libra": "तुला", "Scorpio": "वृश्चिक",
    "Sagittarius": "धनु", "Capricorn": "मकर", "Aquarius": "कुम्भ", "Pisces": "मीन",
}

# Intent keywords.  Order matters: the first matching intent wins, so put the
# narrower topics before the generic "kundli/chart" bucket.
INTENTS: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("compare", ("compare", "comparison", "both charts", "two charts", "तुलना", "दोनों कुंडली")),
    ("dasha", ("dasha", "dasa", "vimshottari", "mahadasha", "antardasha", "विंशोत्तरी", "महादशा", "अंतर्दशा", "दशा")),
    ("panchang", ("panchang", "panchanga", "tithi", "पंचांग", "तिथि", "karana", "yoga", "sunrise", "सूर्योदय")),
    ("navamsa", ("navamsa", "navamsha", "d9", "d-9", "नवांश")),
    ("moon", ("moon sign", "moon", "chandra", "चंद्र", "चंद्रमा", "राशि", "rashi")),
    ("lagna", ("lagna", "ascendant", "rising sign", "लग्न", "उदय")),
    ("planets", ("planet", "planets", "graha", "ग्रह", "positions", "retrograde", "वक्री")),
    ("kundli", ("kundli", "kundali", "birth chart", "horoscope", "जन्म कुंडली", "कुंडली", "chart", "generate", "बनाओ")),
    ("help", ("help", "what can you", "how do", "मदद", "क्या कर", "कैसे")),
    ("greeting", ("hello", "hi", "hey", "namaste", "नमस्ते", "नमस्कार")),
)


def _has(text: str, words: Tuple[str, ...]) -> bool:
    for word in words:
        if all(ord(ch) < 128 for ch in word):
            if re.search(r"(?<![a-z0-9])" + re.escape(word) + r"(?![a-z0-9])", text):
                return True
        elif word in text:
            return True
    return False


def detect_intent(message: str) -> str:
    text = (message or "").strip().lower()
    if not text:
        return "help"
    for intent, words in INTENTS:
        if _has(text, words):
            return intent
    return "kundli"


def _clean_text(value: Any) -> str:
    return str(value or "").replace("\x00", "").strip()


PLACE_STOPWORDS = {
    "a", "an", "against", "and", "are", "at", "aur", "birth", "born", "chart", "charts", "compare",
    "comparison", "d9", "dasha", "dasamsa", "date", "detail", "details", "for",
    "from", "generate", "give", "graha", "horoscope", "in", "is", "jan", "kundali",
    "kundli", "lagna", "mahadasha", "make", "match", "me", "mera", "meri", "moon", "my",
    "navamsa", "on", "other", "panchang", "panchanga", "partner", "person", "planet",
    "planets", "please", "positions", "rashi", "second", "show", "sign", "sun",
    "tell", "the", "then", "time", "to", "today", "versus", "vimshottari", "vs",
    "what", "with", "of",
    "कुंडली", "जन्म", "तिथि", "समय", "स्थान", "मेरी", "मेरा", "बताओ", "बनाओ",
    "चंद्र", "राशि", "लग्न", "नवांश", "दशा", "पंचांग", "ग्रह", "स्थिति", "तुलना",
    "आज", "का", "की", "के", "में", "को", "से", "और", "बनाम", "दूसरी", "दूसरे", "व्यक्ति",
}


def _stopword_place_candidate(text: str) -> Optional[str]:
    stripped = DATE_RE.sub(" ", text)
    stripped = TIME_RE.sub(" ", stripped)
    tokens = re.findall(r"[A-Za-z\u0900-\u097F][A-Za-z\u0900-\u097F'.-]*", stripped)
    kept = [tok.strip(" .-") for tok in tokens if len(tok.strip(" .-")) >= 2]
    kept = [tok for tok in kept if tok.lower() not in PLACE_STOPWORDS]
    if not kept:
        return None
    kept = kept[-4:]
    for start in range(len(kept)):
        candidate = " ".join(kept[start:]).strip(" .-")
        if len(candidate) < 2 or len(candidate) > 60:
            continue
        try:
            if service.search_places(candidate, limit=1):
                return candidate
        except Exception:
            break
    fallback = " ".join(kept).strip(" .-")
    return fallback[:60] if fallback else None


def _profile_from_segment(segment: str) -> Optional[Dict[str, Any]]:
    date_match = DATE_RE.search(segment)
    time_match = TIME_RE.search(segment)
    if not date_match or not time_match:
        return None
    hh = int(time_match.group(1))
    mm = int(time_match.group(2))
    ss = int(time_match.group(3) or 0)
    profile: Dict[str, Any] = {
        "date": date_match.group(1),
        "time": f"{hh:02d}:{mm:02d}:{ss:02d}",
        "ayanamsa": "lahiri",
        "nodes": "mean",
    }
    place_match = PLACE_RE.search(segment)
    if place_match:
        place = place_match.group(1).strip(" .,-")
        place = DATE_RE.sub("", place).strip(" .,-")
        place = re.split(r"[,\n;]", place)[0].strip(" .-")
        if place:
            profile["place"] = place
    if not profile.get("place"):
        candidate = _stopword_place_candidate(segment)
        if candidate:
            profile["place"] = candidate
    return profile


def _profiles_from_message(message: str) -> List[Dict[str, Any]]:
    """Extract up to two chart profiles from explicit ISO date/time pairs."""
    text = _clean_text(message)
    if re.search(r"\b(example|sample|demo|उदाहरण)\b", text, re.IGNORECASE):
        return [dict(REFERENCE_PROFILE)]
    dates = list(DATE_RE.finditer(text))
    if not dates:
        return []
    profiles: List[Dict[str, Any]] = []
    for index, match in enumerate(dates[:2]):
        segment_end = dates[index + 1].start() if index + 1 < len(dates) else len(text)
        segment = text[match.start():segment_end]
        profile = _profile_from_segment(segment)
        if profile is not None:
            profiles.append(profile)
    return profiles


def _profile_from_message(message: str) -> Optional[Dict[str, Any]]:
    """Best-effort extraction of ISO date/time/place from a chat message.

    This is intentionally conservative: only explicit ISO dates and 24-hour
    times are accepted, and a place is only used when it follows a preposition
    such as "in" or "at" or when a leftover token matches the local atlas.
    """
    profiles = _profiles_from_message(message)
    return profiles[0] if profiles else None


def _profile_ready(profile: Optional[Dict[str, Any]]) -> bool:
    if not profile:
        return False
    if not profile.get("date") or not profile.get("time"):
        return False
    if profile.get("place"):
        return True
    return bool(profile.get("latitude") is not None and profile.get("longitude") is not None and profile.get("timezone"))


#: Public alias used by the API layer before storing a consent-gated profile.
profile_ready = _profile_ready


def _missing_fields(profile: Optional[Dict[str, Any]], lang: str) -> List[str]:
    profile = profile or {}
    missing: List[str] = []
    if not profile.get("date"):
        missing.append("date" if lang == "en" else "तिथि")
    if not profile.get("time"):
        missing.append("time" if lang == "en" else "समय")
    if not profile.get("place") and not (
        profile.get("latitude") is not None
        and profile.get("longitude") is not None
        and profile.get("timezone")
    ):
        missing.append("place" if lang == "en" else "स्थान")
    return missing


def _planet_name(planet: Dict[str, Any], lang: str) -> str:
    if lang == "hi":
        return PLANET_HI.get(str(planet.get("key", "")).lower(), str(planet.get("name", "")))
    return str(planet.get("name", ""))


def _sign_name(sign: Any, lang: str) -> str:
    value = str(sign or "")
    if lang == "hi":
        return SIGN_HI.get(value, value)
    return value


def _find_planet(chart: Dict[str, Any], key: str) -> Optional[Dict[str, Any]]:
    for planet in chart.get("planets", []):
        if str(planet.get("key", "")).lower() == key:
            return planet
    return None


def _card(chart: Dict[str, Any]) -> Dict[str, Any]:
    """Compact, serialisable chart summary stored with the assistant message."""
    meta = chart.get("meta", {})
    dasha = chart.get("dasha") or {}
    return {
        "meta": {
            "name": meta.get("name", ""),
            "date": meta.get("date", ""),
            "time": meta.get("time", ""),
            "place": meta.get("place"),
            "ayanamsa": meta.get("ayanamsa", "lahiri"),
            "nodes": meta.get("nodes", "mean"),
        },
        "lagna": chart.get("lagna"),
        "planets": chart.get("planets", []),
        "dasha_current": dasha.get("current"),
        "panchanga": chart.get("panchanga"),
        "navamsa_lagna": (chart.get("navamsa") or {}).get("lagna"),
    }


def _dasha_label(current: Optional[Dict[str, Any]], lang: str) -> str:
    if not current:
        return "—" if lang == "en" else "उपलब्ध नहीं"
    maha = (current.get("mahadasha") or {}).get("lord", "")
    antar = (current.get("antardasha") or {}).get("lord", "")
    return f"{maha} / {antar}" if antar else maha


def _planet_table(chart: Dict[str, Any], lang: str) -> str:
    if lang == "hi":
        head = "| ग्रह | राशि | अंश | भाव | नक्षत्र |\n|---|---|---|---|---|\n"
    else:
        head = "| Planet | Sign | Degree | House | Nakshatra |\n|---|---|---|---|---|\n"
    rows = []
    for planet in chart.get("planets", []):
        rows.append(
            "| {name} | {sign} | {degree} | {house} | {nak} |".format(
                name=_planet_name(planet, lang),
                sign=_sign_name(planet.get("sign"), lang),
                degree=planet.get("degree_dms", ""),
                house=planet.get("house", ""),
                nak=planet.get("nakshatra", ""),
            )
        )
    return head + "\n".join(rows)


def _footer(lang: str) -> str:
    if lang == "hi":
        return (
            "\n\n---\n"
            "*गणना: jhora + Swiss Ephemeris. यह खगोलीय स्थिति है; पारंपरिक "
            "व्याख्या वैज्ञानिक भविष्यवाणी नहीं है।*"
        )
    return (
        "\n\n---\n"
        "*Calculated with jhora + Swiss Ephemeris. This is astronomy; traditional "
        "interpretation is not a scientific prediction.*"
    )


def _chart_intro(chart: Dict[str, Any], lang: str) -> str:
    meta = chart.get("meta", {})
    lagna = chart.get("lagna") or {}
    moon = _find_planet(chart, "moon") or {}
    sun = _find_planet(chart, "sun") or {}
    dasha = chart.get("dasha") or {}
    name = meta.get("name") or ("आपकी" if lang == "hi" else "Your")
    if lang == "hi":
        return (
            f"## {name} की जन्म कुंडली\n\n"
            f"- **लग्न:** {_sign_name(lagna.get('sign'), lang)} {lagna.get('degree_dms', '')} "
            f"({lagna.get('nakshatra', '')}, चरण {lagna.get('pada', '')})\n"
            f"- **चंद्र:** {_sign_name(moon.get('sign'), lang)} {moon.get('degree_dms', '')} — "
            f"{moon.get('nakshatra', '')}, चरण {moon.get('pada', '')}\n"
            f"- **सूर्य:** {_sign_name(sun.get('sign'), lang)} {sun.get('degree_dms', '')}\n"
            f"- **वर्तमान विंशोत्तरी दशा:** {_dasha_label(dasha.get('current'), lang)} "
            f"(as of {(dasha.get('current') or {}).get('as_of', '')})\n"
        )
    return (
        f"## {name} birth chart\n\n"
        f"- **Lagna:** {_sign_name(lagna.get('sign'), lang)} {lagna.get('degree_dms', '')} "
        f"({lagna.get('nakshatra', '')}, pada {lagna.get('pada', '')})\n"
        f"- **Moon:** {_sign_name(moon.get('sign'), lang)} {moon.get('degree_dms', '')} — "
        f"{moon.get('nakshatra', '')}, pada {moon.get('pada', '')}\n"
        f"- **Sun:** {_sign_name(sun.get('sign'), lang)} {sun.get('degree_dms', '')}\n"
        f"- **Current Vimshottari dasha:** {_dasha_label(dasha.get('current'), lang)} "
        f"(as of {(dasha.get('current') or {}).get('as_of', '')})\n"
    )


def _panchang_lines(chart: Dict[str, Any], lang: str) -> str:
    pan = chart.get("panchanga")
    if not pan:
        return "Panchang could not be computed for this birth date." if lang == "en" else "इस जन्म तिथि के लिए पंचांग उपलब्ध नहीं है।"
    fields = [
        ("तिथि" if lang == "hi" else "Tithi", pan.get("tithi")),
        ("पक्ष" if lang == "hi" else "Paksha", pan.get("paksha")),
        ("नक्षत्र" if lang == "hi" else "Nakshatra", pan.get("nakshatra")),
        ("योग" if lang == "hi" else "Yoga", pan.get("yoga")),
        ("करण" if lang == "hi" else "Karana", pan.get("karana")),
        ("सूर्योदय" if lang == "hi" else "Sunrise", pan.get("sunrise")),
        ("सूर्यास्त" if lang == "hi" else "Sunset", pan.get("sunset")),
        ("राहु काल" if lang == "hi" else "Rahu Kalam", pan.get("rahu_kalam")),
    ]
    lines = ["| {k} | {v} |".format(k=k, v=v or "—") for k, v in fields]
    return "| | |\n|---|---|\n" + "\n".join(lines)


def _suggestions(intent: str, lang: str, has_profile: bool) -> List[str]:
    if not has_profile:
        if lang == "hi":
            return ["उदाहरण: 1970-04-04 23:18 Chennai", "मेरी कुंडली बनाओ", "पंचांग बताओ"]
        return ["Try: 1970-04-04 23:18 Chennai", "Generate my Kundli", "Show today's Panchang"]
    if lang == "hi":
        table = {
            "kundli": ["मेरा लग्न बताओ", "चंद्र राशि", "नवांश कुंडली", "विंशोत्तरी दशा"],
            "lagna": ["चंद्र राशि बताओ", "ग्रह स्थिति", "नवांश कुंडली"],
            "moon": ["लग्न बताओ", "नक्षत्र", "विंशोत्तरी दशा"],
            "navamsa": ["राशि कुंडली", "ग्रह स्थिति", "दशा"],
            "dasha": ["अगली महादशा", "अंतर्दशा", "पंचांग"],
            "panchang": ["ग्रह स्थिति", "विंशोत्तरी दशा", "लग्न"],
            "planets": ["चंद्र राशि", "नवांश", "दशा"],
        }
        return table.get(intent, ["मेरी कुंडली", "पंचांग", "विंशोत्तरी दशा"])
    table = {
        "kundli": ["What is my Lagna?", "Moon sign", "Navamsa chart", "Vimshottari dasha"],
        "lagna": ["Moon sign", "Planetary positions", "Navamsa chart"],
        "moon": ["Lagna", "Nakshatra", "Vimshottari dasha"],
        "navamsa": ["Rasi chart", "Planetary positions", "Dasha"],
        "dasha": ["Next Mahadasha", "Antardasha", "Panchang"],
        "panchang": ["Planetary positions", "Vimshottari dasha", "Lagna"],
        "planets": ["Moon sign", "Navamsa", "Dasha"],
    }
    return table.get(intent, ["My Kundli", "Panchang", "Vimshottari dasha"])


def _needs_details(lang: str, missing: List[str]) -> str:
    if lang == "hi":
        return (
            "कुंडली की गणना के लिए मुझे ये विवरण चाहिए:\n\n"
            "- जन्म तिथि (YYYY-MM-DD)\n"
            "- जन्म समय (24-घंटे, जैसे 23:18)\n"
            "- जन्म स्थान (शहर)\n\n"
            "आप ऐसे लिख सकते हैं: `1970-04-04 23:18 Chennai`.\n\n"
            f"अभी गायब: **{', '.join(missing)}**."
        )
    return (
        "To calculate the chart I need:\n\n"
        "- Date of birth (YYYY-MM-DD)\n"
        "- Time of birth (24-hour, e.g. 23:18)\n"
        "- Birth place (city)\n\n"
        "You can type it like: `1970-04-04 23:18 Chennai`.\n\n"
        f"Missing right now: **{', '.join(missing)}**."
    )


def _help_text(lang: str) -> str:
    if lang == "hi":
        return (
            "## OpenJyotish सहायक\n\n"
            "मैं मौजूदा jhora इंजनों से गणना करके ये चीज़ें बता सकता हूँ:\n\n"
            "- जन्म कुंडली (D-1) और नवांश (D-9)\n"
            "- लग्न, चंद्र राशि, सूर्य और सभी ग्रहों की स्थिति\n"
            "- विंशोत्तरी महादशा/अंतर्दशा\n"
            "- जन्म-दिन का पंचांग\n"
            "- दो कुंडलियों की तुलना (दूसरे व्यक्ति का विवरण दें)\n\n"
            "जन्म विवरण ऐसे लिखें: `1970-04-04 23:18 Chennai`.\n\n"
            "मैं गणना और पारंपरिक व्याख्या को अलग रखता हूँ; कोई भविष्यवाणी वैज्ञानिक तथ्य के रूप में नहीं दी जाती।"
        )
    return (
        "## OpenJyotish assistant\n\n"
        "I calculate with the existing jhora engines and can help with:\n\n"
        "- Birth chart (D-1) and Navamsa (D-9)\n"
        "- Lagna, Moon sign, Sun and all planetary positions\n"
        "- Vimshottari Mahadasha / Antardasha\n"
        "- Birth-day Panchang\n"
        "- Comparing two charts (provide the second person's details)\n\n"
        "Type birth details like: `1970-04-04 23:18 Chennai`.\n\n"
        "I keep calculated astronomy separate from traditional interpretation; no prediction is presented as scientific fact."
    )


def _greeting_text(lang: str) -> str:
    if lang == "hi":
        return (
            "नमस्ते! मैं OpenJyotish सहायक हूँ। अपनी जन्म तिथि, समय और स्थान बताइए, "
            "मैं jhora इंजनों से कुंडली की गणना करूँगा।\n\n"
            "उदाहरण: `1970-04-04 23:18 Chennai`."
        )
    return (
        "Namaste! I am the OpenJyotish assistant. Tell me your birth date, time and place "
        "and I will calculate the chart with the jhora engines.\n\n"
        "Example: `1970-04-04 23:18 Chennai`."
    )


def _compare(chart_a: Dict[str, Any], chart_b: Dict[str, Any], lang: str) -> str:
    rows = []
    for label, a, b in (
        ("Lagna" if lang == "en" else "लग्न", chart_a.get("lagna"), chart_b.get("lagna")),
        ("Moon" if lang == "en" else "चंद्र", _find_planet(chart_a, "moon"), _find_planet(chart_b, "moon")),
        ("Sun" if lang == "en" else "सूर्य", _find_planet(chart_a, "sun"), _find_planet(chart_b, "sun")),
    ):
        rows.append(
            "| {label} | {a} | {b} |".format(
                label=label,
                a=f"{_sign_name((a or {}).get('sign'), lang)} {(a or {}).get('degree_dms', '')}",
                b=f"{_sign_name((b or {}).get('sign'), lang)} {(b or {}).get('degree_dms', '')}",
            )
        )
    dasha_a = _dasha_label((chart_a.get("dasha") or {}).get("current"), lang)
    dasha_b = _dasha_label((chart_b.get("dasha") or {}).get("current"), lang)
    rows.append(f"| {'Dasha' if lang == 'en' else 'दशा'} | {dasha_a} | {dasha_b} |")
    head = "| | Chart A | Chart B |\n|---|---|---|\n" if lang == "en" else "| | कुंडली A | कुंडली B |\n|---|---|---|\n"
    title = "## Chart comparison\n\n" if lang == "en" else "## कुंडली तुलना\n\n"
    return title + head + "\n".join(rows)


def _build(profile: Dict[str, Any]) -> Dict[str, Any]:
    payload = {
        "name": profile.get("name", ""),
        "date": profile.get("date", ""),
        "time": profile.get("time", ""),
        "place": profile.get("place"),
        "latitude": profile.get("latitude"),
        "longitude": profile.get("longitude"),
        "timezone": profile.get("timezone"),
        "ayanamsa": profile.get("ayanamsa", "lahiri"),
        "nodes": profile.get("nodes", "mean"),
    }
    return service.build_chart(payload)


def _explain(intent: str, lang: str) -> str:
    if lang == "hi":
        return {
            "lagna": "लग्न जन्म क्षण पर पूर्वी क्षितिज पर उदित राशि है; यह भाव-व्यवस्था का आधार है।",
            "moon": "चंद्र राशि चंद्रमा की उस समय की स्थिति है; विंशोत्तरी दशा भी चंद्र नक्षत्र से बनती है।",
            "navamsa": "नवांश (D-9) प्रत्येक राशि को नौ भागों में बाँटकर बनने वाली वर्ग कुंडली है।",
            "dasha": "विंशोत्तरी दशा चंद्र के नक्षत्र से आरंभ होकर 120 वर्षों का चक्र बनाती है।",
            "panchang": "पंचांग में तिथि, नक्षत्र, योग, करण और सूर्योदय-सूर्यास्त जैसे तत्व आते हैं।",
        }.get(intent, "यह उत्तर jhora इंजनों की गणना पर आधारित है।")
    return {
        "lagna": "The Lagna is the zodiac sign rising on the eastern horizon at birth; it anchors the house system.",
        "moon": "The Moon sign is the Moon's zodiac position at birth; Vimshottari dasha is seeded from its nakshatra.",
        "navamsa": "Navamsa (D-9) divides each sign into nine parts and is a standard varga chart.",
        "dasha": "Vimshottari dasha is a 120-year cycle seeded from the Moon's nakshatra at birth.",
        "panchang": "Panchang covers tithi, nakshatra, yoga, karana and sunrise/sunset for the day.",
    }.get(intent, "This answer is based on calculations from the jhora engines.")


def respond(
    message: str,
    lang: str = "en",
    profile: Optional[Dict[str, Any]] = None,
    compare_with: Optional[Dict[str, Any]] = None,
    history: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Return an assistant reply with markdown content and safe metadata."""
    lang = "hi" if str(lang).lower().startswith("hi") else "en"
    text = _clean_text(message)[:MAX_MESSAGE_CHARS]
    intent = detect_intent(text)

    if intent == "help":
        return {
            "content": _help_text(lang),
            "meta": {
                "intent": "help", "lang": lang, "engine": "rule-based",
                "needs_details": False, "suggestions": _suggestions("help", lang, True),
                "explanation": _explain("help", lang),
            },
        }
    if intent == "greeting":
        return {
            "content": _greeting_text(lang),
            "meta": {
                "intent": "greeting", "lang": lang, "engine": "rule-based",
                "needs_details": True, "suggestions": _suggestions("greeting", lang, False),
                "explanation": _explain("greeting", lang),
            },
        }

    # Use an explicit profile first, then a consent-gated stored profile, then
    # a conservative extraction from the message itself.
    active = profile if _profile_ready(profile) else _profile_from_message(text)
    if intent == "compare" and not _profile_ready(compare_with):
        extracted = _profiles_from_message(text)
        if len(extracted) >= 2:
            if not _profile_ready(active):
                active = extracted[0]
            compare_with = extracted[1]
    if not _profile_ready(active):
        missing = _missing_fields(active, lang)
        return {
            "content": _needs_details(lang, missing),
            "meta": {
                "intent": intent, "lang": lang, "engine": "rule-based",
                "needs_details": True, "suggestions": _suggestions(intent, lang, False),
                "explanation": _explain(intent, lang),
            },
        }

    try:
        chart = _build(active)
    except ValueError as exc:
        content = (
            f"मैं यह कुंडली नहीं बना सका: {exc}. कृपया तिथि, समय और स्थान जाँचें."
            if lang == "hi"
            else f"I could not build that chart: {exc}. Please check the date, time and place."
        )
        return {
            "content": content,
            "meta": {
                "intent": intent, "lang": lang, "engine": "rule-based",
                "needs_details": True, "suggestions": _suggestions(intent, lang, False),
                "explanation": _explain(intent, lang),
            },
        }
    except Exception:
        content = (
            "गणना में त्रुटि हुई। कृपया विवरण जाँचकर फिर प्रयास करें."
            if lang == "hi"
            else "The calculation failed. Please check the details and try again."
        )
        return {
            "content": content,
            "meta": {
                "intent": intent, "lang": lang, "engine": "rule-based",
                "needs_details": False, "suggestions": _suggestions(intent, lang, True),
                "explanation": _explain(intent, lang),
            },
        }

    card = _card(chart)
    meta: Dict[str, Any] = {
        "intent": intent, "lang": lang, "engine": "rule-based",
        "needs_details": False, "chart": card,
        "suggestions": _suggestions(intent, lang, True),
        "explanation": _explain(intent, lang),
    }

    if intent == "compare":
        if not compare_with or not _profile_ready(compare_with):
            content = (
                "दूसरी कुंडली की तुलना के लिए दूसरे व्यक्ति की जन्म तिथि, समय और स्थान भी दें।"
                if lang == "hi"
                else "For a comparison, also provide the second person's birth date, time and place."
            )
            meta["needs_details"] = True
            meta["suggestions"] = _suggestions("compare", lang, False)
        else:
            try:
                other = _build(compare_with)
                content = _compare(chart, other, lang) + _footer(lang)
                meta["charts"] = [card, _card(other)]
            except ValueError as exc:
                content = (
                    f"दूसरी कुंडली नहीं बन सकी: {exc}."
                    if lang == "hi"
                    else f"The second chart could not be built: {exc}."
                )
                meta["needs_details"] = True
    elif intent == "lagna":
        lagna = chart.get("lagna") or {}
        if lang == "hi":
            content = (
                f"## लग्न\n\n**{_sign_name(lagna.get('sign'), lang)}** {lagna.get('degree_dms', '')} — "
                f"{lagna.get('nakshatra', '')}, चरण {lagna.get('pada', '')}. "
                f"राशि स्वामी: {lagna.get('lord', '')}.\n\n"
                f"### सारांश\n{_chart_intro(chart, lang)}"
            )
        else:
            content = (
                f"## Lagna (Ascendant)\n\n**{_sign_name(lagna.get('sign'), lang)}** {lagna.get('degree_dms', '')} — "
                f"{lagna.get('nakshatra', '')}, pada {lagna.get('pada', '')}. "
                f"Sign lord: {lagna.get('lord', '')}.\n\n"
                f"### Chart summary\n{_chart_intro(chart, lang)}"
            )
        content += _footer(lang)
    elif intent == "moon":
        moon = _find_planet(chart, "moon") or {}
        if lang == "hi":
            content = (
                f"## चंद्र राशि\n\n**{_sign_name(moon.get('sign'), lang)}** {moon.get('degree_dms', '')} — "
                f"{moon.get('nakshatra', '')}, चरण {moon.get('pada', '')}. भाव {moon.get('house', '')}.\n\n"
                f"### सारांश\n{_chart_intro(chart, lang)}"
            )
        else:
            content = (
                f"## Moon sign\n\n**{_sign_name(moon.get('sign'), lang)}** {moon.get('degree_dms', '')} — "
                f"{moon.get('nakshatra', '')}, pada {moon.get('pada', '')}. House {moon.get('house', '')}.\n\n"
                f"### Chart summary\n{_chart_intro(chart, lang)}"
            )
        content += _footer(lang)
    elif intent == "navamsa":
        nav = chart.get("navamsa") or {}
        nav_lagna = nav.get("lagna") or {}
        if lang == "hi":
            content = (
                f"## नवांश (D-9)\n\n**नवांश लग्न:** {_sign_name(nav_lagna.get('sign'), lang)} "
                f"{nav_lagna.get('degree_dms', '')}\n\n"
                "### नवांश ग्रह स्थिति\n| ग्रह | राशि | अंश |\n|---|---|---|\n"
            )
        else:
            content = (
                f"## Navamsa (D-9)\n\n**Navamsa Lagna:** {_sign_name(nav_lagna.get('sign'), lang)} "
                f"{nav_lagna.get('degree_dms', '')}\n\n"
                "### Navamsa planetary positions\n| Planet | Sign | Degree |\n|---|---|---|\n"
            )
        for planet in nav.get("planets", []):
            content += f"| {_planet_name(planet, lang)} | {_sign_name(planet.get('sign'), lang)} | {planet.get('degree_dms', '')} |\n"
        content += _footer(lang)
    elif intent == "dasha":
        dasha = chart.get("dasha") or {}
        current = dasha.get("current") or {}
        if lang == "hi":
            content = (
                f"## विंशोत्तरी दशा\n\n"
                f"**वर्तमान महादशा:** {(current.get('mahadasha') or {}).get('lord', '—')} "
                f"({(current.get('mahadasha') or {}).get('start', '')} → {(current.get('mahadasha') or {}).get('end', '')})\n\n"
                f"**वर्तमान अंतर्दशा:** {(current.get('antardasha') or {}).get('lord', '—')} "
                f"({(current.get('antardasha') or {}).get('start', '')} → {(current.get('antardasha') or {}).get('end', '')})\n\n"
                "### महादशा क्रम\n| काल | आरंभ | समाप्ति |\n|---|---|---|\n"
            )
        else:
            content = (
                f"## Vimshottari dasha\n\n"
                f"**Current Mahadasha:** {(current.get('mahadasha') or {}).get('lord', '—')} "
                f"({(current.get('mahadasha') or {}).get('start', '')} → {(current.get('mahadasha') or {}).get('end', '')})\n\n"
                f"**Current Antardasha:** {(current.get('antardasha') or {}).get('lord', '—')} "
                f"({(current.get('antardasha') or {}).get('start', '')} → {(current.get('antardasha') or {}).get('end', '')})\n\n"
                "### Mahadasha sequence\n| Period | Start | End |\n|---|---|---|\n"
            )
        for period in dasha.get("mahadashas", []):
            content += f"| {period.get('lord', '')} | {period.get('start', '')} | {period.get('end', '')} |\n"
        content += _footer(lang)
    elif intent == "panchang":
        title = "## पंचांग (जन्म दिन)\n\n" if lang == "hi" else "## Panchang (birth day)\n\n"
        content = title + _panchang_lines(chart, lang) + _footer(lang)
    elif intent == "planets":
        title = "## ग्रह स्थितियाँ\n\n" if lang == "hi" else "## Planetary positions\n\n"
        content = title + _planet_table(chart, lang) + _footer(lang)
    else:
        content = _chart_intro(chart, lang) + "\n### " + ("ग्रह स्थितियाँ" if lang == "hi" else "Planetary positions") + "\n\n"
        content += _planet_table(chart, lang) + _footer(lang)

    return {"content": content, "meta": meta}


def status() -> Dict[str, Any]:
    """Expose the assistant engine status without leaking configuration."""
    return llm.status().as_dict()


def title_for(message: str) -> str:
    text = re.sub(r"\s+", " ", _clean_text(message)).strip()
    if not text:
        return "New chat"
    return text[:80]
