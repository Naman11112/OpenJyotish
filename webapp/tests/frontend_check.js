#!/usr/bin/env node
/* Node-based frontend checks: pure renderers, i18n coverage, static wiring. */
'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const staticDir = path.join(__dirname, '..', 'static');
const i18n = require(path.join(staticDir, 'i18n.js'));
const charts = require(path.join(staticDir, 'charts.js'));
const render = require(path.join(staticDir, 'render.js'));

function read(name) {
  return fs.readFileSync(path.join(staticDir, name), 'utf8');
}

const html = read('index.html');
const appJs = read('app.js');
const renderJs = read('render.js');
const chartsJs = read('charts.js');
const chatJs = read('chat.js');
const styles = read('styles.css');

/* ------------------------------------------------------------------ */
/* i18n key parity and coverage                                        */
/* ------------------------------------------------------------------ */
const en = i18n.dictionaries.en;
const hi = i18n.dictionaries.hi;
assert.deepEqual(Object.keys(hi).sort(), Object.keys(en).sort(), 'EN/HI key sets must match');

const referenced = new Map();
function note(key, source) {
  if (!referenced.has(key)) referenced.set(key, source);
}
for (const match of html.matchAll(/data-i18n(?:-placeholder|-aria)?="([^"]+)"/g)) {
  note(match[1], 'index.html');
}
for (const match of appJs.matchAll(/\bt\('([A-Za-z0-9_]+)'/g)) {
  note(match[1], 'app.js');
}
for (const match of appJs.matchAll(/showError\('([A-Za-z0-9_]+)'/g)) {
  note(match[1], 'app.js');
}
for (const match of appJs.matchAll(/return '(error[A-Za-z]+)'/g)) {
  note(match[1], 'app.js');
}
for (const match of renderJs.matchAll(/\bt\(lang,\s*'([A-Za-z0-9_]+)'/g)) {
  note(match[1], 'render.js');
}
for (const match of renderJs.matchAll(/\bt\('([A-Za-z0-9_]+)'/g)) {
  note(match[1], 'render.js');
}
for (const match of html.matchAll(/data-prompt-key="([^"]+)"/g)) {
  note(match[1], 'index.html');
}
for (const match of chatJs.matchAll(/\bt\('([A-Za-z0-9_]+)'/g)) {
  note(match[1], 'chat.js');
}
for (const match of chatJs.matchAll(/showErrorKey\('([A-Za-z0-9_]+)'/g)) {
  note(match[1], 'chat.js');
}
for (const key of referenced.keys()) {
  assert.ok(Object.prototype.hasOwnProperty.call(en, key), `missing EN key: ${key}`);
  assert.ok(Object.prototype.hasOwnProperty.call(hi, key), `missing HI key: ${key}`);
}
assert.ok(referenced.size > 100, 'expected broad i18n key coverage');

assert.equal(i18n.format('en', 'chartReady', { place: 'Chennai' }), 'Chart generated for Chennai.');
assert.equal(i18n.format('hi', 'chartReady', { place: 'चेन्नई' }), 'चेन्नई के लिए कुंडली तैयार है।');
assert.equal(i18n.format('en', 'padaShort', {}), 'pada {pada}');
assert.equal(i18n.planetName('hi', 'sun'), 'सूर्य');
assert.equal(i18n.planetName('en', 'sun'), 'sun');
assert.equal(i18n.signName('hi', 'Pisces'), 'मीन');
assert.equal(i18n.nakshatraName('hi', 'Purva Bhadrapada'), 'पूर्वा भाद्रपद');
assert.equal(i18n.dignityName('hi', 'debilitated'), 'नीच');
assert.equal(i18n.dignityName('en', 'debilitated'), 'Debilitated');
assert.equal(i18n.weekdayName('hi', 'Saturday'), 'शनिवार');
assert.equal(i18n.tithiName('hi', 'Trayodashi'), 'त्रयोदशी');
assert.equal(i18n.pakshaName('hi', 'Krishna'), 'कृष्ण पक्ष');
assert.equal(i18n.weekdayName('hi', 'Unknown'), 'Unknown');
assert.notEqual(en.errorRequired, hi.errorRequired);

/* ------------------------------------------------------------------ */
/* Static HTML / JS wiring and CSP-safe markup                         */
/* ------------------------------------------------------------------ */
const ids = new Set([...html.matchAll(/\bid="([^"]+)"/g)].map((m) => m[1]));
for (const match of appJs.matchAll(/\$\('([^']+)'\)/g)) {
  assert.ok(ids.has(match[1]), `app.js references missing element id: ${match[1]}`);
}
for (const match of chatJs.matchAll(/\bbyId\('([^']+)'\)/g)) {
  if (match[1] === 'chat-typing') continue; // created dynamically while waiting
  assert.ok(ids.has(match[1]), `chat.js references missing element id: ${match[1]}`);
}
assert.ok(ids.has('sr-announce'), 'live region must exist');
assert.match(html, /id="sr-announce"[^>]*aria-live="polite"/);
for (const asset of ['/i18n.js', '/charts.js', '/render.js', '/app.js', '/chat.js']) {
  assert.ok(html.includes(`src="${asset}" defer`), `missing deferred script ${asset}`);
}
assert.ok(html.indexOf('/i18n.js') < html.indexOf('/charts.js'));
assert.ok(html.indexOf('/charts.js') < html.indexOf('/render.js'));
assert.ok(html.indexOf('/render.js') < html.indexOf('/app.js'));
assert.ok(html.indexOf('/app.js') < html.indexOf('/chat.js'));
assert.ok(html.includes('rel="stylesheet" href="/styles.css"'));

/* Chat-first shell must be present and legacy dashboard preserved hidden. */
for (const required of [
  'id="chat-shell"', 'id="chat-sidebar"', 'id="chat-messages"', 'id="chat-form"',
  'id="chat-input"', 'id="chat-send"', 'id="chat-stop"', 'id="birth-dialog"',
  'id="chat-welcome"', 'id="chat-history"', 'id="chat-new"', 'id="chat-menu"'
]) {
  assert.ok(html.includes(required), `missing chat UI element: ${required}`);
}
assert.match(html, /<body[^>]*data-mode="chat"/);
assert.match(html, /<div id="legacy-dashboard" hidden>/);
assert.ok(html.indexOf('id="chat-shell"') < html.indexOf('id="legacy-dashboard"'));
assert.match(html, /id="chat-messages"[^>]*role="log"[^>]*aria-live="polite"/);
assert.match(html, /id="chat-stop"[^>]*hidden/);
assert.ok(!/\sstyle=/.test(html), 'index.html must not use inline style attributes');
assert.ok(!/\son[a-z]+\s*=/i.test(html), 'index.html must not use inline event handlers');
for (const [name, src] of [['app.js', appJs], ['render.js', renderJs], ['charts.js', chartsJs], ['chat.js', chatJs]]) {
  assert.ok(!/\sstyle=/.test(src), `${name} must not emit inline style attributes`);
  assert.ok(!/\beval\s*\(/.test(src), `${name} must not use eval`);
  assert.ok(!/\bdocument\.write\b/.test(src), `${name} must not use document.write`);
  assert.ok(!/\son[a-z]+\s*=\s*["']/i.test(src), `${name} must not use inline event handlers`);
}
assert.ok(!/<script[^>]*>[^<]/.test(html.replace(/<script src="[^"]+" defer><\/script>/g, '')), 'no inline scripts allowed');
assert.match(styles, /@media[^{]*max-width/);
assert.match(styles, /prefers-reduced-motion/);
assert.match(styles, /\[data-theme="dark"\]/);
assert.match(styles, /\.chart-planet/);
assert.match(styles, /\.chart-region/);
assert.match(styles, /\.chart-lagna/);
assert.match(styles, /\.chart-planet\.is-dense/);
assert.match(styles, /\.loading-panel/);
/* Mobile chat drawer, fixed composer and safe-area support. */
assert.match(styles, /\.chat-sidebar\.is-open\s*\{[^}]*translateX\(0\)/);
assert.match(styles, /@media \(max-width: 900px\)[\s\S]*?\.chat-sidebar[\s\S]*?translateX\(-105%\)/);
assert.match(styles, /@media \(max-width: 900px\)[\s\S]*?\.chat-menu-btn\s*\{[^}]*display:\s*grid/);
assert.match(styles, /height:\s*100dvh/);
assert.match(styles, /env\(safe-area-inset-bottom/);
assert.match(styles, /\.composer-box[\s\S]*?max-width:\s*820px/);
assert.match(styles, /\.chat-msg\.is-user\s*\.chat-bubble/);
assert.ok(!/@import\s+url/.test(styles), 'no external @import in CSS');

/* ------------------------------------------------------------------ */
/* SVG chart renderers                                                 */
/* ------------------------------------------------------------------ */
const rasi = {
  lagnaSignIndex: 8,
  title: 'Rasi',
  subtitle: 'SOUTH INDIAN · D-1',
  ariaLabel: 'Rasi chart (D-1)',
  planets: [
    { key: 'sun', short: 'Su', house: 4, sign_index: 11 },
    { key: 'moon', short: 'Mo', house: 4, sign_index: 11 },
    { key: 'mars', short: 'Ma', house: 5, sign_index: 0 },
    { key: 'mercury', short: 'Me', house: 5, sign_index: 0 },
    { key: 'jupiter', short: 'Ju', house: 11, sign_index: 6 },
    { key: 'venus', short: 'Ve', house: 5, sign_index: 0 },
    { key: 'saturn', short: 'Sa', house: 5, sign_index: 0 },
    { key: 'rahu', short: 'Ra', house: 3, sign_index: 10 },
    { key: 'ketu', short: 'Ke', house: 9, sign_index: 4 }
  ]
};

const north = charts.renderNorth(rasi);
assert.ok(north.startsWith('<svg ') && north.endsWith('</svg>'));
assert.equal((north.match(/<polygon /g) || []).length, 12);
assert.equal((north.match(/data-house="\d+"/g) || []).length, 24); // polygon + label group
assert.match(north, /data-house="1" class="chart-region chart-lagna"/);
assert.match(north, /class="chart-signnum is-lagna">9<\/text>/);
assert.match(north, /<tspan class="planet-sun">Su<\/tspan>/);
assert.match(north, /<tspan class="planet-ketu">Ke<\/tspan>/);
for (const code of ['Su', 'Mo', 'Ma', 'Me', 'Ju', 'Ve', 'Sa', 'Ra', 'Ke']) {
  assert.equal((north.match(new RegExp(`>${code}<`, 'g')) || []).length, 1, `North ${code}`);
}
assert.ok(!/\sstyle=/.test(north));
assert.ok(!/\son[a-z]+\s*=/i.test(north));

const south = charts.renderSouth(rasi);
assert.ok(south.startsWith('<svg ') && south.endsWith('</svg>'));
assert.equal((south.match(/<g data-sign="\d+"/g) || []).length, 12);
assert.equal((south.match(/class="chart-region chart-lagna"/g) || []).length, 1);
assert.equal((south.match(/class="south-lagna-badge">La<\/text>/g) || []).length, 1);
assert.match(south, /data-sign="9">/);
assert.deepEqual(charts.SOUTH_CELLS[0], [0, 1]);
assert.deepEqual(charts.SOUTH_CELLS[3], [1, 3]);
assert.deepEqual(charts.SOUTH_CELLS[8], [3, 0]);
assert.deepEqual(charts.SOUTH_CELLS[11], [0, 0]);
assert.match(south, /class="chart-center-title">Rasi<\/text>/);
assert.match(south, /class="chart-center-sub">SOUTH INDIAN · D-1<\/text>/);
for (const code of ['Su', 'Mo', 'Ma', 'Me', 'Ju', 'Ve', 'Sa', 'Ra', 'Ke']) {
  assert.equal((south.match(new RegExp(`>${code}<`, 'g')) || []).length, 1, `South ${code}`);
}
assert.ok(!/\sstyle=/.test(south));
assert.ok(!/\son[a-z]+\s*=/i.test(south));

const xssChart = {
  lagnaSignIndex: 99,
  title: '<script>alert(1)</script>',
  subtitle: '"><img src=x onerror=alert(2)>',
  ariaLabel: '"><b>aria</b>',
  planets: [{ key: 'sun', short: '<Su', house: 1, sign_index: 0 }]
};
const xssNorth = charts.renderNorth(xssChart);
const xssSouth = charts.renderSouth(xssChart);
for (const svg of [xssNorth, xssSouth]) {
  assert.ok(!svg.includes('<script>'));
  assert.ok(!svg.includes('<img '));
  assert.ok(!svg.includes('<b>aria</b>'));
  assert.ok(svg.includes('&lt;') || svg.includes('&quot;'));
}
assert.match(xssSouth, /&lt;script&gt;alert\(1\)&lt;\/script&gt;/);

/* ------------------------------------------------------------------ */
/* HTML renderers                                                      */
/* ------------------------------------------------------------------ */
const fixture = {
  meta: {
    name: '<img src=x onerror=alert(1)>',
    date: '1970-04-04',
    time: '23:18:20',
    weekday: 'Saturday',
    place: { name: 'Chennai', country: 'IN' },
    latitude: 13.08,
    longitude: 80.27,
    timezone: '+05:30',
    tz_offset_hours: 5.5,
    ayanamsa: 'lahiri',
    ayanamsa_value: 23.4416,
    nodes: 'mean',
    house_system: 'Placidus',
    ephemeris: { swiss_files: true, files_installed: true },
    julian_day: 2440681.241898
  },
  lagna: {
    sign: 'Sagittarius', sign_index: 8, degree_dms: '1°15′28″',
    nakshatra: 'Mula', pada: 1, lord: 'Jupiter'
  },
  planets: [
    { key: 'sun', name: 'Sun', short: 'Su', sign: 'Pisces', sign_index: 11,
      degree_dms: '21°05′47″', house: 4, nakshatra: 'Revati', pada: 2,
      retrograde: false, dignity: 'friend' },
    { key: 'moon', name: 'Moon', short: 'Mo', sign: 'Pisces', sign_index: 11,
      degree_dms: '1°53′43″', house: 4, nakshatra: 'Purva Bhadrapada', pada: 4,
      retrograde: false, dignity: 'neutral' },
    { key: 'jupiter', name: 'Jupiter', short: 'Ju', sign: 'Libra', sign_index: 6,
      degree_dms: '9°44′00″', house: 11, nakshatra: 'Swati', pada: 3,
      retrograde: true, dignity: 'neutral' },
    { key: 'saturn', name: 'Saturn', short: 'Sa', sign: 'Aries', sign_index: 0,
      degree_dms: '15°07′00″', house: 5, nakshatra: 'Bharani', pada: 4,
      retrograde: false, dignity: 'debilitated' }
  ],
  houses: Array.from({ length: 12 }, (_, i) => ({
    house: i + 1,
    sign: ['Sagittarius', 'Capricorn', 'Aquarius', 'Pisces', 'Aries', 'Taurus',
      'Gemini', 'Cancer', 'Leo', 'Virgo', 'Libra', 'Scorpio'][i],
    lord: ['Jupiter', 'Saturn', 'Saturn', 'Jupiter', 'Mars', 'Venus',
      'Mercury', 'Moon', 'Sun', 'Mercury', 'Venus', 'Mars'][i]
  })),
  dasha: {
    system: 'vimsottari',
    current: {
      as_of: '2026-12-17',
      mahadasha: { lord: 'Venus', start: '2014-12-25', end: '2034-12-25', years: 20 },
      antardasha: { lord: 'Jupiter', start: '2025-02-23', end: '2027-10-25', years: 2.67 }
    },
    mahadashas: [
      { lord: 'Venus', start: '2014-12-25', end: '2034-12-25', years: 20,
        sub_periods: [
          { lord: 'Venus', start: '2014-12-25', end: '2017-12-25', years: 3 },
          { lord: 'Jupiter', start: '2025-02-23', end: '2027-10-25', years: 2.67 }
        ] },
      { lord: 'Sun', start: '2034-12-25', end: '2040-12-25', years: 6, sub_periods: [] }
    ]
  },
  navamsa: {
    lagna: { sign: 'Aries', sign_index: 0, degree: 1.2, degree_dms: '1°12′00″' },
    planets: [
      { key: 'sun', name: 'Sun', short: 'Su', sign: 'Capricorn', sign_index: 9, degree: 2, degree_dms: '2°00′00″' },
      { key: 'rahu', name: 'Rahu', short: 'Ra', sign: 'Pisces', sign_index: 11, degree: 1, degree_dms: '1°00′00″' }
    ]
  },
  panchanga: {
    date: '1970-04-04', weekday: 'Sat', tithi: 'Trayodashi', paksha: 'Krishna',
    nakshatra: 'Purva Bhadrapada', yoga: '<b>Yoga</b>', karana: 'Vanija',
    sunrise: '06:03', sunset: '18:20', moon_sign: 'Aq', rahu_kalam: '09:07-10:39',
    gulika_kalam: '06:03-07:35', yama_gandam: '13:44-15:16',
    varjya1: '09:32-11:00', varjya2: '—', durmuhurta1: '06:03-06:52', durmuhurta2: '—'
  }
};
const options = {
  ayanamsas: [{ key: 'lahiri', label: 'Lahiri (Chitrapaksha)' }]
};

const checks = [
  ['summaryHTML', render.summaryHTML(fixture, 'en')],
  ['planetsHTML', render.planetsHTML(fixture, 'en')],
  ['housesHTML', render.housesHTML(fixture, 'en')],
  ['dashaCurrentHTML', render.dashaCurrentHTML(fixture, 'en')],
  ['dashaListHTML', render.dashaListHTML(fixture, 'en')],
  ['panchangaHTML', render.panchangaHTML(fixture, 'en')],
  ['metaHTML', render.metaHTML(fixture, 'en', options)]
];
for (const [name, output] of checks) {
  assert.ok(output.length > 20, `${name} returned too little markup`);
  assert.ok(!output.includes('undefined'), `${name} leaked undefined`);
  assert.ok(!output.includes('[object Object]'), `${name} leaked object`);
  assert.ok(!/\sstyle=/.test(output), `${name} emitted inline style`);
}
for (const [name, output] of [
  ['summary', render.summaryHTML(fixture, 'hi')],
  ['planets', render.planetsHTML(fixture, 'hi')],
  ['houses', render.housesHTML(fixture, 'hi')],
  ['dasha', render.dashaCurrentHTML(fixture, 'hi')],
  ['panchanga', render.panchangaHTML(fixture, 'hi')],
  ['meta', render.metaHTML(fixture, 'hi', options)]
]) {
  assert.match(output, /[\u0900-\u097F]/, `${name} Hindi output should contain Devanagari`);
  assert.ok(!output.includes('undefined'), `${name} Hindi leaked undefined`);
}

const summary = render.summaryHTML(fixture, 'en');
assert.match(summary, /Sagittarius/);
assert.match(summary, /1°15′28″/);
assert.match(summary, /Venus \/ Jupiter/);
assert.match(summary, /As of 2026-12-17/);

const planetsHtml = render.planetsHTML(fixture, 'en');
assert.equal((planetsHtml.match(/<tr>/g) || []).length, 4);
assert.match(planetsHtml, /retro-badge/);
assert.match(planetsHtml, /is-weak/);
assert.match(planetsHtml, /Su/);

const housesHtml = render.housesHTML(fixture, 'en');
assert.equal((housesHtml.match(/class="house-card/g) || []).length, 12);
assert.equal((housesHtml.match(/class="house-card is-lagna"/g) || []).length, 1);
assert.match(housesHtml, /House 1/);
assert.match(housesHtml, /Lagna/);
assert.match(housesHtml, /Lord Jupiter/);

const dashaCurrent = render.dashaCurrentHTML(fixture, 'en');
assert.match(dashaCurrent, /Venus/);
assert.match(dashaCurrent, /Jupiter/);
assert.match(dashaCurrent, /2014-12-25/);
assert.match(dashaCurrent, /2027-10-25/);
const dashaList = render.dashaListHTML(fixture, 'en');
assert.equal((dashaList.match(/<details/g) || []).length, 2);
assert.match(dashaList, /is-current-row/);
assert.match(dashaList, /is-inline/);
assert.match(dashaList, /<details class="dasha-item is-current" open>/);
assert.equal(render.dashaCurrentHTML({ dasha: { current: null } }, 'en').includes('Not available'), true);

const panchanga = render.panchangaHTML(fixture, 'en');
assert.equal((panchanga.match(/class="panchanga-item"/g) || []).length, 13);
assert.match(panchanga, /Trayodashi/);
assert.match(panchanga, /Aquarius/);
assert.match(panchanga, /&lt;b&gt;Yoga&lt;\/b&gt;/);
assert.ok(!panchanga.includes('<b>Yoga</b>'));
assert.match(render.panchangaHTML({ panchanga: null }, 'en'), /could not be computed/);

const meta = render.metaHTML(fixture, 'en', options);
assert.match(meta, /23\.4416/);
assert.match(meta, /Placidus/);
assert.match(meta, /Swiss Ephemeris/);
assert.match(meta, /13\.08°, 80\.27°/);
assert.ok(!meta.includes('<img'));
assert.ok(meta.includes('&lt;img'));

// Escaping and fallbacks.
assert.equal(render.esc('<a href="x">&\'</a>'), '&lt;a href=&quot;x&quot;&gt;&amp;&#39;&lt;/a&gt;');
assert.equal(render.esc(null), '');
assert.equal(render.dashaListHTML({ dasha: { mahadashas: [] } }, 'en'), '');
assert.equal(render.planetsHTML({}, 'en'), '');
assert.equal(render.housesHTML({}, 'en'), '');
assert.match(render.summaryHTML({ lagna: { sign: 'Aries', degree_dms: '0°00′00″', nakshatra: 'Asvini', pada: 1, lord: 'Mars' } }, 'en'), /Aries/);

/* ------------------------------------------------------------------ */
/* Chart specs (house math for Navamsa)                                */
/* ------------------------------------------------------------------ */
const specs = render.chartSpecs(fixture, 'en');
assert.equal(specs.rasi.lagnaSignIndex, 8);
assert.equal(specs.rasi.planets[0].house, 4);
assert.equal(specs.navamsa.lagnaSignIndex, 0);
assert.equal(specs.navamsa.planets[0].house, 10); // Capricorn from Aries lagna
assert.equal(specs.navamsa.planets[1].house, 12); // Pisces from Aries lagna
assert.equal(specs.rasi.ariaLabel, 'Rasi chart (D-1)');
const specsHi = render.chartSpecs(fixture, 'hi');
assert.match(specsHi.rasi.ariaLabel, /[\u0900-\u097F]/);
assert.match(specsHi.rasi.subtitle, /दक्षिण भारतीय/);
assert.equal(render.chartSpecs({}, 'en').rasi.lagnaSignIndex, 0);

/* ------------------------------------------------------------------ */
/* Chat markdown renderer and XSS escaping                             */
/* ------------------------------------------------------------------ */
const chat = require(path.join(staticDir, 'chat.js'));
assert.equal(chat.escapeHTML('<a href="x">&\'</a>'), '&lt;a href=&quot;x&quot;&gt;&amp;&#39;&lt;/a&gt;');
const md = chat.renderMarkdown([
  '## Heading',
  '',
  '**bold** and *italic* with `code`',
  '',
  '- one',
  '- two',
  '',
  '| A | B |',
  '|---|---|',
  '| 1 | 2 |',
  '',
  '> quoted',
  '',
  '```',
  '<b>block</b>',
  '```',
  ''
].join('\n'));
assert.match(md, /<h2>Heading<\/h2>/);
assert.match(md, /<strong>bold<\/strong>/);
assert.match(md, /<em>italic<\/em>/);
assert.match(md, /<code>code<\/code>/);
assert.match(md, /<ul><li>one<\/li><li>two<\/li><\/ul>/);
assert.match(md, /<table><thead><tr><th>A<\/th><th>B<\/th><\/tr><\/thead><tbody><tr><td>1<\/td><td>2<\/td><\/tr><\/tbody><\/table>/);
assert.match(md, /<blockquote>quoted<\/blockquote>/);
assert.match(md, /<pre><code>&lt;b&gt;block&lt;\/b&gt;<\/code><\/pre>/);

const xss = chat.renderMarkdown('<script>alert(1)</script><img src=x onerror=alert(1)>\n\n**<svg onload=alert(2)>**');
assert.ok(!xss.includes('<script'), 'script tags must be escaped');
assert.ok(!xss.includes('<img'), 'img tags must be escaped');
assert.ok(!xss.includes('<svg'), 'svg tags must be escaped');
assert.ok(xss.includes('&lt;script&gt;'), 'escaped script text should remain visible');
assert.ok(xss.includes('&lt;img'), 'escaped img text should remain visible');
assert.ok(!/<[a-z][^>]*\son[a-z]+\s*=/i.test(xss), 'event handlers must not become markup attributes');
assert.ok(!/<a\s/i.test(chat.renderMarkdown('[x](javascript:alert(1))')), 'links must not be auto-generated');

console.log(`frontend checks passed: ${referenced.size} i18n keys, charts + HTML renderers + chat`);
