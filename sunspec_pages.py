"""SunSpec model reference pages: /sunspec/ (index) and /sunspec/model-N (one page per official SunSpec model), each
with the full point table, offsets, repeating groups, scale factors, enum values, and CSV + JSON downloads.

Source: the SunSpec Alliance model definitions in tools_data/sunspec_json (copied unchanged from
github.com/sunspec/models, Apache License 2.0). Offsets are computed here, independently of js/modbus-integrations.js;
tools/integration_tests checks both against pysunspec2.

build_site.py calls build(write, page) and gets back (paths for the sitemap, lines for llms.txt).
"""
import csv
import glob
import html
import io
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "tools_data", "sunspec_json")
BASE_URL = "https://easymodbus.com"
GITHUB = "https://github.com/sunspec/models/blob/master/json/model_%d.json"

NI = {  # SunSpec "not implemented" values by point type
    "int16": "0x8000 (-32768)", "sunssf": "0x8000 (-32768)", "uint16": "0xFFFF", "count": "0xFFFF",
    "enum16": "0xFFFF", "bitfield16": "0xFFFF", "acc16": "0", "int32": "0x80000000", "uint32": "0xFFFFFFFF",
    "enum32": "0xFFFFFFFF", "bitfield32": "0xFFFFFFFF", "acc32": "0", "ipaddr": "0", "int64": "0x8000000000000000",
    "uint64": "0xFFFFFFFFFFFFFFFF", "acc64": "0", "ipv6addr": "0", "float32": "NaN (0x7FC00000)",
    "float64": "NaN", "string": "all zeros (empty)", "eui48": "FF:FF:FF:FF:FF:FF", "pad": "-",
}
TYPE_TEXT = {
    "int16": "signed 16-bit", "uint16": "unsigned 16-bit", "count": "unsigned 16-bit count", "acc16": "16-bit accumulator",
    "enum16": "16-bit enum", "bitfield16": "16-bit bit field", "sunssf": "scale factor (signed 16-bit)",
    "int32": "signed 32-bit", "uint32": "unsigned 32-bit", "acc32": "32-bit accumulator", "enum32": "32-bit enum",
    "bitfield32": "32-bit bit field", "int64": "signed 64-bit", "uint64": "unsigned 64-bit", "acc64": "64-bit accumulator",
    "float32": "32-bit float", "float64": "64-bit float", "string": "text", "pad": "padding", "ipaddr": "IPv4 address",
    "ipv6addr": "IPv6 address", "eui48": "MAC address (EUI-48)",
}

FAMILIES = [
    ((1, 2), "Common and aggregator",
     "Model 1 (Common) comes first on every SunSpec device: maker, model, serial number, firmware and the device address. "
     "Model 2 groups several devices behind one address."),
    ((3, 9), "Security",
     "Models for signed and encrypted reads and writes and for certificates. Few field devices implement them."),
    ((10, 19), "Communication interfaces",
     "Network and serial settings of the device itself: Ethernet, IPv4, IPv6, proxy, serial, cellular and PPP."),
    ((101, 113), "Inverters",
     "The measurement models of an inverter. 101, 102 and 103 send whole numbers plus scale-factor registers "
     "(single phase, split phase, three phase); 111, 112 and 113 carry the same values as 32-bit floats."),
    ((120, 145), "Inverter ratings, settings and grid functions",
     "Nameplate ratings (120), basic settings (121), status (122), immediate controls such as a power limit (123), "
     "storage control (124) and the older grid-support curves (126-145). Many of these points are writable."),
    ((160, 160), "Multiple MPPT",
     "One block per MPPT input (PV string): DC current, voltage, power and energy for each."),
    ((201, 220), "Meters",
     "AC energy meters. 201-204 send whole numbers plus scale factors (single phase, split phase, wye, delta); "
     "211-214 carry the same values as floats; 220 is a signed meter reading."),
    ((302, 308), "Weather and irradiance",
     "Irradiance, module temperature, inclination, GPS position and weather-station readings."),
    ((401, 404), "String combiners", "DC string combiner boxes: current per input string, plus voltage and power for the advanced models."),
    ((501, 502), "Solar modules", "Measurements from a single PV module, such as module-level power electronics."),
    ((601, 601), "Trackers", "Solar tracker controller: tracker type, angles and per-tracker status."),
    ((701, 715), "DER models (700 series)",
     "The newer distributed energy resource (DER) models. Their points carry IEEE 1547-2018 references: AC and DC "
     "measurements (701, 714), ratings and settings (702), enter service (703), AC controls (704), grid-support curves "
     "(705-712), storage capacity (713) and control (715). Newer inverters and batteries expose these, sometimes alongside "
     "or instead of 101-124."),
    ((801, 809), "Batteries",
     "Battery models: base model (802), lithium-ion bank, string and module (803-805) and flow batteries (806-809). "
     "Model 801 is deprecated."),
    ((63000, 63999), "Test models", "SunSpec's own test models, used to test software. Real devices don't use them."),
    ((64000, 65535), "Vendor and lab models",
     "Models 64000 and up are vendor-specific. The ones here are published in the official SunSpec repository."),
]


