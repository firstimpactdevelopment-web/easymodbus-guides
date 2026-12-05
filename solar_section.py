"""The /solar/ section of easymodbus.com: a hub for solar inverters and home batteries plus four setup guides.

build_site.py calls register(GUIDES). The hub lists every VERIFIED map in register_data whose equipment type is solar
or battery related, so it grows with the library. Affiliate spots are HTML comments marked AFFILIATE PLACEHOLDER: they
render nothing and hold no links until a programme is chosen (see MONETIZATION.md in the SolarModbusSite folder).
"""
import glob
import html
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "register_data")

SOLAR_WORDS = ("solar", "battery inverter", "battery", "pv ", "photovoltaic", "storage", "charge controller")


def _solar_maps():
    groups = {}
    for p in sorted(glob.glob(os.path.join(DATA_DIR, "*", "*.json"))):
        with open(p, encoding="utf-8") as f:
            m = json.load(f)
        if not m.get("verified"):
            continue
        et = (m.get("equipment_type") or "").lower()
        text = " ".join([et, m.get("model", ""), m.get("summary", "")]).lower()
        if not any(w in et for w in SOLAR_WORDS) and "sunspec" not in text:
            continue
        if "frequency drive" in et or "variable frequency" in et or "battery-powered" in et:
            continue
        if "inverter" in et and ("solar" in et or "hybrid" in et or "pv" in et):
            g = "Solar and hybrid inverters"
        elif "battery" in et or "storage" in et:
            g = "Batteries, battery inverters and chargers"
        elif "charge controller" in et:
            g = "Solar charge controllers"
        elif "meter" in et:
            g = "Energy meters (SunSpec)"
        else:
            g = "Gateways, loggers and other solar devices"
        groups.setdefault(g, []).append(m)
    return groups


def _hub_body():
    groups = _solar_maps()
    order = ["Solar and hybrid inverters", "Batteries, battery inverters and chargers", "Solar charge controllers",
             "Energy meters (SunSpec)", "Gateways, loggers and other solar devices"]
    parts = []
    n = 0
    for g in order:
        if g not in groups:
            continue
        rows = []
        for m in sorted(groups[g], key=lambda x: (x["manufacturer"].lower(), x["model"].lower())):
            n += 1
            rows.append('    <tr><td><a href="../modbus-register-maps/%s/%s.html">%s %s</a></td><td>%s</td></tr>' % (
                m["manufacturer_slug"], m["model_slug"], html.escape(m["manufacturer"]), html.escape(m["model"]),
                html.escape(", ".join(m.get("transport") or []))))
        parts.append("  <h2>%s</h2>\n  <table>\n    <tr><th>Device</th><th>Connection</th></tr>\n%s\n  </table>" % (g, "\n".join(rows)))
    return n, "\n".join(parts)


