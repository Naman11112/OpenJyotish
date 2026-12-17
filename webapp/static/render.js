/* OpenJyotish Web Edition — pure HTML builders for chart results (DOM-free, testable). */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory(require('./i18n.js'));
  } else {
    root.OJ_RENDER = factory(root.OJ_I18N);
  }
})(typeof self !== 'undefined' ? self : this, function (I18N) {
  'use strict';

  var SIGN_FROM_SHORT = {
    Ar: 'Aries', Ta: 'Taurus', Ge: 'Gemini', Cn: 'Cancer', Le: 'Leo', Vi: 'Virgo',
    Li: 'Libra', Sc: 'Scorpio', Sg: 'Sagittarius', Cp: 'Capricorn', Aq: 'Aquarius', Pi: 'Pisces'
  };

  function esc(value) {
    return String(value == null ? '' : value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function t(lang, key, vars) {
    return I18N.format(lang, key, vars);
  }

  function planetKey(name) {
    return String(name == null ? '' : name).trim().toLowerCase();
  }

  function findPlanet(planets, key) {
    var list = Array.isArray(planets) ? planets : [];
    for (var i = 0; i < list.length; i += 1) {
      if (String(list[i] && list[i].key).toLowerCase() === key) return list[i];
    }
    return null;
  }

  function fmtYears(value) {
    var n = Number(value);
    return isFinite(n) ? n.toFixed(2) : '0.00';
  }

  function fmtCoord(value) {
    var n = Number(value);
    if (!isFinite(n)) return String(value == null ? '' : value);
    return n.toFixed(4).replace(/\.?0+$/, '');
  }

  function fmtOffset(hours) {
    var total = Math.round(Number(hours) * 60);
    if (!isFinite(total)) total = 0;
    var sign = total >= 0 ? '+' : '-';
    var abs = Math.abs(total);
    var hh = Math.floor(abs / 60);
    var mm = abs % 60;
    return sign + (hh < 10 ? '0' : '') + hh + ':' + (mm < 10 ? '0' : '') + mm;
  }

  function hasValue(value) {
    return value !== null && value !== undefined && value !== '' && value !== '—';
  }

  /* ------------------------------------------------------------------ */
  function summaryCard(label, valueHtml, subHtml, options) {
    var opts = options || {};
    return '<div class="summary-item' + (opts.accent ? ' is-accent' : '') + '">' +
      '<span class="summary-label">' + esc(label) + '</span>' +
      '<div class="summary-value">' +
        (opts.dot ? '<span class="dot dot-' + esc(opts.dot) + '"></span>' : '') +
        valueHtml +
      '</div>' +
      (subHtml ? '<div class="summary-sub">' + subHtml + '</div>' : '') +
      '</div>';
  }

  function summaryHTML(data, lang) {
    var d = data || {};
    var cards = [];
    var lagna = d.lagna || {};
    var lagnaSub = t(lang, 'summaryNakshatraPada', {
      nakshatra: I18N.nakshatraName(lang, lagna.nakshatra),
      pada: lagna.pada
    }) + ' · ' + t(lang, 'summaryLord', { lord: I18N.planetName(lang, lagna.lord) });
    cards.push(summaryCard(
      t(lang, 'summaryLagnaLabel'),
      esc(I18N.signName(lang, lagna.sign)) + ' <span class="num">' + esc(lagna.degree_dms) + '</span>',
      esc(lagnaSub),
      { accent: true }
    ));

    [['summaryMoonLabel', 'moon'], ['summarySunLabel', 'sun']].forEach(function (pair) {
      var p = findPlanet(d.planets, pair[1]);
      if (!p) {
        cards.push(summaryCard(t(lang, pair[0]), '—', '', {}));
        return;
      }
      cards.push(summaryCard(
        t(lang, pair[0]),
        '<span class="dot dot-' + esc(planetKey(p.key)) + '"></span>' +
          esc(I18N.signName(lang, p.sign)) + ' <span class="num">' + esc(p.degree_dms) + '</span>',
        esc(t(lang, 'summaryNakshatraPada', {
          nakshatra: I18N.nakshatraName(lang, p.nakshatra),
          pada: p.pada
        })),
        {}
      ));
    });

    var current = d.dasha && d.dasha.current;
    if (current) {
      var md = current.mahadasha || {};
      var ad = current.antardasha;
      var lordText = I18N.planetName(lang, md.lord) + (ad ? ' / ' + I18N.planetName(lang, ad.lord) : '');
      var subParts = [];
      if (current.as_of) subParts.push(t(lang, 'summaryDashaAsOf', { date: current.as_of }));
      var activeEnd = (ad || md).end;
      if (activeEnd) subParts.push(t(lang, 'summaryDashaUntil', { date: activeEnd }));
      cards.push(summaryCard(
        t(lang, 'summaryDashaLabel'),
        esc(lordText),
        esc(subParts.join(' · ')),
        { dot: planetKey(md.lord) }
      ));
    } else {
      cards.push(summaryCard(t(lang, 'summaryDashaLabel'), esc(t(lang, 'summaryNoDasha')), '', {}));
    }
    return cards.join('');
  }

  /* ------------------------------------------------------------------ */
  function planetsHTML(data, lang) {
    var planets = (data && Array.isArray(data.planets)) ? data.planets : [];
    return planets.map(function (p) {
      var key = planetKey(p.key);
      var name = p.name || p.key || '';
      var retro = p.retrograde
        ? ' <span class="retro-badge" title="' + esc(t(lang, 'retroTitle')) + '">R</span>'
        : '';
      var dignity = String(p.dignity || '').toLowerCase();
      var dignityClass = '';
      if (dignity === 'exalted' || dignity === 'own' || dignity === 'moolatrikona' || dignity === 'friend') {
        dignityClass = ' is-good';
      } else if (dignity === 'debilitated' || dignity === 'enemy') {
        dignityClass = ' is-weak';
      }
      return '<tr>' +
        '<td><span class="planet-cell"><span class="dot dot-' + esc(key) + '"></span>' +
          '<span><span class="planet-name">' + esc(I18N.planetName(lang, name)) + '</span>' + retro +
          '<span class="cell-sub">' + esc(p.short || '') + '</span></span></span></td>' +
        '<td>' + esc(I18N.signName(lang, p.sign)) + '</td>' +
        '<td class="num">' + esc(p.degree_dms) + '</td>' +
        '<td class="num">' + esc(p.house) + '</td>' +
        '<td>' + esc(I18N.nakshatraName(lang, p.nakshatra)) +
          '<span class="cell-sub">' + esc(t(lang, 'padaShort', { pada: p.pada })) + '</span></td>' +
        '<td><span class="dignity' + dignityClass + '">' + esc(I18N.dignityName(lang, p.dignity)) + '</span></td>' +
        '</tr>';
    }).join('');
  }

  /* ------------------------------------------------------------------ */
  function housesHTML(data, lang) {
    var houses = (data && Array.isArray(data.houses)) ? data.houses : [];
    return houses.map(function (h) {
      var isLagna = Number(h.house) === 1;
      return '<div class="house-card' + (isLagna ? ' is-lagna' : '') + '">' +
        '<div class="house-top">' +
          '<span class="house-num">' + esc(t(lang, 'houseLabel', { n: h.house })) + '</span>' +
          (isLagna ? '<span class="house-badge">' + esc(t(lang, 'lagnaBadge')) + '</span>' : '') +
        '</div>' +
        '<div class="house-sign">' + esc(I18N.signName(lang, h.sign)) + '</div>' +
        '<div class="house-sub">' + esc(t(lang, 'houseLord', { lord: I18N.planetName(lang, h.lord) })) + '</div>' +
        '</div>';
    }).join('');
  }

  /* ------------------------------------------------------------------ */
  function dashaNowCard(label, period, lang) {
    return '<div class="dasha-now-card">' +
      '<span class="summary-label">' + esc(label) + '</span>' +
      '<div class="dasha-now-lord"><span class="dot dot-' + esc(planetKey(period.lord)) + '"></span>' +
        esc(I18N.planetName(lang, period.lord)) + '</div>' +
      '<div class="dasha-now-dates">' + esc(period.start) + ' → ' + esc(period.end) +
        ' · ' + esc(t(lang, 'yearsShort', { n: fmtYears(period.years) })) + '</div>' +
      '</div>';
  }

  function dashaCurrentHTML(data, lang) {
    var current = data && data.dasha && data.dasha.current;
    if (!current) return '<p class="muted">' + esc(t(lang, 'summaryNoDasha')) + '</p>';
    var md = current.mahadasha || {};
    var ad = current.antardasha;
    var html = '<div class="dasha-now">' + dashaNowCard(t(lang, 'dashaMahadasha'), md, lang);
    if (ad) html += dashaNowCard(t(lang, 'dashaAntardasha'), ad, lang);
    return html + '</div>';
  }

  function isSamePeriod(a, b) {
    return !!(a && b && a.lord === b.lord && a.start === b.start && a.end === b.end);
  }

  function dashaListHTML(data, lang) {
    var dasha = (data && data.dasha) || {};
    var mahadashas = Array.isArray(dasha.mahadashas) ? dasha.mahadashas : [];
    var current = dasha.current || null;

    return mahadashas.map(function (md) {
      var isCurrentMD = !!(current && isSamePeriod(current.mahadasha, md));
      var subs = Array.isArray(md.sub_periods) ? md.sub_periods : [];
      var body = '';
      if (subs.length) {
        var rows = subs.map(function (ad) {
          var isCurrentAD = !!(isCurrentMD && current.antardasha && isSamePeriod(current.antardasha, ad));
          return '<tr' + (isCurrentAD ? ' class="is-current-row"' : '') + '>' +
            '<td><span class="planet-cell"><span class="dot dot-' + esc(planetKey(ad.lord)) + '"></span>' +
              '<span class="planet-name">' + esc(I18N.planetName(lang, ad.lord)) + '</span>' +
              (isCurrentAD ? '<span class="badge-current is-inline">' + esc(t(lang, 'badgeCurrent')) + '</span>' : '') +
            '</span></td>' +
            '<td class="num">' + esc(ad.start) + '</td>' +
            '<td class="num">' + esc(ad.end) + '</td>' +
            '<td class="num">' + esc(fmtYears(ad.years)) + '</td>' +
            '</tr>';
        }).join('');
        var tableLabel = I18N.planetName(lang, md.lord) + ' — ' + t(lang, 'dashaAntardasha');
        body = '<div class="dasha-sub"><div class="table-wrap" role="region" aria-label="' + esc(tableLabel) + '" tabindex="0">' +
          '<table class="data-table"><thead><tr>' +
            '<th scope="col">' + esc(t(lang, 'colPeriod')) + '</th>' +
            '<th scope="col">' + esc(t(lang, 'colStart')) + '</th>' +
            '<th scope="col">' + esc(t(lang, 'colEnd')) + '</th>' +
            '<th scope="col">' + esc(t(lang, 'colYears')) + '</th>' +
          '</tr></thead><tbody>' + rows + '</tbody></table></div></div>';
      }
      return '<details class="dasha-item' + (isCurrentMD ? ' is-current' : '') + '"' + (isCurrentMD ? ' open' : '') + '>' +
        '<summary class="dasha-summary">' +
          '<span class="dasha-summary-lord"><span class="dot dot-' + esc(planetKey(md.lord)) + '"></span>' +
            esc(I18N.planetName(lang, md.lord)) + '</span>' +
          '<span class="dasha-summary-dates">' + esc(md.start) + ' → ' + esc(md.end) +
            ' · ' + esc(t(lang, 'yearsShort', { n: fmtYears(md.years) })) + '</span>' +
          (isCurrentMD ? '<span class="badge-current">' + esc(t(lang, 'badgeCurrent')) + '</span>' : '') +
        '</summary>' + body + '</details>';
    }).join('');
  }

  /* ------------------------------------------------------------------ */
  function panchangaHTML(data, lang) {
    var p = data && data.panchanga;
    if (!p) return '<p class="muted">' + esc(t(lang, 'panchangaUnavailable')) + '</p>';

    var moonSign = SIGN_FROM_SHORT[p.moon_sign] || p.moon_sign;
    var varjya = [p.varjya1, p.varjya2].filter(hasValue).join(' · ') || '—';
    var durmuhurta = [p.durmuhurta1, p.durmuhurta2].filter(hasValue).join(' · ') || '—';
    var items = [
      [t(lang, 'panchangaTithi'), I18N.tithiName(lang, p.tithi)],
      [t(lang, 'panchangaPaksha'), I18N.pakshaName(lang, p.paksha)],
      [t(lang, 'panchangaNakshatra'), I18N.nakshatraName(lang, p.nakshatra)],
      [t(lang, 'panchangaYoga'), p.yoga],
      [t(lang, 'panchangaKarana'), p.karana],
      [t(lang, 'panchangaMoonSign'), I18N.signName(lang, moonSign)],
      [t(lang, 'panchangaSunrise'), p.sunrise],
      [t(lang, 'panchangaSunset'), p.sunset],
      [t(lang, 'panchangaRahuKalam'), p.rahu_kalam],
      [t(lang, 'panchangaGulikaKalam'), p.gulika_kalam],
      [t(lang, 'panchangaYamaGandam'), p.yama_gandam],
      [t(lang, 'panchangaVarjya'), varjya],
      [t(lang, 'panchangaDurmuhurta'), durmuhurta]
    ];
    return items.map(function (item) {
      return '<div class="panchanga-item">' +
        '<span class="summary-label">' + esc(item[0]) + '</span>' +
        '<div class="summary-value">' + esc(hasValue(item[1]) ? item[1] : '—') + '</div>' +
        '</div>';
    }).join('');
  }

  /* ------------------------------------------------------------------ */
  function ayanamsaLabel(options, key) {
    var list = options && Array.isArray(options.ayanamsas) ? options.ayanamsas : [];
    for (var i = 0; i < list.length; i += 1) {
      if (list[i] && list[i].key === key) return list[i].label;
    }
    return key;
  }

  function metaHTML(data, lang, options) {
    var m = (data && data.meta) || {};
    var parts = [];
    if (m.name) {
      parts.push('<span><strong>' + esc(t(lang, 'metaName')) + ':</strong> ' + esc(m.name) + '</span>');
    }
    var dateLine = [m.date, m.time, I18N.weekdayName(lang, m.weekday)].filter(hasValue).join(' · ');
    if (dateLine) parts.push('<span>' + esc(dateLine) + '</span>');
    if (m.place && m.place.name) {
      var placeLabel = m.place.name + (m.place.country ? ', ' + m.place.country : '');
      parts.push('<span>' + esc(placeLabel) + '</span>');
    }
    if (m.latitude != null && m.longitude != null) {
      parts.push('<span>' + esc(t(lang, 'metaCoordinates', {
        lat: fmtCoord(m.latitude), lon: fmtCoord(m.longitude)
      })) + '</span>');
    }
    if (m.timezone) {
      var offset = m.tz_offset_hours != null ? ' (UTC' + fmtOffset(m.tz_offset_hours) + ')' : '';
      parts.push('<span><strong>' + esc(t(lang, 'metaTimezone')) + ':</strong> ' + esc(m.timezone + offset) + '</span>');
    }
    if (m.ayanamsa) {
      parts.push('<span><strong>' + esc(t(lang, 'metaAyanamsa')) + ':</strong> ' +
        esc(ayanamsaLabel(options, m.ayanamsa)) + ' (' +
        esc(t(lang, 'metaAyanamsaValue', { v: Number(m.ayanamsa_value || 0).toFixed(4) })) + ')</span>');
    }
    if (m.nodes) {
      parts.push('<span><strong>' + esc(t(lang, 'metaNodes')) + ':</strong> ' +
        esc(m.nodes === 'true' ? t(lang, 'metaNodeTrue') : t(lang, 'metaNodeMean')) + '</span>');
    }
    if (m.house_system) {
      parts.push('<span><strong>' + esc(t(lang, 'metaHouseSystem')) + ':</strong> ' + esc(m.house_system) + '</span>');
    }
    if (m.ephemeris) {
      parts.push('<span><strong>' + esc(t(lang, 'metaEphemeris')) + ':</strong> ' +
        esc(m.ephemeris.swiss_files ? t(lang, 'metaSwiss') : t(lang, 'metaMoshier')) + '</span>');
    }
    if (m.julian_day != null) {
      parts.push('<span><strong>' + esc(t(lang, 'metaJulianDay')) + ':</strong> <span class="num">' +
        esc(Number(m.julian_day).toFixed(6)) + '</span></span>');
    }
    return parts.join('');
  }

  /* ------------------------------------------------------------------ */
  function chartSpecs(data, lang) {
    var d = data || {};
    var lagna = d.lagna || {};
    var rasiIndex = Number(lagna.sign_index);
    if (!isFinite(rasiIndex) || rasiIndex < 0 || rasiIndex > 11) rasiIndex = 0;

    var rasiPlanets = (Array.isArray(d.planets) ? d.planets : []).map(function (p) {
      return { key: p.key, short: p.short, house: p.house, sign_index: p.sign_index };
    });

    var navamsa = d.navamsa || {};
    var navLagna = navamsa.lagna || {};
    var navLagnaIndex = Number(navLagna.sign_index);
    if (!isFinite(navLagnaIndex) || navLagnaIndex < 0 || navLagnaIndex > 11) navLagnaIndex = 0;
    var navPlanets = (Array.isArray(navamsa.planets) ? navamsa.planets : []).map(function (p) {
      var sign = Number(p.sign_index);
      if (!isFinite(sign)) sign = 0;
      sign = ((Math.round(sign) % 12) + 12) % 12;
      return {
        key: p.key,
        short: p.short,
        sign_index: sign,
        house: ((sign - navLagnaIndex) % 12 + 12) % 12 + 1
      };
    });

    return {
      rasi: {
        lagnaSignIndex: rasiIndex,
        planets: rasiPlanets,
        title: t(lang, 'centerRasi'),
        subtitle: t(lang, 'southSubRasi'),
        ariaLabel: t(lang, 'chartAriaRasi')
      },
      navamsa: {
        lagnaSignIndex: navLagnaIndex,
        planets: navPlanets,
        title: t(lang, 'centerNavamsa'),
        subtitle: t(lang, 'southSubNavamsa'),
        ariaLabel: t(lang, 'chartAriaNavamsa')
      }
    };
  }

  return {
    esc: esc,
    summaryHTML: summaryHTML,
    planetsHTML: planetsHTML,
    housesHTML: housesHTML,
    dashaCurrentHTML: dashaCurrentHTML,
    dashaListHTML: dashaListHTML,
    panchangaHTML: panchangaHTML,
    metaHTML: metaHTML,
    chartSpecs: chartSpecs
  };
});
