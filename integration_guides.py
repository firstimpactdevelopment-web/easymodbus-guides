"""Step-by-step guides (with annotated screenshots) for the integration tools.

register(GUIDES) adds the guides and cross-links them from the existing guides. Screenshots are made by
tools/integration_tests/make_guide_shots.js; the coloured circles in the images use the same colours as dot() here.
"""

COLORS = {1: "#ff8a00", 2: "#2f9bff", 3: "#22c55e", 4: "#ff4fa3", 5: "#a855f7", 6: "#ef4444", 7: "#14b8a6"}
NAMES = {1: "orange", 2: "blue", 3: "green", 4: "pink", 5: "purple", 6: "red", 7: "teal"}


def dot(n):
    return '<span class="dot" style="background:%s">%d</span>' % (COLORS[n], n)


def steps(items):
    """items: list of (circle number, html). Colour name is spelled out too."""
    rows = "\n".join('    <li>%s <strong>(%s circle)</strong> %s</li>' % (dot(n), NAMES[n], t) for n, t in items)
    return '<ol class="circles">\n%s\n  </ol>' % rows


def fig(name, alt, caption):
    return ('<figure class="wide"><img src="/img/guides/%s.png" alt="%s" loading="lazy">'
            '<figcaption>%s</figcaption></figure>' % (name, alt, caption))


G = []