def family(mid):
    for (lo, hi), name, text in FAMILIES:
        if lo <= mid <= hi:
            return name, text
    return "Other", ""


def load():
    out = {}
    for f in glob.glob(os.path.join(SRC, "model_*.json")):
        with open(f, encoding="utf-8") as fh:
            d = json.load(fh)
        out[d["id"]] = d
    return dict(sorted(out.items()))


def count_of(g):
    c = g.get("count")
    if c is None:
        return 1
    if isinstance(c, str) and re.fullmatch(r"\d+", c):
        return int(c)
    return c


def size(points):
    return sum(int(p.get("size", 1)) for p in points)


def group_len(g, counts=None, reps=1):
    """Registers in ONE instance of group g, with every count = counts.get(name, 1) and count-0 groups = reps."""
    counts = counts or {}
    n = size(g["points"])
    for s in g.get("groups", []):
        c = count_of(s)
        k = reps if c == 0 else (counts.get(c, 1) if isinstance(c, str) else c)
        n += group_len(s, counts, reps) * k
    return n


def length_formula(g, top=True):
    """L as text, e.g. '13 + NCrv x (8 + NPt x 2)'."""
    fixed = size(g["points"]) - (2 if top else 0)
    parts = [str(fixed)]
    for s in g.get("groups", []):
        c = count_of(s)
        inner = length_formula(s, top=False)
        inner = inner if inner.isdigit() else "(" + inner + ")"
        if c == 1:
            parts.append(inner)
        elif c == 0:
            parts.append("n &times; " + inner)
        elif isinstance(c, int):
            parts.append("%d &times; %s" % (c, inner))
        else:
            parts.append("%s &times; %s" % (c, inner))
    if len(parts) == 1:
        return parts[0]
    if parts[0] == "0":
        parts = parts[1:]
    return " + ".join(parts)


def flat_rows(d):
    """Every point of the model with all counts = 1 and count-0 groups repeated once.
    Row = dict(path, off (from the ID register), rel (from the start of its group instance), p)."""
    rows = []
    off = [0]

    def emit(g, path, gdefs):
        start = off[0]
        for p in g["points"]:
            rows.append(dict(path=path, off=off[0], rel=off[0] - start, p=p, gdefs=gdefs))
            off[0] += int(p.get("size", 1))
        for s in g.get("groups", []):
            emit(s, path + [s["name"]], gdefs + [(s["name"], s)])

    emit(d["group"], [], [])
    return rows


def symbols_text(p):
    syms = p.get("symbols") or []
    if not syms:
        return ""
    word = "Bit" if p["type"].startswith("bitfield") else ""
    items = []
    for s in syms:
        lab = s.get("label") or ""
        nm = s["name"]
        txt = "%s%s = %s" % (word + " " if word else "", s["value"], html.escape(nm))
        if lab and lab.replace(" ", "").lower() != nm.replace("_", "").lower():
            txt += " (" + html.escape(lab) + ")"
        items.append(txt)
    return "; ".join(items)


def esc(s):
    return html.escape(str(s or ""))


