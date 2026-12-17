# OpenJyotish Web Edition

An additive, mobile-first FastAPI web app for [OpenJyotish](../README.md).
It reuses the upstream `jhora` calculation engines unchanged — `ChartBuilder`,
`VargaChartComputer`, `VimsottariDasa`, `monthly_panchanga`, and `AtlasReader` —
and does not modify or replace the existing CLI, GUI, or tests.

## Features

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
| `/api/docs` | `GET` | FastAPI OpenAPI/Swagger UI (loads CDN assets; CSP is not applied to docs only) |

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
- `webapp/schemas.py` — Pydantic v1 request/response models
- `webapp/static/` — zero-dependency frontend (`index.html`, `styles.css`, `i18n.js`, `charts.js`, `render.js`, `app.js`, `favicon.svg`)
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
static assets, and file-exposure probes; `test_frontend.py` checks JS syntax,
pure renderers, EN/HI key parity, HTML/SVG escaping, and that a real service
payload feeds the frontend renderers.

## Limitations

- This is a focused web edition, not a port of every upstream CLI/GUI/AI feature.
- Houses use Placidus; Vimshottari Dasha uses the default Moon seed; ayanamsa is selectable from the upstream `SIDMODE_MAP` list.
- Panchang is computed for the civil birth date; sunrise/sunset and kalam timings depend on the supplied coordinates and timezone.
- No database, login, or saved charts: birth details are processed in memory per request and logged only as standard server access logs (no birth payload logging).
- No application-level rate limiting or public multi-tenant hardening; keep a hosted instance private or put it behind an authenticated reverse proxy.
- Without downloaded Swiss Ephemeris files, calculations fall back to Moshier and the UI states this.
- Automated checks cover HTTP/service behavior and pure frontend rendering, but this environment has no installed browser, so real-device visual/interaction testing remains to be done in a browser.
