"""Integration tools for easymodbus.com: the register-map config generator and four calculators.

build_site.py calls register(TOOLS) to add the pages and write_index(write) to publish a small model
index (integration-index.json) that the generator page uses. All logic lives in js/modbus-integrations.js
(the same file the tests under tools/integration_tests run); the pages only wire up inputs and outputs.
"""
import glob
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "register_data")

EXTRA_CSS = """<style>
  [hidden]{display:none!important}
  .tool textarea{width:100%;min-height:9rem;padding:.6rem .7rem;font-size:.9rem;font-family:"IBM Plex Mono",ui-monospace,monospace;
    color:var(--fg);background:var(--code);border:1px solid var(--line);border-radius:8px;resize:vertical}
  .tool textarea.out{min-height:22rem;font-size:.8rem;white-space:pre;overflow:auto}
  .tool h3{margin:1.4rem 0 .4rem;font-size:1rem}
  .tool .btns{display:flex;gap:.6rem;flex-wrap:wrap;margin-top:.8rem}
  .tool .btns button{margin-top:0}
  .tool button.alt{background:transparent;color:var(--accent);border:1px solid var(--accent)}
  .tool .tabs{display:flex;gap:.4rem;flex-wrap:wrap;margin:.6rem 0 .8rem}
  .tool .tabs button{margin-top:0;background:transparent;color:var(--muted);border:1px solid var(--line)}
  .tool .tabs button[aria-selected="true"]{background:var(--accent);color:var(--ink);border-color:var(--accent)}
  .tool .cg-msg{min-height:1.2rem;margin:.6rem 0 0;color:var(--muted)}
  .tool .cg-msg.bad,.tool .err{color:#ff8a7a}
  .tool .err{min-height:1.1rem;margin:.6rem 0 0;font-size:.9rem}
  .tool .scroll{max-height:24rem;overflow:auto;border:1px solid var(--line);border-radius:8px;margin-top:.6rem}
  .tool .scroll table{margin:0;width:100%}
  .tool .scroll td,.tool .scroll th{padding:.3rem .55rem;font-size:.82rem;text-align:left}
  .tool ul.notes{margin:.8rem 0 0;padding-left:1.1rem;color:var(--muted);font-size:.9rem}
  .tool .fb-hex{display:block;font-size:1.05rem;padding:.8rem 1rem;margin:1rem 0 .4rem;word-break:break-all;background:var(--code);border-radius:8px;color:var(--accent)}
  .tool .pt-big{font-size:1.1rem;font-weight:700;color:#fff;margin:1.2rem 0 .2rem}
  .tool .fd-checks{list-style:none;padding:0;margin:.8rem 0}
  .tool .fd-checks .ok{color:#7fd99a}.tool .fd-checks .bad{color:#ff8a7a}
  .tool .hint{color:var(--muted);font-size:.8rem;margin:.25rem 0 0}
  .tool .seg{display:flex;gap:.5rem;margin:.2rem 0 .8rem}
  .tool .seg button{margin-top:0}
  .badge-beta{display:inline-block;font-family:"IBM Plex Mono",monospace;font-size:.68rem;letter-spacing:.12em;text-transform:uppercase;
    color:var(--accent);border:1px solid var(--accent);border-radius:6px;padding:.1rem .4rem;vertical-align:middle;margin-left:.4rem}
</style>
"""

SCRIPTS = '<script src="js/modbus-integrations.js"></script>\n<script src="js/%s.js"></script>\n'

