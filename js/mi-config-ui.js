/* UI for /modbus-config-generator: pick a register map (or paste your own CSV), pick registers, get
   Home Assistant YAML, a Python reader, or a virtual device. Uses window.MI from modbus-integrations.js. */
(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var params = new URLSearchParams(location.search);
  var ALPHA = params.get('alpha') === '1';
  var state = { model: null, regs: [], selected: {}, tab: 'ha', index: null, source: 'library' };

  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function key(r) { return r.table + ':' + r.address; }
  function say(msg, bad) { var m = $('cg-msg'); m.textContent = msg || ''; m.className = bad ? 'cg-msg bad' : 'cg-msg'; }

  function fetchJSON(url) {
    return fetch(url).then(function (r) { if (!r.ok) throw new Error('Could not load ' + url + ' (' + r.status + ')'); return r.json(); });
  }

  /* ---------- pickers ---------- */
  function fillMfrs() {
    var by = {};
    state.index.forEach(function (e) { (by[e.mfr] = by[e.mfr] || []).push(e); });
    state.byMfr = by;
    var sel = $('cg-mfr'); sel.innerHTML = '<option value="">Choose a manufacturer…</option>';
    Object.keys(by).sort(function (a, b) { return a.toLowerCase() < b.toLowerCase() ? -1 : 1; }).forEach(function (m) {
      var o = document.createElement('option'); o.value = m; o.textContent = m + ' (' + by[m].length + ')'; sel.appendChild(o);
    });
  }
  function fillModels(mfr) {
    var sel = $('cg-model'); sel.innerHTML = '<option value="">Choose a model…</option>';
    (state.byMfr[mfr] || []).forEach(function (e) {
      var o = document.createElement('option'); o.value = e.path; o.textContent = e.model; sel.appendChild(o);
    });
  }
  function loadModel(path) {
    say('Loading…');
    var mine = state.loadSeq = (state.loadSeq || 0) + 1;      // only the most recent pick may fill the page
    fetchJSON(path + '.json').then(function (m) {
      if (mine !== state.loadSeq) return;
      state.source = 'library'; setModel(m); say('');
      history.replaceState(null, '', '?m=' + encodeURIComponent(path.replace(/^modbus-register-maps\//, '')) + (ALPHA ? '&alpha=1' : ''));
    }).catch(function (e) { if (mine === state.loadSeq) say(e.message, true); });
  }
  function setModel(m) {
    state.loadSeq = (state.loadSeq || 0) + 1;                   // a CSV load also cancels any model still downloading
    $('cg-unit').value = 1; $('cg-port').value = 502; $('cg-baud').value = 9600; $('cg-parity').value = 'N';   // clear the previous device's settings
    state.model = m;
    state.regs = m.registers.slice();
    state.selected = {};
    var start = MI.starterRegisters(m);
    start.forEach(function (r) { state.selected[key(r)] = true; });
    var d = m.defaults || {};
    if (d.unit_id) $('cg-unit').value = d.unit_id;
    if (d.tcp_port) $('cg-port').value = d.tcp_port;
    if (d.baud) $('cg-baud').value = d.baud;
    if (d.parity) $('cg-parity').value = ({ Even: 'E', Odd: 'O', None: 'N' })[d.parity] || 'N';
    var tr = (m.transport || []);
    $('cg-transport').value = tr.indexOf('TCP') >= 0 || !tr.length ? 'tcp' : 'serial';
    $('cg-model-title').textContent = m.manufacturer + ' ' + m.model;
    $('cg-regs-wrap').hidden = false; $('cg-out-wrap').hidden = false;
    renderRegs(); toggleTransport(); render();
  }
  function fromCSV(text) {
    var r = MI.registersFromCSV(text);
    var box = $('cg-csv-errors'); box.innerHTML = '';
    if (r.errors.length) {
      var ul = document.createElement('ul');
      r.errors.slice(0, 20).forEach(function (e) { var li = document.createElement('li'); li.textContent = e; ul.appendChild(li); });
      if (r.errors.length > 20) { var li2 = document.createElement('li'); li2.textContent = '…and ' + (r.errors.length - 20) + ' more.'; ul.appendChild(li2); }
      box.appendChild(ul);
    }
    if (!r.registers.length) { say('No usable rows found.', true); return; }
    r.registers.forEach(function (x, i) { if (!x.name) x.name = 'Register ' + x.address; });
    var m = { manufacturer: 'My', model: 'device', manufacturer_slug: 'my', model_slug: 'device', transport: ['TCP', 'RTU'], defaults: {}, registers: r.registers, default_word_order: 'ABCD' };
    state.source = 'csv'; setModel(m);
    state.selected = {}; r.registers.forEach(function (x) { state.selected[key(x)] = true; });
    renderRegs(); render();
    say(r.registers.length + ' register' + (r.registers.length === 1 ? '' : 's') + ' loaded' + (r.errors.length ? ', ' + r.errors.length + ' row(s) skipped (see below).' : '.'));
  }

  /* ---------- register table ---------- */
  function renderRegs() {
    var body = $('cg-rows'), q = ($('cg-filter').value || '').toLowerCase(), n = 0, shown = 0;
    body.innerHTML = '';
    var frag = document.createDocumentFragment();
    state.regs.forEach(function (r, i) {
      var text = (r.name + ' ' + r.address + ' ' + r.table + ' ' + (r.units || '')).toLowerCase();
      if (q && text.indexOf(q) < 0) return;
      if (shown >= 600) { shown++; return; }
      shown++;
      var tr = document.createElement('tr');
      var td0 = document.createElement('td'), cb = document.createElement('input');
      cb.type = 'checkbox'; cb.checked = !!state.selected[key(r)]; cb.setAttribute('aria-label', 'Include ' + r.name);
      cb.addEventListener('change', function () { if (cb.checked) state.selected[key(r)] = true; else delete state.selected[key(r)]; updateCount(); render(); });
      td0.appendChild(cb); tr.appendChild(td0);
      [r.name, r.table.replace('_', ' '), String(r.address), r.data_type + (MI.regLen(r) > 1 && r.data_type !== 'STRING' ? ' ' + (r.word_order || '') : ''), r.units || '', r.access || 'R'].forEach(function (t) {
        var td = document.createElement('td'); td.textContent = t; tr.appendChild(td);
      });
      frag.appendChild(tr);
    });
    body.appendChild(frag);
    var more = $('cg-more'); more.hidden = shown <= 600; more.textContent = shown > 600 ? 'Showing the first 600 of ' + shown + ' matches. Narrow the search to see the rest.' : '';
    updateCount();
  }
  function updateCount() {
    var n = Object.keys(state.selected).length;
    $('cg-count').textContent = n + ' of ' + state.regs.length + ' registers selected';
  }
  function setSel(fn) {
    state.selected = {};
    state.regs.forEach(function (r) { if (fn(r)) state.selected[key(r)] = true; });
    renderRegs(); render();
  }
  function selectedRegs() { return state.regs.filter(function (r) { return state.selected[key(r)]; }); }

  /* ---------- options + output ---------- */
  function opts() {
    var n = function (id, dflt) { var v = parseInt($(id).value, 10); return isNaN(v) ? dflt : v; };
    var tr = $('cg-transport').value;
    return { transport: tr, host: $('cg-host').value.trim() || '192.168.1.50', port: n('cg-port', 502), unitId: n('cg-unit', 1),
      serialPort: $('cg-serial').value.trim() || 'COM3', baud: n('cg-baud', 9600), parity: $('cg-parity').value, stopBits: $('cg-parity').value === 'N' ? 2 : 1,
      scanInterval: n('cg-scan', 30), slaveKey: $('cg-slavekey').value, includeWrites: !!($('cg-writes') && $('cg-writes').checked) };
  }
  function toggleTransport() {
    var s = $('cg-transport').value === 'serial';
    $('cg-tcp').hidden = s; $('cg-ser').hidden = !s;
  }
  var NAMES = { ha: ['home-assistant-modbus.yaml', 'text/yaml'], py: ['read_device.py', 'text/x-python'], sim: ['virtual_device.py', 'text/x-python'], tg: ['telegraf-modbus.conf', 'text/plain'] };
  function render() {
    if (!state.model) return;
    var regs = selectedRegs(), o = opts(), res;
    if (state.tab === 'sim') { o.port = 5020; }
    if (!regs.length) { $('cg-out').value = 'Tick at least one register above.'; $('cg-notes').innerHTML = ''; return; }
    try {
      if (state.tab === 'ha') res = MI.toHomeAssistant(state.model, regs, o);
      else if (state.tab === 'py') res = MI.toPython(state.model, regs, o);
      else if (state.tab === 'sim') { o.host = '127.0.0.1'; res = MI.toVirtualDevice(state.model, regs, o); }
      else res = MI.toTelegraf(state.model, regs.map(function (r) { return Object.assign({}, r); }), o);
    } catch (e) { $('cg-out').value = ''; say('Could not generate: ' + e.message, true); return; }
    say('');
    $('cg-out').value = res.text;
    var notes = $('cg-notes'); notes.innerHTML = '';
    var list = (res.warnings || []).slice(0, 8).concat((res.skipped || []).map(function (s) { return s.reg.name + ': skipped, ' + s.why; }));
    if (state.tab === 'sim') list.unshift('Run it with: python virtual_device.py  (listens on port 5020; use --port 502 for the standard port). Standard library only.');
    if (state.tab === 'py') list.unshift('Needs: pip install pymodbus   Then: python read_device.py');
    if (state.tab === 'ha') list.unshift(o.includeWrites ? 'Add this to configuration.yaml and restart Home Assistant. Writable registers are INCLUDED: check every switch before you restart.' : 'Add this to configuration.yaml and restart Home Assistant. Read-only: writable registers are left out (listed in a comment at the end).');
    list.forEach(function (t) { var li = document.createElement('li'); li.textContent = t; notes.appendChild(li); });
    document.querySelectorAll('.cg-tab').forEach(function (b) { b.setAttribute('aria-selected', b.getAttribute('data-tab') === state.tab ? 'true' : 'false'); });
  }
  function download() {
    var nm = NAMES[state.tab], text = $('cg-out').value;
    var base = state.model ? (state.model.manufacturer_slug + '-' + state.model.model_slug) : 'modbus';
    var blob = new Blob([text], { type: nm[1] + ';charset=utf-8' }), a = document.createElement('a');
    a.href = URL.createObjectURL(blob); a.download = base + '-' + nm[0]; document.body.appendChild(a); a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 500);
  }
  function copy() {
    var t = $('cg-out'); t.select();
    var done = function () { $('cg-copy').textContent = 'Copied'; setTimeout(function () { $('cg-copy').textContent = 'Copy'; }, 1500); };
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(t.value).then(done, function () { document.execCommand('copy'); done(); });
    else { document.execCommand('copy'); done(); }
  }

  function init() {
    /* Shelved features (Python reader, virtual device, own CSV, Telegraf) stay in the code but are hidden unless ?alpha=1. */
    if (ALPHA) ['cg-tab-tg', 'cg-tab-py', 'cg-tab-sim', 'cg-seg'].forEach(function (id) { $(id).hidden = false; });
    $('cg-source-lib').addEventListener('click', function () { $('cg-lib').hidden = false; $('cg-csvbox').hidden = true; });
    $('cg-source-csv').addEventListener('click', function () { $('cg-lib').hidden = true; $('cg-csvbox').hidden = false; });
    $('cg-mfr').addEventListener('change', function () { fillModels(this.value); });
    $('cg-model').addEventListener('change', function () { if (this.value) loadModel(this.value); });
    $('cg-file').addEventListener('change', function () {
      var f = this.files[0]; if (!f) return;
      if (f.size > 5e6) { say('That file is over 5 MB; this tool expects a register table.', true); return; }
      var rd = new FileReader(); rd.onload = function () { $('cg-paste').value = rd.result; fromCSV(rd.result); }; rd.readAsText(f);
    });
    $('cg-load-paste').addEventListener('click', function () { fromCSV($('cg-paste').value); });
    $('cg-filter').addEventListener('input', renderRegs);
    $('cg-all').addEventListener('click', function () { setSel(function () { return true; }); });
    $('cg-none').addEventListener('click', function () { setSel(function () { return false; }); });
    $('cg-starter').addEventListener('click', function () { var s = {}; MI.starterRegisters(state.model).forEach(function (r) { s[key(r)] = 1; }); setSel(function (r) { return s[key(r)]; }); });
    $('cg-ro').addEventListener('click', function () { setSel(function (r) { return r.access !== 'W'; }); });
    ['cg-transport'].forEach(function (id) { $(id).addEventListener('change', function () { toggleTransport(); render(); }); });
    ['cg-host', 'cg-port', 'cg-unit', 'cg-serial', 'cg-baud', 'cg-parity', 'cg-scan', 'cg-slavekey', 'cg-writes'].forEach(function (id) { $(id).addEventListener('input', render); $(id).addEventListener('change', render); });
    document.querySelectorAll('.cg-tab').forEach(function (b) { b.addEventListener('click', function () { state.tab = b.getAttribute('data-tab'); render(); }); });
    $('cg-copy').addEventListener('click', copy);
    $('cg-download').addEventListener('click', download);
    fetchJSON('integration-index.json').then(function (idx) {
      state.index = idx; fillMfrs();
      var m = params.get('m');
      if (m) {
        var path = 'modbus-register-maps/' + m.replace(/^\/+/, '').replace(/\.json$/, '');
        if (!/^modbus-register-maps\/[a-z0-9-]+\/[a-z0-9-]+$/.test(path)) { say('That model link is not valid.', true); return; }
        var hit = idx.filter(function (e) { return e.path === path; })[0];
        if (!hit) { say('That model is not in the library.', true); return; }
        $('cg-mfr').value = hit.mfr; fillModels(hit.mfr); $('cg-model').value = hit.path; loadModel(hit.path);
      }
    }).catch(function (e) { say(e.message, true); });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
