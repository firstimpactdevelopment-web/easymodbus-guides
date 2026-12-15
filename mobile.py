"""
Phone layout pass for easymodbus.com, applied by build_site.write() to every HTML page it writes.

Wide screens see the pages exactly as before. Below 640 px:
  * data tables become cards (mobile_tables.py, shared with the sister sites): the row's key column is the card
    title, the other cells are label/value pairs or chips; tables longer than mobile_tables.LONG rows show their
    first rows with a "Show all N rows" button. Header-less tables whose first row is all <th> get a <thead> first so
    they qualify.
  * tables a script fills in the browser (tool pages) are labelled and stacked at run time (class mt-live).
  * long card grids (ul.grid of model / manufacturer cards) show their first GRID_SHOW cards with a "Show all" button;
    typing in the grid's filter box shows every match.
  * tap targets (breadcrumbs, header link, related links, footer links, chips, buttons) get at least 44 px of height,
    code and hex strings wrap with overflow-wrap:anywhere instead of being clipped.
"""
import re

import mobile_tables

GRID_SHOW = 8      # cards shown on a phone before "Show all"
GRID_MIN = 12      # grids with more cards than this get clipped

_TABLE = re.compile(r"<table\b([^>]*)>(.*?)</table>", re.S)
_FIRST_ROW = re.compile(r"^(\s*)(<tr\b[^>]*>.*?</tr>)(.*)$", re.S)
_GRID = re.compile(r'<ul class="grid"([^>]*)>(.*?)</ul>', re.S)
_FOOTER = re.compile(r"<footer\b.*?</footer>", re.S)
_LINKS_P = re.compile(r"<p>((?:\s*<a\b[^>]*>[^<]*</a>\s*(?:&middot;|·)?\s*)+)</p>")


def _promote_head(m):
    """<table><tr><th>..</th>..</tr><tr><td>.. -> <table><thead>first row</thead><tbody>rest</tbody>."""
    attrs, body = m.group(1), m.group(2)
    if "<tbody id=" in body and "mt-js" not in attrs:
        # rows come from a script: no build-time cards, the page script labels and stacks them (mt-live)
        return "<table%s>%s</table>" % (mobile_tables._add_class(attrs, "mt-keep", "mt-js"), body)
    if "<thead" in body or "<tbody" in body or ' id="' in attrs or "<table" in body:
        return m.group(0)
    fm = _FIRST_ROW.match(body)
    if not fm:
        return m.group(0)
    first = fm.group(2)
    if "<td" in first or first.count("<th") < 3 or "<tr" not in fm.group(3):
        return m.group(0)
    return "<table%s>%s<thead>%s</thead><tbody>%s</tbody></table>" % (attrs, fm.group(1), first, fm.group(3))


def _grid(m):
    attrs, inner = m.group(1), m.group(2)
    n = inner.count("<li")
    if n <= GRID_MIN or "gclip" in attrs:
        return m.group(0)
    return '<ul class="grid gclip" data-n="%d"%s>%s</ul>' % (n, attrs, inner)


def _footer(m):
    return _LINKS_P.sub(lambda p: '<p class="flinks">%s</p>' % p.group(1), m.group(0))


def transform(page):
    if "<html" not in page or "</body>" not in page:
        return page
    page = _TABLE.sub(_promote_head, page)
    page = mobile_tables.transform(page)
    # the scrolling wrapper around a card table no longer needs to scroll, frame or clip on a phone
    page = re.sub(r'<div class="(tablewrap|scroll|scroll-x)">(\s*<table[^>]*\bmt-cards\b)',
                  r'<div class="\1 mt-wrap">\2', page)
    page = _GRID.sub(_grid, page)
    page = _FOOTER.sub(_footer, page)
    if "mobile-pass" not in page:
        page = page.replace("</head>", "<style>/* mobile-pass */%s%s</style>\n</head>" % (mobile_tables.CSS, CSS), 1)
        i = page.rfind("</body>")
        page = page[:i] + JS + "\n" + page[i:]
    return page


