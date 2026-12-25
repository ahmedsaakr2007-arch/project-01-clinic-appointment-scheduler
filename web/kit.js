/* Studio kit: tiny UI toolkit shared by the pages of this app (no dependencies). */
(function () {
  'use strict';
  var K = window.K = {};
  var LANG_KEY = 'app_lang', THEME_KEY = 'app_theme';

  /* ---------------------------------------------------------------- DOM */
  K.h = function (tag, attrs) {
    var el = document.createElement(tag);
    if (attrs) Object.keys(attrs).forEach(function (k) {
      var v = attrs[k];
      if (v === null || v === undefined || v === false) return;
      if (k === 'class') el.className = v;
      else if (k === 'html') el.innerHTML = v;
      else if (k === 'style' && typeof v === 'object') Object.keys(v).forEach(function (n) { if (v[n] === null || v[n] === undefined) return; if (n.slice(0, 2) === '--') el.style.setProperty(n, v[n]); else el.style[n] = v[n]; });
      else if (k.slice(0, 2) === 'on' && typeof v === 'function') el.addEventListener(k.slice(2), v);
      else if (v === true) el.setAttribute(k, '');
      else el.setAttribute(k, v);
    });
    for (var i = 2; i < arguments.length; i++) add(el, arguments[i]);
    return el;
  };
  function add(el, c) {
    if (c === null || c === undefined || c === false) return;
    if (Array.isArray(c)) c.forEach(function (x) { add(el, x); });
    else if (c instanceof Node) el.appendChild(c);
    else el.appendChild(document.createTextNode(String(c)));
  }
  var h = K.h;
  K.$ = function (s, r) { return (r || document).querySelector(s); };
  K.$$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  K.clear = function (el) { while (el.firstChild) el.removeChild(el.firstChild); return el; };
  K.svg = function (tag, attrs) {
    var el = document.createElementNS('http://www.w3.org/2000/svg', tag);
    Object.keys(attrs || {}).forEach(function (k) { el.setAttribute(k, attrs[k]); });
    for (var i = 2; i < arguments.length; i++) { if (arguments[i]) el.appendChild(arguments[i]); }
    return el;
  };
  K.esc = function (s) { return String(s).replace(/[&<>"']/g, function (c) {
    return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); };

  /* -------------------------------------------------------------- icons */
  var ICONS = {
    home: 'M3 11l9-8 9 8M5 10v10h5v-6h4v6h5V10',
    calendar: 'M4 6h16v14H4zM4 10h16M8 3v5M16 3v5',
    users: 'M9 11a4 4 0 100-8 4 4 0 000 8zM2 21v-1a6 6 0 0112 0v1M16 3.5a4 4 0 010 7M18 14a6 6 0 013 5v2',
    user: 'M12 12a4.5 4.5 0 100-9 4.5 4.5 0 000 9zM4 21v-1a8 8 0 0116 0v1',
    chart: 'M4 20V10M10 20V4M16 20v-8M22 20H2',
    list: 'M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01',
    clock: 'M12 21a9 9 0 100-18 9 9 0 000 18zM12 7v5l3 2',
    bell: 'M6 9a6 6 0 0112 0c0 7 3 8 3 8H3s3-1 3-8M10 21a2 2 0 004 0',
    search: 'M11 19a8 8 0 100-16 8 8 0 000 16zM21 21l-4.3-4.3',
    plus: 'M12 5v14M5 12h14',
    check: 'M5 12l5 5L20 7',
    x: 'M6 6l12 12M18 6L6 18',
    cog: 'M12 15a3 3 0 100-6 3 3 0 000 6zM19 12l2-1-2-4-2 .6a7 7 0 00-1.6-1L15 4h-4l-.4 2.6a7 7 0 00-1.6 1L7 7 5 11l2 1a7 7 0 000 2l-2 1 2 4 2-.6a7 7 0 001.6 1L11 20h4l.4-2.6a7 7 0 001.6-1l2 .6 2-4-2-1a7 7 0 000-2z',
    file: 'M6 3h9l4 4v14H6zM14 3v5h5M9 13h6M9 17h6',
    heart: 'M12 21s-8-5-8-11a4.5 4.5 0 018-2.5A4.5 4.5 0 0120 10c0 6-8 11-8 11z',
    pill: 'M10.5 20.5a5 5 0 01-7-7l7-7a5 5 0 017 7zM8.5 8.5l7 7',
    download: 'M12 3v12M7 11l5 5 5-5M4 21h16',
    moon: 'M21 13A9 9 0 1111 3a7 7 0 0010 10z',
    sun: 'M12 16a4 4 0 100-8 4 4 0 000 8zM12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5L19 19M5 19l1.5-1.5M17.5 6.5L19 5',
    chevl: 'M15 5l-7 7 7 7', chevr: 'M9 5l7 7-7 7', chevd: 'M5 9l7 7 7-7',
    star: 'M12 3l2.7 5.8 6.3.8-4.6 4.4 1.2 6.3L12 17.3 6.4 20.3l1.2-6.3L3 9.6l6.3-.8z',
    phone: 'M5 4h4l2 5-2.5 1.5a11 11 0 005 5L15 13l5 2v4a2 2 0 01-2 2A16 16 0 013 6a2 2 0 012-2z',
    alert: 'M12 3l10 18H2zM12 10v5M12 18h.01',
    trash: 'M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14',
    edit: 'M4 20h4L20 8l-4-4L4 16zM14 6l4 4',
    printer: 'M7 9V3h10v6M7 17H4v-7h16v7h-3M7 14h10v7H7z',
    globe: 'M12 21a9 9 0 100-18 9 9 0 000 18zM3 12h18M12 3a14 14 0 010 18M12 3a14 14 0 000 18',
    menu: 'M4 6h16M4 12h16M4 18h16', logout: 'M10 4H5v16h5M15 8l4 4-4 4M19 12H9',
    car: 'M5 16V11l2-5h10l2 5v5M3 16h18M7 19v-3M17 19v-3M7.5 13h.01M16.5 13h.01',
    bed: 'M3 19V6M3 15h18v4M21 15v-3a3 3 0 00-3-3h-7v6M7 12h.01',
    dollar: 'M12 3v18M16 7.5C16 6 14.2 5 12 5S8 6 8 8s2 2.6 4 3 4 1 4 3-1.8 3-4 3-4-1-4-2.5',
    truck: 'M2 6h12v11H2zM14 10h4l4 3v4h-8M6.5 20a1.5 1.5 0 100-3 1.5 1.5 0 000 3zM17.5 20a1.5 1.5 0 100-3 1.5 1.5 0 000 3z',
    box: 'M3 7l9-4 9 4v10l-9 4-9-4zM3 7l9 4 9-4M12 11v10',
    ticket: 'M3 8a2 2 0 012-2h14a2 2 0 012 2v2a2 2 0 000 4v2a2 2 0 01-2 2H5a2 2 0 01-2-2v-2a2 2 0 000-4zM14 6v12',
    book: 'M4 4h7a3 3 0 013 3v14a2 2 0 00-2-2H4zM20 4h-7a3 3 0 00-3 3v14a2 2 0 012-2h8z',
    utensils: 'M6 3v8a2 2 0 002 2v8M10 3v8M8 3v6M16 21V3c-2 1-3 4-3 8h3',
    paw: 'M8 11a2 2 0 100-4 2 2 0 000 4zM16 11a2 2 0 100-4 2 2 0 000 4zM4.5 15a2 2 0 100-4 2 2 0 000 4zM19.5 15a2 2 0 100-4 2 2 0 000 4zM12 12c-3 0-5 3-5 5.5C7 19 8.5 20 10 20c1 0 1.5-.5 2-.5s1 .5 2 .5c1.5 0 3-1 3-2.5C17 15 15 12 12 12z',
    parking: 'M6 3h7a5 5 0 010 10H6zM6 3v18M6 13',
    cart: 'M3 4h3l2.5 11h9L20 7H7M10 20h.01M17 20h.01',
    wrench: 'M14.7 6.3a4 4 0 005 5L21 13l-8 8-3-3 8-8zM3 21l5-5',
    wallet: 'M3 7h16a2 2 0 012 2v10H5a2 2 0 01-2-2zM3 7l12-3v3M17 14h.01',
    cap: 'M2 9l10-5 10 5-10 5zM6 11v5c0 1.5 3 3 6 3s6-1.5 6-3v-5',
    scan: 'M4 8V5a1 1 0 011-1h3M16 4h3a1 1 0 011 1v3M20 16v3a1 1 0 01-1 1h-3M8 20H5a1 1 0 01-1-1v-3M4 12h16',
    map: 'M9 4L3 6v14l6-2 6 2 6-2V4l-6 2zM9 4v14M15 6v14',
    flame: 'M12 22c4 0 7-3 7-7 0-3-2-5-3-7-1 2-2 3-3 3 0-4-1-7-4-9 0 4-4 6-4 12 0 4 3 8 7 8z'
  };
  K.icon = function (name, size) {
    var s = size || 20;
    var svg = K.svg('svg', {viewBox: '0 0 24 24', width: s, height: s, fill: 'none', stroke: 'currentColor',
      'stroke-width': '1.8', 'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': 'true', 'class': 'ico'});
    svg.appendChild(K.svg('path', {d: ICONS[name] || ICONS.list}));
    return svg;
  };
  K.registerIcon = function (name, d) { ICONS[name] = d; };

  /* ---------------------------------------------------------------- API */
  K.api = function (path, body) {
    var opts = body === undefined ? {} : {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(body)};
    return fetch('/api/' + path, opts).then(function (r) {
      return r.json().then(function (j) {
        if (!r.ok) { var e = new Error(j.error || 'Request failed'); e.rule = j.rule; throw e; }
        return j;
      });
    });
  };
  K.fail = function (e) { K.toast(e && e.message ? e.message : String(e), 'error'); };

  /* -------------------------------------------------------------- toasts */
  K.toast = function (msg, kind) {
    var box = K.$('#toasts') || document.body.appendChild(h('div', {id: 'toasts', role: 'status', 'aria-live': 'polite'}));
    var t = h('div', {class: 'toast ' + (kind || 'ok')}, K.icon(kind === 'error' ? 'alert' : 'check', 18), h('span', null, msg));
    box.appendChild(t);
    setTimeout(function () { t.classList.add('out'); setTimeout(function () { t.remove(); }, 300); }, kind === 'error' ? 5200 : 3200);
  };

  /* --------------------------------------------------------------- modal */
  K.modal = function (title, body, actions, opts) {
    var wide = opts && opts.wide;
    var back = h('div', {class: 'backdrop', onclick: function (e) { if (e.target === back) close(); }});
    var card = h('div', {class: 'modal' + (wide ? ' wide' : ''), role: 'dialog', 'aria-modal': 'true'},
      h('div', {class: 'modal-head'}, h('h3', null, title), h('button', {class: 'icon-btn', 'aria-label': 'Close', onclick: close}, K.icon('x', 18))),
      h('div', {class: 'modal-body'}, body), actions ? h('div', {class: 'modal-actions'}, actions) : null);
    back.appendChild(card); document.body.appendChild(back);
    function close() { back.remove(); document.removeEventListener('keydown', esc); }
    function esc(e) { if (e.key === 'Escape') close(); }
    document.addEventListener('keydown', esc);
    var f = K.$('input,select,textarea', card); if (f) f.focus();
    return {close: close, el: card};
  };
  K.confirm = function (title, text, okLabel, onOk, danger) {
    var m = K.modal(title, h('p', null, text), [
      h('button', {class: 'btn ghost', onclick: function () { m.close(); }}, 'Cancel'),
      h('button', {class: 'btn ' + (danger ? 'danger' : 'primary'), onclick: function () { m.close(); onOk(); }}, okLabel || 'OK')]);
  };

  /* --------------------------------------------------------- form fields */
  K.field = function (label, input, hint) {
    return h('label', {class: 'field'}, h('span', {class: 'field-label'}, label), input, hint ? h('small', null, hint) : null);
  };
  K.input = function (o) {
    var el = h('input', Object.assign({type: 'text', autocomplete: 'off'}, o || {})); return el;
  };
  K.select = function (options, value, attrs) {
    var s = h('select', attrs || {});
    options.forEach(function (o) {
      var v = Array.isArray(o) ? o[0] : o, l = Array.isArray(o) ? o[1] : o;
      var op = h('option', {value: v}, l); if (String(v) === String(value)) op.selected = true; s.appendChild(op);
    });
    return s;
  };
  K.btn = function (label, cls, fn, icon) {
    return h('button', {class: 'btn ' + (cls || 'primary'), type: 'button', onclick: fn}, icon ? K.icon(icon, 16) : null, label);
  };

  /* ------------------------------------------------------------- formats */
  K.locale = function () { var l = localStorage.getItem(LANG_KEY) || 'en'; return l === 'ku' ? 'ckb' : l; };
  K.num = function (n, o) { try { return new Intl.NumberFormat(K.locale(), o).format(n); } catch (e) { return String(n); } };
  K.money = function (n, cur) { return K.num(n, {style: 'currency', currency: cur || 'USD', maximumFractionDigits: 2}); };
  K.date = function (s, o) {
    var d = typeof s === 'string' ? new Date(s.length === 10 ? s + 'T00:00:00' : s.replace(' ', 'T')) : s;
    try { return new Intl.DateTimeFormat(K.locale(), o || {weekday: 'short', day: 'numeric', month: 'short'}).format(d); }
    catch (e) { return String(s); }
  };
  K.iso = function (d) { var p = function (n) { return (n < 10 ? '0' : '') + n; };
    return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()); };
  K.addDays = function (iso, n) { var d = new Date(iso + 'T00:00:00'); d.setDate(d.getDate() + n); return K.iso(d); };
  K.today = function () { return K.iso(new Date()); };
  K.pct = function (a, b) { return b ? Math.round(a / b * 100) : 0; };

  /* ------------------------------------------------------------- avatars */
  var AV = ['#6366f1', '#ec4899', '#0ea5e9', '#14b8a6', '#f59e0b', '#8b5cf6', '#ef4444', '#22c55e'];
  K.avatar = function (name, size) {
    var s = size || 36, n = String(name || '?').replace(/^(Dr\.?|Mr\.?|Mrs\.?|Ms\.?)\s+/i, '');
    var shown = (window.I18N && I18N.t) ? I18N.t(n) : n, parts = shown.trim().split(/\s+/), ini = (parts[0][0] || '?') + (parts[1] ? parts[1][0] : '');
    var hsh = 0; for (var i = 0; i < n.length; i++) hsh = (hsh * 31 + n.charCodeAt(i)) >>> 0;
    var c = AV[hsh % AV.length];
    return h('span', {class: 'avatar', style: {width: s + 'px', height: s + 'px', fontSize: Math.max(14, Math.round(s * .38)) + 'px',
      background: 'linear-gradient(135deg,' + c + ',' + AV[(hsh + 3) % AV.length] + ')'}}, ini.toUpperCase());
  };
  K.badge = function (text, kind) { return h('span', {class: 'badge ' + (kind || '')}, text); };

  /* -------------------------------------------------------------- charts */
  var NS = 'http://www.w3.org/2000/svg';
  function sv(w, hgt) { return K.svg('svg', {viewBox: '0 0 ' + w + ' ' + hgt, class: 'chart', role: 'img', preserveAspectRatio: 'xMidYMid meet'}); }
  K.spark = function (vals, color) {
    var w = 120, hgt = 36, max = Math.max.apply(null, vals.concat([1])), min = Math.min.apply(null, vals.concat([0]));
    var s = sv(w, hgt), pts = vals.map(function (v, i) { return (i / Math.max(vals.length - 1, 1) * w).toFixed(1) + ',' + (hgt - 4 - (v - min) / Math.max(max - min, 1) * (hgt - 8)).toFixed(1); });
    s.appendChild(K.svg('polyline', {points: pts.join(' '), fill: 'none', stroke: color || 'var(--accent)', 'stroke-width': 2.2, 'stroke-linecap': 'round', 'stroke-linejoin': 'round'}));
    return s;
  };
  K.bars = function (items, o) {   /* items: [{label, value, color?}] */
    o = o || {}; var w = 560, hgt = o.height || 220, padB = 28, padT = 12, n = items.length || 1;
    var max = Math.max.apply(null, items.map(function (i) { return i.value; }).concat([1]));
    var s = sv(w, hgt), bw = w / n;
    for (var g = 0; g <= 4; g++) { var y = padT + (hgt - padT - padB) * g / 4;
      s.appendChild(K.svg('line', {x1: 0, x2: w, y1: y, y2: y, stroke: 'var(--line)', 'stroke-width': 1, 'stroke-dasharray': '3 4'})); }
    items.forEach(function (it, i) {
      var bh = (hgt - padT - padB) * it.value / max, x = i * bw + bw * .22, y = hgt - padB - bh;
      var r = K.svg('rect', {x: x, y: y, width: bw * .56, height: Math.max(bh, 0), rx: Math.min(8, bw * .2), fill: it.color || 'var(--accent)'});
      r.appendChild(K.svg('title', {})).textContent = it.label + ': ' + it.value;
      s.appendChild(r);
      var tx = K.svg('text', {x: x + bw * .28, y: hgt - 8, 'text-anchor': 'middle', 'font-size': 11, fill: 'var(--muted)'}); tx.textContent = it.label; s.appendChild(tx);
      if (it.value) { var vt = K.svg('text', {x: x + bw * .28, y: y - 4, 'text-anchor': 'middle', 'font-size': 11, 'font-weight': 600, fill: 'var(--ink)'}); vt.textContent = it.value; s.appendChild(vt); }
    });
    return s;
  };
  K.line = function (items, o) {
    o = o || {}; var w = 560, hgt = o.height || 220, padB = 28, padT = 16, n = items.length;
    var max = Math.max.apply(null, items.map(function (i) { return i.value; }).concat([1])), s = sv(w, hgt);
    var id = 'g' + Math.floor(Math.random() * 1e6);
    var defs = K.svg('defs', {}, K.svg('linearGradient', {id: id, x1: 0, x2: 0, y1: 0, y2: 1},
      K.svg('stop', {offset: '0%', 'stop-color': 'var(--accent)', 'stop-opacity': .35}), K.svg('stop', {offset: '100%', 'stop-color': 'var(--accent)', 'stop-opacity': 0})));
    s.appendChild(defs);
    for (var g = 0; g <= 4; g++) { var y = padT + (hgt - padT - padB) * g / 4;
      s.appendChild(K.svg('line', {x1: 0, x2: w, y1: y, y2: y, stroke: 'var(--line)', 'stroke-dasharray': '3 4'})); }
    var pts = items.map(function (it, i) { return [n > 1 ? 14 + i * (w - 28) / (n - 1) : w / 2, hgt - padB - (hgt - padT - padB) * it.value / max]; });
    if (pts.length) {
      s.appendChild(K.svg('path', {d: 'M' + pts[0][0] + ',' + (hgt - padB) + ' L' + pts.map(function (p) { return p.join(','); }).join(' L') + ' L' + pts[pts.length - 1][0] + ',' + (hgt - padB) + 'Z', fill: 'url(#' + id + ')'}));
      s.appendChild(K.svg('polyline', {points: pts.map(function (p) { return p.join(','); }).join(' '), fill: 'none', stroke: 'var(--accent)', 'stroke-width': 3, 'stroke-linejoin': 'round', 'stroke-linecap': 'round'}));
    }
    items.forEach(function (it, i) {
      var c = K.svg('circle', {cx: pts[i][0], cy: pts[i][1], r: 4, fill: 'var(--card)', stroke: 'var(--accent)', 'stroke-width': 2.5});
      c.appendChild(K.svg('title', {})).textContent = it.label + ': ' + it.value; s.appendChild(c);
      if (n <= 12 || i % Math.ceil(n / 10) === 0) { var tx = K.svg('text', {x: pts[i][0], y: hgt - 8, 'text-anchor': 'middle', 'font-size': 11, fill: 'var(--muted)'}); tx.textContent = it.label; s.appendChild(tx); }
    });
    return s;
  };
  K.donut = function (parts, o) {   /* parts: [{label,value,color}] */
    o = o || {}; var size = 160, r = 60, c = 2 * Math.PI * r, total = parts.reduce(function (a, p) { return a + p.value; }, 0) || 1, off = 0;
    var s = K.svg('svg', {viewBox: '0 0 ' + size + ' ' + size, class: 'chart donut', role: 'img'});
    s.appendChild(K.svg('circle', {cx: 80, cy: 80, r: r, fill: 'none', stroke: 'var(--head)', 'stroke-width': 18}));
    parts.forEach(function (p) {
      var len = c * p.value / total;
      var seg = K.svg('circle', {cx: 80, cy: 80, r: r, fill: 'none', stroke: p.color, 'stroke-width': 18, 'stroke-dasharray': len + ' ' + (c - len), 'stroke-dashoffset': -off, transform: 'rotate(-90 80 80)'});
      seg.appendChild(K.svg('title', {})).textContent = p.label + ': ' + p.value; s.appendChild(seg); off += len;
    });
    var t = K.svg('text', {x: 80, y: 86, 'text-anchor': 'middle', 'font-size': 22, 'font-weight': 700, fill: 'var(--ink)'}); t.textContent = o.center !== undefined ? o.center : total; s.appendChild(t);
    return s;
  };
  K.ring = function (pct, label) {
    var r = 52, c = 2 * Math.PI * r, s = K.svg('svg', {viewBox: '0 0 140 140', class: 'chart ring', role: 'img'});
    s.appendChild(K.svg('circle', {cx: 70, cy: 70, r: r, fill: 'none', stroke: 'var(--head)', 'stroke-width': 14}));
    s.appendChild(K.svg('circle', {cx: 70, cy: 70, r: r, fill: 'none', stroke: 'var(--accent)', 'stroke-width': 14, 'stroke-linecap': 'round', 'stroke-dasharray': (c * pct / 100) + ' ' + c, transform: 'rotate(-90 70 70)'}));
    var t = K.svg('text', {x: 70, y: 78, 'text-anchor': 'middle', 'font-size': 28, 'font-weight': 700, fill: 'var(--ink)'}); t.textContent = pct + '%'; s.appendChild(t);
    return s;
  };
  K.legend = function (parts) {
    return h('ul', {class: 'legend'}, parts.map(function (p) { return h('li', null, h('i', {style: {background: p.color}}), h('span', null, p.label), h('b', null, p.value)); }));
  };

  /* ------------------------------------------------------------ calendar */
  K.calendar = function (o) {   /* o: {month:'YYYY-MM', selected, marks:{iso:n}, onPick, onMonth} */
    var parts = o.month.split('-'), y = +parts[0], m = +parts[1] - 1;
    var first = new Date(y, m, 1), startDow = (first.getDay() + (o.weekStart === 0 ? 0 : 6)) % 7;
    var days = new Date(y, m + 1, 0).getDate(), today = K.today();
    var root = h('div', {class: 'cal'});
    var title = K.date(new Date(y, m, 1), {month: 'long', year: 'numeric'});
    root.appendChild(h('div', {class: 'cal-head'},
      h('button', {class: 'icon-btn', 'aria-label': 'Previous month', onclick: function () { o.onMonth(new Date(y, m - 1, 1)); }}, K.icon('chevl', 16)),
      h('b', null, title),
      h('button', {class: 'icon-btn', 'aria-label': 'Next month', onclick: function () { o.onMonth(new Date(y, m + 1, 1)); }}, K.icon('chevr', 16))));
    var grid = h('div', {class: 'cal-grid'});
    for (var i = 0; i < 7; i++) grid.appendChild(h('span', {class: 'dow'}, K.date(new Date(2024, 0, 1 + i), {weekday: 'narrow'})));
    for (var b = 0; b < startDow; b++) grid.appendChild(h('span'));
    for (var d = 1; d <= days; d++) {
      (function (d) {
        var iso = y + '-' + (m + 1 < 10 ? '0' : '') + (m + 1) + '-' + (d < 10 ? '0' : '') + d;
        var n = o.marks && o.marks[iso];
        grid.appendChild(h('button', {type: 'button', class: 'day' + (iso === o.selected ? ' sel' : '') + (iso === today ? ' today' : '') + (n ? ' has' : ''),
          title: n ? String(n) : null, onclick: function () { o.onPick(iso); }}, String(d)));
      })(d);
    }
    root.appendChild(grid); return root;
  };

  /* --------------------------------------------------------------- table */
  K.table = function (o) {   /* o: {cols:[{key,label,render?,sort?,align?}], rows, empty, pageSize, onRow, search} */
    var state = {sort: null, dir: 1, page: 0, q: ''}, size = o.pageSize || 8;
    var wrap = h('div', {class: 'tbl'}), body = h('div');
    wrap.appendChild(h('p', {class: 'tbl-hint'}, 'Swipe the table sideways for the rest of the columns.'));
    if (o.search) wrap.appendChild(h('div', {class: 'tbl-tools'}, K.icon('search', 16), h('input', {type: 'search', placeholder: 'Search', 'aria-label': 'Search', oninput: function (e) { state.q = e.target.value.toLowerCase(); state.page = 0; draw(); }})));
    wrap.appendChild(body);
    function draw() {
      var rows = o.rows.slice();
      if (state.q) rows = rows.filter(function (r) { return o.cols.some(function (c) { return String(r[c.key] === undefined ? '' : r[c.key]).toLowerCase().indexOf(state.q) >= 0; }); });
      if (state.sort) rows.sort(function (a, b) { var x = a[state.sort], y = b[state.sort];
        return (x > y ? 1 : x < y ? -1 : 0) * state.dir; });
      var pages = Math.max(1, Math.ceil(rows.length / size)); if (state.page >= pages) state.page = pages - 1;
      var view = rows.slice(state.page * size, state.page * size + size);
      K.clear(body);
      var t = h('table', null, h('thead', null, h('tr', null, o.cols.map(function (c) {
        return h('th', {class: c.align || '', onclick: c.noSort ? null : function () { state.dir = state.sort === c.key ? -state.dir : 1; state.sort = c.key; draw(); }},
          c.label, state.sort === c.key ? (state.dir > 0 ? ' \u25B2' : ' \u25BC') : ''); }))),
        h('tbody', null, view.map(function (r) {
          return h('tr', {class: o.onRow ? 'click' : '', onclick: o.onRow ? function () { o.onRow(r); } : null}, o.cols.map(function (c) {
            return h('td', {class: c.align || ''}, c.render ? c.render(r) : (r[c.key] === null || r[c.key] === undefined ? '' : String(r[c.key]))); })); })));
      body.appendChild(h('div', {class: 'tbl-scroll'}, t));
      if (!rows.length) body.appendChild(h('p', {class: 'empty'}, o.empty || 'Nothing here yet'));
      if (pages > 1) body.appendChild(h('div', {class: 'pager'},
        h('button', {class: 'icon-btn', disabled: state.page === 0, 'aria-label': 'Previous', onclick: function () { state.page--; draw(); }}, K.icon('chevl', 16)),
        h('span', null, (state.page + 1) + ' / ' + pages),
        h('button', {class: 'icon-btn', disabled: state.page >= pages - 1, 'aria-label': 'Next', onclick: function () { state.page++; draw(); }}, K.icon('chevr', 16))));
    }
    draw(); return wrap;
  };

  K.csv = function (name, cols, rows) {
    var q = function (v) { v = v === null || v === undefined ? '' : String(v); return /[",\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; };
    var txt = [cols.join(',')].concat(rows.map(function (r) { return r.map(q).join(','); })).join('\n');
    var a = h('a', {href: URL.createObjectURL(new Blob(['\ufeff' + txt], {type: 'text/csv'})), download: name}); document.body.appendChild(a); a.click(); a.remove();
  };

  /* ------------------------------------------------------------ settings */
  K.theme = function (mode) {
    if (mode) localStorage.setItem(THEME_KEY, mode);
    mode = localStorage.getItem(THEME_KEY) || 'system';
    var dark = mode === 'dark' || (mode === 'system' && window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches);
    document.documentElement.classList.toggle('dark', dark);
    document.documentElement.setAttribute('data-theme', dark ? 'dark' : 'light');
    return mode;
  };
  K.themeButton = function () {
    var b = h('button', {class: 'icon-btn', title: 'Light / dark', 'aria-label': 'Light or dark mode', onclick: function () {
      var dark = document.documentElement.classList.contains('dark'); K.theme(dark ? 'light' : 'dark'); paint(); }});
    function paint() { K.clear(b); b.appendChild(K.icon(document.documentElement.classList.contains('dark') ? 'sun' : 'moon', 18)); }
    paint(); return b;
  };
  K.langPicker = function () {
    var names = (window.I18N && I18N.names) || {en: 'English'};
    var sel = h('select', {class: 'lang', 'aria-label': 'Language', onchange: function () { I18N.set(sel.value); }},
      Object.keys(names).map(function (k) { var o = h('option', {value: k}, names[k]); if (k === I18N.lang) o.selected = true; return o; }));
    return sel;
  };

  /* ------------------------------------------------------- command palette */
  K.palette = function (items) {   /* items: [{label, hint, run}] */
    function open() {
      var list = h('ul', {class: 'pal-list'}), inp = h('input', {type: 'search', placeholder: 'Type to search or jump to a page', 'aria-label': 'Search'}), cur = 0, shown = [];
      function draw() {
        var q = inp.value.toLowerCase(); shown = items.filter(function (i) { return !q || (i.label + ' ' + (i.hint || '')).toLowerCase().indexOf(q) >= 0; }).slice(0, 9);
        K.clear(list); if (cur >= shown.length) cur = 0;
        shown.forEach(function (it, i) { list.appendChild(h('li', {class: i === cur ? 'on' : '', onclick: function () { m.close(); it.run(); }},
          K.icon(it.icon || 'search', 16), h('span', null, it.label), it.hint ? h('small', null, it.hint) : null)); });
        if (!shown.length) list.appendChild(h('li', {class: 'none'}, 'No results'));
      }
      inp.addEventListener('input', draw);
      inp.addEventListener('keydown', function (e) {
        if (e.key === 'ArrowDown') { cur = (cur + 1) % Math.max(shown.length, 1); draw(); e.preventDefault(); }
        else if (e.key === 'ArrowUp') { cur = (cur - 1 + shown.length) % Math.max(shown.length, 1); draw(); e.preventDefault(); }
        else if (e.key === 'Enter' && shown[cur]) { m.close(); shown[cur].run(); }
      });
      var m = K.modal('Quick search', h('div', null, inp, list)); m.el.classList.add('pal'); draw(); inp.focus();
    }
    document.addEventListener('keydown', function (e) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); open(); }
    });
    return open;
  };

  /* -------------------------------------------------------------- router */
  K.router = function (pages, mount, onChange) {
    function seg() { return (location.pathname || '/').replace(/^\/+/, '').split('/'); }
    function go() {
      var name = seg()[0] || Object.keys(pages)[0];
      if (!pages[name]) name = Object.keys(pages)[0];
      K.clear(mount); mount.classList.remove('enter'); void mount.offsetWidth; mount.classList.add('enter');
      var r = pages[name](mount); if (onChange) onChange(name);
      window.scrollTo(0, 0); return r;
    }
    window.addEventListener('popstate', go); K.refresh = go; go();
  };
  K.card = function (title, body, tools, cls) {
    return h('section', {class: 'card ' + (cls || '')}, (title || tools) ? h('header', {class: 'card-head'}, h('h3', null, title || ''), tools || null) : null, body);
  };
  K.stat = function (icon, label, value, note, color) {
    return h('div', {class: 'stat'}, h('span', {class: 'stat-ico', style: color ? {color: color, background: 'color-mix(in srgb,' + color + ' 14%, var(--card))'} : null}, K.icon(icon, 20)),
      h('div', null, h('b', null, value), h('small', null, label), note ? h('em', null, note) : null));
  };
  K.loading = function (el) { K.clear(el); el.appendChild(h('div', {class: 'skeleton'}, h('i'), h('i'), h('i'))); };
})();
