/* UI for /sunspec-home-assistant-generator: build a SunSpec model chain (1, 101-103, 111-113, 120-124, 160, 201-204, 802),
   then write Home Assistant YAML with the scale factors applied. Uses window.MI and window.SUNSPEC_MODELS. */
(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var D = window.SUNSPEC_MODELS, MI = window.MI;
  /* The points most people want; their scale-factor registers are added automatically. */
  var KEY = {
    1: ['Mn', 'Md', 'SN', 'Vr'],
    101: ['A', 'PhVphA', 'W', 'Hz', 'VA', 'VAr', 'PF', 'WH', 'DCA', 'DCV', 'DCW', 'TmpCab', 'St', 'Evt1'],
    111: ['A', 'PhVphA', 'W', 'Hz', 'VA', 'VAr', 'PF', 'WH', 'DCA', 'DCV', 'DCW', 'TmpCab', 'St', 'Evt1'],
    120: ['DERTyp', 'WRtg', 'VARtg', 'WHRtg', 'AhrRtg', 'MaxChaRte', 'MaxDisChaRte'],
    121: ['WMax', 'VRef', 'VAMax'],
    122: ['PVConn', 'StorConn', 'ECPConn', 'ActWh', 'StActCtl', 'Tms'],
    123: ['Conn', 'WMaxLimPct', 'WMaxLim_Ena', 'OutPFSet', 'OutPFSet_Ena'],
    124: ['WChaMax', 'StorCtl_Mod', 'MinRsvPct', 'ChaState', 'InBatV', 'ChaSt', 'OutWRte', 'InWRte', 'ChaGriSet'],
    160: ['N', 'DCA', 'DCV', 'DCW', 'DCWH', 'DCSt', 'Tmp'],
    201: ['A', 'AphA', 'PhV', 'PhVphA', 'Hz', 'W', 'WphA', 'VA', 'VAR', 'PF', 'TotWhExp', 'TotWhImp'],
    802: ['SoC', 'SoH', 'DoD', 'NCyc', 'ChaSt', 'State', 'Typ', 'V', 'A', 'W', 'CellVMax', 'CellVMin', 'WHRtg', 'AHRtg']
  };
  [102, 103].forEach(function (i) { KEY[i] = KEY[101]; });
  [112, 113].forEach(function (i) { KEY[i] = KEY[111]; });
  [103, 113].forEach(function (i) { KEY[i] = KEY[i].concat(['AphB', 'AphC', 'PhVphB', 'PhVphC', 'PPVphAB', 'PPVphBC', 'PPVphCA']); });
  [202, 203, 204].forEach(function (i) { KEY[i] = KEY[201].concat(['AphB', 'AphC', 'PhVphB', 'PhVphC', 'WphB', 'WphC']); });
  var PRESETS = {
    inverter: [1, 103], inverter1: [1, 101], hybrid: [1, 103, 160, 124, 802], meter: [1, 203], fl: [1, 113]
  };
  var rows = [];
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function specL(id, reps) { return MI.sunspecBlockLength(D[id], reps) - 2; }
  function recalc() {
    if (!$('ss-auto').checked) return;
    var base = parseInt($('ss-base').value, 10); if (isNaN(base)) base = 40000;
    var next = base + 2;                                     /* "SunS" marker takes 2 registers */
    rows.forEach(function (r) { r.start = next; next = MI.sunspecNextStart(D, r); });
  }
  function renderRows() {
    recalc();
    var body = $('ss-rows'); body.innerHTML = '';
    rows.forEach(function (r, i) {
      var tr = document.createElement('tr');
      var opts = Object.keys(D).map(function (k) { return '<option value="' + k + '"' + (String(r.id) === k ? ' selected' : '') + '>' + k + ' ' + esc(D[k].label) + '</option>'; }).join('');
      tr.innerHTML = '<td><select aria-label="Model">' + opts + '</select></td>' +
        '<td><input type="number" min="0" max="65535" aria-label="Start address" value="' + r.start + '"' + ($('ss-auto').checked ? ' disabled' : '') + '></td>' +
        '<td><input type="number" min="0" max="65535" aria-label="Length L" value="' + (r.length === undefined ? specL(r.id, r.repeats) : r.length) + '"></td>' +
        '<td>' + (D[r.id].repeat ? '<input type="number" min="0" max="50" aria-label="Repeats" value="' + r.repeats + '">' : '&ndash;') + '</td>' +
        '<td><button type="button" class="alt" aria-label="Remove">&times;</button></td>';
      var f = tr.querySelectorAll('select,input,button');
      f[0].addEventListener('change', function () { r.id = Number(f[0].value); r.length = undefined; r.repeats = 1; renderRows(); render(); });
      f[1].addEventListener('change', function () { r.start = parseInt(f[1].value, 10); render(); });
      f[2].addEventListener('change', function () { var v = parseInt(f[2].value, 10); r.length = isNaN(v) ? undefined : v; renderRows(); render(); });
      var k = 3;
      if (D[r.id].repeat) { var ri = f[3]; ri.addEventListener('change', function () { r.repeats = parseInt(ri.value, 10) || 0; r.length = undefined; renderRows(); render(); }); k = 4; }
      f[k].addEventListener('click', function () { rows.splice(i, 1); renderRows(); render(); });
      body.appendChild(tr);
    });
  }
  function setPreset(name) {
    rows = PRESETS[name].map(function (id) { return { id: id, start: 0, repeats: id === 160 ? 2 : 1, length: id === 1 ? 65 : undefined }; });
    renderRows(); render();
  }
  function opts() {
    var n = function (id, d) { var v = parseInt($(id).value, 10); return isNaN(v) ? d : v; };
    return { transport: 'tcp', host: $('ss-host').value.trim() || '192.168.1.50', port: n('ss-port', 502), unitId: n('ss-unit', 1),
      scanInterval: n('ss-scan', 30), slaveKey: $('ss-slavekey').value, includeWrites: $('ss-writes').checked, hubName: 'sunspec' };
  }
  function render() {
    var out = $('ss-out'), notes = $('ss-notes'), err = $('ss-err');
    notes.innerHTML = ''; err.textContent = '';
    if (!rows.length) { out.value = 'Add at least one SunSpec model.'; return; }
    var c = MI.sunspecChain(D, rows, {});
    if (c.errors.length) { err.textContent = c.errors.join(' '); out.value = ''; return; }
    var all = $('ss-all').checked, regs = c.model.registers.filter(function (r) {
      if (all) return true;
      var m = r.name.match(/^(\d+)(?:#\d+)? ([^ ]+)/); if (!m) return false;
      return (KEY[m[1]] || []).indexOf(m[2]) >= 0;
    });
    var o = opts(), res = MI.toHomeAssistant(c.model, regs, o);
    out.value = res.text;
    var list = [o.includeWrites ? 'Writable registers are INCLUDED. Check every one before you restart Home Assistant.' : 'Read-only: writable control registers are left out and only listed at the end.',
      'Check the start addresses against your device first: read the model ID at each start address and L at the next one.'].concat(res.warnings);
    list.forEach(function (t) { var li = document.createElement('li'); li.textContent = t; notes.appendChild(li); });
  }
  function download() {
    var b = new Blob([$('ss-out').value], { type: 'text/yaml' }), a = document.createElement('a');
    a.href = URL.createObjectURL(b); a.download = 'sunspec-home-assistant.yaml'; document.body.appendChild(a); a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 500);
  }
  function init() {
    if (!D || !MI) return;
    document.querySelectorAll('[data-preset]').forEach(function (b) { b.addEventListener('click', function () { setPreset(b.getAttribute('data-preset')); }); });
    $('ss-add').addEventListener('click', function () { rows.push({ id: 103, start: 0, repeats: 1 }); renderRows(); render(); });
    $('ss-auto').addEventListener('change', function () { renderRows(); render(); });
    ['ss-base'].forEach(function (id) { $(id).addEventListener('input', function () { renderRows(); render(); }); });
    ['ss-host', 'ss-port', 'ss-unit', 'ss-scan', 'ss-slavekey', 'ss-writes', 'ss-all'].forEach(function (id) {
      $(id).addEventListener('input', render); $(id).addEventListener('change', render); });
    $('ss-copy').addEventListener('click', function () {
      var t = $('ss-out'); t.select();
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(t.value); else document.execCommand('copy');
    });
    $('ss-dl').addEventListener('click', download);
    setPreset('inverter');
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