CONFIG_TOOL = EXTRA_CSS + """
<div class="tool" id="cg">
  <h2 style="margin-top:0">1. Pick a device</h2>
  <div class="seg">
    <button type="button" id="cg-source-lib">Register-map library</button>
    <button type="button" id="cg-source-csv" class="alt">My own table (CSV)</button>
  </div>
  <div id="cg-lib">
    <div class="row">
      <div><label for="cg-mfr">Manufacturer</label><select id="cg-mfr"><option value="">Loading&hellip;</option></select></div>
      <div><label for="cg-model">Model</label><select id="cg-model"><option value="">Choose a model&hellip;</option></select></div>
    </div>
  </div>
  <div id="cg-csvbox" hidden>
    <label for="cg-file">CSV file</label><input type="file" id="cg-file" accept=".csv,text/csv,text/plain">
    <label for="cg-paste">&hellip;or paste the CSV</label>
    <textarea id="cg-paste" spellcheck="false" placeholder="Table,Wire address (0-based),Name,Data type,Registers,Word order,Scale,Offset,Units,Access
Holding register,0,Supply temperature,INT16,1,,0.1,0,&deg;C,Read"></textarea>
    <div class="btns"><button type="button" id="cg-load-paste">Load table</button></div>
    <p class="hint">Easiest start: download any CSV from the <a href="modbus-register-maps/index.html">library</a>, edit it, load it here. Needs a wire address and a data type per row; table, registers, word order, scale, offset, units and access are optional.</p>
    <div id="cg-csv-errors" class="err"></div>
  </div>
  <p class="cg-msg" id="cg-msg"></p>

  <div id="cg-regs-wrap" hidden>
    <h2>2. Pick registers for <span id="cg-model-title"></span></h2>
    <div class="row">
      <div style="flex:2 1 240px"><label for="cg-filter">Search</label><input id="cg-filter" type="search" placeholder="name, address, unit&hellip;"></div>
    </div>
    <div class="btns">
      <button type="button" class="alt" id="cg-starter">Starter set</button>
      <button type="button" class="alt" id="cg-ro">All readable</button>
      <button type="button" class="alt" id="cg-all">Everything</button>
      <button type="button" class="alt" id="cg-none">None</button>
    </div>
    <p class="hint" id="cg-count"></p>
    <div class="scroll"><table><thead><tr><th></th><th>Name</th><th>Table</th><th>Address</th><th>Type</th><th>Units</th><th>Access</th></tr></thead><tbody id="cg-rows"></tbody></table></div>
    <p class="hint" id="cg-more" hidden></p>
  </div>

  <div id="cg-out-wrap" hidden>
    <h2>3. Connection</h2>
    <div class="row">
      <div><label for="cg-transport">Link</label><select id="cg-transport"><option value="tcp">Modbus TCP (Ethernet)</option><option value="serial">Serial RTU (RS-485)</option></select></div>
      <div><label for="cg-unit">Unit / slave id</label><input id="cg-unit" type="number" min="0" max="255" value="1"></div>
      <div><label for="cg-scan">Poll every (s)</label><input id="cg-scan" type="number" min="1" value="30"></div>
    </div>
    <div class="row" id="cg-tcp">
      <div style="flex:2 1 240px"><label for="cg-host">Device IP address</label><input id="cg-host" value="192.168.1.50"></div>
      <div><label for="cg-port">TCP port</label><input id="cg-port" type="number" value="502"></div>
    </div>
    <div class="row" id="cg-ser" hidden>
      <div><label for="cg-serial">Serial port</label><input id="cg-serial" value="COM3" placeholder="COM3 or /dev/ttyUSB0"></div>
      <div><label for="cg-baud">Baud</label><input id="cg-baud" type="number" value="9600"></div>
      <div><label for="cg-parity">Parity</label><select id="cg-parity"><option value="N">None (2 stop bits)</option><option value="E">Even</option><option value="O">Odd</option></select></div>
    </div>
    <div class="row">
      <div><label for="cg-slavekey">Home Assistant unit-id key</label><select id="cg-slavekey"><option value="slave">slave (works on every version)</option><option value="device_address">device_address (newer versions)</option></select></div>
    </div>

    <h2>4. Your file</h2>
    <div class="tabs" role="tablist">
      <button type="button" class="cg-tab" data-tab="ha" aria-selected="true">Home Assistant</button>
      <button type="button" class="cg-tab" data-tab="py" aria-selected="false">Python reader</button>
      <button type="button" class="cg-tab" data-tab="sim" aria-selected="false">Virtual device</button>
      <button type="button" class="cg-tab" data-tab="tg" id="cg-tab-tg" aria-selected="false" hidden>Telegraf (alpha)</button>
    </div>
    <label for="cg-out" style="margin-top:0">Output</label>
    <textarea id="cg-out" class="out" readonly spellcheck="false"></textarea>
    <div class="btns"><button type="button" id="cg-copy">Copy</button><button type="button" class="alt" id="cg-download">Download file</button></div>
    <ul class="notes" id="cg-notes"></ul>
  </div>
  <noscript><p>This tool needs JavaScript.</p></noscript>
</div>
""" + SCRIPTS % "mi-config-ui"

