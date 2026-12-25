/* MediSlot web app: the pages of the clinic dashboard. Talks to the Python tiers through /api/*. */
(function () {
  'use strict';
  var h = K.h, A = K.api, $ = K.$;
  var NAV = [
    ['dashboard', 'home', 'Dashboard'], ['appointments', 'calendar', 'Appointments'], ['schedule', 'clock', 'Schedule'],
    ['doctors', 'heart', 'Doctors'], ['patients', 'users', 'Patients'], ['billing', 'wallet', 'Billing'],
    ['reports', 'chart', 'Reports'], ['settings', 'cog', 'Settings']];
  function initials(name) {
    /* Two letters, both read as letters: no digits or digit lookalikes (I reads as 1,
       O as 0), so a word starting with one of those gives its next letter instead. */
    function pick(w) {
      var letters = w.replace(/[^A-Za-z]/g, '');
      if (!letters) return '';
      var c = letters.charAt(0).toUpperCase();
      if ((c === 'I' || c === 'O') && letters.length > 1) c = letters.charAt(1).toUpperCase();
      return c;
    }
    return String(name || '').trim().split(/\s+/).filter(Boolean).slice(0, 2).map(pick).filter(Boolean).join('');
  }
  var COLORS = ['#0B5FA2', '#0E7490', '#15803D', '#B45309', '#7E22CE', '#BE123C', '#0369A1', '#4D7C0F'];
  var SPEC_ICON = {Cardiology: 'heart', General: 'user', Dermatology: 'star', Pediatrics: 'users', Neurology: 'scan',
    Orthopedics: 'wrench', Ophthalmology: 'search', Dentistry: 'pill'};
  var state = {day: K.today(), month: K.today().slice(0, 7), doctor: null, spec: 'All', patient: null, bookSlot: null,
    cache: {}};

  function parts() { return (location.pathname || '/').replace(/^\/+/, '').split('/'); }
  function go(path) { history.pushState({}, '', '/' + String(path).replace(/^\/+/, '')); K.refresh(); }
  function fmtTime(slot) { return slot.slice(11); }
  function when(slot) { return K.date(slot.slice(0, 10)) + ', ' + fmtTime(slot); }
  function statusBadge(s) { return K.badge(s === 'no_show' ? 'No-show' : s, s === 'done' ? 'ok' : s === 'cancelled' ? 'bad' : s === 'no_show' ? 'warn' : 'info'); }
  function payBadge(s) { return s ? K.badge(s, s === 'paid' ? 'ok' : s === 'void' ? '' : 'warn') : null; }
  function who(name, sub, size) { return h('div', {class: 'cell'}, K.avatar(name, size || 34), h('div', null, h('b', null, name), sub ? h('small', null, sub) : null)); }
  /* ---- what this visitor booked, kept in this browser ----
     Vercel runs several instances of this demo and each has its own copy of the
     seed, so a booking written by one request can be missing from the next.
     The browser keeps the visitor's own bookings and every screen reads through
     withLocal() below, so no two screens can disagree about a slot. */
  var LKEY = 'ms_local_v1';
  function lstore() { try { return JSON.parse(localStorage.getItem(LKEY) || '{}'); } catch (e) { return {appts: []}; } }
  function lsave(o) { try { localStorage.setItem(LKEY, JSON.stringify(o)); } catch (e) {} }
  function mineAppts() { var o = lstore(); return o.appts || []; }
  function keepAppt(a) {
    if (!a || !a.slot_time) return;
    var o = lstore(); o.appts = o.appts || [];
    var same = o.appts.filter(function (x) { return x.slot_time === a.slot_time && x.doctor_id === a.doctor_id; })[0];
    if (!same) {
      var rec = {id: a.id, slot_time: a.slot_time, status: a.status || 'booked', doctor_id: a.doctor_id, doctor: a.doctor,
        specialty: a.specialty, patient_id: a.patient_id, patient: a.patient, phone: a.phone, invoice_status: a.invoice_status || 'unpaid',
        amount: a.amount || 0, mine: true};
      /* A booking this browser is holding gets a short reference in the same shape
         as the clinic's own numbers, so the table reads as one table instead of
         showing an internal id among the real ones. */
      if (String(rec.id).indexOf('local-') === 0) { o.seq = (o.seq || 0) + 1; rec.ref = 'L-' + ('00' + o.seq).slice(-3); }
      o.appts.push(rec);
    }
    lsave(o);
  }
  function refOf(r) {
    if (!r) return '';
    if (r.ref) return r.ref;
    /* A booking kept by an older copy of this page has no stored reference, so
       derive a short one from its id rather than showing the whole internal id. */
    if (String(r.id).indexOf('local-') === 0) return 'L-' + String(r.id).slice(-3);
    return r.id;
  }
  function keepPatient(pt) {
    if (!pt || !pt.id) return;
    var o = lstore(); o.patients = o.patients || [];
    if (!o.patients.some(function (x) { return x.id === pt.id; })) o.patients.push(pt);
    lsave(o);
  }
  function minePatients() { var o = lstore(); return o.patients || []; }
  function qsOf(path) { var i = path.indexOf('?'), out = {}; if (i < 0) return out;
    path.slice(i + 1).split('&').forEach(function (kv) { var p = kv.split('='); out[decodeURIComponent(p[0])] = decodeURIComponent(p[1] || ''); }); return out; }
  function withLocal(path, r) {
    var mine = mineAppts(); if (!mine.length) return r;
    var q = qsOf(path);
    if (path.indexOf('slots') === 0) {
      (r || []).forEach(function (sl) {
        if (mine.some(function (m) { return m.status === 'booked' && String(m.doctor_id) === String(q.doctor_id) && m.slot_time === q.day + ' ' + sl.time; })) sl.state = 'booked';
      });
      return r;
    }
    if (path.indexOf('appointments') === 0) {
      var have = {};
      (r || []).forEach(function (a) { have[a.slot_time + '#' + a.doctor_id] = 1; });
      mine.forEach(function (m) {
        if (m.slot_time >= q.start && !have[m.slot_time + '#' + m.doctor_id]) r.push(m);
      });
      return r;
    }
    if (path.indexOf('schedule') === 0 && r && r.appointments) {
      /* The day's timeline and visit table have to see the bookings this browser
         made, or the visitor's own booking vanishes from the screen that shows it. */
      var day = (qsOf(path) || {}).day || '';
      var seen = {};
      r.appointments.forEach(function (a) { seen[a.slot_time + '#' + a.doctor_id] = 1; });
      mine.forEach(function (m) {
        if (m.slot_time.slice(0, 10) === day && !seen[m.slot_time + '#' + m.doctor_id]) r.appointments.push(m);
      });
      return r;
    }
    if (path.indexOf('dashboard') === 0 && r && r.stats) {
      var today = r.today || K.today();
      var extra = mine.filter(function (m) { return m.status === 'booked' && m.slot_time.slice(0, 10) === today; }).length;
      if (extra) { r.stats.appointments_today = Math.max(r.stats.appointments_today, extra); }
      if (r.today_rows) {
        var hv = {}; r.today_rows.forEach(function (a) { hv[a.slot_time + '#' + a.doctor_id] = 1; });
        mine.forEach(function (m) { if (m.slot_time.slice(0, 10) === today && !hv[m.slot_time + '#' + m.doctor_id]) r.today_rows.push(m); });
      }
      return r;
    }
    return r;
  }
  function load(path) { return A(path).then(function (r) { return withLocal(path, r); }).catch(function (e) { K.fail(e); throw e; }); }
  function title(t, sub, actions) { return h('div', {class: 'page-title'}, h('div', null, h('h2', null, t), sub ? h('p', null, sub) : null), actions ? h('div', {class: 'row'}, actions) : null); }
  function greeting() { var hr = new Date().getHours(); return hr < 12 ? 'Good morning' : hr < 18 ? 'Good afternoon' : 'Good evening'; }

  /* ---------------------------------------------------------------- shell */
  function buildShell() {
    var side = $('#side');
    side.appendChild(h('div', {class: 'brand', title: 'MediSlot'}, K.icon('plus', 24)));
    var nav = h('nav', {class: 'nav', 'aria-label': 'Main'});
    NAV.forEach(function (n) { nav.appendChild(h('a', {href: '/' + n[0], 'data-page': n[0], title: n[2], 'aria-label': n[2]}, K.icon(n[1], 22), h('span', null, n[2]))); });
    side.appendChild(nav);
    side.appendChild(h('div', {class: 'side-foot'}, K.themeButton()));
    var open = K.palette(NAV.map(function (n) { return {label: n[2], icon: n[1], hint: 'Page', run: function () { go(n[0]); }}; })
      .concat([{label: 'New appointment', icon: 'plus', hint: 'Action', run: function () { go('appointments'); }}]));
    K.openPalette = open;
    var top = $('#top');
    var bellDot = h('i');
    top.appendChild(h('div', {class: 'crumb', id: 'crumb'}, 'MediSlot'));
    top.appendChild(h('button', {class: 'search', type: 'button', onclick: globalSearch}, K.icon('search', 16), h('span', null, 'Search patients, doctors, pages'), h('kbd', null, 'Ctrl K')));
    top.appendChild(h('div', {class: 'sp'}));
    top.appendChild(K.langPicker());
    top.appendChild(h('button', {class: 'icon-btn bell', 'aria-label': 'Notifications', onclick: function () { go('dashboard'); }}, K.icon('bell', 20), bellDot));
    top.appendChild(h('div', {class: 'me'}, K.avatar('Front Desk', 38), h('div', null, h('b', null, 'Front desk'), h('small', null, 'Reception'))));
  }
  function globalSearch() {
    var inp = K.input({type: 'search', placeholder: 'Name, phone or specialty', 'aria-label': 'Search'}), res = h('div', {class: 'list'});
    var m = K.modal('Search', h('div', {class: 'stack'}, inp, res));
    var timer = null;
    inp.addEventListener('input', function () {
      clearTimeout(timer); timer = setTimeout(function () {
        A('search?q=' + encodeURIComponent(inp.value)).then(function (r) {
          K.clear(res);
          r.patients.forEach(function (p) { res.appendChild(h('div', {class: 'item', style: {cursor: 'pointer'}, onclick: function () { m.close(); go('patients/' + p.id); }}, K.avatar(p.name, 34), h('div', {class: 'grow'}, h('b', null, p.name), h('small', null, p.phone)), K.badge('Patient', 'info'))); });
          r.doctors.forEach(function (d) { res.appendChild(h('div', {class: 'item', style: {cursor: 'pointer'}, onclick: function () { m.close(); go('doctors/' + d.id); }}, K.avatar(d.name, 34), h('div', {class: 'grow'}, h('b', null, d.name), h('small', null, d.specialty)), K.badge('Doctor'))); });
          if (!r.patients.length && !r.doctors.length) res.appendChild(h('p', {class: 'empty'}, inp.value ? 'No results' : 'Start typing'));
        });
      }, 160);
    });
  }

  /* ------------------------------------------------------------ timeline */
  function timeline(doctors, appts, day) {
    var start = 9, end = 21, cols = end - start, total = cols * 60;
    var wrap = h('div', {class: 'tl', style: {'--cols': cols}});
    var head = h('div', {class: 'tl-row head'}, h('div'), h('div', {class: 'tl-hours'}, Array.apply(null, Array(cols)).map(function (_, i) { return h('span', null, String(start + i) + ':00'); })));
    wrap.appendChild(head);
    doctors.forEach(function (d, di) {
      var track = h('div', {class: 'tl-track'});
      appts.filter(function (a) { return a.doctor_id === d.id; }).forEach(function (a) {
        var m = (+a.slot_time.slice(11, 13)) * 60 + (+a.slot_time.slice(14, 16)) - start * 60;
        if (m < 0 || m >= total) return;
        track.appendChild(h('div', {class: 'ev ' + a.status, style: {left: 'calc(' + (m / total * 100) + '% + 2px)', width: 'calc(' + (30 / total * 100) + '% - 4px)'},
          title: a.patient + ' - ' + a.slot_time.slice(11) + ' (' + a.status + ')', 'aria-label': a.patient + ', ' + a.slot_time.slice(11, 16) + ', ' + a.doctor, onclick: function () { apptModal(a.id); }}, initials(a.patient)));
      });
      wrap.appendChild(h('div', {class: 'tl-row'}, h('div', {class: 'tl-name'}, h('b', null, d.name), h('small', null, d.specialty)), track));
    });
    if (day === K.today()) {
      var n = new Date(), mm = n.getHours() * 60 + n.getMinutes() - start * 60;
      if (mm >= 0 && mm < total) {
        var line = h('div', {class: 'now-line'}); wrap.appendChild(h('div', {style: {position: 'absolute', top: 0, bottom: 0, insetInlineStart: '140px', insetInlineEnd: 0, pointerEvents: 'none'}},
          Object.assign(line, {})) );
        line.style.left = (mm / total * 100) + '%';
      }
    }
    return wrap;
  }

  /* ---------------------------------------------------- appointment modal */
  function apptModal(id) {
    load('appointments?start=2000-01-01&end=2100-01-01').then(function (all) {
      var a = all.filter(function (x) { return x.id === id; })[0]; if (!a) return;
      var live = a.status === 'booked', past = new Date(a.slot_time.replace(' ', 'T')) < new Date();
      var acts = [];
      if (live && past) {
        acts.push(K.btn('Mark as done', 'primary', function () { act('done', {id: id}, 'Visit marked as done'); }, 'check'));
        acts.push(K.btn('No-show', 'danger', function () { m.close(); noShow(a); }, 'x'));
      }
      if (live && !past) {
        acts.push(K.btn('Reschedule', 'soft', function () { m.close(); reschedule(a); }, 'clock'));
        acts.push(K.btn('Cancel visit', 'danger', function () { m.close(); cancelVisit(a); }, 'x'));
      }
      acts.push(K.btn('Print slip', 'soft', function () { slip(a); }, 'printer'));
      acts.push(K.btn('Patient file', 'ghost', function () { m.close(); go('patients/' + a.patient_id); }, 'file'));
      var m = K.modal('Appointment #' + refOf(a), h('div', {class: 'stack'},
        who(a.patient, a.phone, 44),
        h('div', {class: 'kv'}, h('div', null, h('small', null, 'Doctor'), h('b', null, a.doctor)), h('div', null, h('small', null, 'Specialty'), h('b', null, a.specialty)),
          h('div', null, h('small', null, 'When'), h('b', null, when(a.slot_time))), h('div', null, h('small', null, 'Status'), statusBadge(a.status)),
          h('div', null, h('small', null, 'Invoice'), h('b', null, K.money(a.amount, 'EGP')), payBadge(a.invoice_status)),
          a.reason ? h('div', {style: {gridColumn: '1 / -1'}}, h('small', null, 'Reason'), h('b', null, a.reason)) : null)), acts);
      function act(path, body, msg) { A(path, body).then(function () { m.close(); K.toast(msg); K.refresh(); }).catch(K.fail); }
    });
  }
  function reschedule(a) {
    var day = K.input({type: 'date', value: a.slot_time.slice(0, 10), min: K.today()}), slots = h('div', {class: 'slots'}), pick = null;
    function draw() {
      load('slots?doctor_id=' + a.doctor_id + '&day=' + day.value).then(function (list) {
        K.clear(slots); pick = null;
        list.forEach(function (s) { var b = h('button', {class: 'slot', type: 'button', disabled: s.state !== 'free', onclick: function () { K.$$('.slot', slots).forEach(function (x) { x.classList.remove('on'); }); b.classList.add('on'); pick = s.time; }}, s.time); slots.appendChild(b); });
      }).catch(K.fail);
    }
    day.addEventListener('change', draw); draw();
    var m = K.modal('Move visit', h('div', {class: 'stack'}, h('p', {class: 'muted'}, a.patient + ' with ' + a.doctor + ', now ' + when(a.slot_time)), K.field('New day', day), slots), [
      K.btn('Cancel', 'ghost', function () { m.close(); }), K.btn('Move visit', 'primary', function () {
        if (!pick) { K.toast('Pick a new slot first', 'error'); return; }
        A('reschedule', {id: a.id, slot: day.value + ' ' + pick}).then(function () { m.close(); K.toast('Visit moved'); K.refresh(); }).catch(K.fail); })]);
  }

  /* ------------------------------------------- cancelling, no-show and slip */
  function cancelVisit(a) {
    var why = K.input({placeholder: 'Patient called, doctor away ...'});
    var m = K.modal('Cancel visit', h('div', {class: 'stack'},
      h('p', {class: 'muted'}, a.patient + ' with ' + a.doctor + ', ' + when(a.slot_time)),
      K.field('Reason', why, 'Optional. Saved with the visit and shown on the appointment.')), [
      K.btn('Keep visit', 'ghost', function () { m.close(); }),
      K.btn('Cancel visit', 'danger', function () {
        A('cancel', {id: a.id, reason: why.value}).then(function () { m.close(); K.toast('Visit cancelled'); K.refresh(); }).catch(K.fail);
      })]);
  }

  var NO_SHOW_REASONS = ['Did not arrive', 'Called ahead', 'Wrong day or time', 'Other'];
  function noShow(a) {
    var pick = K.select(NO_SHOW_REASONS, NO_SHOW_REASONS[0]), note = K.input({placeholder: 'Anything to add? (optional)'});
    var m = K.modal('Record a no-show', h('div', {class: 'stack'},
      h('p', {class: 'muted'}, a.patient + ' with ' + a.doctor + ', ' + when(a.slot_time)),
      K.field('Reason', pick, 'Saved on the appointment. A missed visit is still owed, so the invoice stays open.'),
      K.field('Note', note)), [
      K.btn('Back', 'ghost', function () { m.close(); }),
      K.btn('Record no-show', 'danger', function () {
        var reason = pick.value + (note.value.trim() ? ': ' + note.value.trim() : '');
        A('no-show', {id: a.id, reason: reason}).then(function () { m.close(); K.toast('No-show recorded'); K.refresh(); }).catch(K.fail);
      })]);
  }

  function slip(a) {
    var rows = [['Patient', a.patient], ['Phone', a.phone], ['Doctor', a.doctor], ['Specialty', a.specialty],
      ['Date', K.date(a.slot_time.slice(0, 10))], ['Time', a.slot_time.slice(11)], ['Appointment', '#' + refOf(a)]];
    var sheet = h('div', {class: 'slip'},
      h('div', {class: 'slip-head'},
        h('div', null, h('b', {class: 'slip-clinic'}, 'MediSlot'), h('small', null, 'Clinic appointment slip')),
        h('div', {class: 'slip-when'}, K.date(a.slot_time.slice(0, 10)) + ' \u00B7 ' + a.slot_time.slice(11))),
      h('div', {class: 'slip-rows'}, rows.map(function (r) { return h('div', null, h('small', null, r[0]), h('b', null, r[1])); })),
      h('p', {class: 'slip-foot'}, 'Please arrive 10 minutes early and bring this slip. To change or cancel, call the clinic at least 2 hours before the visit.'));
    var m = K.modal('Appointment slip', sheet, [
      K.btn('Close', 'ghost', function () { m.close(); }),
      K.btn('Print', 'primary', printSlip, 'printer')]);
  }
  function printSlip() {
    document.body.classList.add('slip-open');
    var done = function () { document.body.classList.remove('slip-open'); window.removeEventListener('afterprint', done); };
    window.addEventListener('afterprint', done);
    setTimeout(function () { window.print(); }, 60);
    setTimeout(done, 60000);
  }

  /* ------------------------------------------------------------ dashboard */
  function pageDashboard(root) {
    K.loading(root);
    Promise.all([load('dashboard'), load('doctors'), load('marks?month=' + state.month)]).then(function (r) {
      var d = r[0], docs = r[1], marks = r[2], s = d.stats; K.clear(root);
      root.appendChild(h('div', {class: 'hero'}, h('div', null, h('h2', null, greeting() + ', front desk'),
        h('p', null, s.appointments_today + ' visits today, ' + s.waiting + ' people on the waiting list.')),
        h('div', {class: 'row'}, K.btn('New appointment', 'light', function () { go('appointments'); }, 'plus'), K.btn('Add patient', 'ghost', function () { addPatient(); }, 'user'))));
      var left = h('div', {class: 'stack'}), right = h('div', {class: 'stack'});
      left.appendChild(K.card('Statistic', h('div', {class: 'stat-row'},
        K.stat('users', 'Patients', K.num(s.patients), null, '#0B5FA2'), K.stat('calendar', 'Visits today', K.num(s.appointments_today), null, '#0E7490'),
        K.stat('check', 'Consultations this month', K.num(s.done_month), null, '#B45309'), K.stat('wallet', 'Revenue this month (EGP)', K.num(s.revenue_month), s.unpaid ? K.num(s.unpaid) + ' unpaid' : null, '#16a34a'))));
      var sched = d.today_rows;
      left.appendChild(K.card('Schedule', h('div', null, timeline(docs.filter(function (x) { return sched.some(function (a) { return a.doctor_id === x.id; }); }), sched, d.today),
        sched.length ? null : h('p', {class: 'empty'}, 'No visits today')), h('a', {class: 'btn soft sm', href: '/schedule'}, 'Full schedule')));
      left.appendChild(K.card('Upcoming appointments', K.table({cols: [
        {key: 'patient', label: 'Name', render: function (r) { return who(r.patient, r.phone, 30); }},
        {key: 'specialty', label: 'Disease / specialty'}, {key: 'slot_time', label: 'When', render: function (r) { return when(r.slot_time); }},
        {key: 'doctor', label: 'Doctor'}, {key: 'status', label: 'Status', render: function (r) { return statusBadge(r.status); }},
        {key: 'x', label: '', noSort: true, render: function (r) { return h('button', {class: 'btn soft sm', onclick: function () { apptModal(r.id); }}, 'Details'); }}],
        rows: d.upcoming, pageSize: 8, empty: 'No upcoming visits'})));
      right.appendChild(K.card(null, K.calendar({month: state.month, selected: state.day, marks: marks, onPick: function (iso) { state.day = iso; go('schedule'); },
        onMonth: function (dt) { state.month = K.iso(dt).slice(0, 7); K.refresh(); }})));
      right.appendChild(K.card('This week', h('div', {class: 'stack'}, K.ring(d.completion), h('p', {class: 'muted', style: {textAlign: 'center'}}, 'of this week\'s visits are finished'),
        K.legend([{label: 'Finished', value: d.week_counts.done, color: '#16a34a'}, {label: 'Still to come', value: d.week_counts.booked, color: '#0B5FA2'}, {label: 'Cancelled', value: d.week_counts.cancelled, color: '#B42318'}, {label: 'No-show', value: d.week_counts.no_show || 0, color: '#f59e0b'}]))));
      var act = h('div', null, d.activity.map(function (a) {
        return h('div', {class: 'notif'}, h('span', {class: 'dot'}, K.icon({booked: 'calendar', paid: 'wallet', done: 'check', cancelled: 'x', no_show: 'alert', rx: 'pill', waitlist: 'clock', moved: 'clock', review: 'star', patient: 'user', doctor: 'heart', vitals: 'heart', note: 'file'}[a.kind] || 'bell', 16)),
          h('div', null, h('span', null, a.text), h('small', null, K.date(a.ts.replace(' ', 'T'), {weekday: 'short', hour: '2-digit', minute: '2-digit'}))));
      }));
      right.appendChild(K.card('Last notifications', act.children.length ? act : h('p', {class: 'empty'}, 'Nothing yet')));
      root.appendChild(h('div', {class: 'grid cols-main'}, left, right));
    }).catch(function () {});
  }

  /* -------------------------------------------------------- appointments */
  function pageAppointments(root) {
    var tab = parts()[1] || 'book';
    root.appendChild(title('Appointments', 'Book, move and follow every visit', [K.btn('Join waiting list', 'ghost', function () { waitModal(); }, 'clock')]));
    var tabs = h('div', {class: 'tabs'}, [['book', 'Book a visit'], ['list', 'All appointments'], ['waiting', 'Waiting list']].map(function (t) {
      return h('button', {class: tab === t[0] ? 'on' : '', onclick: function () { go('appointments/' + t[0]); }}, t[1]); }));
    root.appendChild(tabs);
    var body = h('div'); root.appendChild(body);
    if (tab === 'list') return listTab(body);
    if (tab === 'waiting') return waitingTab(body);
    bookTab(body);
  }
  function bookTab(root) {
    K.loading(root);
    Promise.all([load('doctors'), load('patients'), load('marks?month=' + state.month)]).then(function (r) {
      var docs = r[0], pats = r[1], marks = r[2]; K.clear(root);
      var specs = ['All'].concat(docs.map(function (d) { return d.specialty; }).filter(function (v, i, a) { return a.indexOf(v) === i; }));
      if (state.doctor === null || !docs.some(function (d) { return d.id === state.doctor; })) state.doctor = docs[0] && docs[0].id;
      var specRow = h('div', {class: 'chips'}), docList = h('div', {class: 'list'}), slotBox = h('div', {class: 'slots'}), detail = h('div', {class: 'stack'});
      var allPats = pats.slice();
      minePatients().forEach(function (m) { if (!allPats.some(function (p) { return p.id === m.id; })) allPats.push(m); });
      var patSel = K.select(allPats.map(function (p) { return [p.id, p.name + ' - ' + p.phone]; }), state.patient || (allPats[0] && allPats[0].id));
      var cal = h('div'), chosen = null, pickLabel = h('b', null, '-');
      function drawSpecs() { K.clear(specRow); specs.forEach(function (sp) { specRow.appendChild(h('button', {class: 'chip' + (state.spec === sp ? ' on' : ''), onclick: function () { state.spec = sp; drawSpecs(); drawDocs(); }}, sp)); }); }
      function drawDocs() {
        K.clear(docList);
        docs.filter(function (d) { return state.spec === 'All' || d.specialty === state.spec; }).forEach(function (d) {
          docList.appendChild(h('div', {class: 'doc-card' + (d.id === state.doctor ? ' on' : ''), onclick: function () { state.doctor = d.id; chosen = null; drawDocs(); drawSlots(); drawDetail(); }},
            h('div', {class: 'top-row'}, K.avatar(d.name, 46), h('div', {class: 'grow'}, h('b', null, d.name), h('small', null, d.specialty + ' - Room ' + d.room)),
              h('span', {class: 'stars'}, K.icon('star', 14), d.rating ? d.rating.toFixed(1) : 'New')),
            h('div', {class: 'row between'}, h('small', null, d.years + ' years - ' + d.review_count + ' reviews'), h('b', null, K.money(d.fee, 'EGP')))));
        });
      }
      function drawSlots() {
        var d = docs.filter(function (x) { return x.id === state.doctor; })[0]; K.clear(slotBox); if (!d) return;
        load('slots?doctor_id=' + d.id + '&day=' + state.day).then(function (list) {
          K.clear(slotBox);
          list.forEach(function (s) { var b = h('button', {type: 'button', class: 'slot' + (chosen === s.time ? ' on' : ''), disabled: s.state !== 'free', title: s.state, onclick: function () { chosen = s.time; drawSlots(); drawDetail(); }}, s.time); slotBox.appendChild(b); });
          if (!list.length) slotBox.appendChild(h('p', {class: 'empty'}, 'No slots'));
        }).catch(K.fail);
      }
      function drawDetail() {
        var d = docs.filter(function (x) { return x.id === state.doctor; })[0]; K.clear(detail); if (!d) return;
        detail.appendChild(h('div', {class: 'profile-head'}, K.avatar(d.name, 64), h('div', null, h('h3', null, d.name), h('small', {class: 'muted'}, d.specialty), h('div', null, h('span', {class: 'stars'}, K.icon('star', 14), d.rating ? d.rating.toFixed(1) : 'New')))));
        detail.appendChild(h('p', {class: 'muted'}, d.bio));
        detail.appendChild(h('div', {class: 'kv'}, h('div', null, h('small', null, 'Experience'), h('b', null, d.years + ' years')), h('div', null, h('small', null, 'Fee'), h('b', null, K.money(d.fee, 'EGP'))),
          h('div', null, h('small', null, 'Shift'), h('b', null, d.shift_start + ' - ' + d.shift_end)), h('div', null, h('small', null, 'Visits done'), h('b', null, K.num(d.visits_done)))));
        detail.appendChild(K.field('Patient', patSel));
        detail.appendChild(h('p', {class: 'demo-note'}, 'This is a demonstration build with sample data: the doctors, the patients and the visits are examples, and a booking made here stays on this device.'));
        detail.appendChild(h('div', {class: 'row between'}, h('span', {class: 'muted'}, K.date(state.day) + ' at'), chosen ? h('b', null, chosen) : h('span', {class: 'muted'}, 'pick a time')));
        detail.appendChild(h('div', {class: 'row'}, K.btn('Book now', 'primary', function () {
          if (!chosen) { K.toast('Pick a time slot first', 'error'); return; }
          state.patient = patSel.value;
          var pid = +patSel.value, local = minePatients().filter(function (x) { return x.id === pid; })[0];
          var onServer = pats.some(function (x) { return x.id === pid; });
          if (local && !onServer) {
            /* The server that took the patient is not necessarily the one that
               would take the booking, so the booking is kept in this browser and
               the screens read it from there. */
            keepAppt({id: 'local-' + Date.now(), slot_time: state.day + ' ' + chosen, status: 'booked', doctor_id: d.id, doctor: d.name, specialty: d.specialty,
              patient_id: pid, patient: local.name, phone: local.phone, amount: d.fee});
            K.toast('Booked ' + local.name + ' with ' + d.name + ' at ' + chosen);
            chosen = null; drawSlots(); drawDetail(); return;
          }
          A('book', {doctor_id: d.id, patient_id: pid, slot: state.day + ' ' + chosen}).then(function (a) { keepAppt(a); K.toast('Booked ' + a.patient + ' with ' + a.doctor + ' at ' + a.slot_time.slice(11)); chosen = null; drawSlots(); drawDetail(); }).catch(function (e) {
            K.fail(e); if (/Slot taken|fully booked/.test(e.message)) K.toast('You can join the waiting list for it', 'ok'); });
        }, 'check'), K.btn('Add patient', 'ghost', function () { addPatient(function (p) { state.patient = p.id; K.refresh(); }); }, 'plus')));
        detail.appendChild(h('small', {class: 'muted'}, 'This booking is not real: no appointment will be kept.'));
      }
      function drawCal() { K.clear(cal); cal.appendChild(K.calendar({month: state.month, selected: state.day, marks: marks, onPick: function (iso) { state.day = iso; chosen = null; drawCal(); drawSlots(); drawDetail(); },
        onMonth: function (dt) { state.month = K.iso(dt).slice(0, 7); K.refresh(); }})); }
      var leftCol = h('div', {class: 'stack'}, K.card(null, cal), K.card('Free slots', slotBox));
      var mid = h('div', {class: 'stack'}, K.card('Doctor specialty', specRow), K.card('Top doctors', docList));
      root.appendChild(h('div', {class: 'book-grid'}, leftCol, mid, K.card('Doctor details', detail)));
      drawSpecs(); drawDocs(); drawCal(); drawSlots(); drawDetail();
    });
  }
  function listTab(root) {
    var from = K.input({type: 'date', value: K.addDays(K.today(), -7)}), to = K.input({type: 'date', value: K.addDays(K.today(), 14)}), st = K.select([['all', 'All statuses'], ['booked', 'Booked'], ['done', 'Done'], ['cancelled', 'Cancelled'], ['no_show', 'No-show']], 'all'), box = h('div');
    function draw() {
      load('appointments?start=' + from.value + '&end=' + to.value).then(function (rows) {
        rows = rows.filter(function (r) { return st.value === 'all' || r.status === st.value; }).reverse(); K.clear(box);
        box.appendChild(K.table({search: true, pageSize: 12, rows: rows, empty: 'No appointments in this range', onRow: function (r) { apptModal(r.id); }, cols: [
          {key: 'ref', label: '#', render: function (r) { return refOf(r); }}, {key: 'patient', label: 'Patient', render: function (r) { return who(r.patient, r.phone, 30); }}, {key: 'doctor', label: 'Doctor'},
          {key: 'slot_time', label: 'When', render: function (r) { return when(r.slot_time); }}, {key: 'status', label: 'Status', render: function (r) { return statusBadge(r.status); }},
          {key: 'invoice_status', label: 'Invoice', render: function (r) { return payBadge(r.invoice_status); }}]}));
      }).catch(K.fail);
    }
    [from, to, st].forEach(function (x) { x.addEventListener('change', draw); });
    root.appendChild(K.card(null, h('div', {class: 'stack'}, h('div', {class: 'form-grid'}, K.field('From', from), K.field('To', to), K.field('Status', st)), box))); draw();
  }
  function waitingTab(root) {
    load('waiting').then(function (rows) {
      root.appendChild(K.card('Waiting list', K.table({rows: rows, pageSize: 10, empty: 'Nobody is waiting', cols: [
        {key: 'patient', label: 'Patient', render: function (r) { return who(r.patient, r.phone, 30); }}, {key: 'doctor', label: 'Doctor'},
        {key: 'slot_time', label: 'Wants slot', render: function (r) { return when(r.slot_time); }}, {key: 'created_at', label: 'Waiting since'}]}),
        h('small', {class: 'muted'}, 'When the booked patient cancels, the first person here is moved in automatically.')));
    });
  }
  function waitModal() {
    Promise.all([load('doctors'), load('patients')]).then(function (r) {
      var d = K.select(r[0].map(function (x) { return [x.id, x.name + ' - ' + x.specialty]; })), p = K.select(r[1].map(function (x) { return [x.id, x.name]; })),
        day = K.input({type: 'date', value: K.addDays(K.today(), 1)}), time = K.input({type: 'time', value: '10:00', step: 1800});
      var m = K.modal('Join waiting list', h('div', {class: 'stack'}, K.field('Doctor', d), K.field('Patient', p), h('div', {class: 'form-grid'}, K.field('Day', day), K.field('Slot', time))), [
        K.btn('Cancel', 'ghost', function () { m.close(); }), K.btn('Join', 'primary', function () {
          A('waiting/join', {doctor_id: +d.value, patient_id: +p.value, slot: day.value + ' ' + time.value}).then(function () { m.close(); K.toast('Added to the waiting list'); go('appointments/waiting'); K.refresh(); }).catch(K.fail); })]);
    });
  }
  function addPatient(done) {
    var f = {name: K.input({placeholder: 'Full name'}), phone: K.input({placeholder: '11 digits', inputmode: 'numeric'}), year: K.input({type: 'number', placeholder: '1990'}),
      gender: K.select([['', '-'], ['female', 'Female'], ['male', 'Male']]), blood: K.select(['', 'A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']),
      email: K.input({type: 'email'}), address: K.input(), allergies: K.input({placeholder: 'None'}), emergency: K.input({placeholder: 'Phone'})};
    var m = K.modal('New patient', h('div', {class: 'form-grid'}, K.field('Name', f.name), K.field('Phone', f.phone), K.field('Birth year', f.year), K.field('Gender', f.gender),
      K.field('Blood type', f.blood), K.field('Email', f.email), K.field('Address', f.address), K.field('Allergies', f.allergies), K.field('Emergency contact', f.emergency)), [
      K.btn('Cancel', 'ghost', function () { m.close(); }), K.btn('Save patient', 'primary', function () {
        A('patient/add', {name: f.name.value, phone: f.phone.value, birth_year: f.year.value ? +f.year.value : null, gender: f.gender.value, blood_type: f.blood.value,
          email: f.email.value, address: f.address.value, allergies: f.allergies.value, emergency_contact: f.emergency.value}).then(function (p) { keepPatient(p); m.close(); K.toast('Patient saved: ' + p.name); if (done) done(p); else K.refresh(); }).catch(K.fail); })], {wide: true});
  }
  function addDoctor() {
    var f = {name: K.input({placeholder: 'Dr. Name'}), spec: K.input({placeholder: 'Cardiology'}), s: K.input({type: 'time', value: '09:00'}), e: K.input({type: 'time', value: '15:00'}),
      fee: K.input({type: 'number', value: 300}), years: K.input({type: 'number', value: 5}), room: K.input(), email: K.input({type: 'email'}), bio: K.input()};
    var m = K.modal('New doctor', h('div', {class: 'form-grid'}, K.field('Name', f.name), K.field('Specialty', f.spec), K.field('Shift starts', f.s), K.field('Shift ends', f.e),
      K.field('Fee (EGP)', f.fee), K.field('Years of experience', f.years), K.field('Room', f.room), K.field('Email', f.email), K.field('Short bio', f.bio)), [
      K.btn('Cancel', 'ghost', function () { m.close(); }), K.btn('Save doctor', 'primary', function () {
        A('doctor/add', {name: f.name.value, specialty: f.spec.value, shift_start: f.s.value, shift_end: f.e.value, fee: f.fee.value, years: f.years.value, room: f.room.value, email: f.email.value, bio: f.bio.value})
          .then(function (d) { m.close(); K.toast('Doctor added: ' + d.name); K.refresh(); }).catch(K.fail); })], {wide: true});
  }

  /* ------------------------------------------------------------- schedule */
  function pageSchedule(root) {
    var day = state.day, wk = parts()[1] === 'week';
    root.appendChild(title('Schedule', K.date(day, {weekday: 'long', day: 'numeric', month: 'long', year: 'numeric'}), [
      K.btn('Day', wk ? 'ghost' : 'primary', function () { go('schedule'); }), K.btn('Week', wk ? 'primary' : 'ghost', function () { go('schedule/week'); }),
      h('button', {class: 'icon-btn', 'aria-label': 'Previous day', onclick: function () { state.day = K.addDays(day, wk ? -7 : -1); K.refresh(); }}, K.icon('chevl', 18)),
      K.btn('Today', 'ghost', function () { state.day = K.today(); K.refresh(); }),
      h('button', {class: 'icon-btn', 'aria-label': 'Next day', onclick: function () { state.day = K.addDays(day, wk ? 7 : 1); K.refresh(); }}, K.icon('chevr', 18)),
      K.btn('Export CSV', 'soft', exportCsv, 'download')]));
    var box = h('div'); root.appendChild(box); K.loading(box);
    if (!wk) {
      load('schedule?day=' + day).then(function (s) {
        K.clear(box);
        var counts = {booked: 0, done: 0, cancelled: 0, no_show: 0}; s.appointments.forEach(function (a) { counts[a.status]++; });
        box.appendChild(h('div', {class: 'grid cols-5', style: {marginBottom: '18px'}}, K.stat('calendar', 'Booked', counts.booked, null, '#0B5FA2'), K.stat('check', 'Finished', counts.done, null, '#16a34a'),
          K.stat('x', 'Cancelled', counts.cancelled, null, '#B42318'), K.stat('alert', 'No-shows', counts.no_show || 0, null, '#f59e0b'), K.stat('heart', 'Doctors on duty', s.doctors.filter(function (d) { return d.shift_start < '21:00'; }).length, null, '#0E7490')));
        box.appendChild(K.card('Doctors timeline', timeline(s.doctors, s.appointments, day)));
        box.appendChild(h('div', {style: {height: '18px'}}));
        box.appendChild(K.card('All visits of the day', K.table({rows: s.appointments, pageSize: 10, empty: 'No visits on this day', onRow: function (r) { apptModal(r.id); }, cols: [
          {key: 'slot_time', label: 'Time', render: function (r) { return fmtTime(r.slot_time); }}, {key: 'patient', label: 'Patient', render: function (r) { return who(r.patient, r.phone, 30); }},
          {key: 'doctor', label: 'Doctor'}, {key: 'status', label: 'Status', render: function (r) { return statusBadge(r.status); }}]})));
      });
    } else {
      var d0 = new Date(day + 'T00:00:00'); var mon = K.addDays(day, -((d0.getDay() + 6) % 7));
      load('appointments?start=' + mon + '&end=' + K.addDays(mon, 6)).then(function (rows) {
        K.clear(box);
        var g = h('div', {class: 'grid', style: {gridTemplateColumns: 'repeat(7, minmax(120px, 1fr))', overflowX: 'auto'}});
        for (var i = 0; i < 7; i++) {
          (function (iso) {
            var items = rows.filter(function (r) { return r.slot_time.slice(0, 10) === iso; });
            g.appendChild(h('section', {class: 'card', style: {padding: '12px', borderColor: iso === K.today() ? 'var(--accent)' : null}},
              h('b', null, K.date(iso)), h('div', {class: 'stack', style: {marginTop: '10px', gap: '6px'}}, items.length ? items.map(function (a) {
                return h('div', {class: 'ev ' + a.status, style: {position: 'static', padding: '6px 8px', whiteSpace: 'normal'}, onclick: function () { apptModal(a.id); }}, fmtTime(a.slot_time) + ' ' + a.patient.split(' ')[0], h('br'), h('small', null, a.doctor.replace('Dr. ', ''))); }) : h('small', {class: 'muted'}, 'Free'))));
          })(K.addDays(mon, i));
        }
        box.appendChild(g);
      });
    }
  }
  function exportCsv() {
    load('doctors').then(function (docs) {
      var sel = K.select(docs.map(function (d) { return [d.id, d.name]; }));
      var m = K.modal('Export day report', h('div', {class: 'stack'}, K.field('Doctor', sel), h('p', {class: 'muted'}, 'Exports the list of ' + K.date(state.day) + ' as a CSV file.')), [
        K.btn('Cancel', 'ghost', function () { m.close(); }), K.btn('Download', 'primary', function () {
          A('export?doctor_id=' + sel.value + '&day=' + state.day).then(function (r) { m.close(); K.csv('schedule_' + state.day + '.csv', ['slot_time', 'patient', 'phone', 'doctor', 'status'], r.rows.map(function (x) { return [x.slot_time, x.patient, x.phone, x.doctor, x.status]; })); K.toast('Report downloaded'); }).catch(K.fail); }, 'download')]);
    });
  }

  /* -------------------------------------------------------------- doctors */
  function pageDoctors(root) {
    var id = parts()[1];
    if (id) return doctorPage(root, +id);
    root.appendChild(title('Doctors', 'Everyone on duty at the clinic', [K.btn('Add doctor', 'primary', addDoctor, 'plus')]));
    var box = h('div'); root.appendChild(box); K.loading(box);
    load('doctors').then(function (docs) {
      K.clear(box);
      box.appendChild(h('div', {class: 'grid', style: {gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))'}}, docs.map(function (d) {
        return h('div', {class: 'doc-card', onclick: function () { go('doctors/' + d.id); }},
          h('div', {class: 'top-row'}, K.avatar(d.name, 52), h('div', {class: 'grow'}, h('b', null, d.name), h('small', null, d.specialty)), h('span', {class: 'stars'}, K.icon('star', 14), d.rating ? d.rating.toFixed(1) : 'New')),
          h('p', {class: 'muted'}, d.bio), h('div', {class: 'row between'}, h('small', null, 'Shift ' + d.shift_start + ' - ' + d.shift_end), h('b', null, K.money(d.fee, 'EGP'))));
      })));
    });
  }
  function doctorPage(root, id) {
    K.loading(root);
    load('doctor?id=' + id).then(function (d) {
      K.clear(root);
      root.appendChild(title(d.name, d.specialty + ' - Room ' + d.room, [K.btn('Back', 'ghost', function () { go('doctors'); }, 'chevl'), K.btn('Book a visit', 'primary', function () { state.doctor = d.id; go('appointments'); }, 'calendar')]));
      var tl = d.next_free ? when(d.next_free) : 'No free slot soon';
      root.appendChild(h('div', {class: 'grid cols-main'},
        h('div', {class: 'stack'}, K.card('About', h('div', {class: 'stack'}, h('p', null, d.bio), h('div', {class: 'kv'},
          h('div', null, h('small', null, 'Experience'), h('b', null, d.years + ' years')), h('div', null, h('small', null, 'Consultation fee'), h('b', null, K.money(d.fee, 'EGP'))),
          h('div', null, h('small', null, 'Shift'), h('b', null, d.shift_start + ' - ' + d.shift_end)), h('div', null, h('small', null, 'Next free slot'), h('b', null, tl)),
          h('div', null, h('small', null, 'Email'), h('b', null, d.email || '-')), h('div', null, h('small', null, 'Visits finished'), h('b', null, K.num(d.visits_done)))))),
          K.card('Patient reviews', d.reviews.length ? h('div', {class: 'list'}, d.reviews.map(function (r) { return h('div', {class: 'item'}, K.avatar(r.patient, 36), h('div', {class: 'grow'}, h('b', null, r.patient), h('small', null, r.comment || 'No comment')), h('span', {class: 'stars'}, K.icon('star', 14), r.stars)); })) : h('p', {class: 'empty'}, 'No reviews yet'),
            K.btn('Add review', 'soft', function () { reviewModal(d); }, 'star'))),
        h('div', {class: 'stack'}, K.card('Today', h('div', {class: 'stack'}, K.ring(K.pct(d.today.done, d.today.done + d.today.booked)),
          K.legend([{label: 'Booked', value: d.today.booked, color: '#0B5FA2'}, {label: 'Finished', value: d.today.done, color: '#16a34a'}, {label: 'Free slots', value: d.today.free, color: '#94a3b8'}]))))));
    });
  }
  function reviewModal(d) {
    load('patients').then(function (pats) {
      var p = K.select(pats.map(function (x) { return [x.id, x.name]; })), stars = K.select([[5, '5 stars'], [4, '4 stars'], [3, '3 stars'], [2, '2 stars'], [1, '1 star']]), c = K.input({placeholder: 'Comment (optional)'});
      var m = K.modal('Review ' + d.name, h('div', {class: 'stack'}, K.field('Patient', p), K.field('Stars', stars), K.field('Comment', c)), [K.btn('Cancel', 'ghost', function () { m.close(); }), K.btn('Save review', 'primary', function () {
        A('review', {doctor_id: d.id, patient_id: +p.value, stars: +stars.value, comment: c.value}).then(function () { m.close(); K.toast('Thanks for the review'); K.refresh(); }).catch(K.fail); })]);
    });
  }

  /* ------------------------------------------------------------- patients */
  function pagePatients(root) {
    var id = parts()[1];
    if (id) return patientPage(root, +id);
    root.appendChild(title('Patients', 'Files, history and contact details', [K.btn('Add patient', 'primary', function () { addPatient(); }, 'plus')]));
    var box = h('div'); root.appendChild(box); K.loading(box);
    load('patients').then(function (rows) {
      K.clear(box);
      box.appendChild(K.card(null, K.table({search: true, pageSize: 12, rows: rows, onRow: function (r) { go('patients/' + r.id); }, empty: 'No patients yet', cols: [
        {key: 'name', label: 'Patient', render: function (r) { return who(r.name, r.email || r.phone, 34); }}, {key: 'phone', label: 'Phone'},
        {key: 'blood_type', label: 'Blood', render: function (r) { return r.blood_type ? K.badge(r.blood_type, 'info') : '-'; }},
        {key: 'visits', label: 'Visits', align: 'right'}, {key: 'last_visit', label: 'Last visit', render: function (r) { return r.last_visit ? K.date(r.last_visit.slice(0, 10)) : '-'; }},
        {key: 'next_visit', label: 'Next visit', render: function (r) { return r.next_visit ? when(r.next_visit) : '-'; }}]})));
    });
  }
  function patientPage(root, id) {
    K.loading(root);
    load('patient?id=' + id).then(function (p) {
      K.clear(root); var tab = state.ptab || 'overview';
      var age = p.birth_year ? (new Date().getFullYear() - p.birth_year) : null;
      root.appendChild(title(p.name, p.phone, [K.btn('Back', 'ghost', function () { go('patients'); }, 'chevl'), K.btn('Book a visit', 'primary', function () { state.patient = p.id; go('appointments'); }, 'calendar'), K.btn('Print file', 'soft', function () { window.print(); }, 'printer')]));
      var body = h('div');
      var tabs = h('div', {class: 'tabs'}, [['overview', 'Overview'], ['visits', 'Visits'], ['notes', 'Notes'], ['rx', 'Prescriptions'], ['vitals', 'Vital signs'], ['bills', 'Invoices']].map(function (t) {
        return h('button', {class: tab === t[0] ? 'on' : '', onclick: function () { state.ptab = t[0]; K.refresh(); }}, t[1]); }));
      var last = p.appointments.filter(function (a) { return a.status === 'done'; })[0];
      var views = {
        overview: function () { return h('div', {class: 'stack'}, h('div', {class: 'kv'},
          h('div', null, h('small', null, 'Age'), h('b', null, age !== null ? age : '-')), h('div', null, h('small', null, 'Gender'), h('b', null, p.gender || '-')), h('div', null, h('small', null, 'Blood type'), h('b', null, p.blood_type || '-')),
          h('div', null, h('small', null, 'Allergies'), h('b', null, p.allergies || 'None')), h('div', null, h('small', null, 'Email'), h('b', null, p.email || '-')), h('div', null, h('small', null, 'Address'), h('b', null, p.address || '-')),
          h('div', null, h('small', null, 'Emergency contact'), h('b', null, p.emergency_contact || '-')), h('div', null, h('small', null, 'Next visit'), h('b', null, p.next_visit ? when(p.next_visit) : '-')),
          h('div', null, h('small', null, 'Last diagnosis'), h('b', null, p.notes[0] ? p.notes[0].diagnosis : (last ? 'Visit done' : '-')))),
          p.allergies ? h('div', {class: 'item', style: {borderColor: 'var(--bad)'}}, K.icon('alert', 20), h('b', null, 'Allergy alert: ' + p.allergies)) : null); },
        visits: function () { return K.table({rows: p.appointments, pageSize: 8, empty: 'No visits yet', onRow: function (r) { apptModal(r.id); }, cols: [{key: 'slot_time', label: 'When', render: function (r) { return when(r.slot_time); }}, {key: 'doctor', label: 'Doctor'}, {key: 'specialty', label: 'Specialty'}, {key: 'status', label: 'Status', render: function (r) { return statusBadge(r.status); }}]}); },
        notes: function () { return h('div', {class: 'stack'}, K.btn('Add visit note', 'soft', function () { noteModal(p); }, 'plus'), p.notes.length ? h('div', {class: 'list'}, p.notes.map(function (n) { return h('div', {class: 'item'}, K.icon('file', 20), h('div', {class: 'grow'}, h('b', null, n.diagnosis), h('small', null, K.date(n.date)))); })) : h('p', {class: 'empty'}, 'No notes yet')); },
        rx: function () { return h('div', {class: 'stack'}, K.btn('New prescription', 'soft', function () { rxModal(p); }, 'pill'), K.table({rows: p.prescriptions, pageSize: 8, empty: 'No prescriptions', cols: [{key: 'medication', label: 'Medicine', render: function (r) { return h('b', null, r.medication); }}, {key: 'dose', label: 'Dose'}, {key: 'days', label: 'Days', align: 'right'}, {key: 'doctor', label: 'Doctor'}, {key: 'created_at', label: 'Date', render: function (r) { return K.date(r.created_at.slice(0, 10)); }}]})); },
        vitals: function () {
          var v = p.vitals; var box = h('div', {class: 'stack'}, K.btn('Record vital signs', 'soft', function () { vitalsModal(p); }, 'heart'));
          if (v.length) {
            box.appendChild(h('div', {class: 'grid cols-2'}, K.card('Blood pressure (systolic)', K.line(v.map(function (x) { return {label: K.date(x.day, {day: 'numeric', month: 'short'}), value: x.bp_sys}; }), {height: 180})),
              K.card('Weight (kg)', K.line(v.map(function (x) { return {label: K.date(x.day, {day: 'numeric', month: 'short'}), value: x.weight_kg}; }), {height: 180}))));
            box.appendChild(K.table({rows: v.slice().reverse(), pageSize: 6, cols: [{key: 'day', label: 'Date', render: function (r) { return K.date(r.day); }}, {key: 'bp_sys', label: 'Blood pressure', render: function (r) { return r.bp_sys + '/' + r.bp_dia; }}, {key: 'pulse', label: 'Pulse'}, {key: 'temp_c', label: 'Temp C'}, {key: 'weight_kg', label: 'Weight kg'}]}));
          } else box.appendChild(h('p', {class: 'empty'}, 'No measurements yet'));
          return box; },
        bills: function () { return K.table({rows: p.invoices, pageSize: 8, empty: 'No invoices', cols: [{key: 'id', label: '#'}, {key: 'slot_time', label: 'Visit', render: function (r) { return when(r.slot_time); }}, {key: 'doctor', label: 'Doctor'}, {key: 'amount', label: 'Amount', render: function (r) { return K.money(r.amount, 'EGP'); }}, {key: 'status', label: 'Status', render: function (r) { return payBadge(r.status); }}]}); }
      };
      body.appendChild(views[tab]());
      root.appendChild(h('div', {class: 'grid cols-main'}, K.card(null, h('div', null, tabs, body)),
        h('div', {class: 'stack'}, K.card(null, h('div', {class: 'stack', style: {alignItems: 'center', textAlign: 'center'}}, K.avatar(p.name, 84), h('h3', null, p.name), h('div', {class: 'row'}, K.badge(p.visits + ' visits', 'info'), p.blood_type ? K.badge(p.blood_type, 'bad') : null),
          h('a', {class: 'btn ghost', href: 'tel:' + p.phone}, K.icon('phone', 16), p.phone))))));
    });
  }
  function noteModal(p) {
    var t = K.input({placeholder: 'Diagnosis and advice'}); var m = K.modal('Visit note for ' + p.name, K.field('Diagnosis', t), [K.btn('Cancel', 'ghost', function () { m.close(); }), K.btn('Save note', 'primary', function () {
      A('note', {patient_id: p.id, diagnosis: t.value}).then(function () { m.close(); K.toast('Note saved'); K.refresh(); }).catch(K.fail); })]);
  }
  function rxModal(p) {
    load('doctors').then(function (docs) {
      var d = K.select(docs.map(function (x) { return [x.id, x.name]; })), med = K.input({placeholder: 'Medicine'}), dose = K.input({placeholder: '500 mg twice daily'}), days = K.input({type: 'number', value: 5});
      var m = K.modal('New prescription', h('div', {class: 'stack'}, K.field('Doctor', d), K.field('Medicine', med), K.field('Dose', dose), K.field('Days', days)), [K.btn('Cancel', 'ghost', function () { m.close(); }), K.btn('Save', 'primary', function () {
        A('rx', {patient_id: p.id, doctor_id: +d.value, medication: med.value, dose: dose.value, days: days.value}).then(function () { m.close(); K.toast('Prescription saved'); K.refresh(); }).catch(K.fail); })]);
    });
  }
  function vitalsModal(p) {
    var f = {s: K.input({type: 'number', placeholder: '120'}), d: K.input({type: 'number', placeholder: '80'}), p: K.input({type: 'number', placeholder: '72'}), t: K.input({type: 'number', step: '0.1', placeholder: '36.8'}), w: K.input({type: 'number', step: '0.1', placeholder: '70'})};
    var m = K.modal('Vital signs', h('div', {class: 'form-grid'}, K.field('Systolic', f.s), K.field('Diastolic', f.d), K.field('Pulse', f.p), K.field('Temperature C', f.t), K.field('Weight kg', f.w)), [K.btn('Cancel', 'ghost', function () { m.close(); }), K.btn('Save', 'primary', function () {
      A('vitals', {patient_id: p.id, bp_sys: f.s.value, bp_dia: f.d.value, pulse: f.p.value, temp_c: f.t.value, weight_kg: f.w.value}).then(function () { m.close(); K.toast('Vital signs saved'); K.refresh(); }).catch(K.fail); })]);
  }

  /* -------------------------------------------------------------- billing */
  function pageBilling(root) {
    root.appendChild(title('Billing', 'Invoices are created automatically when a visit is booked'));
    var box = h('div'); root.appendChild(box); K.loading(box);
    load('invoices').then(function (rows) {
      K.clear(box);
      var sum = function (st) { return rows.filter(function (r) { return r.status === st; }).reduce(function (a, r) { return a + r.amount; }, 0); };
      box.appendChild(h('div', {class: 'grid cols-3', style: {marginBottom: '18px'}}, K.stat('wallet', 'Paid', K.money(sum('paid'), 'EGP'), null, '#16a34a'), K.stat('alert', 'Unpaid', K.money(sum('unpaid'), 'EGP'), null, '#f59e0b'), K.stat('file', 'Invoices', K.num(rows.length), null, '#0B5FA2')));
      var st = K.select(['all', 'unpaid', 'paid', 'void'], 'all'), tbl = h('div');
      function draw() {
        K.clear(tbl); tbl.appendChild(K.table({search: true, pageSize: 12, empty: 'No invoices', rows: rows.filter(function (r) { return st.value === 'all' || r.status === st.value; }), cols: [
          {key: 'id', label: '#'}, {key: 'patient', label: 'Patient', render: function (r) { return who(r.patient, null, 30); }}, {key: 'doctor', label: 'Doctor'},
          {key: 'slot_time', label: 'Visit', render: function (r) { return when(r.slot_time); }}, {key: 'amount', label: 'Amount', align: 'right', render: function (r) { return K.money(r.amount, 'EGP'); }},
          {key: 'status', label: 'Status', render: function (r) { return payBadge(r.status); }},
          {key: 'x', label: '', noSort: true, render: function (r) { return r.status === 'unpaid' ? K.btn('Take payment', 'soft sm', function () { payModal(r); }, 'wallet') : (r.method ? h('small', {class: 'muted'}, r.method) : null); }}]}));
      }
      st.addEventListener('change', draw);
      box.appendChild(K.card('Invoices', h('div', {class: 'stack'}, h('div', {style: {maxWidth: '200px'}}, K.field('Show', st)), tbl))); draw();
    });
  }
  function payModal(inv) {
    var m = K.select([['cash', 'Cash'], ['card', 'Card'], ['insurance', 'Insurance']]);
    var mod = K.modal('Take payment', h('div', {class: 'stack'}, h('p', null, inv.patient + ' - ' + K.money(inv.amount, 'EGP')), K.field('Payment method', m)), [K.btn('Cancel', 'ghost', function () { mod.close(); }), K.btn('Confirm payment', 'primary', function () {
      A('pay', {id: inv.id, method: m.value}).then(function () { mod.close(); K.toast('Payment recorded'); K.refresh(); }).catch(K.fail); }, 'check')]);
  }

  /* -------------------------------------------------------------- reports */
  function pageReports(root) {
    var days = state.days || 30, sel = K.select([[7, 'Last 7 days'], [14, 'Last 14 days'], [30, 'Last 30 days'], [90, 'Last 90 days']], days);
    sel.addEventListener('change', function () { state.days = +sel.value; K.refresh(); });
    root.appendChild(title('Reports', 'How the clinic is doing', [sel]));
    var box = h('div'); root.appendChild(box); K.loading(box);
    load('reports?days=' + days).then(function (r) {
      K.clear(box);
      var live = r.per_day.reduce(function (a, x) { return a + x.live; }, 0), canc = r.per_day.reduce(function (a, x) { return a + x.cancelled; }, 0);
      var paid = r.revenue.reduce(function (a, x) { return a + x.paid; }, 0), unpaid = r.revenue.reduce(function (a, x) { return a + x.unpaid; }, 0);
      box.appendChild(h('div', {class: 'grid cols-4', style: {marginBottom: '18px'}}, K.stat('calendar', 'Visits', K.num(live), null, '#0B5FA2'), K.stat('x', 'Cancellation rate', K.pct(canc, live + canc) + '%', null, '#B42318'),
        K.stat('wallet', 'Collected (EGP)', K.num(paid), null, '#16a34a'), K.stat('alert', 'Outstanding (EGP)', K.num(unpaid), null, '#f59e0b')));
      box.appendChild(h('div', {class: 'grid cols-2'}, K.card('Visits per day', K.bars(r.per_day.map(function (x) { return {label: K.date(x.day, {day: 'numeric'}), value: x.live}; }))),
        K.card('Revenue per day (EGP)', K.line(r.revenue.map(function (x) { return {label: K.date(x.day, {day: 'numeric'}), value: x.paid}; })))));
      box.appendChild(h('div', {style: {height: '18px'}}));
      var sp = r.specialties.map(function (x, i) { return {label: x.label, value: x.value, color: COLORS[i % COLORS.length]}; });
      var st = [{label: 'Finished', value: r.status.done, color: '#16a34a'}, {label: 'Still booked', value: r.status.booked, color: '#0B5FA2'}, {label: 'Cancelled', value: r.status.cancelled, color: '#B42318'}, {label: 'No-show', value: r.status.no_show || 0, color: '#f59e0b'}];
      box.appendChild(h('div', {class: 'grid cols-3'}, K.card('Visits by specialty', h('div', null, K.donut(sp), K.legend(sp))), K.card('Visit status', h('div', null, K.donut(st), K.legend(st))),
        K.card('Busiest doctors', h('div', {class: 'list'}, r.doctor_load.slice(0, 6).map(function (d) { var max = r.doctor_load[0].value || 1; return h('div', null, h('div', {class: 'row between'}, h('b', null, d.name), h('span', null, d.value)), h('div', {class: 'progress'}, h('i', {style: {width: (d.value / max * 100) + '%'}}))); })))));
    });
  }

  /* ------------------------------------------------------------- settings */
  function pageSettings(root) {
    root.appendChild(title('Settings', 'Language, appearance and shortcuts'));
    var mode = localStorage.getItem('app_theme') || 'system', sel = K.select([['system', 'Follow my device'], ['light', 'Light'], ['dark', 'Dark']], mode);
    sel.addEventListener('change', function () { K.theme(sel.value); });
    root.appendChild(h('div', {class: 'grid cols-2 one-col'}, K.card('Appearance', h('div', {class: 'stack'}, K.field('Theme', sel), K.field('Language', K.langPicker()))),
      K.card('Shortcuts', h('div', {class: 'list'}, h('div', {class: 'item'}, h('kbd', null, 'Ctrl K'), h('span', null, 'Search patients, doctors and pages')), h('div', {class: 'item'}, h('kbd', null, 'Esc'), h('span', null, 'Close any window')))),
      K.card('Business rules', h('ul', {class: 'muted'}, ['One doctor, one visit per slot (R1). In this demo that booking is held in your browser, so it stays taken for you on this device, and a second browser can still take the same time. The real system holds the slot on the server for everyone.', 'Visits only inside the doctor shift, 30 minutes each (R2, R5)', 'Cancel or move a visit at least 2 hours ahead (R3, R13)',
        'One visit per patient per day, at most 16 per doctor per day (R4, R6)', 'Phone numbers have 11 digits and are unique (R7)', 'Notes and prescriptions only after the visit has started (R8, R10)',
        'Invoices are paid once, by cash, card or insurance (R9)', 'Vital signs must be plausible (R11)', 'Only patients with a finished visit can review a doctor (R12)'].map(function (t) { return h('li', null, t); })))));
  }

  /* ----------------------------------------------------------------- boot */
  var PAGES = {dashboard: pageDashboard, appointments: pageAppointments, schedule: pageSchedule, doctors: pageDoctors, patients: pagePatients, billing: pageBilling, reports: pageReports, settings: pageSettings};
  function boot() {
    K.theme(); buildShell();
    document.addEventListener('click', function (e) {
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      var a = e.target && e.target.closest ? e.target.closest('a[href^="/"]') : null;
      if (!a || a.target) return;
      e.preventDefault(); go(a.getAttribute('href').replace(/^\/+/, ''));
    });
    K.router(PAGES, $('#main'), function (name) {
      K.$$('.nav a').forEach(function (a) { a.classList.toggle('on', a.getAttribute('data-page') === name); });
      var n = NAV.filter(function (x) { return x[0] === name; })[0]; $('#crumb').textContent = n ? n[2] : 'MediSlot';
      document.title = 'MediSlot - ' + (n ? n[2] : '');
    });
  }
  boot();
})();
