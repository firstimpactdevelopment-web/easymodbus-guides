/* Page logic for the four calculators: frame builder/decoder, poll time, read grouping, word-order finder.
   Every page includes this file; each section activates only if its container exists. Uses window.MI. */
(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  function clear(el) { while (el.firstChild) el.removeChild(el.firstChild); }
  function cell(tr, text, cls, tag) { var td = document.createElement(tag || 'td'); td.textContent = text; if (cls) td.className = cls; tr.appendChild(td); return td; }
  function table(head, rows) {
    var t = document.createElement('table'), tr = document.createElement('tr');
    head.forEach(function (h) { cell(tr, h, '', 'th'); }); t.appendChild(tr);
    rows.forEach(function (r) { var x = document.createElement('tr'); r.forEach(function (c) { cell(x, c); }); t.appendChild(x); });
    return t;
  }
  function fmt(n, d) { return (Math.round(n * Math.pow(10, d)) / Math.pow(10, d)).toString(); }
  function num(id, dflt) { var v = Number($(id).value); return $(id).value.trim() === '' || isNaN(v) ? dflt : v; }
  function copyBtn(btn, getText) {
    btn.addEventListener('click', function () {
      var t = getText(), done = function () { var o = btn.textContent; btn.textContent = 'Copied'; setTimeout(function () { btn.textContent = o; }, 1500); };
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(t).then(done, done); else done();
    });
  }

  /* ================= frame builder / decoder ================= */
  function frameTool() {
    var fcSel = $('fb-fc');
    function show() {
      var fc = Number(fcSel.value);
      $('fb-qty-row').hidden = !(fc <= 4);
      $('fb-val-row').hidden = !(fc === 5 || fc === 6);
      $('fb-vals-row').hidden = !(fc === 15 || fc === 16);
      $('fb-tid-row').hidden = $('fb-mode').value !== 'tcp';
      $('fb-val-hint').textContent = fc === 5 ? '1 = ON (FF 00), 0 = OFF (00 00)' : 'Decimal or 0x hex, 0-65535';
      $('fb-vals-hint').textContent = fc === 15 ? 'Coils, 0 or 1, separated by spaces or commas' : 'Register values, decimal or 0x hex, separated by spaces or commas';
    }
    function anyNum(s) { s = String(s).trim(); return /^0x/i.test(s) ? parseInt(s, 16) : Number(s); }
    function build() {
      var out = $('fb-out'), err = $('fb-err'); err.textContent = ''; clear(out);
      try {
        var fc = Number(fcSel.value), p = { fc: fc, address: anyNum($('fb-addr').value) };
        if (isNaN(p.address)) throw new Error('Address must be a number.');
        if (fc <= 4) { p.quantity = anyNum($('fb-qty').value); if (isNaN(p.quantity)) throw new Error('Quantity must be a number.'); }
        if (fc === 5) p.value = anyNum($('fb-val').value) ? 1 : 0;
        if (fc === 6) { p.value = anyNum($('fb-val').value); if (isNaN(p.value)) throw new Error('Value must be a number.'); }
        if (fc === 15 || fc === 16) {
          p.values = $('fb-vals').value.split(/[\s,;]+/).filter(Boolean).map(anyNum);
          if (p.values.some(isNaN)) throw new Error('Every value must be a number.');
          if (fc === 15 && p.values.some(function (v) { return v !== 0 && v !== 1; })) throw new Error('Coil values must be 0 or 1.');
        }
        var unit = anyNum($('fb-unit').value), mode = $('fb-mode').value, tid = anyNum($('fb-tid').value || '1');
        var pdu = MI.buildPDU(p), fr = MI.frame(unit, pdu, mode, tid);
        var hexOut = mode === 'ascii' ? String.fromCharCode.apply(null, fr).replace(/\r\n$/, '\\r\\n') : MI.toHex(fr);
        var big = document.createElement('code'); big.className = 'fb-hex'; big.textContent = hexOut; out.appendChild(big);
        var rows = [['Unit id', String(unit)], ['Function', fc + ' = ' + MI.FC_NAMES[fc]]];
        if (mode === 'rtu') rows.push(['CRC-16', MI.hex2(fr[fr.length - 2]) + ' ' + MI.hex2(fr[fr.length - 1]) + ' (low byte first)']);
        if (mode === 'ascii') rows.push(['Framing', '":" + hex pairs + LRC + CR LF']);
        if (mode === 'tcp') rows.push(['MBAP header', 'transaction ' + tid + ', protocol 0, length ' + (pdu.length + 1)]);
        rows.push(['PDU', MI.toHex(pdu)]);
        out.appendChild(table(['Part', 'Value'], rows));
        $('fb-copy').hidden = false; $('fb-copy').setAttribute('data-hex', hexOut);
      } catch (e) { err.textContent = e.message; $('fb-copy').hidden = true; }
    }
    function decode() {
      var out = $('fd-out'), err = $('fd-err'); err.textContent = ''; clear(out);
      var txt = $('fd-in').value;
      if (!txt.trim()) return;
      try {
        var bytes = /^\s*:/.test(txt) ? Array.from(txt.trim()).map(function (c) { return c.charCodeAt(0); }) : MI.parseHex(txt);
        var u = MI.unframe(bytes, $('fd-mode').value === 'auto' ? undefined : $('fd-mode').value);
        var d = MI.describePDU(u.pdu, $('fd-kind').value === 'auto' ? undefined : $('fd-kind').value);
        var rows = [['Framing', u.mode.toUpperCase()], ['Unit id', String(u.unit)]];
        if (u.tid !== undefined) rows.push(['Transaction id', String(u.tid)]);
        rows.push(['Function', (d.fc & 0x7f) + ' = ' + d.fcName + (d.fc & 0x80 ? ' (exception)' : '')], ['Looks like', d.kind]);
        d.fields.forEach(function (f) { rows.push(f); });
        out.appendChild(table(['Field', 'Value'], rows));
        var checks = document.createElement('ul'); checks.className = 'fd-checks';
        u.notes.forEach(function (n) { var p = document.createElement('p'); p.className = 'out-note'; p.textContent = n; out.appendChild(p); });
        u.checks.forEach(function (c) { var li = document.createElement('li'); li.textContent = (c.ok ? 'OK: ' : 'PROBLEM: ') + c.text; li.className = c.ok ? 'ok' : 'bad'; checks.appendChild(li); });
        out.appendChild(checks);
        if (d.values && d.values.words) {
          var w = d.values.words, rr = [];
          w.forEach(function (x, i) {
            rr.push([String(i), String(x), String(x > 32767 ? x - 65536 : x), '0x' + ('000' + x.toString(16).toUpperCase()).slice(-4)]);
          });
          var h = document.createElement('h3'); h.textContent = 'Register values'; out.appendChild(h);
          out.appendChild(table(['#', 'Unsigned', 'Signed', 'Hex'], rr));
          if (w.length >= 2) {
            var pr = [];
            for (var i = 0; i + 1 < w.length; i += 2) {
              pr.push(['#' + i + '-' + (i + 1), String(MI.decodeValue([w[i], w[i + 1]], 'FLOAT32', 'ABCD')), String(MI.decodeValue([w[i], w[i + 1]], 'FLOAT32', 'CDAB')),
                String(MI.decodeValue([w[i], w[i + 1]], 'UINT32', 'ABCD')), String(MI.decodeValue([w[i], w[i + 1]], 'UINT32', 'CDAB'))]);
            }
            var h2 = document.createElement('h3'); h2.textContent = 'Pairs read as 32-bit values'; out.appendChild(h2);
            out.appendChild(table(['Registers', 'Float ABCD', 'Float CDAB', 'UINT32 ABCD', 'UINT32 CDAB'], pr));
          }
        }
        if (d.values && d.values.bits) {
          var h3 = document.createElement('h3'); h3.textContent = 'Bits (first = lowest address)'; out.appendChild(h3);
          var p = document.createElement('p'); p.className = 'fd-bits'; p.textContent = d.values.bits.join(' '); out.appendChild(p);
        }
      } catch (e) { err.textContent = e.message; }
    }
    ['fb-fc', 'fb-mode'].forEach(function (id) { $(id).addEventListener('change', function () { show(); build(); }); });
    ['fb-unit', 'fb-addr', 'fb-qty', 'fb-val', 'fb-vals', 'fb-tid'].forEach(function (id) { $(id).addEventListener('input', build); });
    ['fd-in', 'fd-mode', 'fd-kind'].forEach(function (id) { $(id).addEventListener('input', decode); $(id).addEventListener('change', decode); });
    copyBtn($('fb-copy'), function () { return $('fb-copy').getAttribute('data-hex') || ''; });
    $('fd-use').addEventListener('click', function () { var h = $('fb-copy').getAttribute('data-hex'); if (h) { $('fd-in').value = h; decode(); } });
    show(); build();
  }

  /* ================= poll time ================= */
  function pollTool() {
    function run() {
      var err = $('pt-err'); err.textContent = ''; var out = $('pt-out'); clear(out);
      var o = { baud: num('pt-baud', 9600), parity: $('pt-parity').value, stopBits: num('pt-stop', 1), devices: num('pt-dev', 1),
        requestsPerDevice: num('pt-req', 1), registersPerRequest: num('pt-qty', 10), turnaroundMs: num('pt-turn', 10), fc: num('pt-fc', 3) };
      if (!(o.baud >= 50) || !(o.devices >= 1) || !(o.requestsPerDevice >= 1) || !(o.registersPerRequest >= 1)) { err.textContent = 'Baud rate (at least 50), devices, requests and registers must all be at least 1.'; return; }
      if ([o.devices, o.requestsPerDevice, o.registersPerRequest].some(function (x) { return x !== Math.floor(x); })) { err.textContent = 'Devices, requests and registers must be whole numbers.'; return; }
      if (!(o.turnaroundMs >= 0)) { err.textContent = 'Turnaround cannot be negative.'; return; }
      var max = (o.fc === 1 || o.fc === 2) ? 2000 : 125;
      if (o.registersPerRequest > max) { err.textContent = 'A single read can return at most ' + max + ' ' + (max === 125 ? 'registers' : 'coils') + '.'; return; }
      if (o.devices > 247) { err.textContent = 'Modbus allows at most 247 devices on a bus.'; return; }
      var p = MI.pollTime(o);
      var big = document.createElement('p'); big.className = 'pt-big';
      big.textContent = 'One full poll of every device takes about ' + fmt(p.cycleMs, 1) + ' ms (' + fmt(p.cycleMs / 1000, 2) + ' s). Fastest scan rate: ' + fmt(1000 / p.cycleMs, 2) + ' times per second.';
      out.appendChild(big);
      out.appendChild(table(['Item', 'Value'], [
        ['Bits per character', String(p.bitsPerChar) + ' (start + ' + 8 + ' data + parity + stop)'],
        ['One character', fmt(p.charMs, 3) + ' ms'],
        ['Silent gap between frames (3.5 characters, 1.75 ms above 19200 baud)', fmt(p.t35Ms, 3) + ' ms'],
        ['Request frame', p.requestBytes + ' bytes = ' + fmt(p.requestMs, 2) + ' ms'],
        ['Response frame', p.responseBytes + ' bytes = ' + fmt(p.responseMs, 2) + ' ms'],
        ['Device turnaround (your figure)', fmt(o.turnaroundMs, 1) + ' ms'],
        ['One request, start to start', fmt(p.perRequestMs, 2) + ' ms'],
        ['One device (' + o.requestsPerDevice + ' requests)', fmt(p.perDeviceMs, 1) + ' ms'],
        ['Registers per second', fmt(p.registersPerSecond, 0)],
        ['Share of the time the wire carries data', fmt(p.efficiency * 100, 0) + '%']
      ]));
      var tip = document.createElement('p'); tip.className = 'out-note';
      tip.textContent = 'Turnaround is how long the device takes to answer; check its manual, 5-50 ms is common. Timeouts and retries on a missing device are not included, and each dead device adds one full timeout per poll.';
      out.appendChild(tip);
    }
    ['pt-baud', 'pt-parity', 'pt-stop', 'pt-dev', 'pt-req', 'pt-qty', 'pt-turn', 'pt-fc'].forEach(function (id) { $(id).addEventListener('input', run); $(id).addEventListener('change', run); });
    $('pt-parity').addEventListener('change', function () { $('pt-stop').value = this.value === 'N' ? 2 : 1; run(); });
    run();
  }

  /* ================= read grouping ================= */
  var TYPE_LEN = { uint16: 1, int16: 1, bool: 1, bit: 1, uint32: 2, int32: 2, float32: 2, float: 2, uint64: 4, int64: 4, float64: 4, double: 4 };
  var TABLE_LABEL = { holding_register: 'Holding registers (FC03)', input_register: 'Input registers (FC04)', coil: 'Coils (FC01)', discrete_input: 'Discrete inputs (FC02)' };
  var TABLE_MAX = { holding_register: 125, input_register: 125, coil: 2000, discrete_input: 2000 };
  function parseAddr(tok, fmt, defTable) {
    if (!/^\d+$/.test(tok)) throw new Error('"' + tok + '" is not a whole number.');
    var n = Number(tok);
    if (fmt === 'modicon') {
      var len = tok.length, mod = len === 6 ? 100000 : (len === 5 ? 10000 : 0);
      if (!mod) throw new Error('"' + tok + '": Modicon numbers have 5 or 6 digits (e.g. 40001 or 400001).');
      var t = { 0: 'coil', 1: 'discrete_input', 3: 'input_register', 4: 'holding_register' }[Math.floor(n / mod)];
      if (!t) throw new Error('"' + tok + '": the first digit must be 0, 1, 3 or 4.');
      var off = (n % mod) - 1;
      if (off < 0 || off > 65535) throw new Error('"' + tok + '" is out of range.');
      return { table: t, address: off };
    }
    var a = fmt === '1based' ? n - 1 : n;
    if (a < 0 || a > 65535) throw new Error('"' + tok + '" is out of range (0-65535 on the wire).');
    return { table: defTable, address: a };
  }
  function groupTool() {
    function run() {
      var err = $('rg-err'); err.textContent = ''; var out = $('rg-out'); clear(out);
      var lines = $('rg-in').value.split(/\r?\n/), items = [], addrStyle = $('rg-fmt').value, def = $('rg-table').value, bad = [];
      lines.forEach(function (ln, i) {
        ln = ln.replace(/#.*$/, '').trim(); if (!ln) return;
        var toks = ln.split(/[\s,;]+/).filter(Boolean);
        try {
          var a = parseAddr(toks[0], addrStyle, def), len = 1;
          if (toks[1] !== undefined) {
            var t = toks[1].toLowerCase();
            if (/^\d+$/.test(t)) len = Number(t); else if (TYPE_LEN[t]) len = TYPE_LEN[t]; else throw new Error('"' + toks[1] + '" is not a length or a data type.');
          }
          if (len < 1 || len > TABLE_MAX[a.table]) throw new Error('length must be 1-' + TABLE_MAX[a.table] + ' for this table.');
          a.length = len; items.push(a);
        } catch (e) { bad.push('Line ' + (i + 1) + ': ' + e.message); }
      });
      if (bad.length) err.textContent = bad.slice(0, 6).join('  ') + (bad.length > 6 ? '  (+' + (bad.length - 6) + ' more)' : '');
      if (!items.length) return;
      var baud = num('rg-baud', 9600), turn = num('rg-turn', 10), manualGap = $('rg-gap').value.trim();
      var perReg = 2 * 10 * 1000 / baud;   // ms per register on the wire (2 bytes x 10 bits), 8N1 reference
      var base = MI.pollTime({ baud: baud, devices: 1, requestsPerDevice: 1, registersPerRequest: 1, turnaroundMs: turn }).perRequestMs;
      if (!(baud >= 50)) { err.textContent = 'Baud rate must be at least 50.'; return; }
      if (!(turn >= 0)) { err.textContent = 'Turnaround cannot be negative.'; return; }
      var autoGap = Math.max(0, Math.floor(base / perReg)), autoBitGap = Math.max(0, Math.floor(base / (perReg / 16)));   // a coil costs 1/16 of a register on the wire
      var gap = manualGap === '' ? autoGap : Math.max(0, Number(manualGap)), gapsUsed = {};
      if (isNaN(gap)) { err.textContent = 'The largest gap must be a number.'; return; }
      var maxOverride = num('rg-max', 0), tables = {};
      items.forEach(function (x) { (tables[x.table] = tables[x.table] || []).push(x); });
      var totalReq = 0, totalMs = 0, naiveReq = 0, naiveMs = 0, rows = [], csv = ['table,start,quantity'];
      Object.keys(tables).forEach(function (t) {
        var max = maxOverride > 0 ? Math.min(maxOverride, TABLE_MAX[t]) : TABLE_MAX[t];
        var uniq = {}; tables[t].forEach(function (x) { uniq[x.address + ':' + x.length] = x; });
        var list = Object.keys(uniq).map(function (k) { return uniq[k]; });
        var g, bitT = (t === 'coil' || t === 'discrete_input'), tgap = manualGap === '' ? (bitT ? autoBitGap : autoGap) : gap;
        gapsUsed[t] = tgap;
        try { g = MI.groupReads(list, max, tgap); } catch (e) { err.textContent = e.message; g = null; }
        if (!g) return;
        g.forEach(function (r) {
          var ms = MI.pollTime({ baud: baud, devices: 1, requestsPerDevice: 1, registersPerRequest: r.count, turnaroundMs: turn, fc: bitT ? 1 : 3 }).perRequestMs;
          totalReq++; totalMs += ms;
          rows.push([TABLE_LABEL[t], String(r.start), String(r.count), String(r.items), String(r.wasted), fmt(ms, 1) + ' ms']);
          csv.push(t + ',' + r.start + ',' + r.count);
        });
        list.forEach(function (x) { naiveReq++; naiveMs += MI.pollTime({ baud: baud, devices: 1, requestsPerDevice: 1, registersPerRequest: x.length, turnaroundMs: turn, fc: bitT ? 1 : 3 }).perRequestMs; });
      });
      if (!rows.length) return;
      var p = document.createElement('p'); p.className = 'pt-big';
      p.textContent = naiveReq + ' separate reads become ' + totalReq + ' request' + (totalReq === 1 ? '' : 's') + ': about ' + fmt(totalMs, 0) + ' ms per pass instead of ' + fmt(naiveMs, 0) + ' ms (' + (naiveMs > 0 ? fmt((1 - totalMs / naiveMs) * 100, 0) : 0) + '% faster, at ' + baud + ' baud 8N1).';
      out.appendChild(p);
      out.appendChild(table(['Table', 'Start (0-based)', 'Quantity', 'Items inside', 'Unwanted read through', 'Est. time'], rows));
      var note = document.createElement('p'); note.className = 'out-note';
      var gtxt = Object.keys(gapsUsed).map(function (t) { var u = (t === 'coil' || t === 'discrete_input') ? 'bit' : 'register'; return TABLE_LABEL[t].split(' (')[0] + ': ' + gapsUsed[t] + ' ' + u + (gapsUsed[t] === 1 ? '' : 's'); }).join('; ');
      note.textContent = 'Largest gap read through: ' + gtxt + (manualGap === '' ? ' (worked out from the baud rate: reading unwanted data costs less than starting another request).' : ' (your figure).') + ' Some devices answer exception 2 if a read crosses an unmapped address; if yours does, set the gap to 0.';
      out.appendChild(note);
      var b = document.createElement('button'); b.type = 'button'; b.textContent = 'Copy as CSV';
      copyBtn(b, function () { return csv.join('\n') + '\n'; }); out.appendChild(b);
    }
    ['rg-in', 'rg-fmt', 'rg-table', 'rg-baud', 'rg-turn', 'rg-gap', 'rg-max'].forEach(function (id) { $(id).addEventListener('input', run); $(id).addEventListener('change', run); });
    run();
  }

  /* ================= word-order finder ================= */
  function findTool() {
    function parseWord(s) {
      s = s.trim(); if (s === '') return null;
      var v = /^0x/i.test(s) ? parseInt(s, 16) : (/^-?\d+$/.test(s) ? parseInt(s, 10) : NaN);
      if (isNaN(v)) throw new Error('"' + s + '" is not a number.');
      if (v < -32768 || v > 65535) throw new Error('"' + s + '" does not fit in a 16-bit register.');
      return v & 0xffff;
    }
    function run() {
      var err = $('wf-err'); err.textContent = ''; var out = $('wf-out'); clear(out);
      try {
        var words = $('wf-regs').value.split(/[\s,;]+/).filter(Boolean).map(parseWord).filter(function (x) { return x !== null; });
        if (!words.length) return;
        if (words.length > 4) throw new Error('Enter at most four registers.');
        var raw = $('wf-exp').value.trim();
        if (raw === '') { err.textContent = 'Now enter the value you expect (what the device display shows).'; return; }
        var exp = Number(raw);
        if (isNaN(exp)) throw new Error('The expected value must be a number.');
        var tol = Math.max(0, num('wf-tol', 1)) / 100;
        var res = MI.findInterpretation(words, exp, tol);
        if (!res.length) {
          var p0 = document.createElement('p'); p0.textContent = 'No reading of these registers lands within ' + fmt(tol * 100, 3) + '% of ' + exp + '. Check the expected value, widen the tolerance, or include the neighbouring register.';
          out.appendChild(p0); return;
        }
        var rows = res.slice(0, 15).map(function (r) {
          return [r.label, r.scale === 1 ? 'none' : 'x ' + r.scale, fmt(r.value, 6), fmt(r.error * 100, 4) + '%'];
        });
        var best = document.createElement('p'); best.className = 'pt-big';
        var b = res[0]; best.textContent = 'Best match: ' + b.label + (b.scale === 1 ? '' : ', scale x ' + b.scale) + ' = ' + fmt(b.value, 6) + '.';
        out.appendChild(best);
        out.appendChild(table(['Reading', 'Scale', 'Value', 'Off by'], rows));
        var n = document.createElement('p'); n.className = 'out-note';
        n.textContent = 'Several readings can land near the same number by chance, especially with a loose tolerance or a small value. Read the same register at a second, different value and use the reading that matches both times.';
        out.appendChild(n);
      } catch (e) { err.textContent = e.message; }
    }
    ['wf-regs', 'wf-exp', 'wf-tol'].forEach(function (id) { $(id).addEventListener('input', run); });
    run();
  }

  /* ================= slope and intercept (sensor calibration) ================= */
  function slopeTool() {
    function run() {
      var err = $('si-err'), out = $('si-out'); err.textContent = ''; clear(out);
      var ids = ['si-x1', 'si-y1', 'si-x2', 'si-y2'], v = ids.map(function (id) { return $(id).value.trim() === '' ? NaN : Number($(id).value); });
      if (v.every(isNaN)) return;
      try {
        var r = MI.slopeIntercept(v[0], v[1], v[2], v[3]);
        var big = document.createElement('p'); big.className = 'pt-big';
        big.textContent = 'Slope (scale) = ' + fmt(r.slope, 8) + '    Intercept (offset) = ' + fmt(r.intercept, 8);
        out.appendChild(big);
        var f = document.createElement('p'); f.textContent = 'Real value = raw reading × ' + fmt(r.slope, 8) + (r.intercept < 0 ? ' − ' : ' + ') + fmt(Math.abs(r.intercept), 8);
        out.appendChild(f);
        var raw = $('si-test').value.trim();
        if (raw !== '' && !isNaN(Number(raw))) { var t = document.createElement('p'); t.textContent = 'A raw reading of ' + raw + ' means ' + fmt(Number(raw) * r.slope + r.intercept, 6) + '.'; out.appendChild(t); }
        var n = document.createElement('p'); n.className = 'out-note';
        n.textContent = 'In Home Assistant, scale is the slope and offset is the intercept. For better accuracy, use two points far apart.';
        out.appendChild(n);
      } catch (e) { err.textContent = e.message; }
    }
    ['si-x1', 'si-y1', 'si-x2', 'si-y2', 'si-test'].forEach(function (id) { $(id).addEventListener('input', run); });
    run();
  }

  function boot() {
    if ($('si-x1')) slopeTool();
    if ($('fb-fc')) frameTool();
    if ($('pt-baud')) pollTool();
    if ($('rg-in')) groupTool();
    if ($('wf-regs')) findTool();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
})();