FRAME_TOOL = EXTRA_CSS + """
<div class="tool" id="fb">
  <h2 style="margin-top:0">Build a request</h2>
  <div class="row">
    <div><label for="fb-mode">Framing</label><select id="fb-mode"><option value="rtu">RTU (serial, CRC)</option><option value="tcp">TCP (MBAP header)</option><option value="ascii">ASCII (LRC)</option></select></div>
    <div><label for="fb-unit">Unit id</label><input id="fb-unit" value="1"></div>
    <div><label for="fb-fc">Function</label><select id="fb-fc">
      <option value="3">03 Read holding registers</option><option value="4">04 Read input registers</option>
      <option value="1">01 Read coils</option><option value="2">02 Read discrete inputs</option>
      <option value="6">06 Write single register</option><option value="16">16 Write multiple registers</option>
      <option value="5">05 Write single coil</option><option value="15">15 Write multiple coils</option></select></div>
  </div>
  <div class="row">
    <div><label for="fb-addr">Start address (0-based wire)</label><input id="fb-addr" value="0"></div>
    <div id="fb-qty-row"><label for="fb-qty">Quantity</label><input id="fb-qty" value="10"></div>
    <div id="fb-val-row" hidden><label for="fb-val">Value</label><input id="fb-val" value="1"><p class="hint" id="fb-val-hint"></p></div>
    <div id="fb-tid-row" hidden><label for="fb-tid">Transaction id</label><input id="fb-tid" value="1"></div>
  </div>
  <div id="fb-vals-row" hidden><label for="fb-vals">Values</label><textarea id="fb-vals" style="min-height:4rem" spellcheck="false">10 258</textarea><p class="hint" id="fb-vals-hint"></p></div>
  <div class="err" id="fb-err"></div>
  <div id="fb-out"></div>
  <div class="btns"><button type="button" id="fb-copy" hidden>Copy hex</button></div>

  <h2>Decode a frame</h2>
  <label for="fd-in">Paste hex bytes (or an ASCII frame starting with a colon)</label>
  <textarea id="fd-in" spellcheck="false" placeholder="01 03 00 00 00 0A C5 CD"></textarea>
  <div class="row">
    <div><label for="fd-mode">Framing</label><select id="fd-mode"><option value="auto">Detect</option><option value="rtu">RTU</option><option value="tcp">TCP</option></select></div>
    <div><label for="fd-kind">It is a</label><select id="fd-kind"><option value="auto">Detect</option><option value="request">Request</option><option value="response">Response</option></select></div>
  </div>
  <div class="btns"><button type="button" class="alt" id="fd-use">Use the frame built above</button></div>
  <div class="err" id="fd-err"></div>
  <div id="fd-out"></div>
</div>
""" + SCRIPTS % "mi-calc-ui"

POLL_TOOL = EXTRA_CSS + """
<div class="tool">
  <div class="row">
    <div><label for="pt-baud">Baud rate</label><input id="pt-baud" type="number" value="9600" min="300"></div>
    <div><label for="pt-parity">Parity</label><select id="pt-parity"><option value="N">None</option><option value="E">Even</option><option value="O">Odd</option></select></div>
    <div><label for="pt-stop">Stop bits</label><select id="pt-stop"><option value="1">1</option><option value="2" selected>2</option></select></div>
  </div>
  <div class="row">
    <div><label for="pt-dev">Devices on the bus</label><input id="pt-dev" type="number" value="1" min="1" max="247"></div>
    <div><label for="pt-req">Requests per device</label><input id="pt-req" type="number" value="1" min="1"></div>
    <div><label for="pt-qty">Registers per request</label><input id="pt-qty" type="number" value="10" min="1"></div>
  </div>
  <div class="row">
    <div><label for="pt-fc">Read type</label><select id="pt-fc"><option value="3">Registers (03/04)</option><option value="1">Coils / inputs (01/02)</option></select></div>
    <div><label for="pt-turn">Device turnaround (ms)</label><input id="pt-turn" type="number" value="10" min="0"></div>
  </div>
  <div class="err" id="pt-err"></div>
  <div id="pt-out"></div>
</div>
""" + SCRIPTS % "mi-calc-ui"

GROUP_TOOL = EXTRA_CSS + """
<div class="tool">
  <label for="rg-in">Registers you need, one per line: address, then an optional length or data type</label>
  <textarea id="rg-in" spellcheck="false" style="min-height:11rem">40001 float32
40003 float32
40005 uint16
40011 int32
40101 uint16
40102 uint16</textarea>
  <p class="hint">Examples: <code>100</code> &middot; <code>100 2</code> &middot; <code>40101 float32</code> &middot; lines starting with # are ignored.</p>
  <div class="row">
    <div><label for="rg-fmt">Address style</label><select id="rg-fmt"><option value="modicon">Modicon (40001, 30001, 400001&hellip;)</option><option value="wire">0-based wire address</option><option value="1based">1-based register number</option></select></div>
    <div><label for="rg-table">Table (for wire / 1-based)</label><select id="rg-table"><option value="holding_register">Holding registers</option><option value="input_register">Input registers</option><option value="coil">Coils</option><option value="discrete_input">Discrete inputs</option></select></div>
  </div>
  <div class="row">
    <div><label for="rg-baud">Baud rate</label><input id="rg-baud" type="number" value="9600"></div>
    <div><label for="rg-turn">Device turnaround (ms)</label><input id="rg-turn" type="number" value="10"></div>
    <div><label for="rg-gap">Largest gap to read through</label><input id="rg-gap" placeholder="auto"></div>
    <div><label for="rg-max">Largest read (optional)</label><input id="rg-max" placeholder="125"></div>
  </div>
  <div class="err" id="rg-err"></div>
  <div id="rg-out"></div>
</div>
""" + SCRIPTS % "mi-calc-ui"

