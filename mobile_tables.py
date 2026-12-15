"""
Phone layout for data tables (shared by mbuslibrary.com, n2kdeckhand.com and ocpplibrary.com; keep the three copies equal).

Runs as the last step of the build over every finished HTML file, so translated pages get it too, with their own
translated column names. Wide screens see the same tables as before; below 640 px the CSS turns them into cards.

What it does to each <table>:
  * Tables with a header row and 4 or more columns (3 when the rows hold long text) get class "mt-cards". Every body cell gets data-label="<its column
    name>", so the phone CSS can print the name above or beside the value. Cell roles:
      - the "#" column (or a <th class="mt-badge">) becomes a small badge in the card corner (class mt-n);
      - the title cell is the first other column, or the one whose <th> has class "mt-title" (class mt-t);
      - columns whose <th> has class "mt-chip" become small inline chips (class mt-chip);
      - empty cells and cells holding only a dash are hidden on phones (class mt-e).
  * Tables without a header row whose rows are "label cell + value cell" get class "mt-kv": on phones the label sits
    above the value instead of taking a fixed-width column.
  * Tables with a header row and more than LONG rows (and no id, so no script of their own filters them) get class "mt-long" and
    data-mt-rows; the script added at the end of the page shows the first SHOW rows on phones with a
    "Show all N rows" button.
  * Opt out: class "mt-keep" on the table leaves it alone; an existing class "stack" (OCPP's own card tables) only gets the
    "show the first rows" treatment when it is long.
"""
import html as _html
import io
import os
import re

MIN_COLS = 4
LONG = 14
SHOW = 10
BADGE = {"#", "no.", "nr.", "n°", "nº", "lp.", "n.", "nr"}

_TABLE = re.compile(r"<table\b([^>]*)>(.*?)</table>", re.S)
_ROW = re.compile(r"<tr\b([^>]*)>(.*?)</tr>", re.S)
_CELL = re.compile(r"<(td|th)\b([^>]*)>", re.S)
_TAGS = re.compile(r"<[^>]+>")
_CLASS = re.compile(r'\sclass\s*=\s*"([^"]*)"')
_SPAN = re.compile(r'\scolspan\s*=\s*"?(\d+)')
DASH = {"", "-", "–", "—", "n/a", "−"}


def _text(s):
    return " ".join(_html.unescape(_TAGS.sub(" ", s)).split())


def _classes(attrs):
    m = _CLASS.search(attrs)
    return m.group(1).split() if m else []


def _add_class(attrs, *cls):
    cls = [c for c in cls if c]
    if not cls:
        return attrs
    m = _CLASS.search(attrs)
    if m:
        have = m.group(1).split()
        new = have + [c for c in cls if c not in have]
        return attrs[:m.start()] + ' class="%s"' % " ".join(new) + attrs[m.end():]
    return attrs + ' class="%s"' % " ".join(cls)


def _cells(row):
    """[(start, end, tag, attrs, inner_text)] for the cells of one row (start/end span the opening tag)."""
    ms = list(_CELL.finditer(row))
    out = []
    for i, m in enumerate(ms):
        stop = ms[i + 1].start() if i + 1 < len(ms) else len(row)
        out.append((m.start(), m.end(), m.group(1), m.group(2), row[m.end():stop]))
    return out


def _header(thead):
    rows = list(_ROW.finditer(thead))
    if not rows:
        return []
    cols = []
    for _, _, _, attrs, inner in _cells(rows[-1].group(2)):
        span = int((_SPAN.search(attrs) or [0, 1])[1])
        cols += [(_text(inner.replace("</th>", "")), _classes(attrs))] * max(span, 1)
    return cols


