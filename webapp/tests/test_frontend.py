"""Run the dependency-free Node checks for the static frontend."""

from __future__ import annotations

import json
import shutil
import subprocess
from datetime import date
from pathlib import Path

import pytest

STATIC_DIR = Path(__file__).resolve().parents[1] / "static"
NODE_SCRIPT = Path(__file__).resolve().with_name("frontend_check.js")
JS_FILES = ("i18n.js", "charts.js", "render.js", "app.js", "chat.js")


@pytest.fixture(scope="module")
def node_bin() -> str:
    node = shutil.which("node") or shutil.which("nodejs")
    if not node:
        pytest.skip("Node.js is not installed")
    return node


@pytest.mark.parametrize("filename", JS_FILES)
def test_static_js_parses(node_bin, filename):
    result = subprocess.run(
        [node_bin, "--check", str(STATIC_DIR / filename)],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr


def test_frontend_browser_logic_checks(node_bin):
    result = subprocess.run(
        [node_bin, str(NODE_SCRIPT)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr + result.stdout
    assert "frontend checks passed" in result.stdout


def test_real_chart_payload_renders_in_frontend(node_bin):
    """The live service output must feed the pure JS renderers without drift."""
    from webapp import service

    chart = service.build_chart(
        {
            "name": "Integration check",
            "date": "1970-04-04",
            "time": "23:18:20",
            "place": "Chennai",
            "ayanamsa": "lahiri",
            "nodes": "mean",
        },
        as_of=date(2026, 12, 17),
    )
    static_dir = json.dumps(str(STATIC_DIR))
    script = f"""
const fs = require('node:fs');
const render = require({static_dir} + '/render.js');
const charts = require({static_dir} + '/charts.js');
const data = JSON.parse(fs.readFileSync(0, 'utf8'));
for (const lang of ['en', 'hi']) {{
  const parts = [
    render.summaryHTML(data, lang),
    render.planetsHTML(data, lang),
    render.housesHTML(data, lang),
    render.dashaCurrentHTML(data, lang),
    render.dashaListHTML(data, lang),
    render.panchangaHTML(data, lang),
    render.metaHTML(data, lang, {{ ayanamsas: [] }})
  ];
  for (const html of parts) {{
    if (!html || html.includes('undefined') || /\\sstyle=/.test(html)) throw new Error('bad HTML ' + lang);
  }}
  const specs = render.chartSpecs(data, lang);
  for (const key of ['rasi', 'navamsa']) {{
    for (const svg of [charts.renderNorth(specs[key]), charts.renderSouth(specs[key])]) {{
      if (!svg.startsWith('<svg ') || !svg.includes('<tspan')) throw new Error('bad SVG ' + key + ' ' + lang);
    }}
  }}
}}
if ((render.planetsHTML(data, 'en').match(/<tr>/g) || []).length !== 9) throw new Error('planet rows');
if ((render.housesHTML(data, 'en').match(/class="house-card/g) || []).length !== 12) throw new Error('house cards');
if ((render.dashaListHTML(data, 'en').match(/<details/g) || []).length !== 9) throw new Error('dasha groups');
if ((render.panchangaHTML(data, 'en').match(/class="panchanga-item"/g) || []).length !== 13) throw new Error('panchanga items');
if (!/[\\u0900-\\u097F]/.test(render.summaryHTML(data, 'hi'))) throw new Error('Hindi output missing');
console.log('real chart payload rendered');
"""
    result = subprocess.run(
        [node_bin, "-e", script],
        input=json.dumps(chart),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr + result.stdout
    assert "real chart payload rendered" in result.stdout
