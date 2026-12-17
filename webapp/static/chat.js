/* OpenJyotish Web Edition V2 — chat-first controller (CSP-safe, no dependencies). */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory(null, null);
  } else {
    root.OJ_CHAT = factory(root, root.document);
  }
})(typeof self !== 'undefined' ? self : this, function (root, document) {
  'use strict';

  function escapeHTML(value) {
    return String(value == null ? '' : value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  /* ------------------------------------------------------------------ */
  /* Pure markdown renderer (escapes all HTML before formatting)         */
  /* ------------------------------------------------------------------ */
  function renderMarkdown(text) {
    var source = String(text == null ? '' : text).replace(/\r\n?/g, '\n');
    var lines = source.split('\n');
    var out = [];

    function inline(raw) {
      var s = escapeHTML(raw);
      s = s.replace(/`([^`]+)`/g, '<code>$1</code>');
      s = s.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
      s = s.replace(/(^|[^*])\*([^*\n]+)\*/g, '$1<em>$2</em>');
      return s;
    }

    function isTableSeparator(line) {
      return /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?\s*$/.test(line);
    }

    function splitRow(line) {
      var trimmed = line.trim();
      if (trimmed.charAt(0) === '|') trimmed = trimmed.slice(1);
      if (trimmed.charAt(trimmed.length - 1) === '|') trimmed = trimmed.slice(0, -1);
      return trimmed.split('|').map(function (cell) { return cell.trim(); });
    }

    function startsBlock(line, index) {
      return /^```/.test(line) ||
        /^#{1,4}\s+/.test(line) ||
        /^\s*---+\s*$/.test(line) ||
        /^\s*>\s?/.test(line) ||
        /^\s*[-*]\s+/.test(line) ||
        /^\s*\d+\.\s+/.test(line) ||
        (line.indexOf('|') !== -1 && isTableSeparator(lines[index + 1] || ''));
    }

    var i = 0;
    while (i < lines.length) {
      var line = lines[i];

      if (!line.trim()) { i += 1; continue; }

      if (/^\s*```/.test(line)) {
        var code = [];
        i += 1;
        while (i < lines.length && !/^\s*```/.test(lines[i])) {
          code.push(lines[i]);
          i += 1;
        }
        if (i < lines.length) i += 1;
        out.push('<pre><code>' + escapeHTML(code.join('\n')) + '</code></pre>');
        continue;
      }

      if (/^\s*---+\s*$/.test(line)) {
        out.push('<hr>');
        i += 1;
        continue;
      }

      var heading = /^(#{1,4})\s+(.*)$/.exec(line);
      if (heading) {
        var level = heading[1].length;
        out.push('<h' + level + '>' + inline(heading[2]) + '</h' + level + '>');
        i += 1;
        continue;
      }

      if (i + 1 < lines.length && line.indexOf('|') !== -1 && isTableSeparator(lines[i + 1])) {
        var headers = splitRow(line);
        var rows = [];
        i += 2;
        while (i < lines.length && lines[i].indexOf('|') !== -1 && lines[i].trim()) {
          rows.push(splitRow(lines[i]));
          i += 1;
        }
        var table = ['<table><thead><tr>'];
        headers.forEach(function (cell) { table.push('<th>' + inline(cell) + '</th>'); });
        table.push('</tr></thead><tbody>');
        rows.forEach(function (row) {
          table.push('<tr>');
          headers.forEach(function (_, index) { table.push('<td>' + inline(row[index] || '') + '</td>'); });
          table.push('</tr>');
        });
        table.push('</tbody></table>');
        out.push(table.join(''));
        continue;
      }

      if (/^\s*>\s?/.test(line)) {
        var quote = [];
        while (i < lines.length && /^\s*>\s?/.test(lines[i])) {
          quote.push(lines[i].replace(/^\s*>\s?/, ''));
          i += 1;
        }
        out.push('<blockquote>' + quote.map(inline).join('<br>') + '</blockquote>');
        continue;
      }

      if (/^\s*[-*]\s+/.test(line)) {
        var ul = ['<ul>'];
        while (i < lines.length && /^\s*[-*]\s+/.test(lines[i])) {
          ul.push('<li>' + inline(lines[i].replace(/^\s*[-*]\s+/, '')) + '</li>');
          i += 1;
        }
        ul.push('</ul>');
        out.push(ul.join(''));
        continue;
      }

      if (/^\s*\d+\.\s+/.test(line)) {
        var ol = ['<ol>'];
        while (i < lines.length && /^\s*\d+\.\s+/.test(lines[i])) {
          ol.push('<li>' + inline(lines[i].replace(/^\s*\d+\.\s+/, '')) + '</li>');
          i += 1;
        }
        ol.push('</ol>');
        out.push(ol.join(''));
        continue;
      }

      var paragraph = [line];
      i += 1;
      while (i < lines.length && lines[i].trim() && !startsBlock(lines[i], i)) {
        paragraph.push(lines[i]);
        i += 1;
      }
      out.push('<p>' + paragraph.map(inline).join(' ') + '</p>');
    }
    return out.join('\n');
  }

  if (!root || !document) {
    return { escapeHTML: escapeHTML, renderMarkdown: renderMarkdown };
  }

  var I18N = root.OJ_I18N;
  if (!I18N) return { escapeHTML: escapeHTML, renderMarkdown: renderMarkdown };

  var STORAGE_CLIENT = 'oj.client';
  var MAX_CHARS = 4000;
  var els = {};
  var state = {
    lang: 'en',
    clientId: '',
    conversationId: null,
    conversations: [],
    messages: [],
    birth: null,
    remember: false,
    sending: false,
    aborter: null,
    title: '',
    placeTimer: null
  };

  function t(key, vars) { return I18N.format(state.lang, key, vars); }
  function byId(id) { return document.getElementById(id); }

  function readStorage(key) {
    try { return root.localStorage.getItem(key); } catch (e) { return null; }
  }
  function writeStorage(key, value) {
    try { root.localStorage.setItem(key, value); } catch (e) { /* disabled storage */ }
  }

  function randomClientId() {
    var bytes = new Uint8Array(18);
    if (root.crypto && typeof root.crypto.getRandomValues === 'function') {
      root.crypto.getRandomValues(bytes);
    } else {
      for (var i = 0; i < bytes.length; i += 1) bytes[i] = Math.floor(Math.random() * 256);
    }
    var out = 'oj_';
    for (var j = 0; j < bytes.length; j += 1) out += ('0' + bytes[j].toString(16)).slice(-2);
    return out;
  }

  function ensureClientId() {
    var existing = readStorage(STORAGE_CLIENT);
    if (existing && /^[A-Za-z0-9_-]{16,64}$/.test(existing)) return existing;
    var created = randomClientId();
    writeStorage(STORAGE_CLIENT, created);
    return created;
  }

  function detectLang() {
    return document.documentElement.getAttribute('lang') === 'hi' ? 'hi' : 'en';
  }

  function announce(message) {
    if (!els.srAnnounce) return;
    els.srAnnounce.textContent = '';
    root.setTimeout(function () { els.srAnnounce.textContent = message; }, 30);
  }

  function api(path, options) {
    options = options || {};
    var headers = options.headers || {};
    headers.Accept = 'application/json';
    headers['X-OJ-Client'] = state.clientId;
    if (options.body) headers['Content-Type'] = 'application/json';
    return root.fetch(path, {
      method: options.method || 'GET',
      headers: headers,
      body: options.body,
      signal: options.signal
    }).then(function (response) {
      return response.json().catch(function () { return {}; }).then(function (body) {
        if (!response.ok) {
          var detail = body && body.detail;
          if (Array.isArray(detail)) {
            detail = detail.map(function (item) { return item && item.msg ? item.msg : ''; }).filter(Boolean).join(' ');
          }
          var error = new Error(typeof detail === 'string' && detail ? detail : 'HTTP ' + response.status);
          error.status = response.status;
          throw error;
        }
        return body;
      });
    });
  }

  function showError(message) {
    if (!els.error) return;
    if (!message) {
      els.error.hidden = true;
      els.error.textContent = '';
      return;
    }
    els.error.textContent = message;
    els.error.hidden = false;
  }

  function showErrorKey(key) {
    showError(t(key));
  }

  function setSending(on) {
    state.sending = on;
    els.send.disabled = on;
    els.stop.hidden = !on;
    var label = els.send.querySelector('.send-label');
    if (label) label.textContent = on ? t('chatSending') : t('chatSend');
    els.form.setAttribute('aria-busy', on ? 'true' : 'false');
  }

  function updateTitle() {
    els.title.textContent = state.title || t('chatUntitled');
  }

  function updateWelcome() {
    var hasMessages = state.messages.length > 0 || state.sending;
    els.welcome.hidden = hasMessages;
  }

  function scrollToBottom() {
    if (!els.scroll) return;
    root.setTimeout(function () {
      els.scroll.scrollTop = els.scroll.scrollHeight;
    }, 20);
  }

  function autoResize() {
    if (!els.input) return;
    els.input.style.height = 'auto';
    var height = Math.min(els.input.scrollHeight || 40, 200);
    els.input.style.height = Math.max(height, 40) + 'px';
  }

  /* ------------------------------------------------------------------ */
  /* Chart card                                                         */
  /* ------------------------------------------------------------------ */
  function findPlanet(chart, key) {
    var list = (chart && chart.planets) || [];
    for (var i = 0; i < list.length; i += 1) {
      if (String(list[i].key || '').toLowerCase() === key) return list[i];
    }
    return null;
  }

  function signLabel(sign) {
    return I18N.signName(state.lang, sign || '—');
  }

  function planetLabel(planet) {
    if (!planet) return '—';
    var name = I18N.planetName(state.lang, planet.key || planet.name || '');
    var degree = planet.degree_dms || '';
    return (name + (degree ? ' ' + degree : '')).trim() || '—';
  }

  function lordLabel(lord) {
    if (!lord) return '—';
    return I18N.planetName(state.lang, String(lord).toLowerCase());
  }

  function placeText(place) {
    if (!place) return '';
    if (typeof place === 'string') return place;
    return place.name || '';
  }

  function buildChartCard(chart, label) {
    var card = document.createElement('section');
    card.className = 'chart-card';
    card.setAttribute('aria-label', t('chartCardTitle'));

    var head = document.createElement('div');
    head.className = 'chart-card-head';
    var title = document.createElement('h4');
    title.textContent = t('chartCardTitle') + (label ? ' ' + label : '');
    var sub = document.createElement('span');
    sub.className = 'chart-card-sub';
    var meta = chart.meta || {};
    sub.textContent = [meta.date, meta.time, placeText(meta.place)].filter(Boolean).join(' · ');
    head.appendChild(title);
    if (sub.textContent) head.appendChild(sub);
    card.appendChild(head);

    var facts = document.createElement('dl');
    facts.className = 'chart-facts';

    function addFact(term, value) {
      var item = document.createElement('div');
      item.className = 'chart-fact';
      var dt = document.createElement('dt');
      dt.textContent = term;
      var dd = document.createElement('dd');
      dd.textContent = value || '—';
      item.appendChild(dt);
      item.appendChild(dd);
      facts.appendChild(item);
    }

    var lagna = chart.lagna || {};
    var moon = findPlanet(chart, 'moon');
    var sun = findPlanet(chart, 'sun');
    addFact(t('chartLagna'), signLabel(lagna.sign) + (lagna.degree_dms ? ' ' + lagna.degree_dms : ''));
    addFact(t('chartMoon'), moon ? signLabel(moon.sign) + ' ' + (moon.degree_dms || '') : '—');
    addFact(t('chartSun'), sun ? signLabel(sun.sign) + ' ' + (sun.degree_dms || '') : '—');

    var current = chart.dasha_current;
    var dashaText = '—';
    if (current) {
      var maha = lordLabel((current.mahadasha || {}).lord);
      var antar = lordLabel((current.antardasha || {}).lord);
      dashaText = antar && antar !== '—' ? maha + ' / ' + antar : maha;
    }
    addFact(t('chartDasha'), dashaText);

    var navLagna = chart.navamsa_lagna;
    if (navLagna) addFact(t('chartNavamsa'), signLabel(navLagna.sign) + (navLagna.degree_dms ? ' ' + navLagna.degree_dms : ''));

    var pan = chart.panchanga;
    if (pan) {
      addFact(t('chartTithi'), I18N.tithiName(state.lang, pan.tithi || '') + (pan.paksha ? ' · ' + I18N.pakshaName(state.lang, pan.paksha) : ''));
      addFact(t('chartNakshatra'), I18N.nakshatraName(state.lang, pan.nakshatra || ''));
    }

    card.appendChild(facts);
    return card;
  }

  /* ------------------------------------------------------------------ */
  /* Message rendering                                                  */
  /* ------------------------------------------------------------------ */
  function copyText(text, button) {
    function done(ok) {
      if (!button) return;
      var previous = button.getAttribute('data-label') || button.textContent;
      button.setAttribute('data-label', previous);
      button.textContent = ok ? t('chatCopied') : t('chatCopyFailed');
      root.setTimeout(function () { button.textContent = previous; }, 1500);
    }

    if (root.navigator && root.navigator.clipboard && typeof root.navigator.clipboard.writeText === 'function') {
      root.navigator.clipboard.writeText(text).then(function () { done(true); }, function () { done(false); });
      return;
    }
    try {
      var area = document.createElement('textarea');
      area.value = text;
      area.setAttribute('readonly', 'readonly');
      area.className = 'sr-only';
      document.body.appendChild(area);
      area.select();
      var ok = document.execCommand && document.execCommand('copy');
      document.body.removeChild(area);
      done(!!ok);
    } catch (e) {
      done(false);
    }
  }

  function buildMessageElement(msg, index, total) {
    var article = document.createElement('article');
    var isUser = msg.role === 'user';
    article.className = 'chat-msg ' + (isUser ? 'is-user' : 'is-assistant');

    var role = document.createElement('div');
    role.className = 'chat-msg-role';
    role.textContent = isUser ? t('chatYou') : t('chatAssistant');
    article.appendChild(role);

    var bubble = document.createElement('div');
    bubble.className = 'chat-bubble';
    if (isUser) {
      bubble.textContent = msg.content || '';
    } else {
      bubble.innerHTML = renderMarkdown(msg.content || '');
      if (msg.chart) bubble.appendChild(buildChartCard(msg.chart, null));
      if (Array.isArray(msg.charts)) {
        msg.charts.forEach(function (chart, i) {
          if (chart) bubble.appendChild(buildChartCard(chart, i === 0 ? 'A' : 'B'));
        });
      }
      if (msg.explanation) {
        var details = document.createElement('details');
        details.className = 'chat-explanation';
        var summary = document.createElement('summary');
        summary.textContent = t('chatExplanation');
        var text = document.createElement('p');
        text.textContent = msg.explanation;
        details.appendChild(summary);
        details.appendChild(text);
        bubble.appendChild(details);
      }
    }
    article.appendChild(bubble);

    if (!isUser) {
      var isLastAssistant = index === total - 1;
      var actions = document.createElement('div');
      actions.className = 'chat-message-actions';
      var copyBtn = document.createElement('button');
      copyBtn.type = 'button';
      copyBtn.className = 'message-action';
      copyBtn.textContent = t('chatCopy');
      copyBtn.addEventListener('click', function () { copyText(msg.content || '', copyBtn); });
      actions.appendChild(copyBtn);

      var lastUser = lastUserText();
      if (lastUser) {
        var regenBtn = document.createElement('button');
        regenBtn.type = 'button';
        regenBtn.className = 'message-action';
        regenBtn.textContent = t('chatRegenerate');
        regenBtn.disabled = state.sending;
        regenBtn.addEventListener('click', regenerate);
        actions.appendChild(regenBtn);
      }
      article.appendChild(actions);

      if (isLastAssistant && Array.isArray(msg.suggestions) && msg.suggestions.length && !state.sending) {
        var followups = document.createElement('div');
        followups.className = 'suggestion-grid chat-followups';
        msg.suggestions.slice(0, 4).forEach(function (suggestion) {
          var chip = document.createElement('button');
          chip.type = 'button';
          chip.className = 'suggestion-chip';
          chip.textContent = suggestion;
          chip.addEventListener('click', function () { sendChat(suggestion); });
          followups.appendChild(chip);
        });
        article.appendChild(followups);
      }
    }
    return article;
  }

  function renderAllMessages() {
    if (!els.messages) return;
    els.messages.innerHTML = '';
    state.messages.forEach(function (msg, index) {
      els.messages.appendChild(buildMessageElement(msg, index, state.messages.length));
    });
    updateWelcome();
    if (state.sending) showTyping();
  }

  function showTyping() {
    if (!els.messages) return;
    var existing = byId('chat-typing');
    if (existing) existing.parentNode.removeChild(existing);
    var wrap = document.createElement('div');
    wrap.id = 'chat-typing';
    wrap.className = 'chat-msg is-assistant';
    var role = document.createElement('div');
    role.className = 'chat-msg-role';
    role.textContent = t('chatAssistant');
    var bubble = document.createElement('div');
    bubble.className = 'chat-bubble';
    var status = document.createElement('span');
    status.className = 'chat-typing';
    status.setAttribute('role', 'status');
    var dots = document.createElement('span');
    dots.className = 'typing-dots';
    dots.setAttribute('aria-hidden', 'true');
    for (var i = 0; i < 3; i += 1) dots.appendChild(document.createElement('span'));
    var label = document.createElement('span');
    label.textContent = t('chatThinking');
    status.appendChild(dots);
    status.appendChild(label);
    bubble.appendChild(status);
    wrap.appendChild(role);
    wrap.appendChild(bubble);
    els.messages.appendChild(wrap);
    scrollToBottom();
  }

  function hideTyping() {
    var existing = byId('chat-typing');
    if (existing && existing.parentNode) existing.parentNode.removeChild(existing);
  }

  function lastUserText() {
    for (var i = state.messages.length - 1; i >= 0; i -= 1) {
      if (state.messages[i].role === 'user') return state.messages[i].content || '';
    }
    return '';
  }

  /* ------------------------------------------------------------------ */
  /* Sending, regenerating, stopping                                    */
  /* ------------------------------------------------------------------ */
  function sendChat(rawText, options) {
    options = options || {};
    var text = String(rawText == null ? '' : rawText).trim();
    if (!text) { showErrorKey('chatErrorEmpty'); return; }
    if (text.length > MAX_CHARS) { showErrorKey('chatErrorTooLong'); return; }
    if (state.sending) return;

    showError(null);
    var optimistic = {
      role: 'user',
      content: text,
      options: options
    };
    if (!options.regenerate) {
      state.messages.push(optimistic);
      renderAllMessages();
    }
    state.title = state.title && state.title !== t('chatUntitled') ? state.title : text.slice(0, 60);
    updateTitle();
    setSending(true);
    showTyping();
    scrollToBottom();

    var payload = {
      message: text,
      lang: state.lang
    };
    if (state.conversationId) payload.conversation_id = state.conversationId;
    if (state.birth) {
      payload.birth = state.birth;
      if (state.remember) payload.remember_details = true;
    }
    if (options.regenerate) payload.regenerate = true;

    var controller = null;
    if (typeof root.AbortController === 'function') {
      controller = new root.AbortController();
      state.aborter = controller;
    }

    api('/api/chat', {
      method: 'POST',
      body: JSON.stringify(payload),
      signal: controller ? controller.signal : undefined
    }).then(function (data) {
      state.conversationId = data.conversation_id || state.conversationId;
      if (data.user_message && !options.regenerate) {
        // Replace the optimistic user message with the stored one.
        for (var i = state.messages.length - 1; i >= 0; i -= 1) {
          if (state.messages[i].role === 'user' && state.messages[i].content === text) {
            state.messages[i] = data.user_message;
            break;
          }
        }
      }
      if (data.message) state.messages.push(data.message);
      state.aborter = null;
      hideTyping();
      renderAllMessages();
      scrollToBottom();
      loadConversations();
    }).catch(function (error) {
      state.aborter = null;
      hideTyping();
      if (error && error.name === 'AbortError') {
        showErrorKey('chatStopped');
        return;
      }
      // Put the text back and remove the failed optimistic bubble.
      if (!options.regenerate) {
        for (var i = state.messages.length - 1; i >= 0; i -= 1) {
          if (state.messages[i] === optimistic || (state.messages[i].role === 'user' && state.messages[i].content === text && state.messages[i].id === undefined)) {
            state.messages.splice(i, 1);
            break;
          }
        }
        if (!els.input.value.trim()) {
          els.input.value = text;
          autoResize();
        }
        renderAllMessages();
      }
      if (error && error.status === 422) showError(error.message || t('chatErrorGeneric'));
      else if (error && error.status && error.status < 500) showError(error.message || t('chatErrorGeneric'));
      else if (error && error.message && error.status) showError(error.message);
      else showErrorKey('chatErrorNetwork');
    }).then(function () {
      setSending(false);
      renderAllMessages();
    });
  }

  function regenerate() {
    if (state.sending || !state.conversationId) return;
    var text = lastUserText();
    if (!text) return;
    while (state.messages.length && state.messages[state.messages.length - 1].role === 'assistant') {
      state.messages.pop();
    }
    renderAllMessages();
    sendChat(text, { regenerate: true });
  }

  function stopGeneration() {
    if (state.aborter && typeof state.aborter.abort === 'function') {
      state.aborter.abort();
    }
  }

  /* ------------------------------------------------------------------ */
  /* Conversation history                                               */
  /* ------------------------------------------------------------------ */
  function setActiveHistory() {
    if (!els.history) return;
    var items = els.history.querySelectorAll('.history-item');
    for (var i = 0; i < items.length; i += 1) {
      items[i].classList.toggle('is-active', items[i].getAttribute('data-id') === state.conversationId);
    }
  }

  function renderHistory() {
    if (!els.history) return;
    els.history.innerHTML = '';
    if (!state.conversations.length) {
      var empty = document.createElement('p');
      empty.className = 'history-empty';
      empty.textContent = t('noConversations');
      els.history.appendChild(empty);
      return;
    }
    state.conversations.forEach(function (conv) {
      var item = document.createElement('div');
      item.className = 'history-item' + (conv.id === state.conversationId ? ' is-active' : '');
      item.setAttribute('data-id', conv.id);

      var open = document.createElement('button');
      open.type = 'button';
      open.className = 'history-open';
      var title = document.createElement('span');
      title.className = 'history-title';
      title.textContent = conv.title || t('chatUntitled');
      var meta = document.createElement('span');
      meta.className = 'history-meta';
      meta.textContent = conv.preview || (conv.updated_at ? String(conv.updated_at).slice(0, 10) : '');
      open.appendChild(title);
      if (meta.textContent) open.appendChild(meta);
      open.addEventListener('click', function () { openConversation(conv.id); });
      item.appendChild(open);

      var rename = document.createElement('button');
      rename.type = 'button';
      rename.className = 'history-action';
      rename.setAttribute('aria-label', t('renameConversation'));
      rename.title = t('renameConversation');
      rename.textContent = '✎';
      rename.addEventListener('click', function (event) {
        event.stopPropagation();
        renameConversation(conv);
      });
      item.appendChild(rename);

      var del = document.createElement('button');
      del.type = 'button';
      del.className = 'history-action';
      del.setAttribute('aria-label', t('deleteConversation'));
      del.title = t('deleteConversation');
      del.textContent = '×';
      del.addEventListener('click', function (event) {
        event.stopPropagation();
        deleteConversation(conv);
      });
      item.appendChild(del);

      els.history.appendChild(item);
    });
  }

  function loadConversations() {
    return api('/api/conversations').then(function (data) {
      state.conversations = Array.isArray(data.conversations) ? data.conversations : [];
      renderHistory();
    }).catch(function () { /* history stays usable offline */ });
  }

  function renameConversation(conv) {
    var next = root.prompt(t('renamePrompt'), conv.title || '');
    if (next == null) return;
    next = String(next).trim();
    if (!next) return;
    api('/api/conversations/' + encodeURIComponent(conv.id), {
      method: 'PATCH',
      body: JSON.stringify({ title: next })
    }).then(function (data) {
      conv.title = data.title || next;
      if (conv.id === state.conversationId) {
        state.title = conv.title;
        updateTitle();
      }
      loadConversations();
    }).catch(function () { showErrorKey('chatErrorGeneric'); });
  }

  function deleteConversation(conv) {
    if (!root.confirm(t('deleteConfirm'))) return;
    api('/api/conversations/' + encodeURIComponent(conv.id), { method: 'DELETE' }).then(function () {
      if (conv.id === state.conversationId) startNewChat(false);
      loadConversations();
    }).catch(function () { showErrorKey('chatErrorGeneric'); });
  }

  function clearAllConversations() {
    if (!state.conversations.length) return;
    if (!root.confirm(t('clearAllConfirm'))) return;
    api('/api/conversations', { method: 'DELETE' }).then(function () {
      startNewChat(false);
      loadConversations();
      announce(t('clearAllDone'));
    }).catch(function () { showErrorKey('chatErrorGeneric'); });
  }

  function openConversation(id) {
    showError(null);
    api('/api/conversations/' + encodeURIComponent(id)).then(function (conv) {
      state.conversationId = conv.id;
      state.title = conv.title || t('chatUntitled');
      state.messages = Array.isArray(conv.messages) ? conv.messages : [];
      state.birth = conv.profile || null;
      state.remember = !!conv.remember_details;
      updateTitle();
      renderAllMessages();
      closeSidebar();
      setActiveHistory();
      scrollToBottom();
      announce(t('chatHistoryLoaded'));
    }).catch(function (error) {
      if (error && error.status === 404) {
        loadConversations();
        startNewChat(false);
      }
      showErrorKey('chatErrorGeneric');
    });
  }

  function startNewChat(focus) {
    state.conversationId = null;
    state.messages = [];
    state.birth = null;
    state.remember = false;
    state.title = '';
    showError(null);
    updateTitle();
    renderAllMessages();
    setActiveHistory();
    closeSidebar();
    if (els.input) {
      els.input.value = '';
      autoResize();
      if (focus) els.input.focus();
    }
  }

  /* ------------------------------------------------------------------ */
  /* Sidebar (mobile drawer)                                            */
  /* ------------------------------------------------------------------ */
  function openSidebar() {
    els.sidebar.classList.add('is-open');
    els.backdrop.hidden = false;
    els.menu.setAttribute('aria-expanded', 'true');
    if (els.closeSidebar) els.closeSidebar.focus();
  }

  function closeSidebar() {
    if (!els.sidebar || !els.sidebar.classList.contains('is-open')) return;
    els.sidebar.classList.remove('is-open');
    els.backdrop.hidden = true;
    els.menu.setAttribute('aria-expanded', 'false');
  }

  /* ------------------------------------------------------------------ */
  /* Birth details dialog                                               */
  /* ------------------------------------------------------------------ */
  function birthError(message) {
    if (!els.birthError) return;
    if (!message) {
      els.birthError.hidden = true;
      els.birthError.textContent = '';
      return;
    }
    els.birthError.textContent = message;
    els.birthError.hidden = false;
  }

  function openBirthDialog() {
    var birth = state.birth || {};
    els.birthName.value = birth.name || '';
    els.birthDate.value = birth.date || '';
    els.birthTime.value = birth.time || '';
    els.birthPlace.value = birth.place || '';
    els.birthLat.value = birth.latitude != null ? String(birth.latitude) : '';
    els.birthLon.value = birth.longitude != null ? String(birth.longitude) : '';
    els.birthTz.value = birth.timezone || '';
    els.birthRemember.checked = !!state.remember;
    birthError(null);
    if (typeof els.birthDialog.showModal === 'function') els.birthDialog.showModal();
    else els.birthDialog.setAttribute('open', 'open');
  }

  function closeBirthDialog() {
    if (typeof els.birthDialog.close === 'function') els.birthDialog.close();
    else els.birthDialog.removeAttribute('open');
  }

  function saveBirthDetails(event) {
    event.preventDefault();
    var date = els.birthDate.value.trim();
    var time = els.birthTime.value.trim();
    var place = els.birthPlace.value.trim();
    var latRaw = els.birthLat.value.trim();
    var lonRaw = els.birthLon.value.trim();
    var tz = els.birthTz.value.trim();

    if (!date || !time) {
      birthError(t('birthRequired'));
      return;
    }
    if ((latRaw && !lonRaw) || (!latRaw && lonRaw)) {
      birthError(t('errorLatLon'));
      return;
    }
    var hasCoords = !!(latRaw && lonRaw);
    if (!place && !(hasCoords && tz)) {
      birthError(t('birthRequired'));
      return;
    }

    var profile = {
      name: els.birthName.value.trim(),
      date: date,
      time: time,
      ayanamsa: 'lahiri',
      nodes: 'mean'
    };
    if (place) profile.place = place;
    if (hasCoords) {
      profile.latitude = Number(latRaw);
      profile.longitude = Number(lonRaw);
      if (tz) profile.timezone = tz;
    }
    state.birth = profile;
    state.remember = !!els.birthRemember.checked;
    birthError(null);
    closeBirthDialog();
    announce(t('birthSaved'));
    if (els.input) els.input.focus();
  }

  function forgetBirthDetails() {
    var convId = state.conversationId;
    function clearLocal() {
      state.birth = null;
      state.remember = false;
      els.birthRemember.checked = false;
      els.birthName.value = '';
      els.birthDate.value = '';
      els.birthTime.value = '';
      els.birthPlace.value = '';
      els.birthLat.value = '';
      els.birthLon.value = '';
      els.birthTz.value = '';
      closeBirthDialog();
      announce(t('birthForgotten'));
    }
    if (convId) {
      api('/api/conversations/' + encodeURIComponent(convId) + '/profile', { method: 'DELETE' })
        .then(clearLocal)
        .catch(function () { showErrorKey('chatErrorGeneric'); });
    } else {
      clearLocal();
    }
  }

  function loadPlaceSuggestions() {
    var query = els.birthPlace.value.trim();
    if (query.length < 2) {
      els.placeList.innerHTML = '';
      return;
    }
    api('/api/places?q=' + encodeURIComponent(query) + '&limit=8').then(function (data) {
      els.placeList.innerHTML = '';
      (data.results || []).forEach(function (item) {
        if (!item || !item.name) return;
        var option = document.createElement('option');
        option.value = item.name + (item.country ? ', ' + item.country : '');
        els.placeList.appendChild(option);
      });
    }).catch(function () { /* optional convenience */ });
  }

  function onPlaceInput() {
    if (state.placeTimer) root.clearTimeout(state.placeTimer);
    state.placeTimer = root.setTimeout(loadPlaceSuggestions, 250);
  }

  /* ------------------------------------------------------------------ */
  /* Status and events                                                  */
  /* ------------------------------------------------------------------ */
  function loadStatus() {
    api('/api/chat/status').then(function (data) {
      var engine = data.engine || {};
      var text = t('chatRuleBased');
      if (engine.llm_connected) {
        text = String(engine.provider || 'LLM') + (engine.model ? ' · ' + engine.model : '');
      }
      if (els.engineLine) els.engineLine.textContent = text;
      if (els.engineBadge) els.engineBadge.textContent = text;
    }).catch(function () { /* keep default rule-based label */ });
  }

  function bindEvents() {
    els.form.addEventListener('submit', function (event) {
      event.preventDefault();
      var text = els.input.value;
      var trimmed = text.trim();
      if (!trimmed) { showErrorKey('chatErrorEmpty'); return; }
      if (trimmed.length > MAX_CHARS) { showErrorKey('chatErrorTooLong'); return; }
      els.input.value = '';
      autoResize();
      sendChat(text);
    });
    els.input.addEventListener('input', autoResize);
    els.input.addEventListener('keydown', function (event) {
      if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
        event.preventDefault();
        els.form.dispatchEvent(new root.Event('submit', { cancelable: true, bubbles: true }));
      }
    });
    els.stop.addEventListener('click', stopGeneration);
    els.newChat.addEventListener('click', function () { startNewChat(true); });
    els.birthToggle.addEventListener('click', openBirthDialog);
    els.clearAll.addEventListener('click', clearAllConversations);
    els.menu.addEventListener('click', openSidebar);
    els.closeSidebar.addEventListener('click', closeSidebar);
    els.backdrop.addEventListener('click', closeSidebar);

    var chips = document.querySelectorAll('#chat-suggestions [data-prompt-key]');
    for (var i = 0; i < chips.length; i += 1) {
      chips[i].addEventListener('click', function () {
        var key = this.getAttribute('data-prompt-key');
        sendChat(t(key));
      });
    }

    els.birthForm.addEventListener('submit', saveBirthDetails);
    els.birthCancel.addEventListener('click', closeBirthDialog);
    els.birthClose.addEventListener('click', closeBirthDialog);
    els.birthClear.addEventListener('click', forgetBirthDetails);
    els.birthPlace.addEventListener('input', onPlaceInput);

    els.birthDialog.addEventListener('click', function (event) {
      if (event.target === els.birthDialog) closeBirthDialog();
    });

    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape') closeSidebar();
    });

    root.addEventListener('oj:langchange', function (event) {
      state.lang = (event && event.detail && event.detail.lang) || detectLang();
      setSending(state.sending);
      updateTitle();
      renderAllMessages();
      renderHistory();
      loadStatus();
    });
  }

  function cacheElements() {
    els = {
      srAnnounce: byId('sr-announce'),
      sidebar: byId('chat-sidebar'),
      backdrop: byId('chat-backdrop'),
      menu: byId('chat-menu'),
      closeSidebar: byId('chat-close-sidebar'),
      newChat: byId('chat-new'),
      birthToggle: byId('chat-birth-toggle'),
      clearAll: byId('chat-clear-all'),
      history: byId('chat-history'),
      title: byId('chat-title'),
      engineLine: byId('chat-engine-line'),
      engineBadge: byId('chat-engine-badge'),
      scroll: byId('chat-scroll'),
      welcome: byId('chat-welcome'),
      messages: byId('chat-messages'),
      error: byId('chat-error'),
      form: byId('chat-form'),
      input: byId('chat-input'),
      send: byId('chat-send'),
      stop: byId('chat-stop'),
      birthDialog: byId('birth-dialog'),
      birthForm: byId('chat-birth-form'),
      birthName: byId('chat-birth-name'),
      birthDate: byId('chat-birth-date'),
      birthTime: byId('chat-birth-time'),
      birthPlace: byId('chat-birth-place'),
      placeList: byId('chat-place-options'),
      birthLat: byId('chat-birth-lat'),
      birthLon: byId('chat-birth-lon'),
      birthTz: byId('chat-birth-tz'),
      birthRemember: byId('chat-birth-remember'),
      birthError: byId('chat-birth-error'),
      birthSave: byId('chat-birth-save'),
      birthCancel: byId('chat-birth-cancel'),
      birthClose: byId('chat-birth-close'),
      birthClear: byId('chat-birth-clear')
    };
  }

  function init() {
    cacheElements();
    if (!els.form || !els.messages) return;
    state.lang = detectLang();
    state.clientId = ensureClientId();
    updateTitle();
    updateWelcome();
    autoResize();
    bindEvents();
    loadStatus();
    loadConversations();
    if (els.input) els.input.focus();
  }

  init();
  return {
    escapeHTML: escapeHTML,
    renderMarkdown: renderMarkdown,
    sendChat: sendChat,
    regenerate: regenerate,
    startNewChat: startNewChat
  };
});
