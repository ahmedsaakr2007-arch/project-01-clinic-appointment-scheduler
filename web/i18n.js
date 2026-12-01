/* Language switching: 20 interface languages, applied instantly, remembered by the browser.
   Needs i18n-data.js (names, rtl, data). Right-to-left languages flip the whole page. */
(function () {
  'use strict';
  var D = window.I18N_DATA || {names: {en: 'English'}, rtl: [], data: {}};
  var KEY = 'app_lang', lang = 'en';
  try { lang = localStorage.getItem(KEY) || (navigator.language || 'en').slice(0, 2); } catch (e) {}
  if (!D.names[lang]) lang = 'en';
  var ATTRS = ['placeholder', 'title', 'aria-label'], busy = false;
  var I18N = window.I18N = {names: D.names, lang: lang};
  /* Texts built at run time ("Adjust Tomato", "5 min left", "3 tickets are late") have no exact entry.
     Fallback: translate the known fixed pieces (D.frag) and any known words between them, keep names and numbers. */
  var FR = {};
  function esc(x) { return x.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }
  function fragRe() {
    if (FR[lang] !== undefined) return FR[lang];
    var m = D.data[lang] || {}, ks = (D.frag || []).filter(function (k) { return m[k]; });
    ks.sort(function (a, b) { return b.length - a.length; });
    var re = null;
    if (ks.length) { try { re = new RegExp('(?<![A-Za-z])(?:' + ks.map(esc).join('|') + ')(?![A-Za-z])', 'g'); } catch (e) { re = null; } }
    return (FR[lang] = re);
  }
  var EDGE = /^([\s\d.,:;()\-\u2013\/%+$#!?\u00b7\u2022*]*)([\s\S]*?)([\s\d.,:;()\-\u2013\/%+$#!?\u00b7\u2022*]*)$/;
  function chunk(x) {
    var e = EDGE.exec(x); if (!e || !e[2]) return x;
    var m = D.data[lang], t = m && m[e[2]];
    return t ? e[1] + t + e[3] : x;
  }
  function multi(s) {
    var parts = s.split(/( - | \u00b7 | \| |, | \u2014 )/), hit = false;
    for (var i = 0; i < parts.length; i += 2) {
      var p = parts[i], m = /^((?:[A-Z]{1,6}-?\d+[\w-]*\s+)+)([\s\S]+)$/.exec(p), pre = '';
      if (m) { pre = m[1]; p = m[2]; }
      var o = chunk(p);
      if (o !== p) { hit = true; parts[i] = pre + o; }
    }
    return hit ? parts.join('') : null;
  }
  function frag(s) {
    var re = fragRe(); if (!/[A-Za-z]/.test(s)) return null;
    if (!re) return multi(s);
    var m = D.data[lang], out = '', last = 0, hit = false, x;
    re.lastIndex = 0;
    while ((x = re.exec(s)) !== null) {
      out += chunk(s.slice(last, x.index)) + (m[x[0]] || x[0]); last = x.index + x[0].length; hit = true;
      if (x[0].length === 0) re.lastIndex++;
    }
    if (!hit) return multi(s);
    out += chunk(s.slice(last));
    return out;
  }
  /* Last step: any single known word (names, brand words) left in Latin letters is replaced by its entry.
     Emails and codes (letters next to digits, @ or dots) stay as they are. */
  var EMAIL = /[\w.+-]+@[\w-]+(?:\.[\w-]+)+/g, WORD = /(?<![A-Za-z0-9@._-])[A-Za-z][A-Za-z'\u2019]*(?![A-Za-z0-9@_-])(?!\.[a-z])/g;
  function tok(s) { return D.data[lang] && /[A-Za-z]/.test(s) ? wordsOnly(s) : s; }
  function wordsOnly(s) {
    var m = D.data[lang], keep = [], t = s.replace(EMAIL, function (e) { keep.push(e); return '\u0001' + (keep.length - 1) + '\u0002'; });
    t = t.replace(WORD, function (w) { return m[w] || w; });
    return t.replace(/\u0001(\d+)\u0002/g, function (a, i) { return keep[+i]; });
  }
  function tr(s) {
    var m = D.data[lang]; if (m && m[s]) return m[s];
    var f = frag(s), o = tok(f || s);
    return o !== s ? o : null;
  }
  I18N.t = function (s) { return lang === 'en' ? s : (tr(String(s).trim()) || s); };
  function doText(n) {
    var cur = n.nodeValue;
    if (n.__last !== cur) n.__en = cur;
    var orig = n.__en, trimmed = orig.trim();
    if (!trimmed) { n.__last = cur; return; }
    var out = orig;
    if (lang !== 'en') { var t = tr(trimmed); if (t) out = orig.replace(trimmed, t); }
    if (out !== cur) n.nodeValue = out;
    n.__last = out;
  }
  function doAttrs(el) {
    ATTRS.forEach(function (a) {
      var v = el.getAttribute && el.getAttribute(a); if (v === null || v === undefined) return;
      var k = '__en_' + a;
      if (el[k] === undefined || el['__last_' + a] !== v) el[k] = v;
      var out = el[k]; if (lang !== 'en') { var t = tr(el[k].trim()); if (t) out = t; }
      if (out !== v) el.setAttribute(a, out);
      el['__last_' + a] = out;
    });
  }
  function walk(root) {
    if (!root) return;
    if (root.nodeType === 3) { doText(root); return; }
    if (root.nodeType !== 1) return;
    var tag = root.tagName; if (tag === 'SCRIPT' || tag === 'STYLE') return;
    doAttrs(root);
    for (var c = root.firstChild; c; c = c.nextSibling) walk(c);
  }
  function apply() {
    busy = true;
    document.documentElement.lang = lang;
    var rtl = D.rtl.indexOf(lang) >= 0;
    document.documentElement.dir = rtl ? 'rtl' : 'ltr';
    walk(document.body); busy = false;
  }
  I18N.set = function (l) {
    lang = l; I18N.lang = l;
    try { localStorage.setItem(KEY, l); } catch (e) {}
    apply();
    if (window.K && K.refresh) K.refresh();
  };
  I18N.apply = apply;
  function start() {
    apply();
    new MutationObserver(function (muts) {
      if (busy) return; busy = true;
      muts.forEach(function (m) {
        if (m.type === 'childList') m.addedNodes.forEach(walk);
        else if (m.type === 'characterData') doText(m.target);
        else if (m.type === 'attributes') doAttrs(m.target);
      });
      busy = false;
    }).observe(document.body, {childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ATTRS});
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