def _cards(attrs, body):
    tb0 = body.find("<thead")
    tb1 = body.find("</thead>")
    cols = _header(body[tb0:tb1])
    if len(cols) < MIN_COLS - 1 or (len(cols) == MIN_COLS - 1 and not _wordy(cols, body[tb1:])):
        return _long_only(attrs, body, tb1)
    names = [c[0] for c in cols]
    badge = [i for i, (n, cl) in enumerate(cols) if "mt-badge" in cl or n.lower() in BADGE]
    title = [i for i, (n, cl) in enumerate(cols) if "mt-title" in cl]
    if not title:
        title = [i for i in range(len(cols)) if i not in badge and names[i]][:1]
    chips = {i for i, (n, cl) in enumerate(cols) if "mt-chip" in cl}
    head, rest = body[:tb1 + 8], body[tb1 + 8:]
    nrows = [0]

    def row(m):
        rattrs, inner = m.group(1), m.group(2)
        cells = _cells(inner)
        if not cells:
            return m.group(0)
        nrows[0] += 1
        if len(cells) == 1 and int((_SPAN.search(cells[0][3]) or [0, 1])[1]) > 1:
            return "<tr%s>%s</tr>" % (_add_class(rattrs, "mt-grp"), inner)
        out, pos, col = [], 0, 0
        for start, end, tag, cattrs, content in cells:
            span = int((_SPAN.search(cattrs) or [0, 1])[1])
            cls = []
            if col in badge:
                cls.append("mt-n")
            elif title and col == title[0]:
                cls.append("mt-t")
            elif col in chips:
                cls.append("mt-chip")
            if _text(content.replace("</%s>" % tag, "")).lower() in DASH and "<input" not in content and "<button" not in content \
                    and "<select" not in content and "<img" not in content and "<svg" not in content:
                cls.append("mt-e")
            a = _add_class(cattrs, *cls)
            if col < len(names) and names[col] and "data-label=" not in a:
                a += ' data-label="%s"' % _html.escape(names[col], quote=True)
            out.append(inner[pos:start])
            # the value goes in one span so the label and the value are exactly two grid items
            close = content.rfind("</%s>" % tag)
            val, tail = (content[:close], content[close:]) if close >= 0 else (content.rstrip(), content[len(content.rstrip()):])
            out.append('<%s%s><span class="mt-v">%s</span>%s' % (tag, a, val, tail))
            pos = start + (end - start) + len(content)
            col += max(span, 1)
        out.append(inner[pos:])
        return "<tr%s>%s</tr>" % (rattrs, "".join(out))

    rest = _ROW.sub(row, rest)
    cls = ["mt-cards"]
    if nrows[0] > LONG and _clippable(attrs, rest):
        cls.append("mt-long")
        attrs = attrs + ' data-mt-rows="%d"' % nrows[0]
    return "<table%s>%s%s</table>" % (_add_class(attrs, *cls), head, rest)


_FILTERED = set()   # ids of tables that a <input data-filter="id"> box filters (set per page by transform)
_ID = re.compile(r'\sid\s*=\s*"([^"]*)"')


def _clippable(attrs, body):
    """Tables a script fills or filters are left alone, except the ones filtered by a data-filter box (the script below
    pauses the clipping while that box has text)."""
    if "<tbody id=" in body:
        return False
    m = _ID.search(attrs)
    return m is None or m.group(1) in _FILTERED


def _wordy(cols, rest):
    """A 3-column table is worth a card on a phone when its rows or its headings hold a lot of text."""
    if sum(len(n) for n, _ in cols) > 34:
        return True
    rows = [_text(r.group(2)) for r in _ROW.finditer(rest)]
    return bool(rows) and max(len(r) for r in rows) > 48


def _long_only(attrs, body, tb1):
    """Narrow table that stays a table: only the "show the first rows" treatment when it is long."""
    n = sum(1 for r in _ROW.finditer(body[tb1:]) if _CELL.search(r.group(2)))
    if n > LONG and _clippable(attrs, body):
        return "<table%s>%s</table>" % (_add_class(attrs, "mt-long") + ' data-mt-rows="%d"' % n, body)
    return None


def _kv(attrs, body):
    rows = list(_ROW.finditer(body))
    if not rows:
        return None
    for r in rows:
        cells = _cells(r.group(2))
        if len(cells) != 2 or _SPAN.search(cells[0][3]) or _SPAN.search(cells[1][3]):
            return None
    return "<table%s>%s</table>" % (_add_class(attrs, "mt-kv"), body)


def transform_table(m):
    attrs, body = m.group(1), m.group(2)
    cl = _classes(attrs)
    if "stack" in cl and "mt-long" not in cl and "<table" not in body:
        # OCPP's own card tables keep their look, but a long one still shows only its first rows on a phone
        tb = body.find("<tbody")
        return _long_only(attrs, body, max(tb, 0)) or m.group(0)
    if "mt-keep" in cl or "stack" in cl or "mt-cards" in cl or "mt-kv" in cl or "mt-long" in cl or "<table" in body:
        return m.group(0)
    if "<thead" in body:
        return _cards(attrs, body) or m.group(0)
    return _kv(attrs, body) or m.group(0)