# ---------------------------------------------------------------- Home Assistant
G.append(dict(
    slug="guides/modbus-to-home-assistant",
    title="How to add a Modbus device to Home Assistant (step by step) | Easy Modbus",
    question="How do I add a Modbus device to Home Assistant?",
    description="Step-by-step with screenshots: pick your device in the free generator, tick the registers, copy the Modbus configuration into Home Assistant, restart, and find your sensors.",
    answer_html="""<p>Home Assistant reads Modbus devices from a <code>modbus:</code> block in
    <code>configuration.yaml</code>. Writing that block by hand means looking up every register address, data type, scale and
    word order. The free <a href="../modbus-config-generator.html">Home Assistant generator</a> writes it for you from the
    verified register-map library: pick the device, tick the registers you want, enter the IP address and unit id, copy the
    result into <code>configuration.yaml</code>, and restart Home Assistant.</p>""",
    body_html="""
  <p>This guide uses an Eastron SDM630 power meter as the example. Any device in the
  <a href="../modbus-register-maps/index.html">register-map library</a> works the same way. In the pictures, each
  numbered coloured circle matches a numbered step below it.</p>

  <h2>Before you start</h2>
  <ul>
    <li>Home Assistant is running and you can edit <code>configuration.yaml</code> (the <em>File editor</em> add-on, Samba, or SSH all work).</li>
    <li>The Modbus device is reachable: for Modbus TCP you know its IP address; for a serial (RS-485) device it is wired to a USB adapter on the Home Assistant machine.</li>
    <li>You know the device's unit (slave) id. The factory default is often 1; the <a href="find-modbus-baud-rate-parity.html">baud rate and parity guide</a> covers finding it.</li>
  </ul>

  <h2>Step 1. Pick the device</h2>
  """ + fig("ha-1-pick-device", "Choosing a manufacturer and model in the Home Assistant generator", "Step 1: choose the manufacturer, then the model.") + steps([
        (1, "Choose the <strong>manufacturer</strong> from the first list."),
        (2, "Choose the <strong>model</strong>. The register map loads straight away.")]) + """
  <p>Can't find your device? It isn't in the library yet. You can still use the
  <a href="../modbus-frame-builder-decoder.html">frame builder and decoder</a> and the
  <a href="../modbus-word-order-finder.html">word-order finder</a> to work out its registers by hand.</p>

  <h2>Step 2. Tick the registers you want</h2>
  """ + fig("ha-2-pick-registers", "The register list with checkboxes and the Starter set button", "Step 2: choose which values Home Assistant should read.") + steps([
        (3, "Type in the <strong>search</strong> box to narrow a long list, for example <em>voltage</em> or <em>energy</em>."),
        (4, "<strong>Starter set</strong> ticks the handful of values the library recommends. Good for a first test. <em>All readable</em> ticks everything you can read; <em>None</em> clears the list."),
        (5, "Tick or untick single registers with the checkbox on each row."),
        (6, "The counter shows how many registers are selected.")]) + """
  <p>Start small. Every ticked register becomes a sensor that Home Assistant asks for every 30 seconds by default.
  Hundreds of sensors on a slow serial line will crawl; see the
  <a href="speed-up-modbus-polling.html">guide to making polling faster</a>.</p>

  <h2>Step 3. Say how Home Assistant reaches the device</h2>
  """ + fig("ha-3-connection", "The connection settings: link type, IP address, port and unit id", "Step 3: link type, address and unit id.") + steps([
        (1, "<strong>Link.</strong> Choose <em>Modbus TCP</em> for an Ethernet device or gateway, or <em>Serial RTU</em> for RS-485 on a USB adapter."),
        (2, "<strong>Device IP address.</strong> The address of the device or gateway on your network."),
        (3, "<strong>TCP port.</strong> Almost always 502. Leave it unless the manual says otherwise."),
        (4, "<strong>Unit / slave id.</strong> The device's Modbus address, 0 to 255.")]) + """
  <p>For a serial device the same box asks for the serial port (for example <code>/dev/ttyUSB0</code> on Linux or
  <code>COM3</code> on Windows), baud rate and parity. The library fills in the device's factory defaults where
  the manual states them.</p>
  <p>The last list, <em>Home Assistant unit-id key</em>, can stay on <code>slave</code>, which every Home Assistant version accepts.
  Choose <code>device_address</code> only if you want the newer spelling.</p>

  <h2>Step 4. Copy the file</h2>
  """ + fig("ha-4-copy-file", "The generated Home Assistant configuration with Copy and Download buttons", "Step 4: copy or download the finished configuration.") + steps([
        (1, "This is your finished <code>modbus:</code> block. Scroll through it if you like: every sensor has its address, data type, scale, units and word order."),
        (2, "<strong>Copy</strong> puts it on your clipboard."),
        (3, "<strong>Download file</strong> saves it as a <code>.yaml</code> file instead.")]) + """

  <h2>Step 5. Put it into Home Assistant</h2>
  <ol>
    <li>Open <code>configuration.yaml</code> (Settings &rarr; Add-ons &rarr; File editor, if you use that add-on).</li>
    <li>Paste the block at the bottom of the file.
      <strong>If you already have a <code>modbus:</code> section</strong>, do not add a second one. Paste only the
      <code>- name: ...</code> item (everything under the first <code>modbus:</code> line) into your existing list.</li>
    <li>Check the file: Developer tools &rarr; YAML &rarr; <em>Check configuration</em>. Fix anything it reports before continuing.</li>
    <li>Restart Home Assistant: Developer tools &rarr; YAML &rarr; <em>Restart</em>.</li>
    <li>Find your values: Settings &rarr; Devices &amp; services &rarr; <em>Entities</em>, then search for the register name (for example <em>Phase 1 current</em>).</li>
  </ol>
  <p>The screens inside Home Assistant differ a little between versions, so this guide doesn't show them. The block
  itself is checked against Home Assistant's own configuration validator, and its decoding was compared with Home Assistant's own
  code, but we have not run it on every Home Assistant release. Try it on a test setup first.</p>

  <h2>If something is wrong</h2>
  <table>
    <tr><th>What you see</th><th>Likely cause</th><th>What to do</th></tr>
    <tr><td>Sensors say <em>unavailable</em></td><td>No answer from the device</td><td>Check IP, port, unit id, wiring and baud rate. Look in Settings &rarr; System &rarr; Logs and search for <em>modbus</em>.</td></tr>
    <tr><td>Numbers are far too big or too small</td><td>Scale</td><td>The generator sets scale from the register map. If the manual for your firmware differs, edit the <code>scale:</code> line. The <a href="calibrate-sensor-slope-intercept.html">calibration guide</a> shows how to work it out.</td></tr>
    <tr><td>Numbers look random or huge</td><td>Word order</td><td>Use the <a href="modbus-value-wrong-word-order-and-scale.html">word-order guide</a> to find the right <code>swap:</code> value.</td></tr>
    <tr><td>Every value is off by one register</td><td>Address style</td><td>The generator writes 0-based wire addresses, which is what Home Assistant expects. See <a href="modbus-address-off-by-one.html">why addresses are off by one</a>.</td></tr>
    <tr><td>Home Assistant refuses to start</td><td>A second <code>modbus:</code> section, or a paste with wrong indentation</td><td>Keep a single <code>modbus:</code> key and keep the indentation exactly as generated.</td></tr>
  </table>
  <p>The file only <strong>reads</strong> values. Writable registers are listed in a comment at the bottom; to change one, use
  Home Assistant's <code>modbus.write_register</code> action, and read
  <a href="is-it-safe-to-write-to-modbus.html">is it safe to write to Modbus?</a> first.</p>
""",
    related=[("modbus-address-off-by-one", "Why is my Modbus address off by one?"),
             ("how-to-find-modbus-register-map", "How do I find a Modbus register map?"),
             ("modbus-value-wrong-word-order-and-scale", "My Modbus value is wrong: word order and scale"),
             ("speed-up-modbus-polling", "How do I make Modbus polling faster?")],
))

