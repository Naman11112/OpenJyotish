/* OpenJyotish Web Edition — pure SVG chart renderers (North & South Indian styles).
   No DOM access: each function takes chart data and returns an SVG string. */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.OJCharts = factory();
  }
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  var SHORT_CODES = {
    sun: 'Su', moon: 'Mo', mars: 'Ma', mercury: 'Me', jupiter: 'Ju',
    venus: 'Ve', saturn: 'Sa', rahu: 'Ra', ketu: 'Ke'
  };

  /* North Indian: house polygons in a 360x360 square and label anchors. */
  var NORTH_HOUSES = {
    1:  { pts: '180,0 270,90 180,180 90,90',     x: 180, y: 96,  maxW: 132 },
    2:  { pts: '0,0 180,0 90,90',                x: 90,  y: 30,  maxW: 108 },
    3:  { pts: '0,0 90,90 0,180',                x: 33,  y: 91,  maxW: 50 },
    4:  { pts: '0,180 90,90 180,180 90,270',     x: 93,  y: 180, maxW: 112 },
    5:  { pts: '0,180 90,270 0,360',             x: 33,  y: 269, maxW: 50 },
    6:  { pts: '0,360 90,270 180,360',           x: 90,  y: 330, maxW: 108 },
    7:  { pts: '180,360 90,270 180,180 270,270', x: 180, y: 264, maxW: 112 },
    8:  { pts: '180,360 270,270 360,360',        x: 270, y: 330, maxW: 108 },
    9:  { pts: '360,360 270,270 360,180',        x: 327, y: 269, maxW: 50 },
    10: { pts: '360,180 270,270 180,180 270,90', x: 267, y: 180, maxW: 112 },
    11: { pts: '360,180 270,90 360,0',           x: 327, y: 91,  maxW: 50 },
    12: { pts: '360,0 180,0 270,90',             x: 270, y: 30,  maxW: 108 }
  };

  /* South Indian: fixed sign cells in a 4x4 grid (index = 0-based sign, Aries = 0). */
  var SOUTH_CELLS = [
    [0, 1], [0, 2], [0, 3], [1, 3], [2, 3], [3, 3],
    [3, 2], [3, 1], [3, 0], [2, 0], [1, 0], [0, 0]
  ];

  function esc(value) {
    return String(value == null ? '' : value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function mod(value, base) {
    return ((value % base) + base) % base;
  }

  function shortOf(planet) {
    if (planet && planet.short) return String(planet.short).slice(0, 3);
    var key = String((planet && planet.key) || '').toLowerCase();
    return SHORT_CODES[key] || key.slice(0, 2) || '?';
  }

  function labelOf(planet) {
    return {
      key: String((planet && planet.key) || '').toLowerCase(),
      text: shortOf(planet)
    };
  }

  function packRows(labels, perRow) {
    var rows = [];
    for (var i = 0; i < labels.length; i += perRow) {
      rows.push(labels.slice(i, i + perRow));
    }
    return rows;
  }

  function planetRow(x, y, row, fontSizeClass) {
    var spans = row.map(function (item) {
      return '<tspan class="planet-' + esc(item.key) + '">' + esc(item.text) + '</tspan>';
    }).join('&#160;');
    return '<text x="' + x + '" y="' + y.toFixed(1) + '" text-anchor="middle" ' +
      'class="chart-planet' + (fontSizeClass ? ' ' + fontSizeClass : '') + '">' + spans + '</text>';
  }

  function normalise(chart) {
    var data = chart || {};
    var planets = Array.isArray(data.planets) ? data.planets : [];
    var lagna = Number(data.lagnaSignIndex);
    if (!isFinite(lagna) || lagna < 0 || lagna > 11) lagna = 0;
    return {
      planets: planets,
      lagnaSignIndex: Math.round(lagna),
      title: data.title ? String(data.title) : '',
      subtitle: data.subtitle ? String(data.subtitle) : '',
      ariaLabel: data.ariaLabel ? String(data.ariaLabel) : 'Vedic chart'
    };
  }

  function svgOpen(ariaLabel) {
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 360" role="img" ' +
      'aria-label="' + esc(ariaLabel) + '"><title>' + esc(ariaLabel) + '</title>';
  }

  /* ---------------------------------------------------------------------
     North Indian (diamond) chart
     --------------------------------------------------------------------- */
  function renderNorth(chart) {
    var data = normalise(chart);
    var byHouse = {};
    for (var h = 1; h <= 12; h += 1) byHouse[h] = [];
    data.planets.forEach(function (planet) {
      var house = Number(planet && planet.house);
      if (isFinite(house) && house >= 1 && house <= 12) {
        byHouse[Math.round(house)].push(labelOf(planet));
      }
    });

    var out = [svgOpen(data.ariaLabel)];
    var house;
    var def;
    for (house = 1; house <= 12; house += 1) {
      def = NORTH_HOUSES[house];
      out.push('<polygon points="' + def.pts + '" data-house="' + house + '" class="chart-region' +
        (house === 1 ? ' chart-lagna' : '') + '"/>');
    }

    for (house = 1; house <= 12; house += 1) {
      def = NORTH_HOUSES[house];
      var signNumber = mod(data.lagnaSignIndex + house - 1, 12) + 1;
      var labels = byHouse[house];
      var perRow = Math.max(2, Math.min(6, Math.floor((def.maxW + 4) / 19)));
      var rows = packRows(labels, perRow);
      var hasPlanets = rows.length > 0;
      var lineH = rows.length >= 4 ? 10.4 : (rows.length === 3 ? 11.8 : 13.4);
      var gap = hasPlanets ? 2 : 0;
      var totalH = 9.5 + gap + rows.length * lineH;
      var top = def.y - totalH / 2;

      out.push('<g data-house="' + house + '">');
      out.push('<text x="' + def.x + '" y="' + (top + 7.6).toFixed(1) + '" text-anchor="middle" ' +
        'class="chart-signnum' + (house === 1 ? ' is-lagna' : '') + '">' + signNumber + '</text>');
      rows.forEach(function (row, index) {
        var y = top + 9.5 + gap + (index + 0.78) * lineH;
        var cls = rows.length >= 4 ? 'is-dense' : (rows.length === 3 ? 'is-compact' : '');
        out.push(planetRow(def.x, y, row, cls));
      });
      out.push('</g>');
    }
    out.push('</svg>');
    return out.join('');
  }

  /* ---------------------------------------------------------------------
     South Indian (fixed-sign grid) chart
     --------------------------------------------------------------------- */
  function renderSouth(chart) {
    var data = normalise(chart);
    var bySign = [];
    for (var s = 0; s < 12; s += 1) bySign.push([]);
    data.planets.forEach(function (planet) {
      var sign = Number(planet && planet.sign_index);
      if (isFinite(sign) && sign >= 0 && sign <= 11) {
        bySign[Math.round(sign)].push(labelOf(planet));
      }
    });

    var out = [svgOpen(data.ariaLabel)];
    out.push('<rect x="0" y="0" width="360" height="360" rx="14" class="chart-sheet"/>');

    for (s = 0; s < 12; s += 1) {
      var row = SOUTH_CELLS[s][0];
      var col = SOUTH_CELLS[s][1];
      var x = col * 90;
      var y = row * 90;
      var isLagna = s === data.lagnaSignIndex;

      out.push('<g data-sign="' + (s + 1) + '">');
      out.push('<rect x="' + x + '" y="' + y + '" width="90" height="90" class="chart-region' +
        (isLagna ? ' chart-lagna' : '') + '"/>');
      out.push('<text x="' + (x + 8) + '" y="' + (y + 15) + '" class="chart-signnum' +
        (isLagna ? ' is-lagna' : '') + '">' + (s + 1) + '</text>');
      if (isLagna) {
        out.push('<text x="' + (x + 82) + '" y="' + (y + 15) + '" text-anchor="end" class="south-lagna-badge">La</text>');
      }

      var labels = bySign[s];
      var perRow = 4;
      var rows = packRows(labels, perRow);
      if (rows.length) {
        var lineH = rows.length >= 4 ? 10.4 : (rows.length === 3 ? 11.8 : 13.4);
        var totalH = rows.length * lineH;
        var top = y + 51 - totalH / 2;
        var cls = rows.length >= 4 ? 'is-dense' : (rows.length === 3 ? 'is-compact' : '');
        rows.forEach(function (rowLabels, index) {
          var baseline = top + (index + 0.79) * lineH;
          out.push(planetRow(x + 45, baseline, rowLabels, cls));
        });
      }
      out.push('</g>');
    }

    out.push('<rect x="90" y="90" width="180" height="180" class="chart-center-frame"/>');
    if (data.title) {
      out.push('<text x="180" y="169" text-anchor="middle" class="chart-center-title">' + esc(data.title) + '</text>');
    }
    if (data.subtitle) {
      out.push('<text x="180" y="190" text-anchor="middle" class="chart-center-sub">' + esc(data.subtitle) + '</text>');
    }
    out.push('</svg>');
    return out.join('');
  }

  return {
    renderNorth: renderNorth,
    renderSouth: renderSouth,
    NORTH_HOUSES: NORTH_HOUSES,
    SOUTH_CELLS: SOUTH_CELLS
  };
});
