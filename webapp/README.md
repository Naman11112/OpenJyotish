# OpenJyotish Web Edition

An additive, mobile-first FastAPI web app for [OpenJyotish](../README.md).
It reuses the upstream `jhora` calculation engines unchanged — `ChartBuilder`,
`VargaChartComputer`, `VimsottariDasa`, `monthly_panchanga`, and `AtlasReader` —
and does not modify or replace the existing CLI, GUI, or tests.

## Features

### Conversational assistant (V2.0)

- Chat-first landing page (ChatGPT-style sidebar + conversation area + bottom composer) on desktop and full-screen chat with a history drawer on mobile
- Multiline auto-resizing composer: Enter sends, Shift+Enter adds a newline, with a Stop button while a reply is pending
- Multiple saved conversations per browser: start new chats, reopen history, rename, delete one, or clear all with confirmation
- Natural-language intents in English and Hindi: generate Kundli, explain the birth chart, Moon sign, Lagna, Navamsa (D-9), Vimshottari Dasha, Panchang, planetary positions, and compare two charts
- Missing birth details are requested conversationally; explicit ISO dates, 24-hour times and known city names in a message are understood
- Optional birth-details dialog with place autocomplete and consent checkbox; remember details per conversation only when the user opts in, and forget them at any time
- Responses render Markdown (headings, lists, tables, blockquotes, code), compact chart cards, expandable calculation details, copy-response, regenerate, and suggested follow-ups
- Clearly labelled rule-based assistant with an optional modular LLM provider hook; no LLM or paid API is contacted by default
- Calculated astronomy is kept separate from traditional interpretation; answers include a non-scientific disclaimer

### Existing chart workspace (preserved)

- Birth details form with validation, built-in city atlas autocomplete, and optional manual coordinates/timezone
- Rasi (D-1) and Navamsa (D-9) charts in North Indian and South Indian styles
- Planetary positions with sign, degree, house, nakshatra/pada, dignity, and retrograde state
- Houses and zodiac signs with sign lords
- Vimshottari Mahadasha and Antardasha timeline, highlighting the current period as of today
- Birth-day Panchang: tithi, paksha, nakshatra, yoga, karana, moon sign, sunrise/sunset, Rahu/Gulika/Yama periods, Varjya, and Durmuhurta
- English and Hindi UI switch
- Light and dark themes with responsive mobile-first layout
- Strict Content-Security-Policy; no inline scripts, inline styles, or external frontend assets
- Strict request validation and generic 500 errors; no filesystem or command endpoints

## Local run

Run from the repository root (`OpenJyotish/`):

```bash
python3 -m pip install -r webapp/requirements-dev.txt

# Optional: download Swiss Ephemeris files into the user data directory.
# Without them the engine falls back to Moshier and the UI reports that in calculation details.
PYTHONPATH=src python3 -c "from jhora.paths import download_ephemeris; ok, msg = download_ephemeris(); print(msg)"

PYTHONPATH=src python3 -m webapp
```

Open <http://127.0.0.1:8000>. The server listens on `0.0.0.0:8000` by default;
override with `HOST` and `PORT` environment variables.

```bash
HOST=127.0.0.1 PORT=8080 PYTHONPATH=src python3 -m webapp
```

## GitHub Codespaces

The repository includes `.devcontainer/devcontainer.json`:

- Python 3.12 devcontainer image
- Installs `webapp/requirements-dev.txt`
- Attempts to download the Swiss Ephemeris `.se1` files (non-fatal if the download fails)
- Starts `python3 -m webapp` on `0.0.0.0:8000` after container start
- Forwards port `8000` and opens the preview automatically
- Server log: `/tmp/openjyotish-web.log`
- No paid APIs, credentials, or repository secrets are required

To launch it yourself:

1. Fork or push this repository (with `webapp/` and `.devcontainer/`) to GitHub.
2. On GitHub, choose **Code → Codespaces → Create codespace on the branch**.
3. Wait for setup to finish; the forwarded port `8000` preview opens automatically.
   If it does not, open the **Ports** panel and open port `8000` in the browser.
4. Keep the forwarded port private/signed-in unless you intentionally want a public URL.
   This app has no user accounts or per-user authorization and sends birth details to the server you run.

If the auto-started server is stopped, restart it from the workspace terminal:

```bash
PYTHONPATH=src python3 -m webapp
```

