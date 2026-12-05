/* UI for /sunspec-register-dump-reader: paste registers read from a SunSpec device, find the "SunS" marker, list the
   models in the chain and decode every point with its scale factor. Uses window.MI and window.SUNSPEC_MODELS.
   Nothing leaves the browser. */
(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var D = window.SUNSPEC_MODELS, MI = window.MI;
  var last = null;
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function fmt(v) {
    if (v === null || v === undefined) return '';
    if (typeof v === 'number') return Math.abs(v) >= 1e15 ? v.toExponential(6) : String(Number(v.toPrecision(12)));
    return String(v);
  }
  function hex(raw) { return (raw || []).map(function (x) { return ('000' + x.toString(16).toUpperCase()).slice(-4); }).join(' '); }
  /* Addresses typed in the paste: wire (0-based) or 1-based references (modpoll, mbpoll). */
  function shiftWords(words, by) {
    if (!by) return words;
    var o = {};
    Object.keys(words).forEach(function (k) { o[Number(k) + by] = words[k]; });
    return o;
  }
  function decode() {
    var p = MI.parseRegisterDump($('sd-in').value, parseInt($('sd-first').value, 10), $('sd-hex').checked);
    var mode = $('sd-addr').value, words = p.words, note = '';
    var baseTxt = $('sd-base').value.trim(), base = baseTxt === '' ? null : parseInt(baseTxt, 10);
    var res;
    if (mode === 'one') res = MI.sunspecDecode(D, shiftWords(words, -1), base === null ? null : base - 1);
    else {
      res = MI.sunspecDecode(D, words, base);
      if (mode === 'auto' && res.base !== null && [1, 40001, 50001].indexOf(res.base) >= 0) {
        var alt = MI.sunspecDecode(D, shiftWords(words, -1), null);
        if (alt.base !== null && alt.base % 10000 === 0) { res = alt; note = 'The "SunS" marker sits at ' + (alt.base + 1) + ' in your paste, so the numbers look like 1-based references (modpoll and mbpoll print those). Addresses below are 0-based wire addresses, the ones Home Assistant wants. Change "Addresses in my paste" if that is wrong.'; }
      }
    }
    return { parse: p, res: res, note: note };
  }
  function render() {
    var out = $('sd-out'), msg = $('sd-msg');
    out.innerHTML = ''; msg.innerHTML = '';
    $('sd-gen').hidden = true; $('sd-csv').hidden = true;
    last = null;
    if (!$('sd-in').value.trim()) { msg.innerHTML = '<li>Paste registers above, or load the example.</li>'; return; }
    var d = decode(), res = d.res, notes = [];
    d.parse.errors.forEach(function (e) { notes.push(e); });
    if (d.note) notes.push(d.note);
    res.errors.forEach(function (e) { notes.push(e); });
    notes.unshift('Read ' + d.parse.count + ' register' + (d.parse.count === 1 ? '' : 's') + '.' + (res.base !== null ? ' "SunS" marker at wire address ' + res.base + ' (documented as ' + (res.base + 1) + ').' : ''));
    notes.forEach(function (t) { var li = document.createElement('li'); li.textContent = t; msg.appendChild(li); });
    if (!res.models.length) return;
    last = res;
    var sum = '<h2>Models found</h2><div class="scroll"><table><thead><tr><th>Model</th><th>Name</th><th>Start (wire)</th><th>L</th><th>Groups</th></tr></thead><tbody>';
    res.models.forEach(function (m) {
      var g = [];
      if (m.repeats) g.push(m.repeats + ' repeat' + (m.repeats === 1 ? '' : 's'));
      Object.keys(m.counts).forEach(function (k) { g.push(k + ' = ' + m.counts[k]); });
      sum += '<tr><td>' + (m.known ? '<a href="sunspec/model-' + m.id + '">' + m.id + '</a>' : m.id) + '</td><td>' + esc(m.label) + '</td><td>' + m.start + '</td><td>' + m.L + '</td><td>' + esc(g.join(', ')) + '</td></tr>';
    });
    sum += '</tbody></table></div>';
    var html = sum;
    res.models.forEach(function (m) {
      if (!m.known) { html += '<h3>Model ' + m.id + '</h3><p class="hint">Not an official SunSpec model (vendor models 64000 and up are often private). It is skipped; the chain continues after its ' + m.L + ' registers.</p>'; return; }
      html += '<h3><a href="sunspec/model-' + m.id + '">Model ' + m.id + '</a>: ' + esc(m.label) + ' <span class="hint">(start ' + m.start + ')</span></h3>';
      html += '<div class="scroll"><table class="sd-t"><thead><tr><th>Point</th><th>Value</th><th>Units</th><th>Raw (hex)</th><th>Address</th></tr></thead><tbody>';
      m.points.forEach(function (pt) {
        var val;
        if (pt.missing) val = '<em>not in your paste</em>';
        else if (pt.ni) val = '<em>not implemented</em>';
        else if (pt.sfMissing) val = '<em>scale factor not implemented</em>';
        else val = esc(fmt(pt.value)) + (pt.text ? ' <span class="hint">(' + esc(pt.text) + ')</span>' : '');
        html += '<tr><td title="' + esc(pt.label || '') + '">' + esc(pt.name) + (pt.label ? '<br><span class="hint">' + esc(pt.label) + '</span>' : '') + '</td><td>' + val + '</td><td>' + esc(pt.units || '') + '</td><td><code>' + hex(pt.raw) + '</code></td><td>' + pt.address + '</td></tr>';
      });
      html += '</tbody></table></div>';
    });
    out.innerHTML = html;
    var chain = res.models.filter(function (m) { return m.known; }).map(function (m) {
      var b = { id: m.id, start: m.start, length: m.L };
      if (m.repeats) b.repeats = m.repeats;
      if (Object.keys(m.counts).length) b.counts = m.counts;
      return b;
    });
    if (chain.length) {
      var a = $('sd-gen');
      a.href = 'sunspec-home-assistant-generator?chain=' + encodeURIComponent(JSON.stringify(chain));
      a.hidden = false;
    }
    $('sd-csv').hidden = false;
  }
  function csv() {
    if (!last) return;
    var rows = [['model', 'model_start', 'point', 'label', 'value', 'text', 'units', 'raw_hex', 'address', 'status']];
    last.models.forEach(function (m) {
      m.points.forEach(function (pt) {
        rows.push([m.id, m.start, pt.name, pt.label || '', pt.missing || pt.ni || pt.sfMissing ? '' : fmt(pt.value), pt.text || '', pt.units || '', hex(pt.raw), pt.address,
          pt.missing ? 'not in paste' : pt.ni ? 'not implemented' : pt.sfMissing ? 'scale factor not implemented' : 'ok']);
      });
    });
    var txt = rows.map(function (r) { return r.map(function (c) { c = String(c); return /[",\n]/.test(c) ? '"' + c.replace(/"/g, '""') + '"' : c; }).join(','); }).join('\r\n');
    var b = new Blob([txt], { type: 'text/csv' }), a = document.createElement('a');
    a.href = URL.createObjectURL(b); a.download = 'sunspec-decoded.csv'; document.body.appendChild(a); a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 500);
  }
  /* A made-up three-phase inverter (Common model with L = 66, model 103, end marker), printed the way modpoll does. */
  function example() {
    var w = {}, a = 40000;
    w[a] = 0x5375; w[a + 1] = 0x6E53;
    function put(id, start, vals, strs) {
      var def = D[String(id)], lay = MI.sunspecLayout(def, 0, {}), L = MI.sunspecBlockLength(def, 0, {}) - 2;
      lay.forEach(function (e) { for (var i = 0; i < e.p[2]; i++) w[start + e.off + i] = /^(int16|sunssf)$/.test(e.p[1]) ? 0x8000 : /^(acc|string|pad)/.test(e.p[1]) ? 0 : 0xFFFF; });
      w[start] = id; w[start + 1] = L;
      lay.forEach(function (e) {
        var n = e.p[0];
        if (strs && strs[n] !== undefined) {
          var s = strs[n];
          for (var i = 0; i < e.p[2]; i++) w[start + e.off + i] = ((s.charCodeAt(2 * i) || 0) << 8) | (s.charCodeAt(2 * i + 1) || 0);
        } else if (vals[n] !== undefined) {
          var v = vals[n];
          if (e.p[2] === 2) { v = v < 0 ? v + 0x100000000 : v; w[start + e.off] = Math.floor(v / 65536); w[start + e.off + 1] = v % 65536; }
          else w[start + e.off] = v < 0 ? v + 0x10000 : v;
        }
      });
      return start + 2 + L;
    }
    var n = put(1, a + 2, { DA: 1 }, { Mn: 'Example Solar', Md: 'Demo 10kW', Vr: '1.2.3', SN: 'EX12345' });
    n = put(103, n, { A: 1452, AphA: 484, AphB: 485, AphC: 483, A_SF: -2, PPVphAB: 4005, PPVphBC: 4011, PPVphCA: 3998, PhVphA: 2311, PhVphB: 2315, PhVphC: 2309, V_SF: -1,
      W: 9874, W_SF: 0, Hz: 5001, Hz_SF: -2, VA: 9921, VA_SF: 0, VAr: -310, VAr_SF: 0, PF: 995, PF_SF: -1, WH: 12345678, WH_SF: 0,
      DCA: 2563, DCA_SF: -2, DCV: 6420, DCV_SF: -1, DCW: 10120, DCW_SF: 0, TmpCab: 412, Tmp_SF: -1, St: 4, StVnd: 0, Evt1: 0 }, {});
    w[n] = 0xFFFF; w[n + 1] = 0;
    var lines = [];
    Object.keys(w).map(Number).sort(function (x, y) { return x - y; }).forEach(function (k) { lines.push('[' + (k + 1) + ']: ' + (w[k] >= 0x8000 ? w[k] - 0x10000 : w[k])); });
    $('sd-in').value = lines.join('\n');
    $('sd-addr').value = 'auto';
    render();
  }
  function init() {
    if (!D || !MI) return;
    ['sd-in', 'sd-first', 'sd-base'].forEach(function (id) { $(id).addEventListener('input', render); });
    ['sd-hex', 'sd-addr'].forEach(function (id) { $(id).addEventListener('change', render); });
    $('sd-example').addEventListener('click', example);
    $('sd-clear').addEventListener('click', function () { $('sd-in').value = ''; render(); });
    $('sd-csv').addEventListener('click', csv);
    render();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