def register(GUIDES):
    n, maps_html = _hub_body()
    GUIDES.append(dict(
        slug="solar/index",
        title="Solar inverter and home battery Modbus register maps + Home Assistant | Easy Modbus",
        question="Solar inverter and home battery Modbus maps for Home Assistant",
        description="Verified Modbus register maps for solar inverters, hybrid inverters, home batteries and SunSpec meters, with Home Assistant files that apply scale factors and stay read-only unless you opt in.",
        answer_html="""<p>This is the solar corner of the Easy Modbus library: register maps for inverters, home batteries,
    charge controllers and SunSpec meters, each checked line by line against the maker's own document before it is published.
    Every map has a CSV and JSON download and a button that writes the Home Assistant file for you. Generated files are
    <strong>read-only by default</strong>: power limits and battery commands are left out unless you tick the box to include them.</p>""",
        body_html="""
  <h2>Tools</h2>
  <ul>
    <li><a href="../sunspec-home-assistant-generator.html">SunSpec to Home Assistant generator</a>: pick the SunSpec models your
    inverter, meter or battery has and get YAML that applies the scale factors. <span class="badge-beta">Beta</span></li>
    <li><a href="../sunspec-register-dump-reader.html">SunSpec register dump reader</a>: paste registers read from your device,
    see which SunSpec models it has and every value decoded. <span class="badge-beta">Beta</span></li>
    <li><a href="../sunspec/index.html">Every SunSpec model, point by point</a>: all %(nss)d official models with offsets, scale factors and downloads.</li>
    <li><a href="../modbus-config-generator.html">Home Assistant file for any device in the library</a>. <span class="badge-beta">Beta</span></li>
  </ul>

  <h2>Guides</h2>
  <ul>
    <li><a href="../guides/rs485-vs-tcp-solar-modbus.html">RS-485 or Modbus TCP: which way to connect an inverter</a></li>
    <li><a href="../guides/solarman-stick-vs-direct-modbus.html">WiFi logger stick or direct Modbus?</a></li>
    <li><a href="../guides/read-battery-state-of-charge-modbus.html">Reading battery state of charge over Modbus</a></li>
    <li><a href="../guides/modbus-solar-home-assistant-energy-dashboard.html">Getting Modbus solar data into the Home Assistant Energy dashboard</a></li>
  </ul>

  <div class="callout">
  <p><strong>Safety first.</strong> Reading registers is harmless. Writing them is not: an export limit, a battery charge command
  or a grid-protection setting can trip breakers, wear out a battery or break the rules your installation was approved under.
  Our files never write unless you ask, and many inverters need an installer to enable remote control anyway. If in doubt, leave writes to your installer.</p>
  </div>

  <h2>Register maps (%(n)d verified)</h2>
  <p>Not every popular brand is here. We only publish a map when the maker's own public document states the addressing and
  the word order; several big brands only share theirs privately or under terms that forbid reposting. The <a href="../modbus-register-maps/index.html">full library</a>
  has meters, drives and building equipment too.</p>
%(maps)s
""" % {"n": n, "maps": maps_html, "nss": len(glob.glob(os.path.join(HERE, "tools_data", "sunspec_json", "model_*.json")))},
        related=[
            ("sunspec-home-assistant-generator", "SunSpec to Home Assistant generator"),
            ("modbus-register-maps/index", "The whole register-map library"),
            ("guides/modbus-to-home-assistant", "Guide: add a Modbus device to Home Assistant"),
        ],
    ))

    GUIDES.append(dict(
        slug="guides/rs485-vs-tcp-solar-modbus",
        title="RS-485 or Modbus TCP for a solar inverter or battery? | Easy Modbus",
        question="Should I connect my inverter over RS-485 or Modbus TCP?",
        description="When to use the inverter's network port (Modbus TCP) and when to wire RS-485 through a USB adapter or an RS-485-to-Ethernet gateway, with the wiring rules that save a weekend.",
        answer_html="""<p>If the inverter or battery offers Modbus TCP on its own network port, use that: no extra hardware,
    no wiring, and the device's documentation usually names the port and unit ID. Use RS-485 when the device only has a serial
    port, when TCP has to be switched on by an installer, or when the network port is busy with the maker's cloud link. RS-485 needs
    either a USB adapter on the Home Assistant machine or a small RS-485-to-Ethernet gateway next to the inverter.</p>""",
        body_html="""
  <h2>Modbus TCP: the easy path when it is there</h2>
  <ul>
    <li>Check the map page for the TCP port. Many devices use 502, but not all of them, and some makers have changed the port or
    switched TCP off by default in newer firmware. The map page and the maker's document are the authority.</li>
    <li>Many inverters accept only one or a few Modbus TCP clients at a time. If a second program (a monitoring app, an energy
    manager, a wallbox) is already connected, Home Assistant may get timeouts. Stop the other client or poll through one of them.</li>
    <li>Give the inverter a fixed IP address (a DHCP reservation in your router), or the YAML will point at the wrong place after a power cut.</li>
  </ul>

  <h2>RS-485: two wires, a few rules</h2>
  <ul>
    <li><strong>A to A, B to B.</strong> Makers disagree about which letter is which. If nothing answers, swap the two data wires; it does no harm.</li>
    <li><strong>One master per bus.</strong> Many hybrid inverters use one RS-485 port to talk to their own energy meter or battery. Do not
    tap into that bus: two masters talking at once corrupt each other's frames. Use the port the document reserves for external monitoring.</li>
    <li><strong>Termination.</strong> A 120 ohm resistor at each end of a long cable. Short runs at 9600 baud often work without it.</li>
    <li><strong>Match the settings.</strong> Baud rate, parity, stop bits and unit ID must match the device exactly. The map page lists the defaults the document gives.</li>
  </ul>
  <!-- AFFILIATE PLACEHOLDER: USB to RS-485 adapter (FTDI or CH340 based). No link until a programme is chosen. -->

  <h2>USB adapter or Ethernet gateway?</h2>
  <table>
    <tr><th></th><th>USB to RS-485 adapter</th><th>RS-485 to Ethernet gateway</th></tr>
    <tr><td>Where it sits</td><td>Plugged into the Home Assistant machine</td><td>Next to the inverter, on your network</td></tr>
    <tr><td>Cable run</td><td>RS-485 all the way to Home Assistant</td><td>Short RS-485, then normal network cable or WiFi</td></tr>
    <tr><td>Home Assistant setting</td><td><code>type: serial</code>, port such as /dev/ttyUSB0</td><td><code>type: tcp</code> (gateway in "Modbus TCP" mode) or <code>type: rtuovertcp</code> (transparent mode)</td></tr>
    <tr><td>Good when</td><td>Home Assistant is close to the inverter</td><td>The inverter is in the garage and Home Assistant is not</td></tr>
  </table>
  <!-- AFFILIATE PLACEHOLDER: RS-485 to Ethernet / WiFi gateway (Waveshare, Elfin EW11 type). No link until a programme is chosen. -->
  <p>A gateway in transparent mode passes the raw RTU frames through; set Home Assistant to <code>rtuovertcp</code>. In Modbus TCP
  mode the gateway converts the frames; set Home Assistant to <code>tcp</code>. Mixing these up is the most common reason a
  gateway "connects but reads nothing".</p>
""",
        related=[
            ("solar/index", "Solar inverter and battery hub"),
            ("guides/solarman-stick-vs-direct-modbus", "WiFi logger stick or direct Modbus?"),
            ("guides/modbus-address-off-by-one", "Why is my Modbus address off by one?"),
        ],
    ))

    GUIDES.append(dict(
        slug="guides/solarman-stick-vs-direct-modbus",
        title="Inverter WiFi logger stick or direct Modbus for Home Assistant? | Easy Modbus",
        question="Should I read my inverter through its WiFi logger stick or over direct Modbus?",
        description="What the plug-in WiFi data logger on many hybrid inverters does, how Home Assistant can read through it, and why a direct RS-485 or TCP connection is usually more reliable.",
        answer_html="""<p>Many hybrid inverters ship with a plug-in WiFi or LAN data logger ("stick") that sends data to the maker's cloud.
    Some of those loggers also answer local requests that carry Modbus frames inside the logger's own protocol, and community
    Home Assistant integrations use that. It works without any wiring, but you depend on the logger's firmware. A direct
    connection to the inverter's RS-485 or Modbus TCP port takes a little hardware and is usually steadier.</p>""",
        body_html="""
  <h2>Reading through the logger</h2>
  <ul>
    <li>Nothing to wire: the logger is already on your WiFi.</li>
    <li>The logger has to forward the request to the inverter and back, so readings are slower and more prone to timeouts.</li>
    <li>A logger firmware update can change or close the local port. Keep a note of the working firmware version.</li>
    <li>The cloud keeps polling too, so the inverter's serial line is shared.</li>
  </ul>

  <h2>Reading the inverter directly</h2>
  <ul>
    <li>Needs a USB RS-485 adapter or an RS-485 gateway, or the inverter's own Modbus TCP port if it has one.</li>
    <li>Uses the register map in the maker's document, so the values match the document exactly.</li>
    <li>Keeps working if the maker's cloud or logger firmware changes.</li>
    <li>Check whether the inverter has a separate port for external monitoring. Do not share the port the logger or the energy meter uses.</li>
  </ul>
  <!-- AFFILIATE PLACEHOLDER: RS-485 gateway for replacing / bypassing a logger stick. No link until a programme is chosen. -->

  <h2>Which should you pick?</h2>
  <p>Try the logger route first if you just want to see numbers today. Move to a direct connection when you start automating
  anything (battery charging around a dynamic tariff, say), because a timeout at the wrong moment is more expensive than a
  small adapter. Either way, the registers are the same ones: find your model in the <a href="../solar/index.html">solar map list</a>.</p>
""",
        related=[
            ("solar/index", "Solar inverter and battery hub"),
            ("guides/rs485-vs-tcp-solar-modbus", "RS-485 or Modbus TCP?"),
        ],
    ))

    GUIDES.append(dict(
        slug="guides/read-battery-state-of-charge-modbus",
        title="How to read home battery state of charge over Modbus | Easy Modbus",
        question="How do I read my battery's state of charge over Modbus?",
        description="Where battery state of charge lives in SunSpec (models 124 and 802) and in maker-specific maps, how scale factors change the number, and how to show it in Home Assistant as a battery sensor.",
        answer_html="""<p>State of charge (SoC) is almost always a single 16-bit register holding a percentage. On SunSpec devices it is
    <code>ChaState</code> in the storage model 124 or <code>SoC</code> in the battery model 802, and you must multiply it by ten to the power of
    its scale-factor register (<code>ChaState_SF</code> or <code>SoC_SF</code>). On maker-specific maps the document gives a fixed scale such as
    1 or 0.1. Find the register on your model's map page, then let the generator write the Home Assistant sensor.</p>""",
        body_html="""
  <h2>SunSpec devices</h2>
  <ol>
    <li>Find where model 124 or 802 starts on your device (the map page lists it, or read the model chain from the base address).</li>
    <li>Read <code>ChaState</code> (124) or <code>SoC</code> (802) and its scale factor. A raw 5000 with a scale factor of -2 is 50.00 %.</li>
    <li>A raw value of 0xFFFF (65535) means "not implemented": the device does not report it. Do not show it as 655 %.</li>
  </ol>
  <p>The <a href="../sunspec-home-assistant-generator.html">SunSpec generator</a> does all three for you and marks the sensor
  as a battery sensor, so Home Assistant shows the battery icon and keeps statistics.</p>

  <h2>Maker-specific maps</h2>
  <p>Hybrid inverters that do not use SunSpec list SoC in their own map, usually with a fixed scale. Open your model in the
  <a href="../solar/index.html">solar map list</a> and search the register table for "SOC" or "state of charge". The Home Assistant
  button on the map page writes the sensor with the right scale and unit.</p>

  <h2>Reading is safe; writing the reserve is not</h2>
  <p>Next to SoC you will often find writable registers: minimum reserve, charge limits, forced charge. Our files leave those out
  unless you tick "Include writable registers". Changing them can stop the battery covering a power cut or break your tariff or grid rules.</p>
""",
        related=[
            ("solar/index", "Solar inverter and battery hub"),
            ("sunspec-home-assistant-generator", "SunSpec to Home Assistant generator"),
            ("guides/modbus-solar-home-assistant-energy-dashboard", "Modbus solar data in the Energy dashboard"),
        ],
    ))

    GUIDES.append(dict(
        slug="guides/modbus-solar-home-assistant-energy-dashboard",
        title="Modbus inverter data in the Home Assistant Energy dashboard | Easy Modbus",
        question="How do I get Modbus inverter data into the Home Assistant Energy dashboard?",
        description="The Energy dashboard needs energy sensors (kWh or Wh) with the right device and state class. How to use the inverter's energy counters, and what to do when the map only has power.",
        answer_html="""<p>The Energy dashboard only accepts energy sensors: a unit of Wh or kWh, <code>device_class: energy</code> and a
    <code>state_class</code> of <code>total_increasing</code> (or <code>total</code>). Use the inverter's own energy counters (lifetime yield, grid import,
    grid export, battery charge and discharge) where the map has them. If it only has power in watts, add a Riemann sum
    integral helper to turn power into energy.</p>""",
        body_html="""
  <h2>Step by step</h2>
  <ol>
    <li>On your model's map page, look for registers in Wh or kWh: total yield, grid import and export, battery charge and discharge energy.</li>
    <li>Generate the Home Assistant file with those registers ticked. Our generator gives energy registers
    <code>device_class: energy</code> and <code>state_class: total_increasing</code>, and SunSpec counters (such as <code>WH</code> with <code>WH_SF</code>) get their scale factor applied.</li>
    <li>Restart Home Assistant, wait for a few readings, then add the sensors under Settings, Dashboards, Energy.</li>
  </ol>

  <h2>Only power, no energy counter?</h2>
  <p>Add the "Integral sensor" helper (Riemann sum) on the power sensor, with the method set to "left" and the unit prefix "k".
  It turns watts into kWh. It is less accurate than the inverter's own counter and it misses anything that happens while Home Assistant is down.</p>

  <h2>Signs and directions</h2>
  <ul>
    <li>Grid power is often one register that is positive one way and negative the other. Check the map's description: which sign means import?</li>
    <li>The Energy dashboard wants import and export as two separate, always-rising energy sensors. If the device only gives one
    signed power value, split it with two template sensors and integrate each one.</li>
    <li>Battery charge and discharge work the same way.</li>
  </ul>
  <!-- AFFILIATE PLACEHOLDER: Modbus energy meter for grid import/export (DIN-rail, SunSpec or plain Modbus). No link until a programme is chosen. -->
""",
        related=[
            ("solar/index", "Solar inverter and battery hub"),
            ("guides/read-battery-state-of-charge-modbus", "Reading battery state of charge"),
            ("guides/modbus-to-home-assistant", "Guide: add a Modbus device to Home Assistant"),
        ],
    ))