# Site colours for the shared card CSS, then the site's own phone rules. Two stylesheets feed the pages
# (build_site.CSS uses --box/--muted, register_library.CSS uses --panel/--mut), hence the fallbacks.
CSS = """
:root{--mt-bd:var(--line);--mt-bg:var(--panel,var(--box));--mt-fg:var(--fg);--mt-lb:var(--mut,var(--muted));
  --mt-line:var(--line);--mt-tc:#fff;--mt-nbg:var(--code);--mt-nfg:var(--accent);--mt-cbg:var(--code);
  --mt-bbg:var(--panel,var(--box));--mt-bc:var(--accent);
  --mt-lf:600 .76rem/1.3 "IBM Plex Mono",ui-monospace,monospace;--mt-ls:.06em;--mt-lt:uppercase;
  --mt-tf:700 1.1rem/1.35 "Archivo",system-ui,sans-serif;--mt-nf:600 .8rem/1.5 "IBM Plex Mono",ui-monospace,monospace;
  --mt-bf:700 1rem/1.2 "Archivo",system-ui,sans-serif}
details.grp > summary{list-style:none;cursor:pointer}
details.grp > summary::-webkit-details-marker{display:none}
@media (max-width:640px){
html{-webkit-text-size-adjust:100%}
.mt-wrap{overflow:visible!important;border:0!important;background:none!important;border-radius:0!important;margin-left:0;margin-right:0}
table.mt-cards{min-width:0!important}
table.mt-cards tr{border-radius:12px}
table.mt-cards td.mt-t a{color:inherit}
table.mt-cards td.mt-chip abbr{text-decoration:none}
table.mt-cards td.i small{display:inline;margin-left:.4rem}
table.mt-cards td.t,table.mt-cards td.i,table.mt-cards td.f{white-space:normal}
table.mt-cards .mt-chip .mt-v{min-width:0;overflow-wrap:anywhere}
table.mt-cards td.s,table.mt-cards td.d{color:var(--fg)}
table.pts.mt-cards .acc{font-size:.8rem}
table.pts.mt-cards td.d{order:5}
table.pts.mt-cards td.s{order:6}
table.pts.mt-cards td.s,table.pts.mt-cards td.d{font-size:.97rem}
table.mt-cards td.d,table.mt-cards td.s{grid-template-columns:minmax(0,1fr)}
table.mt-cards td.d .mt-v,table.mt-cards td.s .mt-v{margin-top:.1rem}
table.mt-keep:not(.mt-live){display:table;width:100%;table-layout:auto}
table.mt-keep:not(.mt-live) th,table.mt-keep:not(.mt-live) td{padding:.5rem .45rem}
details.grp > summary{display:flex;align-items:center;justify-content:space-between;gap:.8rem;min-height:52px;padding:.35rem .9rem;
  margin:.6rem 0;border:1px solid var(--line);border-radius:12px;background:var(--panel,var(--box))}
details.grp > summary::after{content:"+";font:700 1.4rem/1 "IBM Plex Mono",monospace;color:var(--accent)}
details.grp[open] > summary::after{content:"\2212"}
details.grp > summary h2{margin:0;font-size:1.08rem}
table.mt-cards td.mt-chip{font-family:"IBM Plex Mono",ui-monospace,monospace}
.mt-more{border-radius:10px}
table.mt-kv{border:1px solid var(--line);border-radius:12px;overflow:visible}
table.mt-kv th,table.mt-kv td{font-size:1rem}
table.mt-kv th,table.mt-kv td:first-child{font-size:.76rem;color:var(--mut,var(--muted))}
/* tables a script fills (tool pages): one stacked block per row */
table.mt-live{display:block;width:100%;min-width:0!important;border:0;margin:1rem 0 0;overflow:visible}
table.mt-live thead{display:none}
table.mt-live tr.mt-hrow{display:none}
table.mt-live td{overflow-wrap:break-word;word-break:normal}
table.mt-live tbody{display:flex;flex-direction:column;gap:.6rem}
table.mt-live tr{display:block;padding:.55rem .85rem;border:1px solid var(--line);border-radius:12px;background:var(--panel,var(--box))}
table.mt-live td{display:block;padding:.22rem 0;border:0;text-align:left;white-space:normal;overflow-wrap:anywhere;width:auto}
table.mt-live td[data-label]::before{content:attr(data-label);display:inline-block;min-width:7rem;margin-right:.6rem;
  font:600 .76rem/1.3 "IBM Plex Mono",ui-monospace,monospace;letter-spacing:.06em;text-transform:uppercase;color:var(--mut,var(--muted))}
table.mt-live td.mt-t{font-weight:700;font-size:1.05rem}
table.mt-live td.mt-t::before{content:none}
table.mt-live input[type=checkbox]{width:24px;height:24px}
.scroll,.scroll-x{overflow-x:visible!important}
.scroll:has(> table:not(.mt-live):not(.mt-cards)),.scroll-x:has(> table:not(.mt-live):not(.mt-cards)){overflow-x:auto!important}
/* card grids: first cards only until "Show all" or a search */
ul.gclip.g-clip:not(.g-search) > li:nth-child(n+%(gs1)d){display:none}
.card p{font-size:.95rem}
.card .meta,.card .k{font-size:.76rem}
/* readable code and hex instead of clipping */
code,kbd,samp{overflow-wrap:anywhere;word-break:normal}
pre{white-space:pre-wrap;overflow-wrap:anywhere}
td,th,dd{overflow-wrap:anywhere}
/* text size */
.muted,footer,.hint,.out-note,.tool .out-note,.updated{font-size:.95rem}
.facts dt{font-size:.74rem}
/* tap targets */
header.site{row-gap:0}
header.site a{display:inline-flex;align-items:center;min-height:44px}
.crumbs{margin-top:.8rem;gap:0 .4rem;font-size:.8rem}
.crumbs a{display:inline-flex;align-items:center;min-height:44px}
.crumbs li{display:flex;align-items:center;min-height:44px}
nav.more li{padding:0}
nav.more a{display:flex;align-items:center;min-height:48px;padding:.55rem 0}
footer p.flinks{display:flex;flex-wrap:wrap;gap:.2rem 1.2rem;font-size:0;margin-top:1rem}
footer p.flinks a{display:inline-flex;align-items:center;min-height:44px;font-size:1rem}
.chips{gap:.5rem}
.chip{min-height:44px;padding:.45rem .95rem;font-size:.85rem}
.btn,.tool button,.btns button,button.alt{min-height:44px}
.search,select.pick,.tool input,.tool select{min-height:48px;font-size:16px}
input[type=checkbox],input[type=radio]{min-height:0!important;width:24px!important;height:24px!important;flex:none}
body .tool .hint,body .tool ul.notes,body .tool .err{font-size:.95rem}
body .tool label{font-size:.8rem}
body .tool .scroll td,body .tool .scroll th{font-size:.97rem}
body .tool textarea{font-size:16px}
.faq summary{padding:.45rem 0;min-height:44px}
ul.toc a,ol.toc a{display:inline-block;padding:.35rem 0}
.cookie-consent{left:.6rem;right:.6rem;bottom:.6rem;font-size:.95rem}
.cookie-consent button{flex:1;min-height:44px}
}
""".replace("%(gs1)d", str(GRID_SHOW + 1))