# ---------------------------------------------------------------- frames
G.append(dict(
    slug="guides/how-to-read-a-modbus-frame",
    title="How to build and read a Modbus frame (RTU, TCP, ASCII) | Easy Modbus",
    question="How do I build or read a raw Modbus message?",
    description="Step-by-step with screenshots: build a Modbus request with the CRC filled in, or paste bytes from a capture and see what each one means and whether the checksum is right.",
    answer_html="""<p>A Modbus message is a short run of bytes: who it is for, what to do, which register, how many, and a
    checksum. The free <a href="../modbus-frame-builder-decoder.html">frame builder and decoder</a> builds a request for you with the
    checksum filled in, and takes bytes you paste from a serial monitor or Wireshark and explains each one.</p>""",
    body_html="""
  <p>Use it when a device won't answer and you want to see exactly what is on the wire, or to check a request by hand
  before you send it. In the pictures, each numbered coloured circle matches a numbered step.</p>

  <h2>Build a request</h2>
  """ + fig("frame-1-build", "The frame builder showing a read of ten holding registers", "Building a read of 10 holding registers from address 0 on unit 1.") + steps([
        (1, "<strong>Framing.</strong> RTU is serial (RS-485) with a CRC. TCP is Ethernet with a 7-byte header. ASCII is the rare readable serial form with a colon and an LRC."),
        (2, "<strong>Unit id.</strong> Which device the message is for."),
        (3, "<strong>Function.</strong> What to do: 03 reads holding registers, 04 reads input registers, 01 and 02 read coils and discrete inputs, 05, 06, 15 and 16 write."),
        (4, "<strong>Start address.</strong> The 0-based <em>wire</em> address. If your manual says 40001, the wire address is 0; the <a href=\"../modbus-address-converter.html\">address converter</a> does the sum."),
        (5, "<strong>Quantity.</strong> How many registers (up to 125) or coils (up to 2000)."),
        (6, "<strong>The bytes.</strong> Copy these into your tool.")]) + """
  <p>The example gives <code>01 03 00 00 00 0A C5 CD</code>:</p>
  <table>
    <tr><th>Bytes</th><th>Meaning</th></tr>
    <tr><td><code>01</code></td><td>Unit id 1</td></tr>
    <tr><td><code>03</code></td><td>Function 3, read holding registers</td></tr>
    <tr><td><code>00 00</code></td><td>Start address 0</td></tr>
    <tr><td><code>00 0A</code></td><td>Quantity 10</td></tr>
    <tr><td><code>C5 CD</code></td><td>CRC-16, sent <em>low byte first</em></td></tr>
  </table>

  <h2>Decode bytes you captured</h2>
  """ + fig("frame-2-decode", "The decoder explaining a response frame and checking its CRC", "Decoding a reply that carries two register values.") + steps([
        (1, "Paste the bytes. Spaces, commas, <code>0x</code> prefixes and line breaks are all fine. Only hex digits are accepted, so stray text is rejected rather than guessed at."),
        (2, "If you know whether it is a request or a response, say so. The tool tells you when it can't be sure."),
        (3, "The table explains the frame: framing type, unit, function and the fields that follow."),
        (4, "The checksum result. <strong>OK</strong> means the bytes arrived intact. <strong>PROBLEM</strong> shows the CRC it expected, which is the quickest way to spot a noisy line or a wrong baud rate."),
        (5, "For a read reply, the register values are shown as unsigned, signed and hex, with 32-bit readings of each pair underneath.")]) + """
  <p>In the example, <code>01 03 04 02 2B 00 64 8A 68</code> is a reply carrying 4 bytes of data: register values
  <code>0x022B</code> (555) and <code>0x0064</code> (100).</p>

  <h2>Reading the result</h2>
  <ul>
    <li><strong>An exception reply</strong> has the function code plus 0x80 and a one-byte code. The decoder spells it out; see
      <a href="modbus-exception-codes.html">what the exception codes mean</a>.</li>
    <li><strong>A wrong CRC</strong> usually means electrical noise, the wrong baud rate or parity, or bytes lost in your capture.
      See <a href="modbus-crc-error.html">Modbus CRC errors</a>.</li>
    <li><strong>Some frames fit two readings.</strong> A frame can sometimes be read as RTU or as TCP. When the RTU checksum is correct, the tool shows RTU and says the other reading exists; use the Framing list to switch.</li>
    <li>Only functions 1 to 6, 15 and 16 are explained. Other valid functions are shown as raw bytes.</li>
  </ul>
""",
    related=[("modbus-crc-error", "What is a Modbus CRC error?"),
             ("modbus-exception-codes", "What do Modbus exception codes mean?"),
             ("modbus-function-codes-explained", "What are Modbus function codes?"),
             ("modbus-address-off-by-one", "Why is my Modbus address off by one?")],
))