def downloads(d):
    """CSV + JSON rows for one model (one instance of each group)."""
    rows = []
    for r in flat_rows(d):
        p = r["p"]
        rows.append({
            "group": "/".join(r["path"]), "offset": r["off"], "offset_in_group": r["rel"], "name": p["name"],
            "label": p.get("label") or "", "type": p["type"], "size": int(p.get("size", 1)), "units": p.get("units") or "",
            "scale_factor": p.get("sf") if p.get("sf") is not None else "", "access": p.get("access") or "R",
            "mandatory": p.get("mandatory") or "O", "static": p.get("static") or "D",
            "not_implemented": NI.get(p["type"], ""), "description": p.get("desc") or "",
            "values": "; ".join("%s=%s" % (s["value"], s["name"]) for s in (p.get("symbols") or [])),
        })
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()), lineterminator="\r\n")
    w.writeheader()
    w.writerows(rows)
    groups = []

    def walk(g, path):
        for s in g.get("groups", []):
            c = count_of(s)
            groups.append({"group": "/".join(path + [s["name"]]),
                           "repeats": "until L is used up" if c == 0 else (c if isinstance(c, int) else "value of " + c),
                           "registers_per_instance": group_len(s)})
            walk(s, path + [s["name"]])

    walk(d["group"], [])
    js = {"model": d["id"], "name": d["group"]["name"], "label": d["group"].get("label") or "",
          "description": d["group"].get("desc") or "", "length": length_formula(d["group"]).replace("&times;", "x"),
          "groups": groups, "points": rows,
          "source": "SunSpec Alliance model definitions, https://github.com/sunspec/models (Apache License 2.0). "
                    "Flattened by easymodbus.com: offsets added, one instance of each repeating group."}
    return buf.getvalue(), json.dumps(js, indent=2, ensure_ascii=False) + "\n"


