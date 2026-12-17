/* OpenJyotish Web Edition — browser controller: form, API calls, preferences, rendering. */
(function () {
  'use strict';

  if (typeof window === 'undefined' || typeof document === 'undefined') return;
  var I18N = window.OJ_I18N;
  var R = window.OJ_RENDER;
  var Charts = window.OJCharts;
  if (!I18N || !R || !Charts) return;

  var YEAR_MIN = 1800;
  var YEAR_MAX = 2399;
  var PLACE_DEBOUNCE_MS = 220;
  var REQUEST_TIMEOUT_MS = 45000;
  var PLACEHOLDER_EXAMPLE = {
    name: 'Example', date: '1970-04-04', time: '23:18:20', place: 'Chennai',
    latitude: '13.08', longitude: '80.27', timezone: 'Asia/Kolkata',
    ayanamsa: 'lahiri', nodes: 'mean'
  };

  var state = {
    lang: 'en',
    theme: 'light',
    chartStyle: 'north',
    view: 'welcome',
    loading: false,
    options: null,
    chart: null,
    error: null,
    requestSeq: 0,
    placeSeq: 0,
    placeTimer: null,
    suggestions: [],
    activeSuggestion: -1,
    autoFilled: false
  };

  var els = {};

  function $(id) { return document.getElementById(id); }
  function t(key, vars) { return I18N.format(state.lang, key, vars); }

  /* ------------------------------------------------------------------ */
  /* Preferences                                                        */
  /* ------------------------------------------------------------------ */
  function readPref(key) {
    try { return window.localStorage.getItem(key); } catch (e) { return null; }
  }

  function writePref(key, value) {
    try { window.localStorage.setItem(key, value); } catch (e) { /* storage may be disabled */ }
  }

  function prefersReducedMotion() {
    return !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  }

  function isNarrow() {
    return !!(window.matchMedia && window.matchMedia('(max-width: 1020px)').matches);
  }

  function scrollToEl(el) {
    if (!el || typeof el.scrollIntoView !== 'function') return;
    try {
      el.scrollIntoView({ behavior: prefersReducedMotion() ? 'auto' : 'smooth', block: 'start' });
    } catch (e) {
      el.scrollIntoView(true);
    }
  }

  function loadPreferences() {
    var savedLang = readPref('oj.lang');
    if (savedLang === 'en' || savedLang === 'hi') {
      state.lang = savedLang;
    } else if (navigator.language && /^hi\b/i.test(navigator.language)) {
      state.lang = 'hi';
    }

    var savedTheme = readPref('oj.theme');
    if (savedTheme === 'light' || savedTheme === 'dark') {
      state.theme = savedTheme;
    } else if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) {
      state.theme = 'dark';
    }

    var savedStyle = readPref('oj.chartStyle');
    if (savedStyle === 'north' || savedStyle === 'south') state.chartStyle = savedStyle;
  }

  /* ------------------------------------------------------------------ */
  /* Static text, theme and view state                                  */
  /* ------------------------------------------------------------------ */
  function applyTheme() {
    els.html.setAttribute('data-theme', state.theme);
    var isDark = state.theme === 'dark';
    els.themeToggle.setAttribute('aria-pressed', isDark ? 'true' : 'false');
    els.themeToggle.setAttribute('aria-label', t('themeToggle'));
    els.themeToggle.setAttribute('title', t('themeToggle'));
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', isDark ? '#100d0a' : '#f5efe4');
    if (typeof window.CustomEvent === 'function' && typeof window.dispatchEvent === 'function') {
      window.dispatchEvent(new window.CustomEvent('oj:themechange', { detail: { theme: state.theme } }));
    }
  }

  function updateSubmitLabel() {
    els.submitLabel.textContent = state.loading ? t('submitLoading') : t('submit');
    els.submitBtn.disabled = state.loading;
    els.exampleBtn.disabled = state.loading;
    els.submitBtn.classList.toggle('is-loading', state.loading);
    els.submitBtn.setAttribute('aria-busy', state.loading ? 'true' : 'false');
  }

  function updateChartStyleButtons() {
    var buttons = document.querySelectorAll('[data-style]');
    for (var i = 0; i < buttons.length; i += 1) {
      var active = buttons[i].getAttribute('data-style') === state.chartStyle;
      buttons[i].setAttribute('aria-pressed', active ? 'true' : 'false');
    }
  }

  function applyLanguage() {
    els.html.setAttribute('lang', state.lang);
    document.title = t('appTitle') + ' — ' + t('appTagline');

    var textNodes = document.querySelectorAll('[data-i18n]');
    for (var i = 0; i < textNodes.length; i += 1) {
      textNodes[i].textContent = t(textNodes[i].getAttribute('data-i18n'));
    }
    var placeholderNodes = document.querySelectorAll('[data-i18n-placeholder]');
    for (var j = 0; j < placeholderNodes.length; j += 1) {
      placeholderNodes[j].setAttribute('placeholder', t(placeholderNodes[j].getAttribute('data-i18n-placeholder')));
    }
    var ariaNodes = document.querySelectorAll('[data-i18n-aria]');
    for (var k = 0; k < ariaNodes.length; k += 1) {
      ariaNodes[k].setAttribute('aria-label', t(ariaNodes[k].getAttribute('data-i18n-aria')));
    }
    var langButtons = document.querySelectorAll('.lang-switch [data-lang]');
    for (var n = 0; n < langButtons.length; n += 1) {
      var isCurrent = langButtons[n].getAttribute('data-lang') === state.lang;
      langButtons[n].setAttribute('aria-pressed', isCurrent ? 'true' : 'false');
    }

    updateSubmitLabel();
    updateChartStyleButtons();
    applyTheme();
    renderError();
    if (state.chart) renderChartData();
    if (typeof window.CustomEvent === 'function' && typeof window.dispatchEvent === 'function') {
      window.dispatchEvent(new window.CustomEvent('oj:langchange', { detail: { lang: state.lang } }));
    }
  }

  function setView(view) {
    state.view = view;
    els.welcome.hidden = view !== 'welcome';
    els.loadingPanel.hidden = view !== 'loading';
    els.resultsBody.hidden = view !== 'chart';
  }

  function announce(message) {
    if (!els.srAnnounce) return;
    els.srAnnounce.textContent = '';
    window.setTimeout(function () { els.srAnnounce.textContent = message; }, 30);
  }

  /* ------------------------------------------------------------------ */
  /* Errors                                                             */
  /* ------------------------------------------------------------------ */
  function renderError() {
    if (!state.error) {
      els.formError.hidden = true;
      els.formError.textContent = '';
      return;
    }
    els.formError.textContent = t(state.error.key, state.error.params);
    els.formError.hidden = false;
  }

  function clearError() {
    state.error = null;
    renderError();
  }

  function showError(key, params, focusId) {
    state.error = { key: key, params: params || null };
    renderError();
    if (focusId) {
      var field = $(focusId);
      if (focusId === 'latitude' || focusId === 'longitude' || focusId === 'timezone') {
        els.advanced.open = true;
      }
      if (field && typeof field.focus === 'function') {
        try { field.focus({ preventScroll: true }); } catch (e) { field.focus(); }
      }
    }
    if (isNarrow()) scrollToEl(els.formError);
  }

  function serverErrorKey(status, body) {
    var detail = body && body.detail;
    if (Array.isArray(detail)) {
      detail = detail.map(function (item) { return item && item.msg ? String(item.msg) : ''; })
        .filter(Boolean).join(' ');
    }
    if (typeof detail !== 'string') detail = '';
    var text = detail.toLowerCase();
    if (text.indexOf('place not found') !== -1) return 'errorPlaceNotFound';
    if (text.indexOf('timezone') !== -1) return 'errorInvalidTz';
    if (text.indexOf('date') !== -1) return 'errorDate';
    if (text.indexOf('time must') !== -1 || text.indexOf('time is') !== -1) return 'errorTime';
    if (text.indexOf('latitude') !== -1 || text.indexOf('longitude') !== -1) return 'errorLatLon';
    if (status === 422) return 'errorGeneric';
    return 'errorGeneric';
  }

  /* ------------------------------------------------------------------ */
  /* Result rendering                                                   */
  /* ------------------------------------------------------------------ */
  function renderCharts() {
    if (!state.chart) return;
    var specs = R.chartSpecs(state.chart, state.lang);
    var renderer = state.chartStyle === 'south' ? Charts.renderSouth : Charts.renderNorth;
    els.chartRasi.innerHTML = renderer(specs.rasi);
    els.chartNavamsa.innerHTML = renderer(specs.navamsa);
    els.chartLegend.textContent = t('chartLegend');
  }

  function renderChartData() {
    if (!state.chart) return;
    els.summaryCards.innerHTML = R.summaryHTML(state.chart, state.lang);
    els.planetsBody.innerHTML = R.planetsHTML(state.chart, state.lang);
    els.housesGrid.innerHTML = R.housesHTML(state.chart, state.lang);
    els.dashaCurrent.innerHTML = R.dashaCurrentHTML(state.chart, state.lang);
    els.dashaList.innerHTML = R.dashaListHTML(state.chart, state.lang);
    els.panchangaGrid.innerHTML = R.panchangaHTML(state.chart, state.lang);
    els.metaLine.innerHTML = R.metaHTML(state.chart, state.lang, state.options);
    renderCharts();
  }

  /* ------------------------------------------------------------------ */
  /* Form validation and submission                                     */
  /* ------------------------------------------------------------------ */
  function isValidDate(value) {
    var match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
    if (!match) return false;
    var y = Number(match[1]);
    var mo = Number(match[2]);
    var d = Number(match[3]);
    if (y < YEAR_MIN || y > YEAR_MAX) return false;
    var dt = new Date(Date.UTC(y, mo - 1, d));
    return dt.getUTCFullYear() === y && dt.getUTCMonth() === mo - 1 && dt.getUTCDate() === d;
  }

  function isValidTime(value) {
    return /^(?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d)?$/.test(value);
  }

  function buildPayload() {
    var date = els.date.value.trim();
    if (!isValidDate(date)) {
      showError('errorDate', null, 'date');
      return null;
    }
    var time = els.time.value.trim();
    if (!isValidTime(time)) {
      showError('errorTime', null, 'time');
      return null;
    }

    var placeText = els.place.value.trim();
    var latRaw = els.latitude.value.trim();
    var lonRaw = els.longitude.value.trim();
    var tzRaw = els.timezone.value.trim();
    var payload = {
      name: els.name.value.trim(),
      date: date,
      time: time,
      ayanamsa: els.ayanamsa.value || 'lahiri',
      nodes: els.nodes.value || 'mean'
    };

    if (latRaw !== '' || lonRaw !== '') {
      if (latRaw === '' || lonRaw === '') {
        showError('errorLatLon', null, latRaw === '' ? 'latitude' : 'longitude');
        return null;
      }
      var lat = Number(latRaw);
      var lon = Number(lonRaw);
      if (!isFinite(lat) || !isFinite(lon)) {
        showError('errorLatLon', null, !isFinite(lat) ? 'latitude' : 'longitude');
        return null;
      }
      if (lat < -90 || lat > 90 || lon < -180 || lon > 180) {
        showError('errorCoordRange', null, (lat < -90 || lat > 90) ? 'latitude' : 'longitude');
        return null;
      }
      if (!tzRaw) {
        showError('errorTzRequired', null, 'timezone');
        return null;
      }
      payload.latitude = lat;
      payload.longitude = lon;
      payload.timezone = tzRaw;
      if (placeText) payload.place = placeText;
      return payload;
    }

    if (!placeText) {
      showError('errorRequired', null, 'place');
      return null;
    }
    payload.place = placeText;
    if (tzRaw) payload.timezone = tzRaw;
    return payload;
  }

  function handleSubmit(event) {
    if (event) event.preventDefault();
    if (state.loading) return;
    clearError();
    closeSuggestions();
    var payload = buildPayload();
    if (!payload) return;
    requestChart(payload);
  }

  function requestChart(payload) {
    state.requestSeq += 1;
    var seq = state.requestSeq;
    state.loading = true;
    updateSubmitLabel();
    setView('loading');
    if (isNarrow()) scrollToEl(els.results);

    var controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
    var timer = window.setTimeout(function () {
      if (controller) controller.abort();
    }, REQUEST_TIMEOUT_MS);

    fetch('/api/chart', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
      body: JSON.stringify(payload),
      signal: controller ? controller.signal : undefined
    }).then(function (response) {
      return response.json().catch(function () { return null; }).then(function (body) {
        if (!response.ok) {
          var error = new Error('HTTP ' + response.status);
          error.status = response.status;
          error.body = body;
          throw error;
        }
        if (!body || typeof body !== 'object' || !body.meta) {
          throw new Error('Malformed chart response');
        }
        return body;
      });
    }).then(function (data) {
      window.clearTimeout(timer);
      if (seq !== state.requestSeq) return;
      state.chart = data;
      state.loading = false;
      updateSubmitLabel();
      renderChartData();
      setView('chart');
      var placeName = (data.meta.place && data.meta.place.name) || payload.place || '';
      announce(t('chartReady', { place: placeName || '—' }));
      if (isNarrow()) scrollToEl(els.resultsBody);
    }).catch(function (error) {
      window.clearTimeout(timer);
      if (seq !== state.requestSeq) return;
      state.loading = false;
      updateSubmitLabel();
      setView(state.chart ? 'chart' : 'welcome');
      if (error && error.status) {
        showError(serverErrorKey(error.status, error.body));
      } else {
        showError('errorNetwork');
      }
    });
  }

  function setSelectValue(select, value) {
    select.value = value;
    if (select.value !== value && select.options.length) select.selectedIndex = 0;
  }

  function fillExample() {
    els.name.value = PLACEHOLDER_EXAMPLE.name;
    els.date.value = PLACEHOLDER_EXAMPLE.date;
    els.time.value = PLACEHOLDER_EXAMPLE.time;
    els.place.value = PLACEHOLDER_EXAMPLE.place;
    els.latitude.value = PLACEHOLDER_EXAMPLE.latitude;
    els.longitude.value = PLACEHOLDER_EXAMPLE.longitude;
    els.timezone.value = PLACEHOLDER_EXAMPLE.timezone;
    setSelectValue(els.ayanamsa, PLACEHOLDER_EXAMPLE.ayanamsa);
    setSelectValue(els.nodes, PLACEHOLDER_EXAMPLE.nodes);
    state.autoFilled = false;
    closeSuggestions();
    clearError();
  }

  function handleExample() {
    if (state.loading) return;
    fillExample();
    var payload = buildPayload();
    if (payload) requestChart(payload);
  }

  /* ------------------------------------------------------------------ */
  /* Place autocomplete                                                 */
  /* ------------------------------------------------------------------ */
  function closeSuggestions() {
    state.placeSeq += 1;
    if (state.placeTimer) {
      window.clearTimeout(state.placeTimer);
      state.placeTimer = null;
    }
    state.suggestions = [];
    state.activeSuggestion = -1;
    els.placeList.hidden = true;
    els.placeList.innerHTML = '';
    els.place.setAttribute('aria-expanded', 'false');
    els.place.removeAttribute('aria-activedescendant');
  }

  function renderSuggestions() {
    var html = '';
    if (!state.suggestions.length) {
      html = '<li class="is-empty" role="presentation">' + R.esc(t('suggestionEmpty')) + '</li>';
    } else {
      html = state.suggestions.map(function (item, index) {
        var coords = (item.latitude != null && item.longitude != null)
          ? Number(item.latitude).toFixed(2) + '°, ' + Number(item.longitude).toFixed(2) + '°'
          : '';
        var meta = [item.country, coords].filter(Boolean).join(' · ');
        var active = index === state.activeSuggestion;
        return '<li id="place-opt-' + index + '" role="option" data-index="' + index + '" aria-selected="' +
          (active ? 'true' : 'false') + '"' + (active ? ' class="is-active"' : '') + '>' +
          '<span class="suggestion-name">' + R.esc(item.name) + '</span>' +
          '<span class="suggestion-meta">' + R.esc(meta) + '</span></li>';
      }).join('');
    }
    els.placeList.innerHTML = html;
    els.placeList.hidden = false;
    els.place.setAttribute('aria-expanded', 'true');
    if (state.activeSuggestion >= 0) {
      els.place.setAttribute('aria-activedescendant', 'place-opt-' + state.activeSuggestion);
      var activeEl = $('place-opt-' + state.activeSuggestion);
      if (activeEl && typeof activeEl.scrollIntoView === 'function') {
        activeEl.scrollIntoView({ block: 'nearest' });
      }
    } else {
      els.place.removeAttribute('aria-activedescendant');
    }
  }

  function selectSuggestion(index) {
    var item = state.suggestions[index];
    if (!item) return;
    els.place.value = item.name;
    if (item.latitude != null && item.longitude != null) {
      els.latitude.value = String(item.latitude);
      els.longitude.value = String(item.longitude);
    }
    if (item.timezone) els.timezone.value = item.timezone;
    state.autoFilled = true;
    clearError();
    closeSuggestions();
    els.place.focus();
  }

  function fetchPlaces(query) {
    state.placeSeq += 1;
    var seq = state.placeSeq;
    fetch('/api/places?q=' + encodeURIComponent(query) + '&limit=8', { headers: { 'Accept': 'application/json' } })
      .then(function (response) {
        if (!response.ok) throw new Error('HTTP ' + response.status);
        return response.json();
      })
      .then(function (data) {
        if (seq !== state.placeSeq) return;
        state.suggestions = data && Array.isArray(data.results) ? data.results : [];
        state.activeSuggestion = state.suggestions.length ? 0 : -1;
        renderSuggestions();
      })
      .catch(function () {
        if (seq !== state.placeSeq) return;
        closeSuggestions();
      });
  }

  function onPlaceInput() {
    if (state.autoFilled) {
      els.latitude.value = '';
      els.longitude.value = '';
      els.timezone.value = '';
      state.autoFilled = false;
    }
    var query = els.place.value.trim();
    state.placeSeq += 1;
    if (state.placeTimer) window.clearTimeout(state.placeTimer);
    if (query.length < 2) {
      closeSuggestions();
      return;
    }
    state.placeTimer = window.setTimeout(function () { fetchPlaces(query); }, PLACE_DEBOUNCE_MS);
  }

  function onPlaceKeydown(event) {
    var key = event.key;
    var hasOptions = state.suggestions.length > 0;
    var isOpen = !els.placeList.hidden;

    if (key === 'ArrowDown' || key === 'ArrowUp') {
      event.preventDefault();
      if (!isOpen || !hasOptions) {
        var query = els.place.value.trim();
        if (query.length >= 2) {
          if (state.placeTimer) window.clearTimeout(state.placeTimer);
          fetchPlaces(query);
        }
        return;
      }
      var count = state.suggestions.length;
      if (key === 'ArrowDown') state.activeSuggestion = (state.activeSuggestion + 1) % count;
      else state.activeSuggestion = (state.activeSuggestion - 1 + count) % count;
      renderSuggestions();
    } else if (key === 'Enter') {
      if (isOpen && hasOptions && state.activeSuggestion >= 0) {
        event.preventDefault();
        selectSuggestion(state.activeSuggestion);
      }
    } else if (key === 'Escape') {
      if (isOpen) {
        event.preventDefault();
        closeSuggestions();
      }
    }
  }

  /* ------------------------------------------------------------------ */
  /* Controls                                                           */
  /* ------------------------------------------------------------------ */
  function toggleTheme() {
    state.theme = state.theme === 'dark' ? 'light' : 'dark';
    writePref('oj.theme', state.theme);
    applyTheme();
  }

  function setLanguage(lang) {
    if (lang !== 'en' && lang !== 'hi') return;
    if (lang === state.lang) return;
    state.lang = lang;
    writePref('oj.lang', lang);
    closeSuggestions();
    applyLanguage();
  }

  function setChartStyle(style) {
    if (style !== 'north' && style !== 'south') return;
    state.chartStyle = style;
    writePref('oj.chartStyle', style);
    updateChartStyleButtons();
    renderCharts();
  }

  function loadOptions() {
    fetch('/api/options', { headers: { 'Accept': 'application/json' } })
      .then(function (response) { return response.ok ? response.json() : null; })
      .then(function (options) {
        if (!options || !Array.isArray(options.ayanamsas)) return;
        state.options = options;
        var select = els.ayanamsa;
        var previous = select.value || options.default_ayanamsa || 'lahiri';
        select.innerHTML = '';
        options.ayanamsas.forEach(function (item) {
          if (!item || !item.key) return;
          var option = document.createElement('option');
          option.value = String(item.key);
          option.textContent = String(item.label || item.key);
          select.appendChild(option);
        });
        setSelectValue(select, previous);
        if (select.value !== previous) setSelectValue(select, options.default_ayanamsa || 'lahiri');
        if (state.chart) els.metaLine.innerHTML = R.metaHTML(state.chart, state.lang, state.options);
      })
      .catch(function () { /* static Lahiri / mean defaults stay usable */ });
  }

  function cacheElements() {
    els.html = document.documentElement;
    els.form = $('birth-form');
    els.name = $('name');
    els.date = $('date');
    els.time = $('time');
    els.place = $('place');
    els.placeList = $('place-list');
    els.advanced = $('advanced');
    els.latitude = $('latitude');
    els.longitude = $('longitude');
    els.timezone = $('timezone');
    els.ayanamsa = $('ayanamsa');
    els.nodes = $('nodes');
    els.formError = $('form-error');
    els.submitBtn = $('submit-btn');
    els.submitLabel = els.submitBtn.querySelector('.btn-label');
    els.exampleBtn = $('example-btn');
    els.themeToggle = $('theme-toggle');
    els.results = $('results');
    els.welcome = $('welcome');
    els.loadingPanel = $('loading-panel');
    els.resultsBody = $('results-body');
    els.summaryCards = $('summary-cards');
    els.chartRasi = $('chart-rasi');
    els.chartNavamsa = $('chart-navamsa');
    els.chartLegend = $('chart-legend');
    els.planetsBody = $('planets-body');
    els.housesGrid = $('houses-grid');
    els.dashaCurrent = $('dasha-current');
    els.dashaList = $('dasha-list');
    els.panchangaGrid = $('panchanga-grid');
    els.metaLine = $('meta-line');
    els.srAnnounce = $('sr-announce');
    els.combo = els.place.closest ? els.place.closest('.combo') : null;
  }

  function bindEvents() {
    els.form.addEventListener('submit', handleSubmit);
    els.exampleBtn.addEventListener('click', handleExample);
    els.themeToggle.addEventListener('click', toggleTheme);

    var langButtons = document.querySelectorAll('.lang-switch [data-lang]');
    for (var i = 0; i < langButtons.length; i += 1) {
      langButtons[i].addEventListener('click', function () {
        setLanguage(this.getAttribute('data-lang'));
      });
    }
    var styleButtons = document.querySelectorAll('[data-style]');
    for (var j = 0; j < styleButtons.length; j += 1) {
      styleButtons[j].addEventListener('click', function () {
        setChartStyle(this.getAttribute('data-style'));
      });
    }

    els.place.addEventListener('input', onPlaceInput);
    els.place.addEventListener('keydown', onPlaceKeydown);
    els.placeList.addEventListener('mousedown', function (event) { event.preventDefault(); });
    els.placeList.addEventListener('click', function (event) {
      var target = event.target;
      while (target && target !== els.placeList && !(target.hasAttribute && target.hasAttribute('data-index'))) {
        target = target.parentNode;
      }
      if (!target || target === els.placeList) return;
      var index = Number(target.getAttribute('data-index'));
      if (isFinite(index)) selectSuggestion(index);
    });
    if (els.combo) {
      els.combo.addEventListener('focusout', function (event) {
        if (!els.combo.contains(event.relatedTarget)) closeSuggestions();
      });
    }
    document.addEventListener('click', function (event) {
      if (els.combo && !els.combo.contains(event.target)) closeSuggestions();
    });

    [els.latitude, els.longitude, els.timezone].forEach(function (input) {
      input.addEventListener('input', function () { state.autoFilled = false; });
    });
  }

  function init() {
    cacheElements();
    loadPreferences();
    applyLanguage();
    setView('welcome');
    updateSubmitLabel();
    bindEvents();
    loadOptions();
  }

  init();
})();