# ---------------------------------------------------------------- grouping
G.append(dict(
    slug="guides/speed-up-modbus-polling",
    title="How to make Modbus polling faster: group your reads | Easy Modbus",
    question="How do I make Modbus polling faster?",
    description="Step-by-step with screenshots: paste the registers you need and get the fewest Modbus read requests, with the time saved at your baud rate.",
    answer_html="""<p>Most of the time in a Modbus poll is spent on the overhead of each request, not on the data. Reading
    registers one at a time is slow; reading neighbours together in one block is fast. The free
    <a href="../modbus-read-grouping-optimizer.html">read-grouping optimizer</a> takes the list of registers you need and works out the fewest
    requests that cover them, and how much time that saves at your baud rate.</p>""",
    body_html="""
  <p>It matters most on serial (RS-485) lines at 9600 baud, where every request costs tens of milliseconds. In the pictures,
  each numbered coloured circle matches a numbered step.</p>

  <h2>Step 1. List what you need</h2>
  """ + fig("group-1-input", "The read-grouping optimizer input area", "Step 1: your register list and your line settings.") + steps([
        (1, "One register per line: the address, then an optional length or data type (<code>40001 float32</code>, <code>100 2</code>, or just <code>100</code>). Lines starting with <code>#</code> are ignored."),
        (2, "<strong>Address style.</strong> <em>Modicon</em> understands 40001 (holding), 30001 (input), 00001 (coils) and 10001 (discrete inputs) in 5 or 6 digits. Choose <em>0-based wire</em> or <em>1-based</em> if your list uses plain numbers, and set the table in the box beside it."),
        (3, "<strong>Baud rate</strong> of your serial line."),
        (4, "<strong>Device turnaround</strong> in milliseconds: how long the device takes to answer. 5 to 50 is common; the manual may say."),
        (5, "<strong>Largest gap to read through.</strong> Leave it on <em>auto</em> and the tool works out when reading a few unwanted registers is cheaper than starting a new request. Type 0 to never read through a gap.")]) + """

  <h2>Step 2. Read the result</h2>
  """ + fig("group-2-result", "The grouped requests and the time saved", "Step 2: the fewest requests, with the time saved.") + steps([
        (1, "The headline: how many separate reads became how many requests, and the estimated time for one pass at your baud rate (8N1 assumed)."),
        (2, "The requests to make: table, start address (0-based), quantity, how many of your items each one covers, and how many unwanted registers it reads through."),
        (3, "Which gap rule was used. <em>Copy as CSV</em> below the table copies the plan.")]) + """

  <h2>Things to know</h2>
  <ul>
    <li>Some devices answer exception 2 (illegal data address) if a block crosses a register that does not exist. If yours does, set the gap to 0. See <a href="modbus-exception-codes.html">the exception codes</a>.</li>
    <li>A single read is limited to 125 registers (2000 coils). The tool splits larger groups for you.</li>
    <li>Times are estimates from the serial timing rules. Real devices add their own delays, so measure the real figure too.</li>
    <li>Using Home Assistant? Fewer, bigger reads are not set in the YAML by the generator, so treat this tool as a way to see how much your sensor list costs. The <a href="modbus-to-home-assistant.html">Home Assistant guide</a> keeps the list short for the same reason.</li>
  </ul>
""",
    related=[("modbus-function-codes-explained", "What are Modbus function codes?"),
             ("modbus-exception-codes", "What do Modbus exception codes mean?"),
             ("how-to-read-a-modbus-frame", "How do I build or read a raw Modbus message?"),
             ("find-modbus-baud-rate-parity", "How do I find a Modbus device's baud rate and parity?")],
))

