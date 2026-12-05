/* Easy Modbus integration tools: one shared core used by every generator and calculator page.
   Runs in the browser (window.MI) and in Node (module.exports) so the same code is unit-tested.
   Nothing here touches the network; pages fetch the register-map JSON themselves. */
(function (root) {
  'use strict';

  /* ---------- register helpers ---------- */
  var SIZE = { INT16: 1, UINT16: 1, BITMAP16: 1, INT32: 2, UINT32: 2, FLOAT32: 2, INT64: 4, UINT64: 4, FLOAT64: 4 };

  function regLen(r) {
    if (r.data_type === 'BIT') return 1;
    if (r.data_type === 'STRING') return r.length || 1;
    return r.length || SIZE[r.data_type] || 1;
  }
  function isBitTable(t) { return t === 'coil' || t === 'discrete_input'; }
  function isWritable(r) { return r.access === 'RW' || r.access === 'W'; }

  /* Word/byte order. ABCD = high word first. CDAB = words reversed. BADC = bytes swapped in each
     word. DCBA = both. Same rule for 32- and 64-bit values (all words reversed for the C... orders). */
  function flags(order) {
    return { rev: order === 'CDAB' || order === 'DCBA', bsw: order === 'BADC' || order === 'DCBA' };
  }
  function wordsToBytes(words, order) {
    var f = flags(order), w = words.slice(), b = [];
    if (f.rev) w.reverse();
    w.forEach(function (x) {
      var hi = (x >> 8) & 255, lo = x & 255;
      if (f.bsw) b.push(lo, hi); else b.push(hi, lo);
    });
    return b;
  }
  function bytesToWords(bytes, order) {
    var f = flags(order), w = [];
    for (var i = 0; i < bytes.length; i += 2) {
      var hi = bytes[i], lo = bytes[i + 1];
      w.push(f.bsw ? ((lo << 8) | hi) : ((hi << 8) | lo));
    }
    if (f.rev) w.reverse();
    return w;
  }
  function viewOf(bytes) {
    var buf = new ArrayBuffer(bytes.length), v = new DataView(buf);
    for (var i = 0; i < bytes.length; i++) v.setUint8(i, bytes[i]);
    return v;
  }
  /* words: array of 16-bit register values. Returns a Number (or string for STRING). */
  function decodeValue(words, type, order) {
    var v;
    if (type === 'STRING') {
      var s = '';
      words.forEach(function (x) { s += String.fromCharCode((x >> 8) & 255, x & 255); });
      return s.replace(/\0+$/, '').replace(/\s+$/, '');
    }
    if (type === 'UINT16' || type === 'BITMAP16') return words[0] & 0xffff;
    if (type === 'INT16') { var x = words[0] & 0xffff; return x > 32767 ? x - 65536 : x; }
    v = viewOf(wordsToBytes(words, order || 'ABCD'));
    switch (type) {
      case 'UINT32': return v.getUint32(0);
      case 'INT32': return v.getInt32(0);
      case 'FLOAT32': return v.getFloat32(0);
      case 'FLOAT64': return v.getFloat64(0);
      case 'UINT64': return Number(v.getBigUint64(0));
      case 'INT64': return Number(v.getBigInt64(0));
    }
    throw new Error('Unknown data type ' + type);
  }
  /* Inverse of decodeValue for numbers: returns an array of 16-bit words. */
  function encodeValue(val, type, order, length) {
    if (type === 'STRING') {
      var n = length || Math.ceil(String(val).length / 2), out = [], s = String(val);
      for (var i = 0; i < n; i++) out.push(((s.charCodeAt(2 * i) || 0) << 8) | (s.charCodeAt(2 * i + 1) || 0));
      return out;
    }
    if (type === 'UINT16' || type === 'BITMAP16') return [Math.round(val) & 0xffff];
    if (type === 'INT16') return [Math.round(val) & 0xffff];
    var n2 = SIZE[type], v = viewOf(new Array(n2 * 2).fill(0));
    switch (type) {
      case 'UINT32': v.setUint32(0, Math.round(val) >>> 0); break;
      case 'INT32': v.setInt32(0, Math.round(val) | 0); break;
      case 'FLOAT32': v.setFloat32(0, val); break;
      case 'FLOAT64': v.setFloat64(0, val); break;
      case 'UINT64': v.setBigUint64(0, BigInt.asUintN(64, BigInt(Math.round(val)))); break;
      case 'INT64': v.setBigInt64(0, BigInt.asIntN(64, BigInt(Math.round(val)))); break;
      default: throw new Error('Unknown data type ' + type);
    }
    var bytes = [];
    for (var j = 0; j < n2 * 2; j++) bytes.push(v.getUint8(j));
    return bytesToWords(bytes, order || 'ABCD');
  }
  function decimals(scale) {
    var s = String(Math.abs(Number(scale))), m = s.match(/^([\d.]+)e-(\d+)$/i);
    if (m) return Number(m[2]) + ((m[1].split('.')[1] || '').length);
    return (s.split('.')[1] || '').length;
  }
  /* A whole number inside [lo, hi], else the fallback (0 is a valid value, unlike with ||). */
  function intIn(v, lo, hi, dflt) {
    var n = Number(v);
    return v !== undefined && v !== null && v !== '' && isFinite(n) && n === Math.floor(n) && n >= lo && n <= hi ? n : dflt;
  }
  /* A number written without an exponent: older YAML parsers read 1e-7 as text, not a float. */
  function plain(n) {
    var s = String(n);
    if (!/e/i.test(s)) return s;
    var out = Number(n).toFixed(Math.min(decimals(n), 20));
    if (out.indexOf('.') >= 0) out = out.replace(/0+$/, '').replace(/\.$/, '.0');
    return /e/i.test(out) ? s : out;
  }
  function engineering(raw, r) {
    var v = raw * (r.scale === undefined || r.scale === null ? 1 : r.scale) + (r.offset || 0);
    return Math.round(v * 1e9) / 1e9;
  }

  /* ---------- text helpers ---------- */
  function q(s) { return JSON.stringify(String(s)); }            /* valid YAML + TOML + Python double-quoted string */
  function slug(s) {
    return String(s).toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '') || 'reg';
  }
  function uniqueNames(regs) {
    var seen = {}, names = [];
    regs.forEach(function (r) {
      var base = String(r.name || 'Register ' + r.address).trim(), n = base;
      if (seen[base.toLowerCase()]) n = base + ' (' + r.address + ')';
      var k = 2, probe = n;
      while (seen[probe.toLowerCase()]) probe = n + ' ' + (k++);
      seen[probe.toLowerCase()] = 1;
      names.push(probe);
    });
    return names;
  }
  /* Used only inside comments and docstrings: one line, no backslashes or double quotes, so it can never end a comment or a string early. */
  function modelTitle(m) {
    return ((m.manufacturer || '') + ' ' + (m.model || ''))
      .replace(/[\u0000-\u001f\u007f\u0085\u2028\u2029]+/g, ' ')
      .split(String.fromCharCode(92)).join('/').replace(/"/g, "'").replace(/\s+/g, ' ').trim();
  }
  function oneLine(t) { return String(t).replace(/[\u0000-\u001f\u007f\u0085\u2028\u2029]+/g, ' ').trim(); }
  function pyRepr(v) {
    if (v === null || v === undefined) return 'None';
    if (typeof v === 'number') return String(v);
    if (typeof v === 'boolean') return v ? 'True' : 'False';
    return JSON.stringify(String(v));
  }

  /* ---------- default register selection ---------- */
  function keyOf(r) { return r.table + ':' + r.address; }
  function starterRegisters(model) {
    var regs = model.registers || [], pick = [];
    var min = (model.integration && model.integration.minimum_registers) || [];
    var want = {};
    min.forEach(function (m) { want[m.table + ':' + m.address] = 1; });
    regs.forEach(function (r) { if (want[keyOf(r)]) pick.push(r); });
    if (!pick.length) pick = regs.filter(function (r) { return r.access !== 'W'; }).slice(0, 25);
    return pick;
  }

  /* ---------- SunSpec model chain -> register map ----------
     defs: SUNSPEC_MODELS (js/sunspec-models.js). A model has top-level points and groups; a group repeats a fixed number
     of times (count 1), until the model length L is used up (count 0), or as many times as a top-level count point says
     (count 'NPrt', 'NCrv' ...). Groups can nest (curve -> point).
     blocks: [{id, start, length, repeats, counts}] where start is the 0-based wire address of the block's ID register
     (the register that reads 1, 103, 802 ...), length is L as the device reports it, repeats is the number of times the
     count-0 group repeats, counts = {NPrt: 2, ...}. Returns a library-style model object whose registers carry
     scale_factor_ref, ready for toHomeAssistant. */
  var SS_TYPE = { int16: 'INT16', uint16: 'UINT16', count: 'UINT16', acc16: 'UINT16', enum16: 'UINT16', bitfield16: 'BITMAP16',
    sunssf: 'INT16', int32: 'INT32', uint32: 'UINT32', acc32: 'UINT32', enum32: 'UINT32', bitfield32: 'UINT32', ipaddr: 'UINT32',
    float32: 'FLOAT32', int64: 'INT64', uint64: 'UINT64', acc64: 'UINT64', float64: 'FLOAT64', string: 'STRING' };
  function ssGroupSize(g, counts, reps) {          /* registers used by ONE instance of group g */
    var n = 0;
    g.points.forEach(function (p) { n += p[2]; });
    (g.groups || []).forEach(function (s) { n += ssGroupSize(s, counts, reps) * ssCount(s, counts, reps); });
    return n;
  }
  function ssCount(g, counts, reps) {
    if (typeof g.count === 'number') return g.count === 0 ? (reps || 0) : g.count;
    var v = counts ? Number(counts[g.count]) : NaN;
    return isNaN(v) || v < 0 ? 1 : Math.min(Math.floor(v), 255);
  }
  /* The count-0 group (repeats until L is used up), if the model has one. */
  function sunspecFillGroup(def) {
    var f = null;
    (def.groups || []).forEach(function (g) { if (g.count === 0) f = g; });
    return f;
  }
  /* Names of the top-level points that give group counts (e.g. ['NCrv', 'NPt']). */
  function sunspecCountPoints(def) {
    var out = [];
    (function walk(gs) { gs.forEach(function (g) {
      if (typeof g.count === 'string' && out.indexOf(g.count) < 0) out.push(g.count);
      walk(g.groups || []);
    }); })(def.groups || []);
    return out;
  }
  function sunspecBlockLength(def, repeats, counts) {
    return ssGroupSize(def, counts || {}, repeats || 0);   /* includes the ID and L registers */
  }
  /* Number of count-0 repeats that fit in L (L = registers after ID and L). */
  function sunspecRepeatsFromL(def, L, counts) {
    var f = sunspecFillGroup(def);
    if (!f) return 0;
    var fixed = sunspecBlockLength(def, 0, counts) - 2, one = ssGroupSize(f, counts || {}, 0);
    return one > 0 && L > fixed ? Math.floor((L - fixed) / one) : 0;
  }
  /* Every point of one model instance with its offset from the ID register.
     Returns [{p, off, path:[[groupName, index|null]...], sf: offset of its scale-factor register or null, sfName}]. */
  function sunspecLayout(def, repeats, counts) {
    var out = [], off = 0;
    counts = counts || {};
    function emit(g, path, scopes) {
      var scope = {}, mine = [];
      scopes = [scope].concat(scopes);
      g.points.forEach(function (p) {
        if (p[1] === 'sunssf') scope[p[0]] = off;
        var e = { p: p, off: off, path: path, sf: null, sfName: null, scopes: scopes };
        out.push(e); mine.push(e);
        off += p[2];
      });
      (g.groups || []).forEach(function (s) {
        var n = ssCount(s, counts, repeats), fixed1 = s.count === 1;
        for (var k = 1; k <= n; k++) emit(s, path.concat([[s.name, fixed1 ? null : k]]), scopes);
      });
    }
    emit(def, [], []);
    out.forEach(function (e) {
      var sf = e.p[3];
      if (sf === null || sf === undefined || /^-?\d+$/.test(String(sf))) { delete e.scopes; return; }
      for (var i = 0; i < e.scopes.length; i++) if (e.scopes[i][sf] !== undefined) { e.sf = e.scopes[i][sf]; break; }
      e.sfName = String(sf);
      delete e.scopes;
    });
    return out;
  }
  function ssPathText(path) {
    return path.length ? ' (' + path.map(function (x) { return x[1] === null ? x[0] : x[0] + ' ' + x[1]; }).join(', ') + ')' : '';
  }
  function sunspecChain(defs, blocks, o) {
    o = o || {};
    var regs = [], errors = [], seen = {};
    blocks.forEach(function (b) {
      var def = defs[String(b.id)];
      if (!def) { errors.push('Unknown SunSpec model ' + b.id + '.'); return; }
      var start = intIn(b.start, 0, 65535, -1);
      if (start < 0) { errors.push('Model ' + b.id + ': start address must be 0-65535.'); return; }
      var reps = sunspecFillGroup(def) ? intIn(b.repeats, 0, 255, 1) : 0;
      /* L as the device reports it (register start+1). Older devices report fewer registers than the current spec
         (Common model: 65 instead of 66); points past start + 2 + L are not read. */
      var specL = sunspecBlockLength(def, reps, b.counts) - 2, L = intIn(b.length, 0, 65535, specL);
      var limit = start + 2 + L;
      if (limit > 65536) { errors.push('Model ' + b.id + ' runs past address 65535.'); return; }
      var prefix = String(b.id) + (seen[b.id] ? '#' + (seen[b.id] + 1) : '') + ' ';
      seen[b.id] = (seen[b.id] || 0) + 1;
      sunspecLayout(def, reps, b.counts).forEach(function (e) {
        var p = e.p, type = SS_TYPE[p[1]], size = p[2], a = start + e.off;
        if (a + size > limit || !type || p[1] === 'pad') return;
        var r = { table: 'holding_register', address: a, documented: String(a + 1), name: prefix + p[0] + ssPathText(e.path),
          description: (p[6] ? p[6] + (p[7] && p[7] !== p[6] ? ': ' + p[7] : '') : p[7] || '').slice(0, 140),
          data_type: type, length: type === 'STRING' ? size : (SIZE[type] || 1), word_order: (type === 'STRING' || size === 1) ? null : 'ABCD',
          scale: 1, scale_factor_ref: null, units: p[4] || '', access: p[5] === 'RW' ? 'RW' : 'R', values: p[8] || null, bits: null, sunspec_type: p[1] };
        if (p[3] !== null && p[3] !== undefined && /^-?\d+$/.test(String(p[3]))) r.scale = Math.pow(10, Number(p[3]));
        else if (e.sfName) {
          if (e.sf === null || start + e.sf >= limit) errors.push(r.name + ': scale factor ' + e.sfName + ' not found in model ' + b.id + '.');
          else r.scale_factor_ref = { table: 'holding_register', address: start + e.sf };
        }
        regs.push(r);
      });
    });
    var ids = blocks.map(function (b) { return b.id; }).join('-');
    return { model: { manufacturer: 'SunSpec', manufacturer_slug: 'sunspec', model: 'SunSpec device (models ' + blocks.map(function (b) { return b.id; }).join(', ') + ')',
      model_slug: 'sunspec-' + ids, summary: 'SunSpec model chain', default_word_order: 'ABCD', registers: regs }, errors: errors };
  }
  /* Next block's start = this start + 2 + L. */
  function sunspecNextStart(defs, block) {
    var def = defs[String(block.id)];
    if (!def) return null;
    var specL = sunspecBlockLength(def, sunspecFillGroup(def) ? intIn(block.repeats, 0, 255, 1) : 0, block.counts) - 2;
    return Number(block.start) + 2 + intIn(block.length, 0, 65535, specL);
  }

  /* ---------- SunSpec register dump reader ----------
     words: {address: value 0-65535} (0-based wire addresses). Finds "SunS" (0x5375 0x6E53) at one of the usual base
     addresses (or base if given), walks the model chain and decodes every point. Returns
     {base, models:[{id, start, L, known, label, repeats, counts, points:[{name, label, units, raw, value, text, ni}]}], errors} */
  var SS_BASES = [40000, 0, 50000, 39999, 40001, 49999, 50001, 1];
  function ssWord(words, a) { var v = words[a]; return v === undefined ? null : v & 0xFFFF; }
  function ssRead(words, a, p) {
    var t = p[1], n = p[2], i, w = [];
    for (i = 0; i < n; i++) { var x = ssWord(words, a + i); if (x === null) return { missing: true }; w.push(x); }
    if (t === 'string') {
      var s = '';
      w.forEach(function (x) { s += String.fromCharCode(x >> 8) + String.fromCharCode(x & 255); });
      s = s.replace(/\u0000[\s\S]*$/, '').replace(/\s+$/, '');
      return { raw: w, value: s, ni: s === '' };
    }
    if (t === 'ipaddr' || t === 'ipv6addr' || t === 'eui48' || t === 'pad') return { raw: w, value: w.map(function (x) { return ('000' + x.toString(16)).slice(-4); }).join(' '), ni: t === 'pad' };
    if (t === 'float32') {
      var dv = new DataView(new ArrayBuffer(4)); dv.setUint16(0, w[0]); dv.setUint16(2, w[1]);
      var f = dv.getFloat32(0);
      return { raw: w, value: f, ni: isNaN(f) };
    }
    if (n === 4) {
      var big = 0n; w.forEach(function (x) { big = (big << 16n) | BigInt(x); });
      var ni64 = /^int/.test(t) ? big === 0x8000000000000000n : (t === 'acc64' ? big === 0n : big === 0xFFFFFFFFFFFFFFFFn);
      if (/^int/.test(t) && big >= 0x8000000000000000n) big -= 0x10000000000000000n;
      return { raw: w, value: Number(big), ni: ni64 };
    }
    var u = n === 2 ? w[0] * 65536 + w[1] : w[0], v = u;
    var signed = t === 'int16' || t === 'int32' || t === 'sunssf';
    if (signed && n === 1 && u >= 0x8000) v = u - 0x10000;
    if (signed && n === 2 && u >= 0x80000000) v = u - 0x100000000;
    var ni;
    if (signed) ni = n === 1 ? u === 0x8000 : u === 0x80000000;
    else if (/^acc/.test(t)) ni = u === 0;
    else ni = n === 1 ? u === 0xFFFF : u === 0xFFFFFFFF;
    return { raw: w, value: v, ni: ni };
  }
  function sunspecDecode(defs, words, base) {
    var errors = [], tries = (base !== undefined && base !== null && base !== '') ? [Number(base)] : SS_BASES, found = null;
    tries.forEach(function (b) { if (found === null && ssWord(words, b) === 0x5375 && ssWord(words, b + 1) === 0x6E53) found = b; });
    if (found === null) {
      Object.keys(words).map(Number).sort(function (x, y) { return x - y; }).forEach(function (b) {
        if (found === null && ssWord(words, b) === 0x5375 && ssWord(words, b + 1) === 0x6E53) found = b;
      });
    }
    if (found === null) return { base: null, models: [], errors: ['No "SunS" marker (0x5375 0x6E53) found in the registers you pasted.'] };
    var a = found + 2, models = [], guard = 0;
    while (guard++ < 200) {
      var id = ssWord(words, a), L = ssWord(words, a + 1);
      if (id === null) { errors.push('The dump ends at address ' + a + ' before the end marker (0xFFFF). Read more registers to see the rest of the chain.'); break; }
      if (id === 0xFFFF) break;
      if (L === null) { errors.push('Model ' + id + ' at ' + a + ': the length register is missing from the dump.'); break; }
      var def = defs[String(id)], m = { id: id, start: a, L: L, known: !!def, label: def ? def.label : 'Unknown or vendor model', repeats: 0, counts: {}, points: [] };
      models.push(m);
      if (def) {
        /* Count points are top-level, so their offsets don't depend on any count. */
        sunspecCountPoints(def).forEach(function (cn) {
          var off = 0;
          def.points.some(function (p) { if (p[0] === cn) return true; off += p[2]; return false; });
          var v = ssWord(words, a + off);
          m.counts[cn] = v === null || v === 0xFFFF ? 0 : v;
        });
        m.repeats = sunspecRepeatsFromL(def, L, m.counts);
        var lay = sunspecLayout(def, m.repeats, m.counts), sfv = {};
        var need = sunspecBlockLength(def, m.repeats, m.counts) - 2;
        if (need !== L) errors.push('Model ' + id + ' at ' + a + ': the device says L = ' + L + ', the SunSpec definition gives ' + need + ' for these counts. Points past L are not read.');
        lay.forEach(function (e) { if (e.p[1] === 'sunssf') { var r = ssRead(words, a + e.off, e.p); sfv[e.off] = r.missing || r.ni ? null : r.value; } });
        lay.forEach(function (e) {
          var p = e.p;
          if (e.off < 2 || e.off + p[2] > L + 2 || p[1] === 'pad') return;
          var r = ssRead(words, a + e.off, p), pt = { name: p[0] + ssPathText(e.path), type: p[1], label: p[6], units: p[4], address: a + e.off };
          if (r.missing) { pt.missing = true; m.points.push(pt); return; }
          pt.raw = r.raw; pt.ni = r.ni; pt.value = r.value;
          var sf = null;
          if (p[3] !== null && p[3] !== undefined && /^-?\d+$/.test(String(p[3]))) sf = Number(p[3]);
          else if (e.sfName) { sf = e.sf === null ? null : sfv[e.sf]; if (sf === null || sf === undefined) pt.sfMissing = true; }
          if (!r.ni && typeof r.value === 'number' && sf !== null && sf !== undefined && p[1] !== 'sunssf') {
            pt.value = Number((r.value * Math.pow(10, sf)).toFixed(sf < 0 ? Math.min(-sf, 10) : 0));
          }
          if (pt.sfMissing && !r.ni && p[1] !== 'sunssf') pt.value = null;
          if (p[8] && !r.ni && /^enum/.test(p[1])) pt.text = p[8][String(r.value)] || '';
          if (p[8] && !r.ni && /^bitfield/.test(p[1])) {
            var on = [];
            Object.keys(p[8]).forEach(function (bit) { if (Math.floor(Number(r.value) / Math.pow(2, Number(bit))) % 2 === 1) on.push(p[8][bit]); });
            pt.text = on.join(', ');
          }
          m.points.push(pt);
        });
      }
      a += 2 + L;
    }
    return { base: found, models: models, errors: errors };
  }
  /* Parses pasted registers: "addr value" / "addr,value" / "[addr]: value" lines, or a flat list of values starting at
     firstAddr. Values may be decimal, 0x hex or 4-digit hex words (set hexWords). Returns {words, count, errors}. */
  function parseRegisterDump(text, firstAddr, hexWords) {
    var words = {}, count = 0, errors = [], flat = [], pairs = 0, skipped = 0;
    var num = function (s) {
      if (/^0x[0-9a-f]+$/i.test(s)) return parseInt(s, 16);
      if (hexWords && /^[0-9a-f]{1,4}$/i.test(s)) return parseInt(s, 16);
      if (/^-?\d+$/.test(s)) return parseInt(s, 10);
      return NaN;
    };
    String(text || '').split(/\r?\n/).forEach(function (line, i) {
      var t = line.replace(/#.*$/, '').trim();
      if (!t) return;
      var m = t.match(/^\[?\s*(\d+)\s*\]?\s*[:=,;\t ]\s*(-?(?:0x)?[0-9a-f]+)\s*$/i);
      if (m && !hexWords) { var v0 = num(m[2]); if (!isNaN(v0)) { words[Number(m[1])] = v0 & 0xFFFF; pairs++; count++; return; } }
      /* Banner and status lines from modpoll, mbpoll and friends: skip quietly. */
      if (/[g-wyz]/i.test(t.replace(/0x/gi, ''))) { skipped++; return; }
      t.split(/[\s,;\[\]()]+/).forEach(function (tok) {
        if (!tok) return;
        var v = num(tok);
        if (isNaN(v)) { if (errors.length < 5) errors.push('Line ' + (i + 1) + ': "' + tok.slice(0, 20) + '" is not a number.'); return; }
        flat.push(v & 0xFFFF);
      });
    });
    if (flat.length) {
      var s = intIn(firstAddr, 0, 65535, 40000);
      flat.forEach(function (v, k) { words[s + k] = v; count++; });
    }
    return { words: words, count: count, pairs: pairs, skipped: skipped, errors: errors };
  }

  /* ---------- Home Assistant ---------- */
  var HA_CLASS = {
    'V': 'voltage', 'mV': 'voltage', 'A': 'current', 'mA': 'current', 'W': 'power', 'kW': 'power',
    'kWh': 'energy', 'Wh': 'energy', 'MWh': 'energy', 'Hz': 'frequency', 'VA': 'apparent_power',
    'var': 'reactive_power', '°C': 'temperature', 'degC': 'temperature', '°F': 'temperature',
    'bar': 'pressure', 'kPa': 'pressure', 'Pa': 'pressure', 'hPa': 'pressure', 'psi': 'pressure'
  };
  var HA_TYPE = { INT16: 'int16', UINT16: 'uint16', BITMAP16: 'uint16', INT32: 'int32', UINT32: 'uint32',
    FLOAT32: 'float32', INT64: 'int64', UINT64: 'uint64', FLOAT64: 'float64' };
  var HA_SWAP = { ABCD: 'none', CDAB: 'word', BADC: 'byte', DCBA: 'word_byte' };

  function haConn(o, lines) {
    var tr = o.transport || 'tcp';
    lines.push('    type: ' + tr);
    if (tr === 'serial') {
      lines.push('    port: ' + q(o.serialPort || 'COM3'));
      lines.push('    baudrate: ' + intIn(o.baud, 50, 4000000, 9600));
      lines.push('    bytesize: ' + (o.dataBits || 8));
      lines.push('    method: rtu');
      lines.push('    parity: ' + q(o.parity || 'N'));
      lines.push('    stopbits: ' + (o.stopBits || 1));
    } else {
      lines.push('    host: ' + q(o.host || '192.168.1.50'));
      lines.push('    port: ' + intIn(o.port, 1, 65535, 502));
    }
  }
  /* SunSpec marks a register it does not implement with a fixed raw value. sunssf (scale factors) use 0x8000. */
  var SUNSPEC_NAN = { INT16: -32768, UINT16: 65535, BITMAP16: 65535, INT32: -2147483648, UINT32: 4294967295,
    INT64: '-0x8000000000000000', UINT64: '0xFFFFFFFFFFFFFFFF' };   /* 64-bit as hex text: too big for a JS number */
  function isSunSpecModel(model) {
    if ((model.registers || []).some(function (r) { return !!r.scale_factor_ref; })) return true;
    return /sunspec/i.test([model.model, model.model_slug, model.summary].join(' '));
  }
  /* Same result as Home Assistant's slugify() for ASCII names: the entity_id HA gives a YAML Modbus entity. */
  function haSlug(s) {
    var t = String(s);
    if (t.normalize) t = t.normalize('NFKD').replace(/[\u0300-\u036f]/g, '');
    return t.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '') || 'unknown';
  }
  /* SunSpec unit spellings -> what Home Assistant's device classes accept. */
  var SUNSPEC_UNIT = { 'C': '°C', 'Pct': '%', 'Secs': 's', 'Tmp': '°C', 'W': 'W', 'Wh': 'Wh', 'VAh': 'VAh', 'varh': 'varh' };
  function templateDecimals(sf) { return sf < 0 ? -sf : 0; }

  /* Returns {text, skipped:[{reg,why}], warnings:[]}.  o.slaveKey: 'slave' (default) or 'device_address'.
     o.includeWrites: false (default) = read-only file: writable registers and coils (setpoints, power limits, battery
     commands) are left out and only listed in a comment. true = they are read as sensors and writable coils become switches.
     SunSpec value x 10^SF registers: the raw register and its scale-factor register are read as plain Modbus sensors
     and a template sensor applies the scale factor; SunSpec "not implemented" values become unknown, not numbers. */
  function toHomeAssistant(model, regs, o) {
    o = o || {};
    var slaveKey = o.slaveKey || 'slave', slave = intIn(o.unitId, 0, 255, 1), scan = intIn(o.scanInterval, 1, 86400, 30);
    var allowWrites = !!o.includeWrites, sunspec = isSunSpecModel(model);
    var hub = o.hubName || slug(model.model_slug);
    var skipped = [], warnings = [];
    var names = uniqueNames(regs), used = {}, usedNames = {};
    names.forEach(function (n) { usedNames[n.toLowerCase()] = 1; });
    var sensors = [], bins = [], switches = [], writable = [], templates = [], sfSensors = {}, sfOrder = [];
    function uidFor(r, i) {
      var u = (o.hubName ? slug(o.hubName) + '_' : '') + slug(model.manufacturer_slug + '_' + model.model_slug) + '_' + r.table.slice(0, 2) + '_' + r.address;
      if (used[u]) u += '_' + i; used[u] = 1;
      return u;
    }
    function helperName(base) {          /* a name for a helper sensor that no other entity in this file uses */
      var n = hub + ' ' + base, k = 2, p = n;
      while (usedNames[p.toLowerCase()]) p = n + ' ' + (k++);
      usedNames[p.toLowerCase()] = 1;
      return p;
    }
    function nanLine(r) {
      /* SunSpec accumulators (acc16/32/64: energy totals) say "not implemented" with 0, not all-ones. Reading 0 as a
         number would look like a meter reset to Home Assistant's Energy dashboard. */
      var v = r.sunspec_type && /^acc/.test(r.sunspec_type) ? 0 : SUNSPEC_NAN[r.data_type];
      return v === undefined ? null : '        nan_value: ' + (typeof v === 'string' ? q(v) : v);
    }
    function sfSensor(ref) {
      var k = ref.table + ':' + ref.address;
      if (sfSensors[k]) return sfSensors[k];
      var src = (model.registers || []).filter(function (x) { return x.table === ref.table && x.address === ref.address; })[0];
      var nm = helperName((src && src.name ? src.name : 'SF ' + ref.address) + ' scale factor');
      var uid = slug(model.manufacturer_slug + '_' + model.model_slug) + '_sf_' + ref.table.slice(0, 2) + '_' + ref.address;
      if (o.hubName) uid = slug(o.hubName) + '_' + uid;
      if (used[uid]) uid += '_x'; used[uid] = 1;
      sfSensors[k] = { entity: 'sensor.' + haSlug(nm), text: ['      - name: ' + q(nm), '        unique_id: ' + q(uid), '        address: ' + ref.address,
        '        input_type: ' + (ref.table === 'input_register' ? 'input' : 'holding'), '        ' + slaveKey + ': ' + slave,
        '        data_type: int16', '        nan_value: -32768', '        precision: 0', '        scan_interval: ' + scan].join('\n') };
      sfOrder.push(k);
      return sfSensors[k];
    }
    var sfRefd = {};                     /* SF registers some selected register needs: read once, as the helper sensor */
    regs.forEach(function (r) { if (r.scale_factor_ref) sfRefd[r.scale_factor_ref.table + ':' + r.scale_factor_ref.address] = 1; });
    regs.forEach(function (r, i) {
      var nm = names[i], uid = uidFor(r, i);
      if (sfRefd[keyOf(r)] && !r.scale_factor_ref) return;
      var tlabel = { coil: 'coil', discrete_input: 'discrete input', input_register: 'input', holding_register: 'holding' }[r.table];
      if (isWritable(r) && !allowWrites) { writable.push(nm + ' (' + tlabel + ' ' + r.address + (r.access === 'W' ? ', write-only' : '') + ')'); return; }
      if (r.table === 'coil' || r.table === 'discrete_input') {
        if (r.table === 'coil' && isWritable(r) && allowWrites) {
          switches.push(['      - name: ' + q(nm), '        unique_id: ' + q(uid), '        address: ' + r.address,
            '        write_type: coil', '        ' + slaveKey + ': ' + slave, '        scan_interval: ' + scan].join('\n'));
          return;
        }
        if (r.access === 'W') { writable.push(nm + ' (coil ' + r.address + ', write-only)'); return; }
        bins.push(['      - name: ' + q(nm), '        unique_id: ' + q(uid), '        address: ' + r.address,
          '        input_type: ' + (r.table === 'coil' ? 'coil' : 'discrete_input'), '        ' + slaveKey + ': ' + slave,
          '        scan_interval: ' + scan].join('\n'));
        return;
      }
      if (r.access === 'W') { writable.push(nm + ' (' + (r.table === 'input_register' ? 'input' : 'holding') + ' ' + r.address + ', write-only)'); return; }
      var len = regLen(r), s = [], typeLine;
      if (r.data_type === 'STRING') typeLine = ['        data_type: string', '        count: ' + len];
      else if (HA_TYPE[r.data_type]) {
        typeLine = ['        data_type: ' + HA_TYPE[r.data_type]];
        if (len > 1) {
          var sw = HA_SWAP[r.word_order || model.default_word_order || 'ABCD'];
          if (sw && sw !== 'none') typeLine.push('        swap: ' + sw);
        }
      } else { skipped.push({ reg: r, why: 'data type ' + r.data_type + ' has no Home Assistant equivalent' }); return; }
      var units = r.units ? (sunspec && SUNSPEC_UNIT[r.units] ? SUNSPEC_UNIT[r.units] : r.units) : '';
      if (sunspec && /^%/.test(units)) units = '%';        /* SunSpec "% WMax", "%WHRtg": a plain percentage */
      var dc = units ? HA_CLASS[units] : null;
      if (units === '%' && /\bsoc\b|state of charge|chastate|soc_/i.test(r.name + ' ' + (r.description || ''))) dc = 'battery';
      var energy = /^(kWh|Wh|MWh)$/.test(units);
      if (r.scale_factor_ref) {
        /* 1) raw register, 2) its scale-factor register, 3) a template sensor = raw x 10^SF */
        var rawNm = helperName(nm + ' raw'), sfs = sfSensor(r.scale_factor_ref), rawEnt = 'sensor.' + haSlug(rawNm);
        s.push('      - name: ' + q(rawNm), '        unique_id: ' + q(uid + '_raw'), '        address: ' + r.address,
          '        input_type: ' + (r.table === 'input_register' ? 'input' : 'holding'), '        ' + slaveKey + ': ' + slave);
        s = s.concat(typeLine);
        var nl = nanLine(r); if (nl) s.push(nl);
        s.push('        precision: 0', '        scan_interval: ' + scan);
        sensors.push(s.join('\n'));
        var avail = "{{ has_value('" + rawEnt + "') and has_value('" + sfs.entity + "') and -10 <= (states('" + sfs.entity + "') | int(99)) <= 10 }}";
        var state = "{% set sf = states('" + sfs.entity + "') | int %}{{ ((states('" + rawEnt + "') | float) * 10 ** sf) | round(sf * -1 if sf < 0 else 0) }}";
        var t = ['      - name: ' + q(nm), '        unique_id: ' + q(uid)];
        if (units) t.push('        unit_of_measurement: ' + q(units));
        if (dc) t.push('        device_class: ' + dc);
        if (dc || units) t.push('        state_class: ' + (energy ? 'total_increasing' : 'measurement'));
        t.push('        availability: ' + q(avail), '        state: ' + q(state));
        templates.push(t.join('\n'));
        if (isWritable(r)) writable.push(nm + ' (' + (r.table === 'input_register' ? 'input' : 'holding') + ' ' + r.address + ', read here; the value you write is also x 10^SF)');
        return;
      }
      s.push('      - name: ' + q(nm), '        unique_id: ' + q(uid), '        address: ' + r.address,
        '        input_type: ' + (r.table === 'input_register' ? 'input' : 'holding'),
        '        ' + slaveKey + ': ' + slave);
      s = s.concat(typeLine);
      if (sunspec && r.data_type !== 'STRING') { var nl2 = nanLine(r); if (nl2) s.push(nl2); }
      if (r.data_type !== 'STRING') {
        var sc = r.scale === undefined || r.scale === null ? 1 : r.scale;
        if (sc !== 1) s.push('        scale: ' + plain(sc));
        if (r.offset) s.push('        offset: ' + plain(r.offset));
        var isFloat = r.data_type === 'FLOAT32' || r.data_type === 'FLOAT64';
        s.push('        precision: ' + Math.min(Math.max(decimals(sc), decimals(r.offset || 0), isFloat ? 2 : 0), 6));
      }
      if (units && r.data_type !== 'STRING') {           /* a unit makes Home Assistant expect a number: never on text */
        s.push('        unit_of_measurement: ' + q(units));
        if (dc) s.push('        device_class: ' + dc);
        if (dc || r.data_type !== 'BITMAP16') s.push('        state_class: ' + (energy ? 'total_increasing' : 'measurement'));
      }
      s.push('        scan_interval: ' + scan);
      if (r.data_type === 'BITMAP16' && r.bits) warnings.push(nm + ': packed status bits are shown as one number; split bits with a template sensor.');
      sensors.push(s.join('\n'));
      if (isWritable(r)) writable.push(nm + ' (' + (r.table === 'input_register' ? 'input' : 'holding') + ' ' + r.address + ')');
    });
    if (templates.length) warnings.push(templates.length + ' SunSpec value(s) use a scale-factor register: the file reads the raw value and the scale factor, and a template sensor shows value x 10^SF.');
    var L = [];
    L.push('# Home Assistant Modbus configuration for ' + modelTitle(model));
    L.push('# Generated by easymodbus.com. Paste under your configuration.yaml (or a packages file), then restart Home Assistant.');
    L.push('# Addresses are 0-based wire addresses, exactly what Home Assistant expects.');
    if (!allowWrites) L.push('# Read-only: nothing in this file can write to the device.');
    else L.push('# WRITES INCLUDED: the switches below change the device. Check every one before you restart Home Assistant.');
    if (templates.length) {
      L.push('# SunSpec scale factors: each "raw" sensor is the register as read, each "scale factor" sensor is its SunSpec SF');
      L.push('# register, and the template sensors at the bottom show the real value (raw x 10^SF). "Not implemented" values');
      L.push('# (0x8000, 0xFFFF, ...) show as unknown instead of a wrong number. If configuration.yaml already has a');
      L.push('# template: section, move the template sensors into it (or save this whole file as a package).');
    }
    L.push('modbus:');
    L.push('  - name: ' + q(hub));
    haConn(o, L);
    var sfText = sfOrder.map(function (k) { return sfSensors[k].text; });
    if (sensors.length || sfText.length) { L.push('    sensors:'); L.push(sensors.concat(sfText).join('\n')); }
    if (bins.length) { L.push('    binary_sensors:'); L.push(bins.join('\n')); }
    if (switches.length) { L.push('    switches:'); L.push(switches.join('\n')); }
    if (templates.length) { L.push(''); L.push('template:'); L.push('  - sensor:'); L.push(templates.join('\n')); }
    if (writable.length) {
      L.push('');
      L.push(allowWrites ? '# Writable registers, read above (write them with the modbus.write_register action; check the value first):'
        : '# Writable control registers left out on purpose (read-only file). Power limits and battery commands can damage');
      if (!allowWrites) L.push('# equipment or break grid rules. Tick "Include writable registers" in the generator only if you need them:');
      writable.forEach(function (w) { L.push('#   ' + w); });
    }
    if (!sensors.length && !bins.length && !switches.length && !sfText.length) {
      L.push('    # No registers were selected.');
    }
    return { text: L.join('\n') + '\n', skipped: skipped, warnings: warnings };
  }

  /* ---------- Telegraf (alpha: hidden behind ?alpha=1 until tested against a real Telegraf) ---------- */
  function toTelegraf(model, regs, o) {
    o = o || {};
    var names = uniqueNames(regs), groups = { holding_register: [], input_register: [], coil: [], discrete_input: [] };
    regs.forEach(function (r, i) { r._n = names[i]; groups[r.table].push(r); });
    var tr = o.transport === 'serial' ? ('file://' + (o.serialPort || 'COM3')) : ('tcp://' + (o.host || '192.168.1.50') + ':' + intIn(o.port, 1, 65535, 502));
    var L = ['# Telegraf [[inputs.modbus]] for ' + modelTitle(model), '[[inputs.modbus]]',
      '  name = ' + q(slug(model.model_slug)), '  slave_id = ' + intIn(o.unitId, 0, 255, 1), '  timeout = "1s"',
      '  controller = ' + q(tr), '  configuration_type = "request"'];
    var map = { holding_register: 'holding_registers', input_register: 'input_registers', coil: 'coils', discrete_input: 'discrete_inputs' };
    var TT = { INT16: 'INT16', UINT16: 'UINT16', BITMAP16: 'UINT16', INT32: 'INT32', UINT32: 'UINT32', FLOAT32: 'FLOAT32', INT64: 'INT64', UINT64: 'UINT64', FLOAT64: 'FLOAT64' };
    Object.keys(groups).forEach(function (t) {
      groups[t].forEach(function (r) {
        if (r.data_type === 'STRING') return;
        L.push('', '  [[inputs.modbus.request]]', '    fc = ' + { holding_register: 3, input_register: 4, coil: 1, discrete_input: 2 }[t]);
        L.push('    # ' + map[t]);
        if (isBitTable(t)) {
          L.push('    fields = [{ name = ' + q(slug(r._n)) + ', address = ' + r.address + ' }]');
        } else {
          var ord = regLen(r) > 1 ? ', byte_order = ' + q(r.word_order || 'ABCD') : '';
          var sc = r.scale && r.scale !== 1 ? ', scale = ' + r.scale : '';
          L.push('    fields = [{ name = ' + q(slug(r._n)) + ', address = ' + r.address + ', type = ' + q(TT[r.data_type]) + ord + sc + ' }]');
        }
      });
    });
    return { text: L.join('\n') + '\n', skipped: [], warnings: ['Telegraf output has not been tested against a real Telegraf install.'] };
  }

  /* ---------- Python reader (pymodbus) ---------- */
  function toPython(model, regs, o) {
    o = o || {};
    var names = uniqueNames(regs), tcp = (o.transport || 'tcp') !== 'serial';
    var rows = regs.map(function (r, i) {
      return '    (' + [q(oneLine(names[i])), q(r.table), r.address, q(r.data_type), regLen(r), q(r.word_order || 'ABCD'),
        pyRepr(r.scale_factor_ref ? 1 : (r.scale === undefined || r.scale === null ? 1 : r.scale)),
        pyRepr(r.offset || 0), q(oneLine(r.units || ''))].join(', ') + '),';
    });
    var L = [];
    L.push('#!/usr/bin/env python3');
    L.push('"""Read the ' + modelTitle(model) + ' register map over Modbus and print every value.');
    L.push('');
    L.push('Generated by easymodbus.com. Requires:  pip install pymodbus');
    L.push('Addresses are 0-based wire addresses. Edit the CONNECTION block, then run:  python read_device.py');
    L.push('"""');
    L.push('import inspect, struct, sys');
    L.push('from pymodbus.client import ' + (tcp ? 'ModbusTcpClient' : 'ModbusSerialClient'));
    L.push('');
    L.push('# ---- CONNECTION ----');
    if (tcp) {
      L.push('HOST = ' + q(o.host || '192.168.1.50'));
      L.push('PORT = ' + intIn(o.port, 1, 65535, 502));
    } else {
      L.push('SERIAL_PORT = ' + q(o.serialPort || 'COM3'));
      L.push('BAUD, PARITY, STOPBITS, BYTESIZE = ' + intIn(o.baud, 50, 4000000, 9600) + ', ' + q(o.parity || 'N') + ', ' + (o.stopBits || 1) + ', ' + (o.dataBits || 8));
    }
    L.push('UNIT_ID = ' + intIn(o.unitId, 0, 255, 1));
    L.push('');
    L.push('# (name, table, wire address, data type, registers, word order, scale, offset, units)');
    L.push('REGISTERS = [');
    rows.forEach(function (x) { L.push(x); });
    L.push(']');
    L.push('');
    L.push(PY_READER_BODY.replace('__CLIENT__', tcp ? 'ModbusTcpClient(HOST, port=PORT, timeout=3)'
      : 'ModbusSerialClient(port=SERIAL_PORT, baudrate=BAUD, parity=PARITY, stopbits=STOPBITS, bytesize=BYTESIZE, timeout=3)'));
    return { text: L.join('\n') + '\n', skipped: [], warnings: [] };
  }
  var PY_READER_BODY = [
    'SIZES = {"INT16": 1, "UINT16": 1, "BITMAP16": 1, "INT32": 2, "UINT32": 2, "FLOAT32": 2,',
    '         "INT64": 4, "UINT64": 4, "FLOAT64": 4}',
    'FMT = {"INT32": ">i", "UINT32": ">I", "FLOAT32": ">f", "INT64": ">q", "UINT64": ">Q", "FLOAT64": ">d"}',
    '',
    'def to_bytes(words, order):',
    '    words = list(words)',
    '    if order in ("CDAB", "DCBA"):',
    '        words.reverse()',
    '    out = bytearray()',
    '    for w in words:',
    '        hi, lo = (w >> 8) & 255, w & 255',
    '        out += bytes((lo, hi)) if order in ("BADC", "DCBA") else bytes((hi, lo))',
    '    return bytes(out)',
    '',
    'def decode(words, dtype, order):',
    '    if dtype == "STRING":',
    '        return b"".join(w.to_bytes(2, "big") for w in words).decode("latin-1").rstrip("\\x00 ")',
    '    if dtype in ("UINT16", "BITMAP16"):',
    '        return words[0]',
    '    if dtype == "INT16":',
    '        return words[0] - 65536 if words[0] > 32767 else words[0]',
    '    return struct.unpack(FMT[dtype], to_bytes(words, order))[0]',
    '',
    'def unit_keyword(fn):',
    '    # pymodbus renamed the unit-id keyword between releases (unit -> slave -> device_id).',
    '    # Older versions silently swallow unknown keywords, so pick by inspecting the signature.',
    '    params = inspect.signature(fn).parameters',
    '    for kw in ("device_id", "slave", "unit"):',
    '        if kw in params:',
    '            return kw',
    '    return "device_id"',
    '',
    'def call(fn, address, count):',
    '    return fn(address, count=count, **{unit_keyword(fn): UNIT_ID})',
    '',
    'def main():',
    '    client = __CLIENT__',
    '    if not client.connect():',
    '        sys.exit("Could not connect. Check the address/port, cabling and that nothing else holds the port.")',
    '    readers = {"holding_register": client.read_holding_registers, "input_register": client.read_input_registers,',
    '               "coil": client.read_coils, "discrete_input": client.read_discrete_inputs}',
    '    print("%-44s %-8s %s" % ("Name", "Address", "Value"))',
    '    for name, table, addr, dtype, count, order, scale, offset, units in REGISTERS:',
    '        n = 1 if dtype == "BIT" else count',
    '        try:',
    '            rr = call(readers[table], addr, n)',
    '        except Exception as exc:        # no reply, wrong unit id, dropped link: report it and carry on',
    '            print("%-44s %-8d ERROR %s" % (name[:44], addr, exc))',
    '            continue',
    '        if rr.isError():',
    '            print("%-44s %-8d ERROR %s" % (name[:44], addr, rr))',
    '            continue',
    '        if dtype == "BIT":',
    '            val = bool(rr.bits[0])',
    '        else:',
    '            val = decode(rr.registers, dtype, order)',
    '            if dtype != "STRING":',
    '                val = round(val * scale + offset, 9)',
    '        print("%-44s %-8d %s %s" % (name[:44], addr, val, units))',
    '    client.close()',
    '',
    'if __name__ == "__main__":',
    '    main()'
  ].join('\n');

  /* ---------- Virtual device (pure-Python Modbus TCP server, standard library only) ---------- */
  var SAMPLE = { 'V': 230, 'mV': 230000, 'A': 12.5, 'mA': 4200, 'W': 1500, 'kW': 7.5, 'VA': 1800, 'var': 300,
    'Hz': 50, '°C': 21.5, '°F': 70.7, '%': 45, 'kWh': 12345.6, 'Wh': 12345, 'MWh': 12.3, 'rpm': 1450,
    'bar': 2.4, 'kPa': 240, 'Pa': 120, 's': 30, 'min': 15, 'h': 4200, 'l/s': 3.2, 'm3/h': 18 };
  function sampleRaw(r) {
    var type = r.data_type;
    if (type === 'BIT') return r.address % 2;
    if (type === 'STRING') return 'SIM' + r.address;
    if (type === 'BITMAP16') return 5;
    if (r.values) { var k = Object.keys(r.values)[0]; if (k !== undefined) return Number(k) || 0; }
    var eng = SAMPLE[r.units];
    if (eng === undefined) eng = 42;
    var sc = r.scale_factor_ref ? 1 : (r.scale === undefined || r.scale === null ? 1 : r.scale), off = r.offset || 0;
    if (!sc || !isFinite(sc)) sc = 1;
    var raw = (eng - off) / sc;
    if (!isFinite(raw)) raw = 0;
    if (type === 'FLOAT32' || type === 'FLOAT64') return raw;
    raw = Math.round(raw);
    var lim = { INT16: [-32768, 32767], UINT16: [0, 65535], INT32: [-2147483648, 2147483647], UINT32: [0, 4294967295],
      INT64: [-9e15, 9e15], UINT64: [0, 9e15] }[type];
    if (lim) raw = Math.max(lim[0], Math.min(lim[1], raw));
    return raw;
  }
  /* Returns {tables:{holding_register:{addr:word},...}, access:{table:{addr:'R'|'RW'|'W'}}, items:[...]} */
  function buildImage(regs) {
    var img = { holding_register: {}, input_register: {}, coil: {}, discrete_input: {} };
    var acc = { holding_register: {}, input_register: {}, coil: {}, discrete_input: {} }, overlaps = 0;
    regs.forEach(function (r) {
      var raw = sampleRaw(r);
      /* Where two map rows overlap, the first one keeps its value (a long value stays intact). */
      if (isBitTable(r.table)) {
        if (img[r.table][r.address] === undefined) { img[r.table][r.address] = raw ? 1 : 0; acc[r.table][r.address] = r.access || 'R'; } else overlaps++;
        return;
      }
      var known = SIZE[r.data_type] || r.data_type === 'STRING';       /* anything else (e.g. BIT in a register table) is held as one 16-bit word */
      var words = encodeValue(raw, known ? r.data_type : 'UINT16', r.word_order || 'ABCD', known ? regLen(r) : 1), hit = false;
      words.forEach(function (w, i) {
        var a = r.address + i;
        if (a > 65535) return;
        if (img[r.table][a] === undefined) { img[r.table][a] = w; acc[r.table][a] = r.access || 'R'; } else hit = true;
      });
      if (hit) overlaps++;
    });
    return { image: img, access: acc, overlaps: overlaps };
  }
  function toVirtualDevice(model, regs, o) {
    o = o || {};
    var b = buildImage(regs);
    function dump(obj) {
      var rows = [];
      Object.keys(obj).map(Number).sort(function (x, y) { return x - y; }).forEach(function (a) { rows.push(a + ': ' + obj[a]); });
      return '{' + rows.join(', ') + '}';
    }
    var L = [];
    L.push('#!/usr/bin/env python3');
    L.push('"""Virtual ' + modelTitle(model) + ': a Modbus TCP server that answers from its register map.');
    L.push('');
    L.push('Generated by easymodbus.com. Standard library only; nothing to install.');
    L.push('Point your gateway, BMS or software at this computer\'s IP address and the port below to test an integration');
    L.push('without the real device. Registers hold sample values; writable ones accept writes (kept in memory).');
    L.push('');
    L.push('  python virtual_device.py                 listens on port ' + intIn(o.port, 1, 65535, 5020) + ', unit id ' + intIn(o.unitId, 0, 255, 1));
    L.push('  python virtual_device.py --port 502      use the standard port (may need administrator rights)');
    L.push('  python virtual_device.py --lenient       unmapped addresses read as 0 instead of exception 2');
    L.push('  python virtual_device.py --any-unit      answer every unit id, not just the one above');
    if (b.overlaps) { L.push(''); L.push('Note: ' + b.overlaps + ' register row(s) in this map overlap another row; the first row keeps its value.'); }
    L.push('"""');
    L.push('import argparse, socketserver, struct, threading');
    L.push('');
    L.push('UNIT_ID = ' + intIn(o.unitId, 0, 255, 1));
    L.push('HOLDING = ' + dump(b.image.holding_register));
    L.push('INPUT = ' + dump(b.image.input_register));
    L.push('COILS = ' + dump(b.image.coil));
    L.push('DISCRETE = ' + dump(b.image.discrete_input));
    L.push('WRITABLE = {');
    ['holding_register', 'coil'].forEach(function (t) {
      var ks = Object.keys(b.access[t]).filter(function (a) { return b.access[t][a] !== 'R'; }).map(Number).sort(function (x, y) { return x - y; });
      L.push('    "' + (t === 'coil' ? 'coil' : 'holding') + '": {' + ks.join(', ') + '},');
    });
    L.push('}');
    L.push('');
    L.push(PY_SERVER_BODY.replace('__PORT__', String(intIn(o.port, 1, 65535, 5020))));
    return { text: L.join('\n') + '\n', skipped: [], warnings: [] };
  }
  var PY_SERVER_BODY = [
    'LOCK = threading.Lock()',
    'STRICT = True',
    'ANY_UNIT = False',
    '',
    'def exception(fc, code):',
    '    return bytes((fc | 0x80, code))',
    '',
    'def handle(pdu):',
    '    fc = pdu[0]',
    '    try:',
    '        if fc in (1, 2, 3, 4):',
    '            addr, qty = struct.unpack(">HH", pdu[1:5])',
    '            bits = fc in (1, 2)',
    '            if qty < 1 or qty > (2000 if bits else 125):',
    '                return exception(fc, 3)',
    '            table = {1: COILS, 2: DISCRETE, 3: HOLDING, 4: INPUT}[fc]',
    '            vals = []',
    '            for a in range(addr, addr + qty):',
    '                if a not in table and STRICT:',
    '                    return exception(fc, 2)',
    '                vals.append(table.get(a, 0))',
    '            if bits:',
    '                out = bytearray((qty + 7) // 8)',
    '                for i, v in enumerate(vals):',
    '                    if v:',
    '                        out[i // 8] |= 1 << (i % 8)',
    '                return bytes((fc, len(out))) + bytes(out)',
    '            return bytes((fc, qty * 2)) + b"".join(struct.pack(">H", v) for v in vals)',
    '        if fc == 5:',
    '            addr, val = struct.unpack(">HH", pdu[1:5])',
    '            if val not in (0, 0xFF00):',
    '                return exception(fc, 3)',
    '            if addr not in COILS or addr not in WRITABLE["coil"]:',
    '                return exception(fc, 2)',
    '            COILS[addr] = 1 if val else 0',
    '            return pdu[:5]',
    '        if fc == 6:',
    '            addr, val = struct.unpack(">HH", pdu[1:5])',
    '            if addr not in HOLDING or addr not in WRITABLE["holding"]:',
    '                return exception(fc, 2)',
    '            HOLDING[addr] = val',
    '            return pdu[:5]',
    '        if fc == 15:',
    '            addr, qty, nbytes = struct.unpack(">HHB", pdu[1:6])',
    '            if qty < 1 or qty > 1968 or nbytes != (qty + 7) // 8 or len(pdu) != 6 + nbytes:',
    '                return exception(fc, 3)',
    '            for i in range(qty):',
    '                if addr + i not in COILS or addr + i not in WRITABLE["coil"]:',
    '                    return exception(fc, 2)',
    '            for i in range(qty):',
    '                COILS[addr + i] = (pdu[6 + i // 8] >> (i % 8)) & 1',
    '            return pdu[:5]',
    '        if fc == 16:',
    '            addr, qty, nbytes = struct.unpack(">HHB", pdu[1:6])',
    '            if qty < 1 or qty > 123 or nbytes != qty * 2 or len(pdu) != 6 + nbytes:',
    '                return exception(fc, 3)',
    '            for i in range(qty):',
    '                if addr + i not in HOLDING or addr + i not in WRITABLE["holding"]:',
    '                    return exception(fc, 2)',
    '            for i in range(qty):',
    '                HOLDING[addr + i] = struct.unpack(">H", pdu[6 + 2 * i:8 + 2 * i])[0]',
    '            return pdu[:5]',
    '    except (struct.error, IndexError):',
    '        return exception(fc, 3)',
    '    return exception(fc, 1)',
    '',
    'class Handler(socketserver.BaseRequestHandler):',
    '    def recv_exact(self, n):',
    '        buf = b""',
    '        while len(buf) < n:',
    '            chunk = self.request.recv(n - len(buf))',
    '            if not chunk:',
    '                return None',
    '            buf += chunk',
    '        return buf',
    '',
    '    def handle(self):',
    '        while True:',
    '            head = self.recv_exact(7)',
    '            if head is None:',
    '                return',
    '            tid, proto, length, unit = struct.unpack(">HHHB", head)',
    '            if proto != 0 or length < 2 or length > 254:',
    '                return',
    '            pdu = self.recv_exact(length - 1)',
    '            if pdu is None:',
    '                return',
    '            if unit != UNIT_ID and not ANY_UNIT:',
    '                continue            # a real unit that is not on the line stays silent',
    '            with LOCK:',
    '                resp = handle(pdu)',
    '            self.request.sendall(struct.pack(">HHHB", tid, 0, len(resp) + 1, unit) + resp)',
    '',
    'class Server(socketserver.ThreadingTCPServer):',
    '    allow_reuse_address = True',
    '    daemon_threads = True',
    '',
    'if __name__ == "__main__":',
    '    ap = argparse.ArgumentParser(description="Virtual Modbus TCP device")',
    '    ap.add_argument("--host", default="0.0.0.0")',
    '    ap.add_argument("--port", type=int, default=__PORT__)',
    '    ap.add_argument("--lenient", action="store_true")',
    '    ap.add_argument("--any-unit", action="store_true")',
    '    args = ap.parse_args()',
    '    STRICT = not args.lenient',
    '    ANY_UNIT = args.any_unit',
    '    with Server((args.host, args.port), Handler) as srv:',
    '        print("Virtual device listening on %s:%d, unit id %d (%s). Ctrl+C to stop." % (',
    '            args.host, args.port, UNIT_ID, "any unit id" if ANY_UNIT else "that unit id only"))',
    '        try:',
    '            srv.serve_forever()',
    '        except KeyboardInterrupt:',
    '            pass'
  ].join('\n');

  /* ---------- CSV (the file our register-map pages download) ---------- */
  function parseCSV(text) {
    var rows = [], row = [], cur = '', inq = false, i, c;
    text = String(text).replace(/^﻿/, '');
    for (i = 0; i < text.length; i++) {
      c = text[i];
      if (inq) {
        if (c === '"') { if (text[i + 1] === '"') { cur += '"'; i++; } else inq = false; } else cur += c;
      } else if (c === '"') inq = true;
      else if (c === ',') { row.push(cur); cur = ''; }
      else if (c === '\n' || c === '\r') {
        if (c === '\r' && text[i + 1] === '\n') i++;
        row.push(cur); cur = ''; rows.push(row); row = [];
      } else cur += c;
    }
    if (cur !== '' || row.length) { row.push(cur); rows.push(row); }
    return rows.filter(function (r) { return r.some(function (x) { return x.trim() !== ''; }); });
  }
  var TABLE_NAMES = { 'holding register': 'holding_register', 'holding': 'holding_register', 'holding_register': 'holding_register',
    'input register': 'input_register', 'input': 'input_register', 'input_register': 'input_register',
    'coil': 'coil', 'discrete input': 'discrete_input', 'discrete_input': 'discrete_input' };
  /* Accepts the CSV from a register-map page, or any CSV with Table, Wire address, Name, Data type
     [, Registers, Word order, Scale, Offset, Units, Access]. Returns {registers, errors}. */
  function registersFromCSV(text) {
    var rows = parseCSV(text), errors = [], regs = [];
    while (rows.length && /^#/.test(rows[0][0] || '')) rows.shift();
    if (!rows.length) return { registers: [], errors: ['The file is empty.'] };
    var head = rows.shift().map(function (h) { return h.trim().toLowerCase(); });
    function col(re) { for (var i = 0; i < head.length; i++) if (re.test(head[i])) return i; return -1; }
    var cT = col(/^table/), cA = col(/wire address|^address/), cN = col(/^name/), cD = col(/data type|^type/),
      cL = col(/^registers|^length|^count/), cW = col(/word order|byte order/), cS = col(/^scale/), cO = col(/^offset/),
      cU = col(/^units?/), cX = col(/^access/);
    if (cA < 0 || cD < 0) return { registers: [], errors: ['Need at least an address column ("Wire address (0-based)") and a "Data type" column.'] };
    rows.forEach(function (r, ix) {
      var line = ix + 2, t = cT >= 0 ? (TABLE_NAMES[(r[cT] || '').trim().toLowerCase()]) : 'holding_register';
      if (!t) { errors.push('Line ' + line + ': unknown table "' + r[cT] + '".'); return; }
      var addr = Number((r[cA] || '').trim());
      if (!/^\d+$/.test((r[cA] || '').trim()) || addr > 65535) { errors.push('Line ' + line + ': wire address must be a whole number 0-65535 (got "' + r[cA] + '").'); return; }
      var dt = (r[cD] || '').trim().toUpperCase();
      var strChars = (dt.match(/^STRING\[(\d+)\]$/) || [])[1];
      if (strChars) dt = 'STRING';
      if (dt === 'BOOL' || dt === 'BOOLEAN') dt = 'BIT';
      if (!SIZE[dt] && dt !== 'BIT' && dt !== 'STRING') { errors.push('Line ' + line + ': unknown data type "' + r[cD] + '".'); return; }
      var len = cL >= 0 && (r[cL] || '').trim() !== '' ? Number(r[cL]) : (strChars ? Math.ceil(Number(strChars) / 2) : (SIZE[dt] || 1));
      if (!(len >= 1) || len > 125) { errors.push('Line ' + line + ': bad register count "' + r[cL] + '".'); return; }
      if (addr + len - 1 > 65535) { errors.push('Line ' + line + ': address ' + addr + ' plus ' + len + ' registers runs past 65535.'); return; }
      var ord = cW >= 0 ? (r[cW] || '').trim().toUpperCase() : '';
      if (ord && !/^(ABCD|CDAB|BADC|DCBA)$/.test(ord)) { errors.push('Line ' + line + ': word order must be ABCD, CDAB, BADC or DCBA.'); return; }
      var scText = cS >= 0 ? (r[cS] || '').trim() : '', sfRef = null;
      if (/10\^/i.test(scText)) { sfRef = { table: t, address: null, text: scText }; scText = '1'; }   /* SunSpec "x 10^SF" rows */
      var sc = scText !== '' ? Number(scText) : 1;
      var of = cO >= 0 && (r[cO] || '').trim() !== '' ? Number(r[cO]) : 0;
      if (isNaN(sc) || isNaN(of)) { errors.push('Line ' + line + ': scale/offset must be numbers.'); return; }
      var ac = cX >= 0 ? (r[cX] || '').trim().toLowerCase() : 'read';
      var access = /^(rw|read\/write|read-write|read\/write)$/.test(ac) || /write/.test(ac) && /read/.test(ac) ? 'RW' : (/^w/.test(ac) ? 'W' : 'R');
      regs.push({ table: t, address: addr, name: cN >= 0 ? (r[cN] || '').trim() : '', data_type: dt, length: (SIZE[dt] ? Math.max(len, SIZE[dt]) : len),
        word_order: (SIZE[dt] > 1 || len > 1) && dt !== 'STRING' ? (ord || 'ABCD') : null, scale: sc, offset: of, units: cU >= 0 ? (r[cU] || '').trim() : '', access: access,
        scale_factor_ref: sfRef });
    });
    return { registers: regs, errors: errors };
  }

  /* ---------- frames: CRC / LRC / build / decode ---------- */
  function crc16(bytes) {
    var crc = 0xffff;
    for (var i = 0; i < bytes.length; i++) {
      crc ^= bytes[i];
      for (var j = 0; j < 8; j++) crc = (crc & 1) ? ((crc >> 1) ^ 0xa001) : (crc >> 1);
    }
    return crc & 0xffff;
  }
  function lrc(bytes) {
    var s = 0; bytes.forEach(function (b) { s = (s + b) & 255; });
    return ((~s + 1) & 255);
  }
  function hex2(n) { return ('0' + (n & 255).toString(16)).slice(-2).toUpperCase(); }
  function toHex(bytes) { return bytes.map(hex2).join(' '); }
  function parseHex(text) {
    var t = String(text).replace(/0x/gi, ' ').replace(/[\s,;:\-]+/g, ' ').trim();
    if (!t) return [];
    if (/[^0-9a-fA-F ]/.test(t)) throw new Error('Only hex digits (0-9, A-F) may be pasted here; found "' + t.match(/[^0-9a-fA-F ]/)[0] + '".');
    var parts = t.split(' ');
    if (parts.every(function (p) { return p.length === 2; })) return parts.map(function (p) { return parseInt(p, 16); });
    var joined = parts.join('');
    if (joined.length % 2) throw new Error('Odd number of hex digits.');
    var out = [];
    for (var i = 0; i < joined.length; i += 2) out.push(parseInt(joined.substr(i, 2), 16));
    return out;
  }
  var FC_NAMES = { 1: 'Read Coils', 2: 'Read Discrete Inputs', 3: 'Read Holding Registers', 4: 'Read Input Registers',
    5: 'Write Single Coil', 6: 'Write Single Register', 15: 'Write Multiple Coils', 16: 'Write Multiple Registers',
    22: 'Mask Write Register', 23: 'Read/Write Multiple Registers', 43: 'Encapsulated Interface (device ID)' };
  var EXC = { 1: 'Illegal function', 2: 'Illegal data address', 3: 'Illegal data value', 4: 'Server device failure',
    5: 'Acknowledge (still working)', 6: 'Server device busy', 8: 'Memory parity error', 10: 'Gateway path unavailable',
    11: 'Gateway target failed to respond' };

  /* Build a request PDU. p: {fc, address, quantity, value (single), values (array of numbers: words or bits)} */
  function buildPDU(p) {
    var fc = p.fc, a = p.address, w = function (x) { return [(x >> 8) & 255, x & 255]; };
    if (a < 0 || a > 65535 || a !== Math.floor(a)) throw new Error('Address must be 0-65535.');
    switch (fc) {
      case 1: case 2:
        if (!(p.quantity >= 1 && p.quantity <= 2000)) throw new Error('Quantity for coils must be 1-2000.');
        return [fc].concat(w(a), w(p.quantity));
      case 3: case 4:
        if (!(p.quantity >= 1 && p.quantity <= 125)) throw new Error('Quantity for registers must be 1-125.');
        return [fc].concat(w(a), w(p.quantity));
      case 5: return [5].concat(w(a), p.value ? [0xff, 0] : [0, 0]);
      case 6:
        if (!(p.value >= 0 && p.value <= 65535)) throw new Error('Register value must be 0-65535.');
        return [6].concat(w(a), w(p.value));
      case 15: {
        var bits = p.values || [], n = bits.length;
        if (n < 1 || n > 1968) throw new Error('Coil count must be 1-1968.');
        var by = []; for (var i = 0; i < Math.ceil(n / 8); i++) by.push(0);
        bits.forEach(function (b, k) { if (b) by[k >> 3] |= 1 << (k & 7); });
        return [15].concat(w(a), w(n), [by.length], by);
      }
      case 16: {
        var vals = p.values || [];
        if (vals.length < 1 || vals.length > 123) throw new Error('Register count must be 1-123.');
        var data = [];
        vals.forEach(function (v) {
          if (!(v >= 0 && v <= 65535)) throw new Error('Register values must be 0-65535.');
          data = data.concat(w(v));
        });
        return [16].concat(w(a), w(vals.length), [data.length], data);
      }
    }
    throw new Error('Function ' + fc + ' is not supported by the builder.');
  }
  /* Wrap a PDU. mode: 'rtu' | 'tcp' | 'ascii'. */
  function frame(unit, pdu, mode, tid) {
    if (!(unit >= 0 && unit <= 255)) throw new Error('Unit id must be 0-255.');
    if (mode === 'tcp') {
      var t = tid === undefined ? 1 : tid, len = pdu.length + 1;
      return [(t >> 8) & 255, t & 255, 0, 0, (len >> 8) & 255, len & 255, unit].concat(pdu);
    }
    var body = [unit].concat(pdu);
    if (mode === 'ascii') {
      var s = ':' + body.concat([lrc(body)]).map(hex2).join('') + '\r\n';
      return s.split('').map(function (c) { return c.charCodeAt(0); });
    }
    var c = crc16(body);
    return body.concat([c & 255, (c >> 8) & 255]);
  }
  /* Detect and decode a pasted frame. Returns {mode, unit, tid, pdu, checks:[{ok,text}], notes:[...]}. Throws on garbage. */
  function unframe(bytes, hint) {
    var res = { checks: [], notes: [] };
    if (!bytes.length) throw new Error('Nothing to decode.');
    if (bytes[0] === 0x3a) {
      var txt = bytes.map(function (b) { return String.fromCharCode(b); }).join('').replace(/\r?\n$/, '').slice(1);
      if (txt.length % 2 || /[^0-9A-Fa-f]/.test(txt)) throw new Error('ASCII frame has non-hex characters.');
      var raw = []; for (var i = 0; i < txt.length; i += 2) raw.push(parseInt(txt.substr(i, 2), 16));
      if (raw.length < 4) throw new Error('ASCII frame too short.');
      var got = raw.pop(), want = lrc(raw);
      res.mode = 'ascii'; res.unit = raw[0]; res.pdu = raw.slice(1);
      res.checks.push({ ok: got === want, text: 'LRC ' + hex2(got) + (got === want ? ' is correct' : ' is wrong (expected ' + hex2(want) + ')') });
      return res;
    }
    var looksTcp = bytes.length >= 8 && bytes[2] === 0 && bytes[3] === 0 && ((bytes[4] << 8) | bytes[5]) === bytes.length - 6;
    var rtuOk = bytes.length >= 4 && crc16(bytes.slice(0, -2)) === (bytes[bytes.length - 2] | (bytes[bytes.length - 1] << 8));
    var protoZero = bytes.length >= 8 && bytes[2] === 0 && bytes[3] === 0;
    /* Auto: a correct CRC is strong evidence for RTU (a request like 01 03 00 00 00 02 C4 0B also looks like a TCP header);
       with a bad CRC and a zero protocol id, call it TCP. */
    var useTcp = hint === 'tcp' || (hint !== 'rtu' && !rtuOk && looksTcp);
    if (!hint && rtuOk && looksTcp) res.notes.push('These bytes are also a valid Modbus TCP frame. The RTU CRC matches, so they are shown as RTU; pick TCP above to read them the other way.');
    if (!hint && !rtuOk && !looksTcp && protoZero) res.notes.push('The CRC is wrong. If this is Modbus TCP (with a damaged length field), pick TCP above.');
    if (useTcp) {
      if (bytes.length < 8) throw new Error('Modbus TCP frame needs at least 8 bytes.');
      var len = (bytes[4] << 8) | bytes[5];
      res.mode = 'tcp'; res.tid = (bytes[0] << 8) | bytes[1]; res.unit = bytes[6]; res.pdu = bytes.slice(7);
      res.checks.push({ ok: bytes[2] === 0 && bytes[3] === 0, text: 'Protocol id is ' + (bytes[2] === 0 && bytes[3] === 0 ? '0 (Modbus)' : 'not 0') });
      res.checks.push({ ok: len === bytes.length - 6, text: 'Length field ' + len + (len === bytes.length - 6 ? ' matches the bytes that follow' : ' does not match the ' + (bytes.length - 6) + ' bytes that follow') });
      return res;
    }
    if (bytes.length < 4) throw new Error('RTU frame needs at least 4 bytes.');
    var body = bytes.slice(0, -2), c = crc16(body), gotc = bytes[bytes.length - 2] | (bytes[bytes.length - 1] << 8);
    res.mode = 'rtu'; res.unit = bytes[0]; res.pdu = bytes.slice(1, -2);
    res.checks.push({ ok: gotc === c, text: 'CRC ' + hex2(gotc & 255) + ' ' + hex2(gotc >> 8) + (gotc === c ? ' is correct' : ' is wrong (expected ' + hex2(c & 255) + ' ' + hex2(c >> 8) + ')') });
    return res;
  }
  /* Describe a PDU. Tries request first, then response; the caller can force with kind 'request'|'response'. */
  function describePDU(pdu, kind) {
    var fc = pdu[0], out = { fc: fc, fcName: FC_NAMES[fc & 0x7f] || 'Function ' + (fc & 0x7f), fields: [], values: null, kind: null };
    var u16 = function (i) { return (pdu[i] << 8) | pdu[i + 1]; };
    if (fc & 0x80) {
      out.kind = 'exception'; out.fcName = FC_NAMES[fc & 0x7f] || 'Function ' + (fc & 0x7f);
      out.fields.push(['Exception code', pdu.length < 2 ? 'missing (an exception response carries one code byte)' : pdu[1] + ' = ' + (EXC[pdu[1]] || 'unknown')]);
      if (pdu.length !== 2) out.fields.push(['Warning', 'An exception response is exactly 2 bytes; this has ' + pdu.length + '.']);
      return out;
    }
    if ([1, 2, 3, 4, 5, 6, 15, 16].indexOf(fc) < 0) {
      out.kind = 'not explained here';
      out.fields.push(['Note', 'Function ' + fc + ' is valid Modbus, but this decoder only explains functions 1-6, 15 and 16. The raw bytes after the function code are: ' + (pdu.length > 1 ? toHex(pdu.slice(1)) : 'none') + '.']);
      return out;
    }
    function asRequest() {
      switch (fc) {
        case 1: case 2: case 3: case 4:
          if (pdu.length !== 5) return null;
          return [['Start address', u16(1) + ' (0x' + u16(1).toString(16).toUpperCase() + ')'], ['Quantity', u16(3)]];
        case 5:
          if (pdu.length !== 5) return null;
          return [['Coil address', u16(1)], ['Value', u16(3) === 0xff00 ? 'ON (FF 00)' : u16(3) === 0 ? 'OFF (00 00)' : 'Invalid (' + hex2(pdu[3]) + ' ' + hex2(pdu[4]) + ')']];
        case 6:
          if (pdu.length !== 5) return null;
          return [['Register address', u16(1)], ['Value', u16(3) + ' (0x' + u16(3).toString(16).toUpperCase() + ')']];
        case 15: case 16:
          if (pdu.length < 6 || pdu.length !== 6 + pdu[5]) return null;
          var need = fc === 15 ? Math.ceil(u16(3) / 8) : 2 * u16(3), rows = [['Start address', u16(1)], ['Quantity', u16(3)], ['Byte count', pdu[5]]];
          if (pdu[5] !== need) rows.push(['Warning', 'Byte count ' + pdu[5] + ' does not match quantity ' + u16(3) + ' (should be ' + need + '); a device will answer exception 3.']);
          return rows;
      }
      return null;
    }
    function asResponse() {
      switch (fc) {
        case 1: case 2: case 3: case 4:
          if (pdu.length !== 2 + pdu[1] || ((fc === 3 || fc === 4) && pdu[1] % 2)) return null;
          return [['Byte count', pdu[1]]];
        case 5: case 6: case 15: case 16:
          if (pdu.length !== 5) return null;
          return [['Echo of address', u16(1)], [fc === 15 || fc === 16 ? 'Quantity written' : 'Value written',
            fc === 5 ? (u16(3) === 0xff00 ? 'ON (FF 00)' : u16(3) === 0 ? 'OFF (00 00)' : 'Invalid (' + hex2(pdu[3]) + ' ' + hex2(pdu[4]) + ')') : u16(3)]];
      }
      return null;
    }
    var f = null;
    if (kind === 'response') f = asResponse(); else if (kind === 'request') f = asRequest();
    else {
      var rq = asRequest(), rs = asResponse();
      /* A read PDU of exactly 5 bytes is ambiguous only when byte count fits; prefer the one that parses uniquely. */
      if (rq && rs) {
        f = ((fc <= 4) ? rq : rs); out.kind = (fc <= 4) ? 'request (probably)' : 'request or response (identical)';
        if (fc <= 4) f = f.concat([['Warning', 'These bytes also fit a response carrying ' + pdu[1] + ' data byte(s). Pick Request or Response above if you know which it is.']]);
      }
      else f = rq || rs, out.kind = rq ? 'request' : 'response';
    }
    if (kind) out.kind = kind;
    if (!f) { out.kind = out.kind || 'unknown'; out.fields.push(['Warning', 'Length does not fit a ' + (kind || 'standard') + ' ' + out.fcName + ' PDU.']); return out; }
    out.fields = f;
    if (out.kind === 'response' && fc >= 1 && fc <= 4) {
      var data = pdu.slice(2);
      if (fc <= 2) { var bits = []; data.forEach(function (b) { for (var k = 0; k < 8; k++) bits.push((b >> k) & 1); }); out.values = { bits: bits }; }
      else { var words = []; for (var i = 0; i + 1 < data.length; i += 2) words.push((data[i] << 8) | data[i + 1]); out.values = { words: words }; if (data.length % 2) out.fields.push(['Warning', 'Odd byte count for a register response.']); }
    }
    if (out.kind === 'request' && (fc === 15 || fc === 16)) {
      var d2 = pdu.slice(6);
      if (fc === 16) { var w2 = []; for (var j = 0; j + 1 < d2.length; j += 2) w2.push((d2[j] << 8) | d2[j + 1]); out.values = { words: w2 }; }
      else { var b2 = []; d2.forEach(function (b) { for (var k = 0; k < 8; k++) b2.push((b >> k) & 1); }); out.values = { bits: b2.slice(0, u16(3)) }; }
    }
    return out;
  }

  /* ---------- poll-time (RTU) ---------- */
  /* o: baud, dataBits(8), parity('N'|'E'|'O'), stopBits, devices, requestsPerDevice, registersPerRequest,
     turnaroundMs (device think time), fc (3/4 default; 1/2 coils), masterGapMs. */
  function pollTime(o) {
    var dataBits = o.dataBits || 8, par = (o.parity || 'N') !== 'N' ? 1 : 0, stop = o.stopBits || (par ? 1 : 2);
    var bitsPerChar = 1 + dataBits + par + stop;
    var charMs = bitsPerChar * 1000 / o.baud;
    /* Modbus RTU: 3.5 character silent interval, fixed at 1.75 ms above 19200 baud. */
    var t35 = o.baud > 19200 ? 1.75 : 3.5 * charMs, t15 = o.baud > 19200 ? 0.75 : 1.5 * charMs;
    var qty = o.registersPerRequest, bitsRead = (o.fc === 1 || o.fc === 2);
    var reqBytes = 8, respBytes = 5 + (bitsRead ? Math.ceil(qty / 8) : 2 * qty);
    var reqMs = reqBytes * charMs, respMs = respBytes * charMs;
    var turn = o.turnaroundMs === undefined ? 10 : o.turnaroundMs;
    var per = reqMs + t35 + turn + respMs + t35;
    var total = per * o.requestsPerDevice * o.devices;
    return { bitsPerChar: bitsPerChar, charMs: charMs, t35Ms: t35, t15Ms: t15, requestBytes: reqBytes, responseBytes: respBytes,
      requestMs: reqMs, responseMs: respMs, perRequestMs: per, perDeviceMs: per * o.requestsPerDevice, cycleMs: total,
      registersPerSecond: total > 0 ? (qty * o.requestsPerDevice * o.devices) / (total / 1000) : 0,
      efficiency: per > 0 ? (respMs + reqMs) / per : 0 };
  }

  /* ---------- read grouping ---------- */
  /* items: [{address, length}] (0-based). max: largest quantity per request. maxGap: biggest unrequested gap (in
     registers/bits) a request may swallow. Returns [{start, count, items:n, wasted}] using the greedy cover, which is
     optimal for the request count under those two limits. */
  function groupReads(items, max, maxGap) {
    var s = items.map(function (x) { return { a: x.address, e: x.address + (x.length || 1) }; })
      .sort(function (x, y) { return x.a - y.a || x.e - y.e; });
    var out = [], i = 0;
    while (i < s.length) {
      var start = s[i].a, end = s[i].e, n = 1, used = s[i].e - s[i].a, j = i + 1;
      if (end - start > max) throw new Error('A single item (' + (end - start) + ' registers at ' + start + ') is larger than the maximum read of ' + max + '.');
      while (j < s.length) {
        var gap = Math.max(0, s[j].a - end), newEnd = Math.max(end, s[j].e);
        if (gap > maxGap || newEnd - start > max) break;
        used += Math.max(0, newEnd - Math.max(end, s[j].a));
        end = newEnd; n++; j++;
      }
      out.push({ start: start, count: end - start, items: n, wasted: (end - start) - used });
      i = j;
    }
    return out;
  }

  /* ---------- word-order / scale finder ---------- */
  /* words: 1-4 register values; expected: the number you believe it should read; tol: relative tolerance (0.01 = 1%).
     Returns candidate interpretations that land within tolerance, best first. */
  function findInterpretation(words, expected, tol) {
    tol = tol === undefined ? 0.01 : tol;
    var out = [], scales = [1, 0.1, 0.01, 0.001, 10, 100, 1000, 0.0001];
    var ORD = ['ABCD', 'CDAB', 'BADC', 'DCBA'];
    function consider(label, type, order, raw) {
      if (!isFinite(raw)) return;
      scales.forEach(function (sc) {
        var v = raw * sc, err = expected === 0 ? Math.abs(v) : Math.abs(v - expected) / Math.abs(expected);
        if (err <= tol) out.push({ type: type, order: order, scale: sc, raw: raw, value: v, error: err, label: label });
      });
    }
    var f = function (t, ws, o) { try { return decodeValue(ws, t, o); } catch (e) { return NaN; } };
    words.forEach(function (w, i) {
      consider('register ' + (i + 1) + ' as unsigned 16-bit', 'UINT16', null, f('UINT16', [w]));
      consider('register ' + (i + 1) + ' as signed 16-bit', 'INT16', null, f('INT16', [w]));
    });
    var ts2 = ['FLOAT32', 'UINT32', 'INT32'];
    for (var i = 0; i + 1 < words.length; i++) {
      ts2.forEach(function (t) {
        ORD.forEach(function (o) {
          consider('registers ' + (i + 1) + '-' + (i + 2) + ' as ' + t + ' ' + o, t, o, f(t, [words[i], words[i + 1]], o));
        });
      });
    }
    if (words.length >= 4) {
      ['FLOAT64', 'UINT64', 'INT64'].forEach(function (t) {
        ORD.forEach(function (o) { consider('registers 1-4 as ' + t + ' ' + o, t, o, f(t, words.slice(0, 4), o)); });
      });
    }
    /* Prefer scale 1, float32/16-bit, ABCD, then smaller error. */
    out.sort(function (a, b) { return (a.error - b.error) || (Math.abs(Math.log10(a.scale)) - Math.abs(Math.log10(b.scale))); });
    return out;
  }

  /* Two-point calibration: actual = raw * slope + intercept. */
  function slopeIntercept(x1, y1, x2, y2) {
    var v = [x1, y1, x2, y2];
    if (v.some(function (n) { return typeof n !== 'number' || !isFinite(n); })) throw new Error('Enter all four numbers.');
    if (x1 === x2) throw new Error('The two raw readings must be different.');
    var slope = (y2 - y1) / (x2 - x1);
    return { slope: slope, intercept: y1 - slope * x1 };
  }

  var api = {
    slopeIntercept: slopeIntercept,
    SIZE: SIZE, regLen: regLen, isBitTable: isBitTable, isWritable: isWritable,
    wordsToBytes: wordsToBytes, bytesToWords: bytesToWords, decodeValue: decodeValue, encodeValue: encodeValue,
    decimals: decimals, plain: plain, engineering: engineering, uniqueNames: uniqueNames, starterRegisters: starterRegisters,
    haSlug: haSlug, isSunSpecModel: isSunSpecModel, SUNSPEC_NAN: SUNSPEC_NAN, sunspecChain: sunspecChain,
    sunspecNextStart: sunspecNextStart, sunspecBlockLength: sunspecBlockLength,
    sunspecLayout: sunspecLayout, sunspecFillGroup: sunspecFillGroup, sunspecCountPoints: sunspecCountPoints,
    sunspecRepeatsFromL: sunspecRepeatsFromL, sunspecDecode: sunspecDecode, parseRegisterDump: parseRegisterDump,
    toHomeAssistant: toHomeAssistant, toTelegraf: toTelegraf, toPython: toPython, toVirtualDevice: toVirtualDevice,
    buildImage: buildImage, sampleRaw: sampleRaw, parseCSV: parseCSV, registersFromCSV: registersFromCSV,
    crc16: crc16, lrc: lrc, hex2: hex2, toHex: toHex, parseHex: parseHex, buildPDU: buildPDU, frame: frame,
    unframe: unframe, describePDU: describePDU, FC_NAMES: FC_NAMES, EXC: EXC,
    pollTime: pollTime, groupReads: groupReads, findInterpretation: findInterpretation
  };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.MI = api;
})(typeof window !== 'undefined' ? window : this);