def model_body(d, ids):
    g = d["group"]
    mid = d["id"]
    fam, fam_text = family(mid)
    rows = flat_rows(d)
    pts = [r["p"] for r in rows]
    n_sf = sum(1 for p in pts if p["type"] == "sunssf")
    n_rw = sum(1 for p in pts if (p.get("access") or "R") == "RW")
    n_mand = sum(1 for p in pts if p.get("mandatory") == "M")
    has_groups = bool(g.get("groups"))
    fixedL = None if has_groups else size(g["points"]) - 2
    floats = any(p["type"] in ("float32", "float64") for p in pts)
    std = sorted({s for p in pts for s in (p.get("standards") or [])})

    facts = [("Model ID", str(mid)), ("Family", fam),
             ("Length L (registers after ID and L)", str(fixedL) if fixedL is not None else length_formula(g)),
             ("Points", "%d (%d mandatory)" % (len(pts), n_mand)),
             ("Scale-factor registers", str(n_sf)),
             ("Writable points", str(n_rw))]
    if std:
        facts.append(("Standards referenced", ", ".join(std)))
    facts_html = "\n".join("    <tr><th>%s</th><td>%s</td></tr>" % (esc(a), b if "&times;" in b else esc(b)) for a, b in facts)

    parts = []
    parts.append("  <table>\n%s\n  </table>" % facts_html)
    if fam_text:
        parts.append("  <p>%s</p>" % esc(fam_text))
    if mid == 801 or "DEPRECATED" in (g.get("label") or "").upper():
        parts.append('  <div class="callout"><p><strong>Deprecated.</strong> SunSpec marks this model as deprecated. New devices use model 802 and the 803-805 battery models instead.</p></div>')
    if "DRAFT" in (g.get("label") or "").upper():
        parts.append('  <div class="callout"><p><strong>Draft.</strong> SunSpec still labels this model a draft, so devices may differ.</p></div>')
    if n_rw:
        parts.append('  <div class="callout"><p><strong>%d writable point%s.</strong> Writing these changes how the device runs '
                     '(limits, modes, settings). Read them freely; write only when you know what the site was approved for. '
                     'Our Home Assistant generator leaves them out unless you tick the box.</p></div>' % (n_rw, "" if n_rw == 1 else "s"))

    # how to address it
    parts.append("  <h2>Finding it on a device</h2>")
    parts.append("""  <p>A SunSpec device starts with the text <code>SunS</code> in two registers at its base address
  (usually wire address 40000, documented as 40001; some devices use 0 or 50000). Model 1 follows, then each model in turn: an ID
  register, a length register L, and L registers of points. A model with ID 0xFFFF ends the chain. The point table below gives
  each point's <strong>offset from the model's ID register</strong>, so a point's wire address is the model's start address plus its offset.</p>
  <p>Model %d's ID register reads <code>%d</code>%s.</p>""" % (
        mid, mid, (" and the register after it (L) reads <code>%d</code>" % fixedL) if fixedL is not None else
        ", and L depends on how many times its groups repeat (see below)"))
    if mid == 1:
        parts.append("  <p>Many devices made before the current definition report L = 65 for this model, not 66: they leave out the "
                     "final padding register. Every later model then starts one register earlier. Always read L from the device.</p>")
    parts.append("""  <ul>
    <li><a href="../sunspec-register-dump-reader.html">Paste a register read into the dump reader</a> to see which models a device has and decode them.</li>
    <li><a href="../sunspec-home-assistant-generator.html?models=%s">Make a Home Assistant file with this model</a> (scale factors applied, read-only by default).</li>
    <li>Download this table: <a href="model-%d.csv">CSV</a> or <a href="model-%d.json">JSON</a>.</li>
  </ul>""" % ("1" if mid == 1 else "1,%d" % mid, mid, mid))

    if n_sf and not floats:
        parts.append("""  <h2>Scale factors</h2>
  <p>Most values in this model are whole numbers. The real value is the number times 10 to the power of the scale factor named in the
  table: a reading of 2311 with a scale factor of -1 is 231.1. A scale factor of 0x8000 means "not implemented". Scale factors are
  usually fixed, but read them at least once after every restart.</p>""")
    elif n_sf:
        parts.append("""  <h2>Scale factors</h2>
  <p>Points with a scale factor named in the table are whole numbers: multiply by 10 to the power of the scale factor. Float points need no scaling.</p>""")

    present = []
    for p in pts:
        if p["type"] not in present and p["type"] != "pad":
            present.append(p["type"])
    parts.append("  <h2>Not-implemented values</h2>\n  <p>A device that doesn't support an optional point fills it with a fixed value. In this model:</p>\n  <table>\n    <tr><th>Type</th><th>Means</th><th>Not implemented</th></tr>\n%s\n  </table>" % "\n".join(
        "    <tr><td><code>%s</code></td><td>%s</td><td>%s</td></tr>" % (esc(t), esc(TYPE_TEXT.get(t, t)), esc(NI.get(t, "-"))) for t in present))

    # point tables: top level, then each group
    def table(rs, rel):
        out = ['  <div class="scroll-x"><table class="pts">',
               "    <tr><th>Offset</th><th>Name</th><th>Type (size)</th><th>Units, scale factor</th><th>Access</th><th>Description</th></tr>"]
        for r in rs:
            p = r["p"]
            desc = esc(p.get("label") or "")
            d2 = p.get("desc") or ""
            if d2 and d2 != p.get("label"):
                desc += ("<br>" if desc else "") + '<span class="muted">' + esc(d2) + "</span>"
            sy = symbols_text(p)
            if sy:
                desc += '<br><span class="muted">' + ("Bits: " if p["type"].startswith("bitfield") else "Values: ") + sy + "</span>"
            us = [x for x in (esc(p.get("units") or ""), esc(p.get("sf") if p.get("sf") is not None else "")) if x != ""]
            out.append('    <tr><td>%d</td><td><code>%s</code></td><td>%s (%d)</td><td>%s</td><td>%s<br><span class="muted">%s</span></td><td>%s</td></tr>' % (
                r["rel"] if rel else r["off"], esc(p["name"]), esc(p["type"]), int(p.get("size", 1)), "<br>".join(us),
                esc(p.get("access") or "R"), "required" if p.get("mandatory") == "M" else "optional", desc))
        out.append("  </table></div>")
        return "\n".join(out)

    parts.append("  <h2>Points</h2>")
    top = [r for r in rows if not r["path"]]
    parts.append(table(top, False))

    def group_sections(gr, path, start_off):
        for s in gr.get("groups", []):
            pth = path + [s["name"]]
            rs = [r for r in rows if r["path"] == pth]
            c = count_of(s)
            if c == 0:
                how = "repeats until L is used up: the number of repeats is (L - %d) / %d" % (
                    group_len(d["group"], reps=0) - 2, group_len(s))
            elif isinstance(c, int):
                how = "appears %s" % ("once" if c == 1 else "%d times" % c)
            else:
                how = "repeats as many times as the <code>%s</code> point says" % esc(c)
            first = rs[0]["off"] if rs else start_off
            parts.append("  <h3>Group <code>%s</code></h3>\n  <p>This group %s. Each instance is %d registers. Offsets below count from the start of "
                         "each instance; the first instance starts at offset %d from the model's ID register (with every count set to 1).</p>" % (
                             esc("/".join(pth)), how, group_len(s), first))
            parts.append(table(rs, True))
            group_sections(s, pth, first)

    group_sections(d["group"], [], 0)

    i = ids.index(mid)
    nav = []
    if i > 0:
        nav.append('<a href="model-%d.html">&larr; Model %d</a>' % (ids[i - 1], ids[i - 1]))
    nav.append('<a href="index.html">All SunSpec models</a>')
    if i < len(ids) - 1:
        nav.append('<a href="model-%d.html">Model %d &rarr;</a>' % (ids[i + 1], ids[i + 1]))
    parts.append('  <p class="muted">%s</p>' % " &middot; ".join(nav))
    parts.append('  <p class="muted">Source: SunSpec Alliance model definition <a href="%s">model_%d.json</a> '
                 '(Apache License 2.0). Offsets and the length formula were worked out by this site from that file and '
                 'cross-checked against the SunSpec Alliance\'s own Python library (pysunspec2).</p>' % (GITHUB % mid, mid))
    return "\n\n".join(parts), fixedL