# "Show all N rows" for long card tables, in the page language
JS = ("<script>(function(){var T={en:['Show all %n rows','Show fewer rows'],de:['Alle %n Zeilen zeigen','Weniger Zeilen zeigen'],"
      "fr:['Afficher les %n lignes','Afficher moins de lignes'],es:['Mostrar las %n filas','Mostrar menos filas'],"
      "it:['Mostra tutte le %n righe','Mostra meno righe'],pl:['Pokaż wszystkie wiersze (%n)','Pokaż mniej wierszy'],"
      "nl:['Alle %n rijen tonen','Minder rijen tonen']},t=T[(document.documentElement.lang||'en').slice(0,2)]||T.en;"
      "[].forEach.call(document.querySelectorAll('table.mt-long'),function(tb){var n=tb.getAttribute('data-mt-rows'),"
      "b=document.createElement('button'),w=tb.parentNode&&/(^| )(table-?wrap|tablewrap|scroll-x)( |$)/.test(tb.parentNode.className)?tb.parentNode:tb;"
      "b.type='button';b.className='mt-more';function s(c){tb.classList.toggle('mt-clip',c);b.setAttribute('aria-expanded',c?'false':'true');"
      "b.textContent=c?t[0].replace('%n',n):t[1];}s(true);b.addEventListener('click',function(){var c=!tb.classList.contains('mt-clip');s(c);"
      "if(c&&w.getBoundingClientRect().top<0)w.scrollIntoView();});w.parentNode.insertBefore(b,w.nextSibling);"
      "var fs=tb.id?document.querySelectorAll('input[data-filter=\"'+tb.id+'\"],select[data-for=\"'+tb.id+'\"]'):[];"
      "function u(){var on=[].some.call(fs,function(f){return !!f.value.trim();});w.parentNode.classList.toggle('mt-searching',on);b.hidden=on;}"
      "[].forEach.call(fs,function(f){f.addEventListener('input',u);f.addEventListener('change',u);});});})();</script>")


def transform(page):
    if "<table" not in page:
        return page
    _FILTERED.clear()
    _FILTERED.update(re.findall(r'data-filter="([^"]+)"', page))
    _FILTERED.update(re.findall(r'<select[^>]*\sdata-for="([^"]+)"', page))
    new = _TABLE.sub(transform_table, page)
    if "mt-long" in new and "</body>" in new and "table.mt-long" not in new:
        i = new.rfind("</body>")
        new = new[:i] + JS + "\n" + new[i:]
    return new


