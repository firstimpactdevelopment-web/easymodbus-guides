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
  .tool .sd-t td{vertical-align:top}
  .tool .ss-cnt{display:inline-flex;gap:.3em;align-items:center;font-weight:normal;margin:0 .4em 0 0}.tool .ss-cnt input{width:4.5em}
  .tool a.button{display:inline-block;padding:.55rem 1rem;border-radius:8px;background:var(--accent);color:var(--ink);font-weight:600;text-decoration:none}
  .badge-beta{display:inline-block;font-family:"IBM Plex Mono",monospace;font-size:.68rem;letter-spacing:.12em;text-transform:uppercase;
    color:var(--accent);border:1px solid var(--accent);border-radius:6px;padding:.1rem .4rem;vertical-align:middle;margin-left:.4rem}
</style>
"""

SCRIPTS = '<script src="js/modbus-integrations.js"></script>\n<script src="js/%s.js"></script>\n'

CONFIG_TOOL = EXTRA_CSS + """
<div class="tool" id="cg">
  <h2 style="margin-top:0">1. Pick a device</h2>
  <div class="seg" id="cg-seg" hidden>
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
    <div class="row">
      <div style="flex:1 1 100%"><label for="cg-writes" style="display:flex;gap:.5em;align-items:flex-start;font-weight:normal"><input id="cg-writes" type="checkbox" style="width:auto;margin-top:.25em"> <span>Include writable registers (setpoints, power limits, battery commands). Off by default: the file is read-only and these are only listed in a comment. Turn on only if you know what each one does; writable coils become switches that change the device.</span></label></div>
    </div>

    <h2>4. Your file</h2>
    <div class="tabs" role="tablist">
      <button type="button" class="cg-tab" data-tab="ha" aria-selected="true">Home Assistant</button>
      <button type="button" class="cg-tab" data-tab="py" id="cg-tab-py" aria-selected="false" hidden>Python reader</button>
      <button type="button" class="cg-tab" data-tab="sim" id="cg-tab-sim" aria-selected="false" hidden>Virtual device</button>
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