CSS = """<style>
  .scroll-x{overflow-x:auto;margin:.6rem 0 1.2rem}
  table.pts td,table.pts th{font-size:.82rem;vertical-align:top;padding:.3rem .5rem}
  table.pts td:nth-child(2) code{white-space:nowrap}
  table.pts td:last-child{min-width:15rem}
  table.pts td:nth-child(3){white-space:nowrap}
</style>"""

UPDATED, UPDATED_HUMAN = "2026-12-05", "5 December 2026"


def dated(h):
    """page() stamps the site-wide guide date; these pages are newer."""
    h = re.sub(r'(<p class="updated">Updated )[^<]+', lambda m: m.group(1) + UPDATED_HUMAN, h, count=1)
    return re.sub(r'("date(?:Published|Modified)": ")[0-9-]+', lambda m: m.group(1) + UPDATED, h)


TITLE_MAX, DESC_MAX = 60, 155


def _short_label(label, room):
    """Cut a long model label at a word boundary, dropping a dangling '(' part."""
    out = ""
    for w in label.split():
        nxt = (out + " " + w).strip()
        if len(nxt) > room:
            break
        out = nxt
    while out.count("(") > out.count(")"):
        out = out[:out.rfind("(")].rstrip()
    if out != label and ")" in out:
        out = out[:out.rfind(")") + 1]  # end on a complete "(...)" part, e.g. "Meter (Single Phase)"
    return out.rstrip(" ,;:-") or label[:room].rstrip()


def model_title(mid, label):
    """Search title, at most TITLE_MAX characters: keyword first, brand only if it fits."""
    head = "SunSpec model %d: " % mid
    for lab in (label, _short_label(label, TITLE_MAX - len(head))):
        base = head + lab
        for t in (base + " register map | Easy Modbus", base + " | Easy Modbus", base + " register map", base):
            if len(t) <= TITLE_MAX:
                return t
    return base[:TITLE_MAX]


def model_description(mid, label, n_pts, has_groups):
    """Meta description, at most DESC_MAX characters; longer labels get the shorter wording."""
    lab = label if len(label) <= 40 else _short_label(label, 40)  # comma, not brackets: labels have their own (...)
    head = "SunSpec model %d, %s: all %d points with register offsets, types, units" % (mid, lab, n_pts)
    extra = "repeating groups" if has_groups else "not-implemented values"
    for d in (head + ", scale factors and %s. CSV/JSON download and a Home Assistant generator." % extra,
              head + " and scale factors. CSV/JSON download and a Home Assistant generator.",
              head + " and scale factors. CSV and JSON download.",
              "SunSpec model %d, %s: %d points with offsets, types, units and scale factors. CSV and JSON download." % (
                  mid, lab, n_pts)):
        if len(d) <= DESC_MAX:
            return d
    return d