def run(out_dir):
    """Rewrite every .html file under out_dir in place. Returns how many files changed."""
    n = 0
    for base, _, files in os.walk(out_dir):
        for f in files:
            if not f.endswith(".html"):
                continue
            p = os.path.join(base, f)
            with io.open(p, encoding="utf-8") as fh:
                src = fh.read()
            new = transform(src)
            if new != src:
                with io.open(p, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(new)
                n += 1
    return n


# Phone CSS. Each site sets the --mt-* colours (see the comment in its stylesheet); the fallbacks are neutral.
CSS = """
.mt-more{display:none}
@media (max-width:640px){
table.mt-cards{display:block;width:100%;border:0;background:none;margin:1rem 0;font-size:1rem;overflow:visible}
table.mt-cards thead{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
table.mt-cards tbody{display:flex;flex-direction:column;gap:.7rem;background:none}
table.mt-cards tr{display:flex;flex-wrap:wrap;align-items:center;gap:.4rem;position:relative;margin:0;padding:.65rem .85rem .8rem;
  border:var(--mt-bw,1px) solid var(--mt-bd,#888);background:var(--mt-bg,transparent);color:var(--mt-fg,inherit)}
table.mt-cards tr[hidden],table.mt-cards tr.hide,table.mt-cards tr.off{display:none}
table.mt-cards tr:hover{background:var(--mt-bg,transparent)}
table.mt-cards td,table.mt-cards tbody th{display:grid;grid-template-columns:minmax(5.5rem,34%) minmax(0,1fr);gap:.15rem .75rem;align-items:baseline;
  width:100%;min-width:0;margin:0;padding:.4rem 0 0;border:0;border-top:1px solid var(--mt-line,rgba(127,127,127,.3));background:none;color:inherit;
  font:inherit;font-size:.97rem;line-height:1.45;text-align:left;text-transform:none;letter-spacing:normal;white-space:normal;overflow-wrap:anywhere;box-shadow:none}
table.mt-cards td::before,table.mt-cards tbody th::before{content:attr(data-label);font:var(--mt-lf,600 .8rem/1.3 system-ui,sans-serif);
  letter-spacing:var(--mt-ls,.02em);text-transform:var(--mt-lt,none);color:var(--mt-lb,inherit);overflow-wrap:normal}
table.mt-cards .mt-t{display:block;order:-1;border-top:0;padding:0 2.9rem .15rem 0;font:var(--mt-tf,700 1.08rem/1.35 inherit);color:var(--mt-tc,inherit)}
table.mt-cards .mt-t::before{content:none}
table.mt-cards .mt-t code{font-size:1em;white-space:normal;overflow-wrap:anywhere}
table.mt-cards .mt-n{position:absolute;top:.55rem;right:.6rem;display:inline-flex;justify-content:center;align-items:center;width:auto;min-width:2rem;
  padding:.05rem .4rem;border:0;font:var(--mt-nf,600 .78rem/1.5 monospace);background:var(--mt-nbg,rgba(127,127,127,.2));color:var(--mt-nfg,inherit)}
table.mt-cards .mt-n::before{content:"#";font:inherit;color:inherit;letter-spacing:0;text-transform:none}
table.mt-cards .mt-chip{display:inline-flex;gap:.4rem;align-items:baseline;width:auto;flex:none;max-width:100%;margin:.15rem 0 0;padding:.2rem .55rem;
  border:1px solid var(--mt-line,rgba(127,127,127,.35));background:var(--mt-cbg,transparent);font-size:.9rem;line-height:1.35}
table.mt-cards .mt-chip::before{font-size:.72rem}
table.mt-cards .mt-t + .mt-chip,table.mt-cards .mt-n + .mt-chip{margin-top:.3rem}
table.mt-cards .mt-chip + td:not(.mt-chip):not(.mt-e){margin-top:.3rem}
table.mt-cards .mt-e{display:none}
table.mt-cards code{white-space:normal;overflow-wrap:anywhere;word-break:normal}
table.mt-cards td.num{text-align:left}
table.mt-cards tr.mt-grp{display:block;padding:.5rem .85rem;border:0;background:none}
table.mt-cards tr.mt-grp > *{display:block;border:0;padding:0;font-weight:700}
table.mt-cards tr.mt-grp > *::before{content:none}
table.mt-clip tbody tr:nth-child(n+%(show1)d){display:none}
main pre,main pre code{white-space:pre-wrap;overflow-wrap:anywhere;word-break:normal}
main select{max-width:100%}
.mt-searching table.mt-cards.mt-clip tbody tr:not([hidden]):not(.hide):not(.off){display:flex}
.mt-searching table.mt-clip:not(.mt-cards):not(.stack) tbody tr:not([hidden]):not(.hide):not(.off){display:table-row}
.mt-searching table.stack.mt-clip tbody tr:not([hidden]):not(.hide):not(.off),table.stack.mt-clip tbody tr:target{display:block}
.mt-searching .mt-more,.mt-more[hidden]{display:none}
.mt-more{display:flex;align-items:center;justify-content:center;width:100%%;min-height:48px;margin:-.2rem 0 1.2rem;padding:.6rem 1rem;cursor:pointer;
  font:var(--mt-bf,700 1rem/1.2 inherit);border:var(--mt-bw,1px) solid var(--mt-bd,#888);background:var(--mt-bbg,transparent);color:var(--mt-bc,inherit)}
.mt-more[aria-expanded=true]{margin-top:.6rem}
table.mt-kv{display:block;border-width:var(--mt-bw,1px)}
table.mt-kv tbody,table.mt-kv tr{display:block}
table.mt-kv tr{padding:.55rem .85rem .65rem;border-bottom:1px solid var(--mt-line,rgba(127,127,127,.3))}
table.mt-kv tr:last-child{border-bottom:0}
table.mt-kv th,table.mt-kv td{display:block;width:auto!important;min-width:0;padding:0;border:0;background:none;color:inherit;white-space:normal;overflow-wrap:anywhere}
table.mt-kv th,table.mt-kv td:first-child{font:var(--mt-lf,600 .8rem/1.3 system-ui,sans-serif);letter-spacing:var(--mt-ls,.02em);text-transform:var(--mt-lt,none);color:var(--mt-lb,inherit);margin-bottom:.2rem}
table.mt-kv code{white-space:normal;overflow-wrap:anywhere}
}
""".replace("%(show1)d", str(SHOW + 1)).replace("%%", "%")