SUNSPEC_TOOL = EXTRA_CSS + """
<div class="tool" id="ss">
  <h2 style="margin-top:0">1. Which SunSpec models does your device have?</h2>
  <p class="hint">Start from a preset, then match the list to your device. Most inverters: Common (1) then one inverter model.</p>
  <div class="btns">
    <button type="button" class="alt" data-preset="inverter">Three-phase inverter (1, 103)</button>
    <button type="button" class="alt" data-preset="inverter1">Single-phase inverter (1, 101)</button>
    <button type="button" class="alt" data-preset="hybrid">Hybrid with battery (1, 103, 160, 124, 802)</button>
    <button type="button" class="alt" data-preset="meter">Three-phase meter (1, 203)</button>
    <button type="button" class="alt" data-preset="fl">Float inverter (1, 113)</button>
    <button type="button" class="alt" data-preset="der">Newer DER models (1, 701, 702, 713, 714)</button>
  </div>
  <p class="hint">Not sure which models your device has? Paste a register read into the <a href="sunspec-register-dump-reader">SunSpec register dump reader</a>: it lists the chain and sends it here with every start address filled in. Every model has its own reference page: <a href="sunspec/">all SunSpec models</a>.</p>
  <div class="row" style="margin-top:1rem">
    <div><label for="ss-base">Base address ("SunS" marker)</label><input id="ss-base" type="number" min="0" max="65535" value="40000"></div>
    <div style="flex:2 1 260px"><label for="ss-auto" style="display:flex;gap:.5em;align-items:center;font-weight:normal;margin-top:1.6rem"><input id="ss-auto" type="checkbox" checked style="width:auto"> Work out each start address from the one before</label></div>
  </div>
  <p class="hint">Addresses are 0-based wire addresses, the numbers Home Assistant wants. A device that documents "40001" for the marker means base 40000.
    L is the block length your device reports in the register after the model ID. Older devices report 65 for the Common model instead of 66, which moves every later block by one.
    Some models repeat a block: MPPT inputs (160), DC ports (714, count NPrt), battery strings (803, NStr), curves and their points (705, NCrv and NPt). Set the counts your device reports.</p>
  <div class="scroll"><table>
    <thead><tr><th>Model</th><th>Start (ID register)</th><th>L</th><th>Repeats / counts</th><th></th></tr></thead>
    <tbody id="ss-rows"></tbody>
  </table></div>
  <div class="btns"><button type="button" class="alt" id="ss-add">Add a model</button></div>
  <p class="err" id="ss-err" role="alert"></p>

  <h2>2. Connection</h2>
  <div class="row">
    <div style="flex:2 1 240px"><label for="ss-host">Device IP address</label><input id="ss-host" value="192.168.1.50"></div>
    <div><label for="ss-port">TCP port</label><input id="ss-port" type="number" value="502"></div>
    <div><label for="ss-unit">Unit id</label><input id="ss-unit" type="number" min="0" max="255" value="1"></div>
    <div><label for="ss-scan">Poll every (s)</label><input id="ss-scan" type="number" min="1" value="30"></div>
  </div>
  <div class="row">
    <div><label for="ss-slavekey">Home Assistant unit-id key</label><select id="ss-slavekey"><option value="slave">slave (works on every version)</option><option value="device_address">device_address (newer versions)</option></select></div>
  </div>
  <div class="row">
    <div style="flex:1 1 100%"><label for="ss-all" style="display:flex;gap:.5em;align-items:flex-start;font-weight:normal"><input id="ss-all" type="checkbox" style="width:auto;margin-top:.25em"> <span>Every point in the chosen models (off = the key values most people want)</span></label></div>
    <div style="flex:1 1 100%"><label for="ss-writes" style="display:flex;gap:.5em;align-items:flex-start;font-weight:normal"><input id="ss-writes" type="checkbox" style="width:auto;margin-top:.25em"> <span>Include writable control registers (power limits, battery charge commands). Off by default: the file is read-only and these are only listed in a comment.</span></label></div>
  </div>

  <h2>3. Your file</h2>
  <label for="ss-out" style="margin-top:0">Home Assistant YAML</label>
  <textarea id="ss-out" class="out" readonly spellcheck="false"></textarea>
  <div class="btns"><button type="button" id="ss-copy">Copy</button><button type="button" class="alt" id="ss-dl">Download .yaml</button></div>
  <ul class="notes" id="ss-notes"></ul>
  <p class="hint">Model definitions: SunSpec Alliance, <a href="https://github.com/sunspec/models">github.com/sunspec/models</a>, Apache License 2.0 (<a href="js/sunspec-models-LICENSE.txt">licence text</a>). Reduced to the fields this page needs.</p>
</div>
<script src="js/modbus-integrations.js"></script>
<script src="js/sunspec-models.js"></script>
<script src="js/mi-sunspec-ui.js"></script>
"""