def build(write, page):
    models = load()
    ids = list(models)
    paths, llms = [], []
    index_rows = {}
    for mid, d in models.items():
        g = d["group"]
        label = (g.get("label") or g["name"]).strip()
        body, fixedL = model_body(d, ids)
        fam, _ = family(mid)
        desc0 = (g.get("desc") or "").strip()
        slug = "sunspec/model-%d" % mid
        n_pts = len(flat_rows(d))
        title = model_title(mid, label)
        question = "SunSpec model %d: %s" % (mid, label)
        description = model_description(mid, label, n_pts, bool(g.get("groups")))
        def _norm(t):
            return re.sub(r"\b(model|the)\b|[^a-z0-9]", "", t.lower())
        extra = desc0 if desc0 and _norm(desc0) != _norm(label) else ""
        if extra and not extra.endswith("."):
            extra += "."
        answer = ("<p>SunSpec model %d, <strong>%s</strong>, belongs to the %s group. %s It has %d points%s. The table below lists every point "
                  "with its offset from the model's ID register, type, units, scale factor and access.</p>" % (
                      mid, esc(label), esc(fam), esc(extra), n_pts,
                      (" in %d registers after the ID and length registers (L = %d)" % (fixedL, fixedL)) if fixedL is not None
                      else ", some in groups that repeat, so its length L depends on the device"))
        related = [("sunspec/index", "All SunSpec models"),
                   ("sunspec-register-dump-reader", "SunSpec register dump reader"),
                   ("sunspec-home-assistant-generator", "SunSpec to Home Assistant generator"),
                   ("solar/index", "Solar inverter and home battery Modbus hub")]
        write(slug + ".html", dated(page(slug, title, question, answer, CSS + "\n" + body, related, description)))
        c, j = downloads(d)
        write("sunspec/model-%d.csv" % mid, c)
        write("sunspec/model-%d.json" % mid, j)
        paths.append(slug + ".html")
        llms.append("- [SunSpec model %d: %s](%s/%s): %d points, offsets, scale factors, CSV/JSON." % (mid, label, BASE_URL, slug, n_pts))
        index_rows.setdefault(fam, []).append((mid, label, str(fixedL) if fixedL is not None else "varies", n_pts))

    secs = []
    for _, fam, text in FAMILIES:
        if fam not in index_rows:
            continue
        rows = "\n".join('    <tr><td><a href="model-%d.html">%d</a></td><td><a href="model-%d.html">%s</a></td><td>%s</td><td>%d</td></tr>' % (
            m, m, m, esc(l), L, n) for m, l, L, n in index_rows[fam])
        secs.append("  <details class=\"grp\" open><summary><h2>%s</h2></summary>\n  <p>%s</p>\n  <table class=\"mt-keep idx\">\n    <tr><th>ID</th><th>Model</th><th>L</th><th>Points</th></tr>\n%s\n  </table></details>" % (
            esc(fam), esc(text), rows))
    body = """  <ul>
    <li><a href="../sunspec-register-dump-reader.html">SunSpec register dump reader</a>: paste registers read from a device, see which models it has and the decoded values.</li>
    <li><a href="../sunspec-home-assistant-generator.html">SunSpec to Home Assistant generator</a>: YAML with every scale factor applied, read-only by default.</li>
    <li><a href="../solar/index.html">Solar inverter and home battery maps</a>: verified maker register maps, SunSpec and not.</li>
  </ul>
  <h2>How a SunSpec device is laid out</h2>
  <p>The device puts <code>SunS</code> (0x5375 0x6E53) at its base address, usually wire address 40000 (documented as 40001), sometimes 0 or 50000.
  Then come the models one after another, each as an ID register, a length register L, and L registers of points, until a model with ID 0xFFFF.
  Every model below has a page with all its points, the offset of each one from the model's ID register, and CSV and JSON downloads.
  L is the number of registers after the ID and L registers; "varies" means the model has groups that repeat.</p>

%s

  <p class="muted">%d models. Source: SunSpec Alliance model definitions, <a href="https://github.com/sunspec/models">github.com/sunspec/models</a>
  (Apache License 2.0), commit 90b4a33 (20 August 2026).</p>""" % ("\n\n".join(secs), len(models))
    write("sunspec/index.html", dated(page(
        "sunspec/index", "SunSpec register maps for every model ID | Easy Modbus",
        "Every SunSpec model, point by point",
        "<p>All %d official SunSpec information models, from Common (1) and the inverter models (101-113) to meters (201-220), "
        "the 700-series DER models and batteries (801-809). Each page lists every point with its offset, type, units and scale factor, "
        "and has CSV and JSON downloads.</p>" % len(models),
        body,
        [("sunspec-register-dump-reader", "SunSpec register dump reader"),
         ("sunspec-home-assistant-generator", "SunSpec to Home Assistant generator"),
         ("solar/index", "Solar inverter and home battery Modbus hub")],
        "All %d official SunSpec Modbus models, one page each: every point with offset, type, units and scale factor, "
        "plus CSV and JSON downloads." % len(models))))
    paths.insert(0, "sunspec/index.html")
    llms.insert(0, "- [All SunSpec models](%s/sunspec/index): reference pages for every official SunSpec model." % BASE_URL)
    return paths, llms