JS = """<script>/* mobile-pass */(function(){
var nouns={all:'models',models:'models'};
[].forEach.call(document.querySelectorAll('ul.gclip'),function(ul){
  var n=ul.getAttribute('data-n'),b=document.createElement('button'),noun=ul.getAttribute('data-noun')||nouns[ul.id]||'cards';
  b.type='button';b.className='mt-more';
  function s(c){ul.classList.toggle('g-clip',c);b.setAttribute('aria-expanded',c?'false':'true');b.textContent=c?'Show all '+n+' '+noun:'Show fewer';}
  s(true);b.addEventListener('click',function(){var c=!ul.classList.contains('g-clip');s(c);if(c&&ul.getBoundingClientRect().top<0)ul.scrollIntoView();});
  ul.parentNode.insertBefore(b,ul.nextSibling);
  var f=ul.id&&document.querySelector('input[data-filter="'+ul.id+'"]');
  if(f)f.addEventListener('input',function(){var on=!!f.value.trim();ul.classList.toggle('g-search',on);b.hidden=on;});
});
/* a type chip filters a clipped table too: show every match while one is pressed */
[].forEach.call(document.querySelectorAll('table.mt-long[id]'),function(tb){
  var chips=document.querySelectorAll('[data-chip-for="'+tb.id+'"]'),f=document.querySelector('input[data-filter="'+tb.id+'"]');
  if(!chips.length)return;
  var w=tb.closest('.tablewrap,.scroll-x,.scroll')||tb,b=w.nextElementSibling;
  function upd(){var on=!!(f&&f.value.trim())||[].some.call(chips,function(c){return c.getAttribute('aria-pressed')==='true';});
    w.parentNode.classList.toggle('mt-searching',on);if(b&&b.classList.contains('mt-more'))b.hidden=on;}
  [].forEach.call(chips,function(c){c.addEventListener('click',function(){setTimeout(upd,0);});});
  if(f)f.addEventListener('input',upd);
});
/* filtering a scope (a div of grouped tables or a grid): open its groups, show every matching row */
[].forEach.call(document.querySelectorAll('input[data-filter]'),function(f){var sc=document.getElementById(f.getAttribute('data-filter'));if(!sc||sc.tagName==='TABLE')return;
  f.addEventListener('input',function(){var on=!!f.value.trim();sc.classList.toggle('mt-searching',on);
    [].forEach.call(sc.querySelectorAll('.mt-more'),function(b){b.hidden=on;});
    if(on)[].forEach.call(sc.querySelectorAll('details.grp'),function(d){d.open=true;});});});
/* collapsible groups start closed on a phone */
if(window.matchMedia&&matchMedia('(max-width:640px)').matches)[].forEach.call(document.querySelectorAll('details.grp[open]'),function(d){d.open=false;});
/* a link to one row (#r-hr-40) opens the clipped table it sits in */
function hash(){var id=decodeURIComponent(location.hash.slice(1));if(!id)return;var el=document.getElementById(id);if(!el||!el.closest)return;
  var d=el.closest('details');if(d)d.open=true;
  var tb=el.closest('table.mt-clip');if(tb){var w=tb.closest('.tablewrap,.scroll-x,.scroll')||tb,b=w.nextElementSibling;if(b&&b.classList.contains('mt-more'))b.click();el.scrollIntoView();}
  var ul=el.closest('ul.g-clip');if(ul){var g=ul.nextElementSibling;if(g&&g.classList.contains('mt-more'))g.click();el.scrollIntoView();}}
hash();window.addEventListener('hashchange',hash);
/* tables a script fills: label every cell with its column name so the phone CSS can stack them */
var q=0;
function live(){q=0;[].forEach.call(document.querySelectorAll('table:not(.mt-cards):not(.mt-kv):not(.mt-keep),table.mt-js'),function(t){
  var h=t.tHead&&t.tHead.rows[t.tHead.rows.length-1];
  if(!h&&t.rows.length&&![].some.call(t.rows[0].cells,function(c){return c.tagName!=='TH';})){h=t.rows[0];h.classList.add('mt-hrow');}
  if(!h)return;
  var names=[],ti=-1;[].forEach.call(h.cells,function(c){for(var k=0;k<(c.colSpan||1);k++)names.push(c.textContent.trim());});
  if(names.length<4&&!t.classList.contains('mt-live'))return;
  t.classList.add('mt-live');for(var k=0;k<names.length;k++)if(names[k]){ti=k;break;}
  [].forEach.call(t.tBodies,function(tb){[].forEach.call(tb.rows,function(r){if(r===h)return;var i=0;[].forEach.call(r.cells,function(c){
    if(names[i]&&!c.hasAttribute('data-label'))c.setAttribute('data-label',names[i]);if(i===ti)c.classList.add('mt-t');i+=c.colSpan||1;});});});});}
live();if(window.MutationObserver)new MutationObserver(function(){if(!q)q=requestAnimationFrame(live);}).observe(document.body,{childList:true,subtree:true});
})();</script>"""