FIND_TOOL = EXTRA_CSS + """
<div class="tool">
  <div class="row">
    <div style="flex:2 1 260px"><label for="wf-regs">The register values you read (1 to 4)</label><input id="wf-regs" value="0x8000 0x4366" placeholder="17254 32768"></div>
    <div><label for="wf-exp">The value you expect</label><input id="wf-exp" value="230.5"></div>
    <div><label for="wf-tol">Tolerance (%)</label><input id="wf-tol" type="number" value="1" min="0"></div>
  </div>
  <p class="hint">Decimal or 0x hex, separated by spaces. Use the numbers your tool shows for the raw registers, in the order they were read.</p>
  <div class="err" id="wf-err"></div>
  <div id="wf-out"></div>
</div>

<div class="tool" id="si">
  <h2 style="margin-top:0">Sensor calibration: slope and intercept</h2>
  <p>Measure two known points. Get the numbers that turn the sensor's raw reading into the real value.</p>
  <div class="row">
    <div><label for="si-x1">Point 1: raw reading</label><input id="si-x1" inputmode="decimal" placeholder="e.g. 4"></div>
    <div><label for="si-y1">Point 1: real value</label><input id="si-y1" inputmode="decimal" placeholder="e.g. 0"></div>
  </div>
  <div class="row">
    <div><label for="si-x2">Point 2: raw reading</label><input id="si-x2" inputmode="decimal" placeholder="e.g. 20"></div>
    <div><label for="si-y2">Point 2: real value</label><input id="si-y2" inputmode="decimal" placeholder="e.g. 100"></div>
  </div>
  <div class="row">
    <div><label for="si-test">Try a raw reading (optional)</label><input id="si-test" inputmode="decimal"></div>
  </div>
  <div class="err" id="si-err"></div>
  <div id="si-out"></div>
</div>
""" + SCRIPTS % "mi-calc-ui"