## API

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/health` | `GET` | Service status, version, ephemeris readiness |
| `/api/options` | `GET` | Supported ayanamsas, node modes, year range, example defaults |
| `/api/places?q=...&limit=8` | `GET` | Bundled city-atlas lookup (2–60 character query) |
| `/api/chart` | `POST` | Validated birth-detail payload → complete chart bundle |
| `/api/chat/status` | `GET` | Active chat engine, limits, and LLM connection status |
| `/api/chat` | `POST` | Send a chat message, optionally with birth details / `compare_with`, returns reply and chart card |
| `/api/conversations` | `GET` / `DELETE` | List or clear conversations for the calling browser |
| `/api/conversations/{id}` | `GET` / `PATCH` / `DELETE` | Fetch history, rename, or delete one conversation |
| `/api/conversations/{id}/profile` | `DELETE` | Forget the remembered birth profile for a conversation |
| `/api/docs` | `GET` | FastAPI OpenAPI/Swagger UI (loads CDN assets; CSP is not applied to docs only) |

Chat requests carry a random browser-generated `X-OJ-Client` header (16–64
`[A-Za-z0-9_-]` characters) which the server hashes with SHA-256 before use;
conversations from one browser are never visible to another. Requests without
the header share the legacy `anonymous` scope. Chat messages are limited to
4000 characters; each client can have up to 100 conversations and each
conversation up to 400 messages.

Chat conversations and consent-gated birth profiles are stored in a local
SQLite database (`~/.openjyotish/chat.sqlite3` by default; override with
`OPENJYOTISH_CHAT_DB`). Nothing is sent to an external service.

Example chat request:

```bash
curl -s http://127.0.0.1:8000/api/chat \
  -H 'Content-Type: application/json' \
  -H 'X-OJ-Client: example-client-123456' \
  -d '{"message":"Generate my Kundli","lang":"en","birth":{"date":"1970-04-04","time":"23:18:20","place":"Chennai","ayanamsa":"lahiri","nodes":"mean"}}'
```

Example request:

```bash
curl -s http://127.0.0.1:8000/api/chart \
  -H 'Content-Type: application/json' \
  -d '{"name":"Example","date":"1970-04-04","time":"23:18:20","place":"Chennai","ayanamsa":"lahiri","nodes":"mean"}'
```

Either provide `place`, or provide both `latitude` and `longitude` together with
`timezone` (an IANA name such as `Asia/Kolkata`, or an ISO offset such as
`+05:30`). Legacy decimal timezone signs are rejected.

## Architecture

- `webapp/app.py` — FastAPI routes, security headers/CSP, static file mount
- `webapp/service.py` — validation/normalisation, engine calls, JSON serialisation, Panchang month cache, compute lock
- `webapp/schemas.py` — Pydantic v1 request/response models (including chat schemas)
- `webapp/chat_engine.py` — rule-based EN/HI intent detection and answer composition, using `service.build_chart`
- `webapp/chat_store.py` — SQLite conversation history, client scoping, consent-gated profiles, limits
- `webapp/llm.py` — optional LLM provider contract; reports `rule-based` when none is registered
- `webapp/static/` — zero-dependency frontend (`index.html`, `styles.css`, `i18n.js`, `charts.js`, `render.js`, `app.js`, `chat.js`, `favicon.svg`)
- `webapp/tests/` — API, service/upstream parity, and Node frontend checks
- `webapp/requirements.txt` / `webapp/requirements-dev.txt` — pinned runtime/test dependencies

Pydantic is pinned to `1.10.27` (pure Python) and FastAPI to `0.115.14` so the
same versions also install on Android/Termux CPython 3.14, where Rust-built
`pydantic-core` wheels are unavailable. Swiss Ephemeris calculations remain
serialized through a process lock because the library keeps global state.

## Tests

```bash
PYTHONPATH=src:. python3 -m pytest webapp/tests -q
node webapp/tests/frontend_check.js
```

`test_service.py` compares service output against the upstream engines and the
reference chart; `test_api.py` covers request validation, errors, headers,
static assets, and file-exposure probes; `test_chat.py` covers the chat API,
intent handling in English and Hindi, engine parity, conversation scoping and
lifecycle, consent/forgetting, regeneration, limits, XSS/command-injection
safety, and security headers; `test_frontend.py` checks JS syntax, pure
renderers, EN/HI key parity, HTML/SVG escaping, chat markup/CSS, and that a
real service payload feeds the frontend renderers.

## Limitations

- This is a focused web edition, not a port of every upstream CLI/GUI/AI feature.
- Houses use Placidus; Vimshottari Dasha uses the default Moon seed; ayanamsa is selectable from the upstream `SIDMODE_MAP` list.
- Panchang is computed for the civil birth date; sunrise/sunset and kalam timings depend on the supplied coordinates and timezone.
- No login or accounts: chat history is scoped by a random browser-generated
  client ID hashed server-side, not by authenticated identity; clearing browser
  storage loses access to that browser's stored conversations.
- No LLM is connected by default; the assistant is a clearly labelled
  rule-based engine (LLM integration is an optional provider hook).
- Chat replies use the existing jhora engines; traditional interpretations are
  informational and are not scientific predictions.
- No application-level rate limiting or public multi-tenant hardening; keep a hosted instance private or put it behind an authenticated reverse proxy.
- Without downloaded Swiss Ephemeris files, calculations fall back to Moshier and the UI states this.
- Automated checks cover HTTP/service behavior and pure frontend rendering, but real-device visual/interaction testing in a browser must be performed separately (in particular Android Chrome).