# ---------------------------------------------------------------- word order + scale
G.append(dict(
    slug="guides/modbus-value-wrong-word-order-and-scale",
    title="Modbus value wrong? Find the word order and scale | Easy Modbus",
    question="My Modbus value is wrong: how do I find the word order and scale?",
    description="Step-by-step with screenshots: enter the raw registers and the number the device shows, and find which data type, word order (ABCD, CDAB) and scale gives it.",
    answer_html="""<p>A 32-bit number takes two Modbus registers, and manufacturers store the two halves in different orders.
    Many devices also store a value multiplied by 10 or 100. Read it the wrong way and you get nonsense. If you know roughly what the
    value should be, for example the number on the device's display, the free
    <a href="../modbus-word-order-finder.html">word-order and scale finder</a> tries every reading and shows the ones that match.</p>""",
    body_html="""
  <p>In the pictures, each numbered coloured circle matches a numbered step.</p>
  <h2>Steps</h2>
  """ + fig("finder-1", "The word-order and scale finder with a matching result", "Raw registers 0x8000 and 0x4366, expected value 230.5.") + steps([
        (1, "Enter the <strong>raw register values</strong> exactly as your tool shows them (one to four, decimal or <code>0x</code> hex, in the order they were read). Here the two registers are <code>0x8000</code> and <code>0x4366</code>."),
        (2, "Enter the <strong>value you expect</strong>, such as the voltage on the meter's display. Here, 230.5."),
        (3, "<strong>Tolerance</strong> is how close counts as a match, in percent. 1 is a good start."),
        (4, "The <strong>best match</strong>. Here the pair is a FLOAT32 with the words swapped (CDAB) and no scale: <code>0x4366 0x8000</code> is 230.5 as a standard float."),
        (5, "Every reading that came within tolerance, with its scale and how far off it is.")]) + """

  <h2>What the answer means</h2>
  <table>
    <tr><th>Result says</th><th>Meaning</th><th>Where to use it</th></tr>
    <tr><td>FLOAT32 ABCD</td><td>The high register comes first</td><td>Home Assistant: no <code>swap</code> line needed</td></tr>
    <tr><td>FLOAT32 CDAB</td><td>The low register comes first (very common)</td><td>Home Assistant: <code>swap: word</code></td></tr>
    <tr><td>BADC</td><td>Bytes swapped inside each register</td><td>Home Assistant: <code>swap: byte</code></td></tr>
    <tr><td>DCBA</td><td>Everything reversed</td><td>Home Assistant: <code>swap: word_byte</code></td></tr>
    <tr><td>Scale x 0.1</td><td>The device stores tenths</td><td>Multiply the raw number by 0.1 (<code>scale: 0.1</code>)</td></tr>
  </table>

  <h2>Be careful with</h2>
  <ul>
    <li><strong>Chance matches.</strong> Several readings can land near the same number, especially when the value is small or the tolerance is loose. Read the same register at a second, different value and keep the reading that matches both times.</li>
    <li><strong>The registers must belong together.</strong> If a value spans two registers, enter both, in the order read. A neighbouring register that is something else will give a false answer.</li>
    <li>It is a way to check a guess, not a replacement for the manual. The <a href="how-to-find-modbus-register-map.html">register-map guide</a> says where to find one.</li>
  </ul>
""",
    related=[("modbus-address-off-by-one", "Why is my Modbus address off by one?"),
             ("how-to-find-modbus-register-map", "How do I find a Modbus register map?"),
             ("calibrate-sensor-slope-intercept", "How do I calibrate a sensor with slope and intercept?"),
             ("modbus-to-home-assistant", "How do I add a Modbus device to Home Assistant?")],
))