def register(TOOLS):
    TOOLS.extend([
        dict(
            slug="modbus-config-generator",
            title="Modbus register map to Home Assistant, Python and virtual device | Easy Modbus",
            question="Modbus register map to Home Assistant YAML, Python reader and virtual device",
            description="Pick a device from the register-map library (or load your own CSV) and get a Home Assistant Modbus configuration, a pymodbus reader script, or a virtual Modbus TCP device to test with. Free, runs in your browser.",
            intro_html="""<p>Typing a register map into another system by hand is where the mistakes come from: one wrong
    word order and a voltage reads as nonsense. This page takes a verified map from the library, or your own CSV,
    and writes the file for you. <span class="badge-beta">Beta</span></p>
    <ul>
      <li><strong>Home Assistant:</strong> a ready <code>modbus:</code> block with address, data type, scale, units and word order for each register you tick.</li>
      <li><strong>Python reader:</strong> a short pymodbus script that reads every ticked register and prints the real values.</li>
      <li><strong>Virtual device:</strong> a Modbus TCP server (standard-library Python, nothing to install) that answers from the map, so you can build and test a gateway, BMS or dashboard before the real unit arrives.</li>
    </ul>
    <p>Nothing is uploaded: the map is read in your browser and the file is built there. Test any generated file on a spare system before you rely on it.</p>""",
            tool_html=CONFIG_TOOL,
            related=[
                ("modbus-address-converter", "Modbus address converter (40001 &harr; 0)"),
                ("modbus-float-decoder", "Modbus float and byte-order decoder"),
                ("modbus-read-grouping-optimizer", "Modbus read-grouping optimizer"),
                ("modbus-register-maps/index", "Modbus register-map library"),
            ],
        ),
        dict(
            slug="modbus-frame-builder-decoder",
            title="Modbus frame builder and decoder (RTU, TCP, ASCII, CRC) | Easy Modbus",
            question="Modbus frame builder and decoder",
            description="Build a Modbus request as RTU, TCP or ASCII with the CRC or LRC filled in, or paste hex from a capture and see every field, the checksum result and the register values. Free, in your browser.",
            intro_html="""<p>Build any common request and get the exact bytes with the CRC (RTU), MBAP header (TCP) or LRC (ASCII)
    already worked out, or paste a frame from a serial monitor or Wireshark and see what it says: unit, function,
    address, quantity, exception codes, whether the checksum is right, and the register values with 32-bit readings
    beside them. <span class="badge-beta">Beta</span></p>""",
            tool_html=FRAME_TOOL,
            related=[
                ("guides/modbus-exception-codes", "What do Modbus exception codes mean?"),
                ("guides/modbus-function-codes-explained", "What are Modbus function codes?"),
                ("modbus-float-decoder", "Modbus float and byte-order decoder"),
                ("modbus-poll-time-calculator", "Modbus poll-time calculator"),
            ],
        ),
        dict(
            slug="modbus-poll-time-calculator",
            title="Modbus RTU poll-time calculator (baud, devices, registers) | Easy Modbus",
            question="Modbus RTU poll-time calculator",
            description="Work out how long one full poll of an RS-485 Modbus RTU bus takes from baud rate, parity, number of devices, registers per request and device turnaround. Free, in your browser.",
            intro_html="""<p>How often can a serial Modbus bus really be polled? The answer comes from character time, the silent gap
    between frames, the size of each request and reply, and how long the devices take to answer. Enter your numbers
    and get the time for one pass over every device, the fastest scan rate, and how much of that time the wire
    actually carries data. <span class="badge-beta">Beta</span></p>""",
            tool_html=POLL_TOOL,
            related=[
                ("modbus-read-grouping-optimizer", "Modbus read-grouping optimizer"),
                ("guides/find-modbus-baud-rate-parity", "How do I find a Modbus device's baud rate and parity?"),
                ("modbus-frame-builder-decoder", "Modbus frame builder and decoder"),
            ],
        ),
        dict(
            slug="modbus-read-grouping-optimizer",
            title="Modbus read-grouping optimizer: fewest requests for a register list | Easy Modbus",
            question="Modbus read-grouping optimizer",
            description="Paste the registers you need and get the fewest Modbus read requests that cover them, honouring the 125-register limit and a sensible gap. Free, runs in your browser.",
            intro_html="""<p>Reading 40 registers one at a time can be several times slower than reading them in a handful of blocks, but a block
    that crosses an unmapped address makes some devices answer with an error. Paste what you need; this finds the
    smallest number of requests, reads through small gaps only where that is cheaper than a new request at your baud
    rate, and shows the time saved. <span class="badge-beta">Beta</span></p>""",
            tool_html=GROUP_TOOL,
            related=[
                ("modbus-poll-time-calculator", "Modbus poll-time calculator"),
                ("modbus-address-converter", "Modbus address converter (40001 &harr; 0)"),
                ("guides/modbus-function-codes-explained", "What are Modbus function codes?"),
            ],
        ),
        dict(
            slug="modbus-word-order-finder",
            title="Modbus word-order and scale finder (ABCD, CDAB) | Easy Modbus",
            question="Modbus word-order and scale finder",
            description="Enter the raw register values and the number the device display shows, and find which data type, word order (ABCD, CDAB, BADC, DCBA) and scale gives that number. Free, in your browser.",
            intro_html="""<p>You can read the registers but not the manual. If you know roughly what the value should be (the number on the
    device's display, say), enter the raw registers and it tries 16-bit, 32-bit and 64-bit integers and floats in all
    four word orders and common scales, and lists the readings that land on your number. <span class="badge-beta">Beta</span></p>""",
            tool_html=FIND_TOOL,
            related=[
                ("modbus-float-decoder", "Modbus float and byte-order decoder"),
                ("modbus-address-converter", "Modbus address converter (40001 &harr; 0)"),
                ("guides/modbus-address-off-by-one", "Why is my Modbus address off by one?"),
            ],
        ),
    ])


def write_index(write):
    """Small model index for the generator page: [{mfr, model, path}] with relative paths."""
    rows = []
    for p in sorted(glob.glob(os.path.join(DATA_DIR, "*", "*.json"))):
        with open(p, encoding="utf-8") as f:
            m = json.load(f)
        rows.append({"mfr": m["manufacturer"], "model": m["model"],
                     "path": "modbus-register-maps/%s/%s" % (m["manufacturer_slug"], m["model_slug"])})
    rows.sort(key=lambda r: (r["mfr"].lower(), r["model"].lower()))
    write("integration-index.json", json.dumps(rows, ensure_ascii=False, separators=(",", ":")) + "\n")
    return len(rows)