SUNSPEC_DUMP_TOOL = EXTRA_CSS + """
<div class="tool" id="sd">
  <h2 style="margin-top:0">1. Paste the registers</h2>
  <p class="hint">Read holding registers from the device with any Modbus tool, starting at the "SunS" marker (usually 40001 in the manual,
    wire address 40000), and paste the result. A few hundred registers cover most inverters; read more for batteries and meters.
    These formats work: modpoll or mbpoll output (<code>[40001]: 21365</code>), <code>address,value</code> lines, or a plain list of values
    (set the first address below). Nothing is uploaded: the page runs in your browser.</p>
  <label for="sd-in">Registers</label>
  <textarea id="sd-in" class="out" spellcheck="false" style="min-height:12rem" placeholder="[40001]: 21365&#10;[40002]: 28243&#10;[40003]: 1&#10;..."></textarea>
  <div class="btns"><button type="button" class="alt" id="sd-example">Load an example</button><button type="button" class="alt" id="sd-clear">Clear</button></div>
  <div class="row">
    <div><label for="sd-addr">Addresses in my paste</label><select id="sd-addr"><option value="auto">Work it out</option><option value="wire">0-based wire addresses</option><option value="one">1-based (modpoll, mbpoll)</option></select></div>
    <div><label for="sd-first">First address of a plain list</label><input id="sd-first" type="number" min="0" max="65535" value="40000"></div>
    <div><label for="sd-base">"SunS" marker address (blank = search)</label><input id="sd-base" type="number" min="0" max="65535" placeholder="search"></div>
  </div>
  <div class="row"><div style="flex:1 1 100%"><label for="sd-hex" style="display:flex;gap:.5em;align-items:center;font-weight:normal"><input id="sd-hex" type="checkbox" style="width:auto"> Values are 4-digit hex words (5375 6E53 ...)</label></div></div>
  <h2>2. What the device says</h2>
  <ul class="notes" id="sd-msg" aria-live="polite"></ul>
  <div class="btns"><a class="button" id="sd-gen" href="sunspec-home-assistant-generator" hidden>Make Home Assistant YAML for this chain</a><button type="button" class="alt" id="sd-csv" hidden>Download decoded values (.csv)</button></div>
  <div id="sd-out"></div>
  <p class="hint">Model definitions: SunSpec Alliance, <a href="https://github.com/sunspec/models">github.com/sunspec/models</a>, Apache License 2.0 (<a href="js/sunspec-models-LICENSE.txt">licence text</a>).
    Decoding was cross-checked against the SunSpec Alliance's own Python library (pysunspec2).</p>
</div>
<script src="js/modbus-integrations.js"></script>
<script src="js/sunspec-models.js"></script>
<script src="js/mi-sunspec-dump-ui.js"></script>
"""