# ---------------------------------------------------------------- calibration
G.append(dict(
    slug="guides/calibrate-sensor-slope-intercept",
    title="Calibrate a sensor: slope and intercept from two points | Easy Modbus",
    question="How do I calibrate a sensor with slope and intercept?",
    description="Step-by-step with a screenshot: measure two known points, enter them, and get the slope and intercept that turn a raw sensor reading into the real value.",
    answer_html="""<p>A sensor's raw reading usually relates to the real value by a straight line:
    <code>real = raw &times; slope + intercept</code>. Measure two points you know to be true, enter them in the free
    <a href="../modbus-word-order-finder.html">slope and intercept calculator</a>, and it gives you the slope and intercept. In Home
    Assistant and many other tools, the slope is the <em>scale</em> and the intercept is the <em>offset</em>.</p>""",
    body_html="""
  <p>In the picture, each numbered coloured circle matches a numbered step. The calculator is at the bottom of the
  <a href="../modbus-word-order-finder.html">word-order finder</a> page.</p>

  <h2>Steps</h2>
  """ + fig("slope-1", "The slope and intercept calculator for a 4 to 20 milliamp sensor", "A 4 to 20 mA sensor that should read 0 to 100.") + steps([
        (1, "<strong>Point 1: raw reading.</strong> What the sensor reports with the first known condition. Here, 4 (mA)."),
        (2, "<strong>Point 1: real value.</strong> What it really is at that moment, from a reference you trust. Here, 0."),
        (3, "<strong>Point 2: raw reading.</strong> The reading at a second condition. Here, 20."),
        (4, "<strong>Point 2: real value.</strong> What it really is then. Here, 100."),
        (5, "Optional: type any raw reading to see what it means. 12 means 50."),
        (6, "The answer: slope 6.25 and intercept &minus;25, so <code>real = raw &times; 6.25 &minus; 25</code>.")]) + """

  <h2>Choosing your two points</h2>
  <ul>
    <li>Pick points <strong>far apart</strong>, near the bottom and top of the range you use. Points close together magnify any measuring error.</li>
    <li>Use a reference that is more accurate than the sensor: an ice bath (0 &deg;C), a calibrated meter, a known weight or pressure.</li>
    <li>Let both readings settle before you write them down.</li>
  </ul>

  <h2>Another example: a temperature probe</h2>
  <p>A probe reads 2.0 in an ice bath (really 0) and 98.0 in boiling water (really 100). Enter 2.0 &rarr; 0 and 98.0 &rarr; 100.
  The calculator gives slope 1.04166667 and intercept &minus;2.08333333. A raw reading of 50 then means 50 &times; 1.04166667 &minus; 2.08333333 = 50.</p>

  <h2>Where to put the two numbers</h2>
  <ul>
    <li><strong>Home Assistant:</strong> on the sensor, <code>scale:</code> is the slope and <code>offset:</code> is the intercept. The
      <a href="modbus-to-home-assistant.html">Home Assistant guide</a> shows where the sensor lines live.</li>
    <li><strong>Other systems:</strong> look for gain/offset, scale/bias or slope/intercept fields. The formula is the same, but check whether the system applies
      the offset before or after the scale.</li>
  </ul>
  <p>If the value is off by a huge factor or looks random rather than slightly wrong, the problem is probably not calibration.
  See <a href="modbus-value-wrong-word-order-and-scale.html">the word-order and scale guide</a>.</p>
""",
    related=[("modbus-value-wrong-word-order-and-scale", "My Modbus value is wrong: word order and scale"),
             ("modbus-to-home-assistant", "How do I add a Modbus device to Home Assistant?"),
             ("how-to-find-modbus-register-map", "How do I find a Modbus register map?")],
))


def register(GUIDES):
    for g in G:     # related links are written relative to guides/; the page builder wants site-root paths
        g["related"] = [(r[0] if r[0].startswith("guides/") else "guides/" + r[0], r[1]) for r in g["related"]]
    GUIDES.extend(G)
    # link the new guides from existing, relevant guides
    extra = {
        "guides/modbus-address-off-by-one": [("modbus-to-home-assistant", "How do I add a Modbus device to Home Assistant?")],
        "guides/how-to-find-modbus-register-map": [("modbus-to-home-assistant", "How do I add a Modbus device to Home Assistant?"),
                                                    ("modbus-value-wrong-word-order-and-scale", "My Modbus value is wrong: word order and scale")],
        "guides/modbus-crc-error": [("how-to-read-a-modbus-frame", "How do I build or read a raw Modbus message?")],
        "guides/modbus-exception-codes": [("how-to-read-a-modbus-frame", "How do I build or read a raw Modbus message?")],
        "guides/modbus-function-codes-explained": [("how-to-read-a-modbus-frame", "How do I build or read a raw Modbus message?"),
                                                    ("speed-up-modbus-polling", "How do I make Modbus polling faster?")],
        "guides/find-modbus-baud-rate-parity": [("speed-up-modbus-polling", "How do I make Modbus polling faster?")],
    }
    by = {g["slug"]: g for g in GUIDES}
    for slug, items in extra.items():
        g = by.get(slug)
        if not g:
            continue
        have = {r[0] for r in g["related"]}
        for it in items:
            # existing related entries use paths relative to guides/ (page() adds the prefix)
            key = it[0] if it[0].startswith("guides/") else "guides/" + it[0]
            if key not in have and it[0] not in have:
                g["related"].append((key, it[1]))