def register(TOOLS):
    TOOLS.extend([
        dict(
            slug="sunspec-home-assistant-generator",
            title="SunSpec to Home Assistant generator (scale factors applied) | Easy Modbus",
            question="SunSpec to Home Assistant YAML generator",
            description="Pick the SunSpec models your inverter, meter or battery has (any official model: 1, 101-103, 160, 201-214, 701-715, 802-805 and more), set the base address and unit ID, and get Home Assistant YAML that applies every scale factor and hides not-implemented values. Free, in your browser.",
            intro_html="""<p>SunSpec inverters (SMA, Fronius, SolarEdge, Kostal and many more) send most values as a whole number plus a separate
    scale-factor register: the real value is the number times ten to the power of the scale factor. Home Assistant's Modbus integration cannot do
    that on its own. This page writes a file that reads both registers and adds a template sensor that does the sum. <span class="badge-beta">Beta</span></p>
    <p>Values the device marks as "not implemented" (0x8000, 0xFFFF and friends, and 0 for energy totals) show as unknown instead of a wild number. Power, energy and
    battery sensors get the right device and state classes for the Energy dashboard. The file is read-only unless you ask for writes.
    Nothing is uploaded. Try the file on a spare Home Assistant first.</p>"""
            ,
            tool_html=SUNSPEC_TOOL,
            related=[
                ("solar/index", "Solar inverter and home battery Modbus hub"),
                ("sunspec-register-dump-reader", "SunSpec register dump reader"),
                ("sunspec/index", "Every SunSpec model, point by point"),
                ("modbus-config-generator", "Home Assistant generator for any library device"),
                ("modbus-address-converter", "Modbus address converter (40001 &harr; 0)"),
            ],
        ),
        dict(
            slug="sunspec-register-dump-reader",
            title="SunSpec register dump reader: find the models and decode the values | Easy Modbus",
            question="SunSpec register dump reader",
            description="Paste holding registers read from a SunSpec inverter, meter or battery. The page finds the SunS marker, lists every model in the chain and decodes each value with its scale factor. Free, in your browser.",
            intro_html="""<p>Not sure which SunSpec models your inverter, meter or battery has, or where they start? Read a block of registers
    with any Modbus tool and paste it here. The page finds the "SunS" marker, walks the model chain (ID, length, ID, length ...) to the end
    marker, and decodes every point: scale factors applied, enums and bit fields named, not-implemented values marked. <span class="badge-beta">Beta</span></p>
    <p>Then one click sends the chain, with every start address, length and count, to the <a href="sunspec-home-assistant-generator">SunSpec to Home Assistant generator</a>.</p>"""
            ,
            tool_html=SUNSPEC_DUMP_TOOL,
            related=[
                ("sunspec-home-assistant-generator", "SunSpec to Home Assistant generator"),
                ("sunspec/index", "Every SunSpec model, point by point"),
                ("solar/index", "Solar inverter and home battery Modbus hub"),
            ],
        ),
        dict(
            slug="modbus-config-generator",
            title="Modbus register map to Home Assistant YAML generator | Easy Modbus",
            question="Modbus register map to Home Assistant YAML generator",
            description="Pick a device from the register-map library and get a ready Home Assistant Modbus configuration with the right addresses, data types, word order, scale and units. Free, runs in your browser.",
            intro_html="""<p>Typing a register map into Home Assistant by hand is where the mistakes come from: one wrong
    word order and a voltage reads as nonsense. Pick a device from the library, tick the registers you want, and this page writes the
    <code>modbus:</code> block for you: address, data type, scale, units and word order for every register. <span class="badge-beta">Beta</span></p>
    <p>Nothing is uploaded: the map is read in your browser and the file is built there. Try the file on a spare Home Assistant before you rely on it.
    New to this? Follow the <a href="guides/modbus-to-home-assistant.html">step-by-step guide with screenshots</a>.</p>"""
            ,
            tool_html=CONFIG_TOOL,
            related=[
                ("guides/modbus-to-home-assistant", "Guide: add a Modbus device to Home Assistant"),
                ("modbus-address-converter", "Modbus address converter (40001 &harr; 0)"),
                ("modbus-float-decoder", "Modbus float and byte-order decoder"),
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
    beside them. <span class="badge-beta">Beta</span></p>
    <p>New to this? Follow the <a href="guides/how-to-read-a-modbus-frame.html">step-by-step guide with screenshots</a>.</p>""",
            tool_html=FRAME_TOOL,
            related=[
                ("guides/how-to-read-a-modbus-frame", "Guide: build or read a raw Modbus message"),
                ("guides/modbus-exception-codes", "What do Modbus exception codes mean?"),
                ("guides/modbus-function-codes-explained", "What are Modbus function codes?"),
                ("modbus-float-decoder", "Modbus float and byte-order decoder"),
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
    rate, and shows the time saved. <span class="badge-beta">Beta</span></p>
    <p>New to this? Follow the <a href="guides/speed-up-modbus-polling.html">step-by-step guide with screenshots</a>.</p>""",
            tool_html=GROUP_TOOL,
            related=[
                ("guides/speed-up-modbus-polling", "Guide: make Modbus polling faster"),
                ("modbus-address-converter", "Modbus address converter (40001 &harr; 0)"),
                ("guides/modbus-function-codes-explained", "What are Modbus function codes?"),
            ],
        ),
        dict(
            slug="modbus-word-order-finder",
            title="Modbus word-order and scale finder (ABCD, CDAB) | Easy Modbus",
            question="Modbus word-order and scale finder",
            description="Enter the raw register values and the number the device display shows, and find which data type, word order (ABCD, CDAB, BADC, DCBA) and scale gives that number. Also has a slope and intercept calculator for sensor calibration. Free, in your browser.",
            intro_html="""<p>You can read the registers but not the manual. If you know roughly what the value should be (the number on the
    device's display, say), enter the raw registers and it tries 16-bit, 32-bit and 64-bit integers and floats in all
    four word orders and common scales, and lists the readings that land on your number. <span class="badge-beta">Beta</span></p>
    <p>New to this? Follow the <a href="guides/modbus-value-wrong-word-order-and-scale.html">step-by-step guide with screenshots</a>. Further down this page is a <a href="#si">slope and intercept calculator</a> for calibrating sensors (<a href="guides/calibrate-sensor-slope-intercept.html">guide</a>).</p>""",
            tool_html=FIND_TOOL,
            related=[
                ("guides/modbus-value-wrong-word-order-and-scale", "Guide: find the word order and scale"),
                ("guides/calibrate-sensor-slope-intercept", "Guide: calibrate a sensor with slope and intercept"),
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
