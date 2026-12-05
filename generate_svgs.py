"""Generate the profile README SVGs into ./assets.

    python generate_svgs.py

Fonts (all SIL OFL, in ./fonts) are instanced, subset to the glyphs each SVG
uses, and embedded as base64 WOFF2 -- GitHub serves README SVGs through <img>,
which blocks external fonts, so this is the only way they render everywhere.
The portrait is embedded the same way. Links can't live inside an <img>, so
every link stays in README.md.
"""
import base64
import io
import math
import random
import re
from datetime import date
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from PIL import Image, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "assets"
FONTS = ROOT / "fonts"
OUT.mkdir(exist_ok=True)

# --------------------------------------------------------------- facts
# Keep these verifiable. PUBLIC_REPOS = `gh api users/utsavmehta24 --jq .public_repos`
NAME_1, NAME_2 = "UTSAV", "MEHTA"
HANDLE = "@utsavmehta24"
CITY = "Bengaluru"
ROLE = "Analyst @ dentsu Global Services"
PUBLIC_REPOS = 31
SNAPSHOT = date.today().strftime("%d %b %Y").upper()

# --------------------------------------------------------------- palette
BG0, BG1 = "#060a14", "#0a1226"
CARD, CARD2, LINE = "#0d1528", "#111b33", "#1c2844"
TEXT, MUTED, DIM = "#eef2f8", "#a3aec3", "#7d8aa5"
CYAN, CYAN2 = "#22d3ee", "#38bdf8"
AMBER = "#fbbf24"
RED, GREEN = "#f87171", "#34d399"
EASE = "cubic-bezier(.16,1,.3,1)"

# --------------------------------------------------------------- fonts
# (family, weight, file, variable-axis weight or None)
FACES = [
    ("UM Display", 800, "barlow-xb.ttf", None),
    ("UM Display", 700, "barlow-bold.ttf", None),
    ("UM Sans", 400, "jakarta.ttf", 400),
    ("UM Sans", 600, "jakarta.ttf", 600),
    ("UM Sans", 800, "jakarta.ttf", 800),
    ("UM Mono", 400, "mono.ttf", 400),
    ("UM Mono", 700, "mono.ttf", 700),
]
_static = {}  # (family, weight) -> ttf bytes


def _load_faces():
    for fam, wt, fn, axis in FACES:
        f = TTFont(FONTS / fn)
        if axis is not None:
            f = instancer.instantiateVariableFont(f, {"wght": axis})
        buf = io.BytesIO()
        f.save(buf)
        _static[(fam, wt)] = buf.getvalue()


_load_faces()
_pil = {}


def tw(s, fam="UM Sans", wt=400, size=14, ls=0.0):
    """Exact rendered width of s in px, from the same font that gets embedded."""
    key = (fam, wt, size)
    if key not in _pil:
        _pil[key] = ImageFont.truetype(io.BytesIO(_static[(fam, wt)]), size)
    return _pil[key].getlength(s) + ls * len(s)


def font_css(svg_text):
    """@font-face rules, each subset to only the glyphs this SVG uses."""
    chars = set()
    for chunk in re.findall(r">([^<>]+)<", svg_text):
        chars |= set(chunk.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">"))
    chars |= set(" ·")
    used = set()
    for fam, wt in re.findall(r'class="(?:[^"]*\s)?f-(d|s|m)(\d)(?:\s[^"]*)?"', svg_text):
        used.add(({"d": "UM Display", "s": "UM Sans", "m": "UM Mono"}[fam], int(wt) * 100))
    rules = []
    for (fam, wt), data in _static.items():
        if (fam, wt) not in used:
            continue
        f = TTFont(io.BytesIO(data))
        opts = subset.Options()
        opts.flavor = "woff2"
        opts.layout_features = ["kern", "liga"]
        opts.name_IDs = []
        opts.notdef_outline = True
        sub = subset.Subsetter(opts)
        sub.populate(text="".join(sorted(chars)))
        sub.subset(f)
        buf = io.BytesIO()
        f.flavor = "woff2"
        f.save(buf)
        b64 = base64.b64encode(buf.getvalue()).decode()
        rules.append(f"@font-face{{font-family:'{fam}';font-weight:{wt};"
                     f"src:url(data:font/woff2;base64,{b64}) format('woff2');}}")
    return "\n".join(rules)


# font classes: f-d8 = display 800, f-s6 = sans 600, f-m4 = mono 400 ...
FONT_CLASSES = """
.f-d8{font-family:'UM Display',Impact,sans-serif;font-weight:800}
.f-d7{font-family:'UM Display',Impact,sans-serif;font-weight:700}
.f-s4{font-family:'UM Sans',system-ui,sans-serif;font-weight:400}
.f-s6{font-family:'UM Sans',system-ui,sans-serif;font-weight:600}
.f-s8{font-family:'UM Sans',system-ui,sans-serif;font-weight:800}
.f-m4{font-family:'UM Mono',ui-monospace,monospace;font-weight:400}
.f-m7{font-family:'UM Mono',ui-monospace,monospace;font-weight:700}
"""


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def T(x, y, s, cls="f-s4", size=14, fill=TEXT, anchor="start", ls=0, extra=""):
    a = f' text-anchor="{anchor}"' if anchor != "start" else ""
    l = f' letter-spacing="{ls}"' if ls else ""
    return f'<text x="{x:.1f}" y="{y:.1f}" class="{cls}" font-size="{size}" fill="{fill}"{a}{l} {extra}>{esc(s)}</text>'


def eyebrow(x, y, num, label):
    return (f'<text x="{x}" y="{y}" class="f-m7" font-size="12" letter-spacing="2.5" fill="{MUTED}">'
            f'<tspan fill="{CYAN}">{num}</tspan> / {esc(label)}</text>')


def in_(delay, body, cls="in"):
    return f'<g class="{cls}" style="animation-delay:{delay:.2f}s">{body}</g>'


def frame(w, h, body, css="", title="", defs=""):
    inner = f"""<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="{BG0}"/><stop offset=".6" stop-color="{BG1}"/><stop offset="1" stop-color="{BG0}"/>
  </linearGradient>
  <linearGradient id="edge" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="{CYAN}" stop-opacity=".45"/><stop offset=".5" stop-color="{LINE}" stop-opacity=".8"/><stop offset="1" stop-color="{AMBER}" stop-opacity=".4"/>
  </linearGradient>
  <pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse">
    <circle cx="1" cy="1" r="1" fill="#ffffff" opacity=".045"/>
  </pattern>
  <radialGradient id="gC"><stop offset="0" stop-color="{CYAN}" stop-opacity=".22"/><stop offset="1" stop-color="{CYAN}" stop-opacity="0"/></radialGradient>
  <radialGradient id="gA"><stop offset="0" stop-color="{AMBER}" stop-opacity=".16"/><stop offset="1" stop-color="{AMBER}" stop-opacity="0"/></radialGradient>
  <linearGradient id="cyanText" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="{CYAN}"/><stop offset="1" stop-color="{CYAN2}"/>
  </linearGradient>
  <clipPath id="frameClip"><rect width="{w}" height="{h}" rx="20"/></clipPath>
  {defs}
</defs>
<style>
{FONT_CLASSES}
@keyframes rise {{ from {{ opacity:0; transform:translateY(14px); }} to {{ opacity:1; transform:none; }} }}
@keyframes fade {{ from {{ opacity:0; }} to {{ opacity:1; }} }}
@keyframes pulse {{ 0%,100% {{ opacity:1; }} 50% {{ opacity:.3; }} }}
.in {{ animation: rise .9s {EASE} both; }}
.fade {{ animation: fade 1.2s ease-out both; }}
.pulse {{ animation: pulse 2.2s ease-in-out infinite; }}
{css}
@media (prefers-reduced-motion: reduce) {{ *,*::before {{ animation:none !important; }} .slide.s0,.pip.s0 {{ opacity:1; }} .shine {{ display:none; }} }}
</style>
<g clip-path="url(#frameClip)">
<rect width="{w}" height="{h}" fill="url(#bg)"/>
<rect width="{w}" height="{h}" fill="url(#grid)"/>
{body}
</g>
<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="20" fill="none" stroke="url(#edge)"/>"""
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(title)}">\n'
            f"<title>{esc(title)}</title>\n")
    fonts = font_css(inner)
    inner = inner.replace("<style>\n", f"<style>\n{fonts}\n", 1)
    return head + inner + "\n</svg>\n"


def portrait_b64(size):
    im = Image.open(ROOT / "assets" / "avatar-src.png").convert("RGBA").resize((size, size), Image.LANCZOS)
    a = im.getchannel("A").filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(size / 260))
    im.putalpha(a)  # feather the cut-out edge so it melts into the glow
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=86, method=6)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode()


# --------------------------------------------------------------- icons (24px grid, stroke)
def icon(kind, x, y, col=MUTED, s=16):
    k = s / 24
    paths = {
        "pin": '<path d="M12 21s-7-6.2-7-11.5A7 7 0 0 1 19 9.5C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>',
        "brief": '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M9 7V5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2M3 13h18"/>',
        "repo": '<path d="M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3z"/><path d="M5 17a3 3 0 0 1 3-3h11"/>',
        "bolt": '<path d="M13 2 4 14h7l-1 8 9-12h-7z"/>',
        "shield": '<path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6z"/><path d="m9 12 2 2 4-4"/>',
        "braces": '<path d="M8 3c-2 0-3 1-3 3v3c0 1.5-1 2.5-2 3 1 .5 2 1.5 2 3v3c0 2 1 3 3 3M16 3c2 0 3 1 3 3v3c0 1.5 1 2.5 2 3-1 .5-2 1.5-2 3v3c0 2-1 3-3 3"/>',
        "search": '<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>',
    }
    return (f'<g transform="translate({x:.1f},{y:.1f}) scale({k:.3f})" fill="none" stroke="{col}" '
            f'stroke-width="{2/k*0.75:.2f}" stroke-linecap="round" stroke-linejoin="round">{paths[kind]}</g>')


# ================================================================ 01 HERO
def hero():
    W, H = 1080, 600
    L = 52
    css = f"""
@keyframes nameIn {{ from {{ opacity:0; transform:translateY(40px); }} to {{ opacity:1; transform:none; }} }}
.name {{ animation: nameIn 1.1s {EASE} both; }}
@keyframes portraitIn {{ from {{ opacity:0; transform:translateY(24px) scale(.97); }} to {{ opacity:1; transform:none; }} }}
.portrait {{ transform-box: fill-box; transform-origin: 50% 100%; animation: portraitIn 1.4s {EASE} .2s both; }}
@keyframes blink {{ 50% {{ opacity:0; }} }}
.cursor {{ animation: blink 1.05s steps(1) infinite; }}
"""
    p = []
    # glows
    p.append(f'<circle cx="840" cy="300" r="330" fill="url(#gC)"/><circle cx="1010" cy="560" r="260" fill="url(#gA)"/>')
    # top bar
    p.append(in_(0, T(L, 44, "UM / ANALYST → ML · DEVOPS", "f-m4", 12, MUTED, ls=2.5)
              + T(620, 44, f"{CITY.upper()}, IN", "f-m4", 12, MUTED, ls=2.5)
              + T(W - L, 46, "///", "f-d8", 22, AMBER, "end", ls=1)
              + f'<line x1="{L}" y1="66" x2="{W-L}" y2="66" stroke="{LINE}"/>', "fade"))
    # status pill
    pill_txt = "OPEN TO ML / DEVOPS ROLES"
    pw = tw(pill_txt, "UM Mono", 700, 11, 1.8) + 44
    p.append(in_(.15, f'<rect x="{L}" y="90" width="{pw:.0f}" height="28" rx="6" fill="{CYAN}" fill-opacity=".07" stroke="{CYAN}" stroke-opacity=".5"/>'
                  + f'<circle class="pulse" cx="{L+16}" cy="104" r="4" fill="{GREEN}"/>'
                  + T(L + 29, 108, pill_txt, "f-m7", 11, CYAN, ls=1.8)))
    p.append(in_(.25, T(L, 166, "Hi there, I'm", "f-m4", 18, MUTED) + f'<rect class="cursor" x="{L+tw("Hi there, I'm", "UM Mono", 400, 18)+6:.0f}" y="151" width="9" height="19" fill="{CYAN}"/>'))
    # NAME
    ns = 138
    p.append(f'<g class="name" style="animation-delay:.3s">{T(L-4, 290, NAME_1, "f-d8", ns, TEXT, ls=1)}</g>')
    p.append(f'<g class="name" style="animation-delay:.42s">{T(L-4, 404, NAME_2, "f-d8", ns, "url(#cyanText)", ls=1)}</g>')
    mx = L - 4 + tw(NAME_2, "UM Display", 800, ns, 1) + 20
    p.append(in_(.7, T(mx, 336, "///", "f-d8", 22, AMBER, ls=1)
                  + T(mx, 368, "DATA IN.", "f-d8", 38, TEXT, ls=.5)
                  + T(mx, 403, "TRUST OUT.", "f-d8", 38, AMBER, ls=.5)))
    assert mx + tw("TRUST OUT.", "UM Display", 800, 38, .5) < 640, mx
    # role + description
    role = "Analyst @ dentsu"
    rw = tw(role, "UM Sans", 800, 24)
    nxt = "→ next: ML · DevOps"
    p.append(in_(.8, T(L, 452, role, "f-s8", 24, TEXT)
                  + T(L + rw + 12, 451, nxt, "f-m7", 14, CYAN)))
    assert L + rw + 12 + tw(nxt, "UM Mono", 700, 14) < 660
    p.append(in_(.9, T(L, 490, "Pipelines that validate what they ingest", "f-m4", 15, MUTED)
                  + T(L, 514, "& ML tools that explain their own scores.", "f-m4", 15, MUTED)))
    # footer facts
    facts = [("pin", CITY), ("brief", "Data · ML · DevOps"), ("repo", f"{PUBLIC_REPOS} repos"), ("bolt", "Live ML demo")]
    fx = L
    row = [f'<line x1="{L}" y1="540" x2="640" y2="540" stroke="{LINE}"/>']
    for kind, label in facts:
        row.append(icon(kind, fx, 558, AMBER if kind == "bolt" else MUTED, 16) + T(fx + 24, 571, label, "f-m4", 13, MUTED))
        fx += 24 + tw(label, "UM Mono", 400, 13) + 30
    assert fx < 680, fx
    p.append(in_(1.0, "".join(row)))
    # portrait
    cx, cy = 845, 300
    rings = f"""
<circle cx="{cx}" cy="{cy}" r="196" fill="none" stroke="{LINE}" stroke-width="1"/>
<circle cx="{cx}" cy="{cy}" r="222" fill="none" stroke="{CYAN}" stroke-opacity=".18" stroke-dasharray="2 7">
  <animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" to="360 {cx} {cy}" dur="80s" repeatCount="indefinite"/>
</circle>
<g><path d="M{cx-196*math.cos(math.radians(60)):.1f} {cy-196*math.sin(math.radians(60)):.1f} A196 196 0 0 1 {cx+196*math.cos(math.radians(70)):.1f} {cy-196*math.sin(math.radians(70)):.1f}"
   fill="none" stroke="{AMBER}" stroke-width="3" stroke-linecap="round"/>
  <animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" to="360 {cx} {cy}" dur="24s" repeatCount="indefinite"/></g>
<g><path d="M{cx+222:.1f} {cy} A222 222 0 0 1 {cx+222*math.cos(math.radians(40)):.1f} {cy+222*math.sin(math.radians(40)):.1f}"
   fill="none" stroke="{CYAN}" stroke-width="2" stroke-linecap="round" stroke-opacity=".8"/>
  <animateTransform attributeName="transform" type="rotate" from="360 {cx} {cy}" to="0 {cx} {cy}" dur="36s" repeatCount="indefinite"/></g>
"""
    # particles orbiting the outer ring
    orbit = f"M{cx+222} {cy} A222 222 0 1 1 {cx-222} {cy} A222 222 0 1 1 {cx+222} {cy}"
    parts = []
    for i, (col, r) in enumerate([(CYAN, 4), (AMBER, 3.5), (CYAN, 3)]):
        parts.append(f'<circle r="{r}" fill="{col}"><animateMotion dur="{18+i*7}s" begin="-{i*6}s" repeatCount="indefinite" path="{orbit}"/></circle>')
    img = portrait_b64(420)
    port = f"""
<mask id="fadeBottom" maskContentUnits="objectBoundingBox">
  <rect width="1" height="1" fill="url(#fadeGrad)"/>
</mask>
<g class="portrait"><image x="{cx-210}" y="{cy-196}" width="420" height="420" href="{img}" xlink:href="{img}" mask="url(#fadeBottom)"/></g>
"""
    p.append(rings + "".join(parts) + port)
    # badge over portrait
    bx, by = 700, 470
    p.append(in_(1.2, f'<rect x="{bx}" y="{by}" width="300" height="62" rx="10" fill="{CARD}" fill-opacity=".92" stroke="{LINE}"/>'
                  + T(bx + 20, by + 32, "///", "f-d8", 20, AMBER)
                  + T(bx + 54, by + 32, "DATA × ML", "f-d8", 24, TEXT, ls=.5)
                  + T(bx + 54, by + 50, HANDLE, "f-m4", 12, MUTED)
                  + f'<circle class="pulse" cx="{bx+276}" cy="{by+31}" r="4" fill="{GREEN}"/>'))
    p.append(in_(1.3, T(W - L, 578, "01 / DATA IN · TRUST OUT", "f-m4", 11, MUTED, "end", ls=2), "fade"))
    defs = f"""<linearGradient id="fadeGrad" x1="0" y1="0" x2="0" y2="1">
  <stop offset=".6" stop-color="#fff"/><stop offset=".9" stop-color="#fff" stop-opacity="0"/></linearGradient>"""
    return frame(W, H, "\n".join(p), css,
                 f"Utsav Mehta, {ROLE}, {CITY}. Heading into ML and DevOps. Data in, trust out.", defs)


# ================================================================ 02 HOW I WORK
def about():
    W, H = 1080, 640
    L = 52
    p = [f'<circle cx="980" cy="60" r="260" fill="url(#gA)"/><circle cx="120" cy="620" r="260" fill="url(#gC)"/>']
    p.append(in_(0, eyebrow(L, 56, "02", "HOW I WORK")))
    a = "BAD DATA "
    p.append(in_(.1, f'<text x="{L-2}" y="124" class="f-d8" font-size="66" letter-spacing=".5" fill="{TEXT}">{a}<tspan fill="{AMBER}">NEVER SHIPS.</tspan></text>'))
    p.append(in_(.2, T(L, 158, "Same discipline, every data project. Rejects get quarantined, not merged.", "f-m4", 14, MUTED)))

    # ---- pipeline
    ly = 222
    stages = [("sources", "csv · json · api", MUTED), ("bronze", "raw → s3", "#d08a4a"), ("silver", "pydantic checks", "#c9d1dc"),
              ("gold", "pyspark · parquet", AMBER), ("serve", "postgres · bi · ml", CYAN)]
    xs = [140, 340, 540, 740, 940]
    bw, bh = 168, 60
    track = f"M{xs[0]} {ly} H{xs[-1]}"
    p.append(f'<path d="{track}" stroke="{LINE}" stroke-width="2"/>')
    p.append(f'<path d="M{xs[2]} {ly+bh/2} V{ly+86}" stroke="{RED}" stroke-opacity=".5" stroke-width="2" stroke-dasharray="4 5"/>')
    # good packets: colour shifts as they pass each stage
    span = xs[-1] - xs[0]
    kt = [0] + [round((x - xs[0]) / span, 3) for x in xs[1:-1]] + [1]
    cols = [MUTED, "#d08a4a", "#c9d1dc", AMBER, CYAN]
    for i in range(5):
        p.append(f'<circle r="5" fill="{MUTED}"><animateMotion dur="7s" begin="-{i*1.4:.1f}s" repeatCount="indefinite" path="{track}"/>'
                 f'<animate attributeName="fill" dur="7s" begin="-{i*1.4:.1f}s" repeatCount="indefinite" calcMode="discrete" '
                 f'keyTimes="{";".join(map(str, kt))}" values="{";".join(cols)}"/></circle>')
    # rejected packet: drops into quarantine
    bad = f"M{xs[0]} {ly} H{xs[2]} V{ly+108}"
    p.append(f'<circle r="5" fill="{RED}"><animateMotion dur="7s" begin="-2s" repeatCount="indefinite" path="{bad}" keyPoints="0;1;1" keyTimes="0;.55;1" calcMode="linear"/>'
             f'<animate attributeName="opacity" dur="7s" begin="-2s" repeatCount="indefinite" values="1;1;0;0" keyTimes="0;.55;.65;1"/></circle>')
    for i, ((name, sub, col), x) in enumerate(zip(stages, xs)):
        halo = (f'<rect x="{x-bw/2-4}" y="{ly-bh/2-4}" width="{bw+8}" height="{bh+8}" rx="14" fill="none" stroke="{col}" stroke-opacity=".25">'
                f'<animate attributeName="stroke-opacity" values=".05;.35;.05" dur="7s" begin="{(x-xs[0])/span*7-1.2:.2f}s" repeatCount="indefinite"/></rect>')
        p.append(in_(.3 + i * .08, halo
                      + f'<rect x="{x-bw/2}" y="{ly-bh/2}" width="{bw}" height="{bh}" rx="11" fill="{CARD}" stroke="{col}" stroke-opacity=".75"/>'
                      + T(x, ly - 3, name, "f-m7", 16, col, "middle")
                      + T(x, ly + 17, sub, "f-m4", 11, MUTED, "middle")))
    qy = ly + 92
    p.append(in_(.8, f'<rect x="{xs[2]-bw/2}" y="{qy}" width="{bw}" height="38" rx="9" fill="#2a1216" stroke="{RED}" stroke-opacity=".7" stroke-dasharray="5 4">'
                      f'<animate attributeName="stroke-opacity" values=".35;.35;1;.35" keyTimes="0;.5;.58;1" dur="7s" begin="-2s" repeatCount="indefinite"/></rect>'
                      + T(xs[2], qy + 24, "quarantine/", "f-m7", 13, RED, "middle")
                      + T(xs[2] + bw / 2 + 16, qy + 24, "← bad rows land here, never in a table", "f-m4", 12, MUTED)))

    # ---- principles
    cy0 = 392
    cards = [
        (RED, "shield", "Quarantine, don't corrupt", "Bad rows get isolated.", "Runs finish. Tables stay clean."),
        (AMBER, "braces", "Schemas are explicit", "Typed contracts at every edge.", "Drift fails loud, and early."),
        (CYAN, "search", "Scores explain themselves", "Every number traces to a rule.", "No trace, no ship."),
    ]
    cw = (W - 2 * L - 2 * 20) / 3
    for i, (col, ic, title, l1, l2) in enumerate(cards):
        x = L + i * (cw + 20)
        p.append(in_(.9 + i * .1,
                     f'<rect x="{x:.0f}" y="{cy0}" width="{cw:.0f}" height="126" rx="14" fill="{CARD}" stroke="{LINE}"/>'
                     f'<rect x="{x+20:.0f}" y="{cy0}" width="56" height="3" rx="1.5" fill="{col}"/>'
                     f'<circle cx="{x+40:.0f}" cy="{cy0+44}" r="20" fill="{col}" fill-opacity=".1"/>'
                     + icon(ic, x + 30, cy0 + 34, col, 20)
                     + T(x + 72, cy0 + 50, title, "f-s8", 17, TEXT)
                     + T(x + 22, cy0 + 88, l1, "f-s4", 14, MUTED)
                     + T(x + 22, cy0 + 109, l2, "f-s4", 14, TEXT)))
        assert tw(title, "UM Sans", 800, 17) + 72 < cw - 10, title

    # ---- right-now carousel
    ry = 540
    slides = [(AMBER, "LEARNING", "Kafka · Airflow · MLOps · Kubernetes"),
              (CYAN, "WRITING", "Breaking down what I build, on Medium"),
              (GREEN, "OPEN TO", "ML, DevOps & data engineering roles")]
    dur, n = 12, len(slides)
    css = f"""
@keyframes slide {{ 0% {{ opacity:0; transform:translateY(10px); }} 4% {{ opacity:1; transform:none; }}
  29% {{ opacity:1; transform:none; }} 33.3% {{ opacity:0; transform:translateY(-10px); }} 100% {{ opacity:0; }} }}
.slide {{ opacity:0; animation: slide {dur}s {EASE} infinite; }}
@keyframes pip {{ 0%,33.2% {{ opacity:1; }} 33.4%,100% {{ opacity:.18; }} }}
.pip {{ opacity:.18; animation: pip {dur}s linear infinite; }}
"""
    body = [f'<rect x="{L}" y="{ry}" width="{W-2*L}" height="72" rx="14" fill="{CARD2}" stroke="{LINE}"/>',
            T(L + 24, ry + 41, "RIGHT NOW", "f-m7", 11, DIM, ls=2.5)]
    for i, (col, lab, txt) in enumerate(slides):
        lw = tw(lab, "UM Mono", 700, 12, 1.5) + 24
        body.append(f'<g class="slide s{i}" style="animation-delay:{i*dur/n:.1f}s">'
                    f'<rect x="{L+150}" y="{ry+22}" width="{lw:.0f}" height="28" rx="6" fill="{col}" fill-opacity=".12" stroke="{col}" stroke-opacity=".6"/>'
                    + T(L + 150 + lw / 2, ry + 41, lab, "f-m7", 12, col, "middle", ls=1.5)
                    + T(L + 150 + lw + 16, ry + 42, txt, "f-s6", 18, TEXT) + "</g>")
        body.append(f'<rect class="pip s{i}" x="{W-L-24-(n-1-i)*30-22}" y="{ry+33}" width="22" height="6" rx="3" fill="{col}" style="animation-delay:{i*dur/n:.1f}s"/>')
    p.append(in_(1.2, "".join(body)))
    return frame(W, H, "\n".join(p), css,
                 "How I work: bad data never ships. Pipeline sources → bronze → silver → gold → serve, with bad rows routed to quarantine. "
                 "Principles: quarantine don't corrupt; explicit schemas; explainable scores. Right now: learning Kafka, Airflow, MLOps; writing on Medium; open to ML, DevOps and data engineering roles.")


# ================================================================ 03 TOOLKIT
def stack():
    W, H = 1080, 540
    L = 52
    groups = [
        (CYAN, "LANGUAGES", ["Python", "SQL", "JavaScript", "TypeScript", "Java", "Bash"]),
        (AMBER, "DATA & PIPELINES", ["PySpark", "pandas", "Pydantic", "PostgreSQL", "MySQL", "Parquet"]),
        (CYAN, "INFRASTRUCTURE", ["Docker", "Terraform", "Ansible", "LocalStack", "Nginx", "AWS S3 / RDS"]),
        (AMBER, "ML & ANALYTICS", ["scikit-learn", "NLP", "Power BI", "Tableau", "Jupyter", "Excel / VBA"]),
        (CYAN, "WEB", ["Flask", "Gradio", "React", "Node.js"]),
        (MUTED, "LEARNING NEXT", ["Kafka", "Airflow", "MLOps", "Kubernetes"]),
    ]
    p = [f'<circle cx="240" cy="356" r="240" fill="url(#gC)"/><circle cx="1040" cy="40" r="220" fill="url(#gA)"/>']
    p.append(in_(0, eyebrow(L, 56, "03", "TOOLKIT")))
    p.append(in_(.08, T(L - 2, 118, "TOOLS I", "f-d8", 62, TEXT, ls=.5) + T(L - 2, 176, "REACH FOR.", "f-d8", 62, "url(#cyanText)", ls=.5)))
    # orbit system
    cx, cy = 238, 356
    radii = [84, 120, 152]
    # (label, ring, angle): one rigid rotation, 45 deg apart on alternating rings, so labels never collide
    sats = [("Python", 0, 0), ("PySpark", 1, 45), ("Power BI", 2, 90), ("pandas", 1, 135),
            ("SQL", 0, 180), ("PostgreSQL", 2, 225), ("Docker", 1, 270), ("Pydantic", 2, 315)]
    DUR = 48
    orb = []
    for i, r in enumerate(radii):
        orb.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{LINE}" stroke-dasharray="2 6">'
                   f'<animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" to="{360 if i%2 else -360} {cx} {cy}" dur="{60+i*20}s" repeatCount="indefinite"/></circle>')
    orb.append(f'<circle cx="{cx}" cy="{cy}" r="48" fill="{CARD}" stroke="{CYAN}" stroke-opacity=".6"/>'
               f'<circle cx="{cx}" cy="{cy}" r="48" fill="none" stroke="{CYAN}" stroke-opacity=".5">'
               f'<animate attributeName="r" values="48;62" dur="3s" repeatCount="indefinite"/>'
               f'<animate attributeName="stroke-opacity" values=".5;0" dur="3s" repeatCount="indefinite"/></circle>'
               + T(cx, cy - 2, "data", "f-m7", 16, TEXT, "middle") + T(cx, cy + 16, "in → value out", "f-m4", 10, MUTED, "middle"))
    for j, (lab, ri, ang) in enumerate(sats):
        r = radii[ri]
        path = f"M{cx+r} {cy} A{r} {r} 0 1 1 {cx-r} {cy} A{r} {r} 0 1 1 {cx+r} {cy}"
        col = [CYAN, AMBER][j % 2]
        lw = tw(lab, "UM Mono", 700, 11) + 18
        orb.append(f'<g><rect x="{-lw/2:.1f}" y="-11" width="{lw:.1f}" height="22" rx="11" fill="{BG0}" stroke="{col}" stroke-opacity=".7"/>'
                   f'<text x="0" y="4" class="f-m7" font-size="11" fill="{col}" text-anchor="middle">{esc(lab)}</text>'
                   f'<animateMotion dur="{DUR}s" begin="-{DUR*ang/360:.2f}s" repeatCount="indefinite" path="{path}"/></g>')
    assert cx - 152 - 40 > 0 and cy + 152 + 11 < H, "orbit clipped"
    p.append(in_(.2, "".join(orb), "fade"))
    # chips
    gx, top, rh = 470, 66, 72
    for i, (col, label, items) in enumerate(groups):
        y = top + i * rh
        dashed = label == "LEARNING NEXT"
        chips, x = [], gx
        for it in items:
            w = tw(it, "UM Sans", 600, 13) + 26
            chips.append(f'<rect x="{x:.1f}" y="{y+14}" width="{w:.1f}" height="30" rx="8" fill="{col}" fill-opacity="{.03 if dashed else .08}" '
                         f'stroke="{col}" stroke-opacity="{.75 if dashed else .4}"{" stroke-dasharray=\"4 3\"" if dashed else ""}/>'
                         + T(x + w / 2, y + 34, it, "f-s6", 13, "#c3ccdb" if dashed else TEXT, "middle"))
            x += w + 8
        assert x < W - L, (label, x)
        p.append(in_(.15 + i * .07, T(gx, y + 4, label, "f-m7", 11, col, ls=2) + "".join(chips)))
    alt = "Toolkit. " + " ".join(f"{l.title()}: {', '.join(it)}." for _, l, it in groups)
    return frame(W, H, "\n".join(p), "", alt)


# ================================================================ 04 CREDENTIALS
def idcard():
    W, H = 1080, 600
    L = 52
    random.seed(24)
    p = [f'<circle cx="230" cy="340" r="300" fill="url(#gC)"/><circle cx="1050" cy="580" r="260" fill="url(#gA)"/>']
    p.append(f'<text x="24" y="250" class="f-d8" font-size="230" fill="{TEXT}" opacity=".03" letter-spacing="4">DATA</text>')
    # ---- lanyard + card (swings from the strap's top)
    sx = 230
    cardx, cardy, cw, ch = 80, 124, 300, 440
    img = portrait_b64(340)
    bars, bx = [], cardx + 26
    while bx < cardx + cw - 80:
        w = random.choice([1, 1, 2, 3])
        bars.append(f'<rect x="{bx}" y="{cardy+372}" width="{w}" height="30" fill="{TEXT}" opacity=".7"/>')
        bx += w + random.choice([2, 3, 4])
    strap_txt = "DATA × ML"
    card = f"""
<rect x="{sx-17}" y="-10" width="34" height="112" fill="url(#strap)"/>
<text transform="translate({sx+4},14) rotate(90)" class="f-m7" font-size="10" letter-spacing="2" fill="{BG0}" opacity=".85">{esc(strap_txt)}</text>
<rect x="{sx-22}" y="98" width="44" height="22" rx="5" fill="#9aa6b8"/><rect x="{sx-14}" y="104" width="28" height="10" rx="3" fill="#5b6679"/>
<rect x="{sx-6}" y="118" width="12" height="12" rx="2" fill="#7b8698"/>
<rect x="{cardx}" y="{cardy}" width="{cw}" height="{ch}" rx="18" fill="{CARD}" stroke="{LINE}"/>
<g clip-path="url(#cardClip)">
  <rect x="{cardx}" y="{cardy}" width="{cw}" height="6" fill="{AMBER}"/>
  <rect x="{sx-24}" y="{cardy+16}" width="48" height="8" rx="4" fill="{BG0}"/>
  {T(cardx+22, cardy+52, "UM / DATA PASS", "f-m7", 12, TEXT, ls=1.5)}
  {T(cardx+cw-22, cardy+52, "#UM-24", "f-m7", 12, CYAN, "end")}
  <rect x="{cardx+20}" y="{cardy+68}" width="{cw-40}" height="200" rx="12" fill="url(#photoBg)" stroke="{LINE}"/>
  <image x="{cardx+cw/2-170}" y="{cardy+14}" width="340" height="340" href="{img}" xlink:href="{img}" clip-path="url(#photoClip)"/>
  <rect x="{cardx+32}" y="{cardy+238}" width="104" height="24" rx="6" fill="{CYAN}"/>
  {T(cardx+84, cardy+255, "DATA × ML", "f-m7", 11, BG0, "middle", ls=1.2)}
  {T(cardx+22, cardy+316, "UTSAV MEHTA", "f-d8", 38, TEXT, ls=.5)}
  {T(cardx+22, cardy+342, f"{CITY.upper()} / INDIA", "f-m4", 12, MUTED, ls=2)}
  <rect x="{cardx+cw-62}" y="{cardy+288}" width="40" height="32" rx="6" fill="{AMBER}"/>
  <path d="M{cardx+cw-62} {cardy+299} h40 M{cardx+cw-62} {cardy+309} h40 M{cardx+cw-49} {cardy+288} v32 M{cardx+cw-35} {cardy+288} v32" stroke="#b7860f" stroke-width="1.5"/>
  {''.join(bars)}
  {T(cardx+22, cardy+422, f"PUBLIC PROFILE · {SNAPSHOT}", "f-m4", 10, DIM, ls=1.2)}
  <g transform="skewX(-18)"><rect class="shine" x="{cardx+60}" y="{cardy}" width="90" height="{ch}" fill="url(#shineG)"/></g>
</g>"""
    p.append(f'<g class="drop"><g>{card}<animateTransform attributeName="transform" type="rotate" values="-1.8 {sx} 0;1.8 {sx} 0;-1.8 {sx} 0" '
             f'keyTimes="0;.5;1" calcMode="spline" keySplines=".45 0 .55 1;.45 0 .55 1" dur="6s" repeatCount="indefinite"/></g></g>')
    # ---- right column
    R = 446
    RW = W - L - R
    p.append(in_(.1, eyebrow(R, 56, "04", "CREDENTIALS")))
    hl = "REAL DATA. REAL TRUST."
    hs = 60
    while tw(hl, "UM Display", 800, hs, .5) > RW:
        hs -= 2
    p.append(in_(.18, f'<text x="{R-2}" y="{56+hs+8}" class="f-d8" font-size="{hs}" letter-spacing=".5" fill="{TEXT}">REAL DATA. <tspan fill="{AMBER}">REAL TRUST.</tspan></text>'))
    p.append(in_(.24, T(R, 150, f"PUBLIC SNAPSHOT / {SNAPSHOT}", "f-m4", 11, DIM, ls=2)))
    stats = [(str(PUBLIC_REPOS), "PUBLIC REPOS", "GITHUB TOTAL", CYAN),
             ("4", "BI DASHBOARDS", "TABLEAU · POWER BI", AMBER),
             ("1", "LIVE ML DEMO", "HUGGING FACE SPACES", GREEN)]
    tile = (RW - 2 * 14) / 3
    for i, (n, lab, sub, col) in enumerate(stats):
        x = R + i * (tile + 14)
        assert tw(sub, "UM Mono", 400, 9.5, 1) < tile - 36, sub
        p.append(in_(.3 + i * .08,
                     f'<rect x="{x:.0f}" y="168" width="{tile:.0f}" height="118" rx="12" fill="{CARD}" stroke="{LINE}"/>'
                     + T(x + 18, 194, lab, "f-m7", 10.5, MUTED, ls=1.5)
                     + T(x + 16, 250, n, "f-d8", 58, col)
                     + T(x + 18, 272, sub, "f-m4", 9.5, DIM, ls=1)))
    # featured builds
    p.append(in_(.55, T(R, 322, "FEATURED BUILDS", "f-m7", 11, DIM, ls=2.5)))
    builds = [("Resume Analyzer", "live on HF Spaces", GREEN, True),
              ("RetailFlow", "medallion pipeline · runs locally", AMBER, False),
              ("SecOpsPulse", "security audit as code", CYAN, False),
              ("PlacementRisk-AI", "multi-factor risk model", CYAN, False)]
    for i, (nm, proof, col, live) in enumerate(builds):
        y = 352 + i * 34
        dot = (f'<circle class="pulse" cx="{R+5}" cy="{y-5}" r="4" fill="{col}"/>' if live
               else f'<circle cx="{R+5}" cy="{y-5}" r="3.5" fill="none" stroke="{col}" stroke-width="1.5"/>')
        p.append(in_(.6 + i * .06, dot + T(R + 20, y, nm, "f-s6", 15, TEXT)
                     + T(W - L, y, proof, "f-m4", 12, MUTED, "end")
                     + f'<line x1="{R}" y1="{y+13}" x2="{W-L}" y2="{y+13}" stroke="{LINE}"/>'))
    # now box
    ny = 498
    p.append(in_(.85, f'<rect x="{R}" y="{ny}" width="{RW}" height="70" rx="12" fill="{CARD2}" stroke="{LINE}"/>'
                  f'<rect x="{R+20}" y="{ny+16}" width="44" height="20" rx="5" fill="{AMBER}"/>'
                  + T(R + 42, ny + 30, "NOW", "f-m7", 10, BG0, "middle", ls=1.5)
                  + T(R + 78, ny + 32, ROLE, "f-s8", 17, TEXT)
                  + T(R + 20, ny + 56, "LEARNING KAFKA · AIRFLOW · MLOPS · KUBERNETES", "f-m4", 10.5, MUTED, ls=1.5)))
    css = f"""
@keyframes drop {{ from {{ opacity:0; transform:translateY(-60px); }} to {{ opacity:1; transform:none; }} }}
.drop {{ animation: drop 1.2s {EASE} both; }}
@keyframes shine {{ 0% {{ transform:translateX(-200px); }} 55%,100% {{ transform:translateX(480px); }} }}
.shine {{ animation: shine 5.5s ease-in-out 1.4s infinite; }}
"""
    defs = f"""
<linearGradient id="strap" x1="0" x2="1"><stop offset="0" stop-color="{CYAN}"/><stop offset="1" stop-color="{CYAN2}"/></linearGradient>
<linearGradient id="shineG" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".09"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<radialGradient id="photoBg" cx=".5" cy=".55" r=".7"><stop offset="0" stop-color="#16325a"/><stop offset="1" stop-color="{BG0}"/></radialGradient>
<clipPath id="cardClip"><rect x="{cardx}" y="{cardy}" width="{cw}" height="{ch}" rx="18"/></clipPath>
<clipPath id="photoClip"><rect x="{cardx+20}" y="{cardy+68}" width="{cw-40}" height="200" rx="12"/></clipPath>
"""
    return frame(W, H, "\n".join(p), css,
                 f"Developer pass: Utsav Mehta, {CITY}, India. {ROLE}. {PUBLIC_REPOS} public repos, 4 BI dashboards, 1 live ML demo. "
                 "Featured builds: Resume Analyzer, RetailFlow, SecOpsPulse, PlacementRisk-AI.", defs)


# ================================================================ 05 CONNECT
def connect():
    W, H = 1080, 300
    L = 52
    p = [f'<circle cx="900" cy="150" r="280" fill="url(#gC)"/><circle cx="60" cy="300" r="200" fill="url(#gA)"/>']
    p.append(in_(0, eyebrow(L, 56, "05", "CONNECT")))
    # headline, letter by letter
    lines = [("LET'S BUILD DATA", TEXT, 122), ("PEOPLE CAN TRUST.", "url(#cyanText)", 184)]
    k = 0
    for txt, col, y in lines:
        spans = []
        for ch in txt:
            spans.append(f'<tspan class="ch" style="animation-delay:{.15+k*.035:.3f}s">{esc(ch)}</tspan>')
            k += 1
        p.append(f'<text x="{L-2}" y="{y}" class="f-d8" font-size="62" letter-spacing=".5" fill="{col}">{"".join(spans)}</text>')
    p.append(in_(1.2, T(L, 232, "Fastest replies on LinkedIn or email. Links below ↓", "f-s4", 16, MUTED)
                 + T(L, 258, "Issues and PRs welcome on every repo.", "f-m4", 12, DIM)))
    # terminal card
    tx, ty, tW, tH = 640, 52, 388, 200
    term = [f'<rect x="{tx}" y="{ty}" width="{tW}" height="{tH}" rx="14" fill="{BG0}" fill-opacity=".85" stroke="{LINE}"/>',
            f'<path d="M{tx} {ty+34} H{tx+tW}" stroke="{LINE}"/>']
    for i, c in enumerate([RED, AMBER, GREEN]):
        term.append(f'<circle cx="{tx+20+i*16}" cy="{ty+17}" r="5" fill="{c}" fill-opacity=".85"/>')
    term.append(T(tx + tW / 2, ty + 22, "~/utsav — zsh", "f-m4", 11, DIM, "middle"))
    lines = [("$ ", "whoami", None), ("", "analyst @ dentsu → next: ML · DevOps", MUTED),
             ("$ ", "contact --fastest", None), ("", "linkedin · email   (links below ↓)", MUTED),
             ("$ ", "status", None), ("● ", "open to ML / DevOps roles", GREEN)]
    for i, (pre, txt, col) in enumerate(lines):
        y = ty + 62 + i * 22
        if col is None:
            body = f'<tspan fill="{AMBER}">{pre}</tspan><tspan fill="{TEXT}">{esc(txt)}</tspan>'
        elif pre:
            body = f'<tspan fill="{col}">{pre}</tspan><tspan fill="{TEXT}">{esc(txt)}</tspan>'
        else:
            body = f'<tspan fill="{col}">{esc(txt)}</tspan>'
        term.append(f'<text x="{tx+20}" y="{y}" class="f-m4 tl" font-size="13" style="animation-delay:{.5+i*.35:.2f}s">{body}</text>')
    term.append(f'<rect class="cursor tl" x="{tx+20}" y="{ty+62+6*22-12}" width="8" height="15" fill="{CYAN}" style="animation-delay:{.5+6*.35:.2f}s"/>')
    p.append(in_(.3, "".join(term)))
    css = """
@keyframes chIn { from { fill-opacity:0; } to { fill-opacity:1; } }
.ch { animation: chIn .5s ease-out both; }
@keyframes tl { from { opacity:0; } to { opacity:1; } }
.tl { animation: tl .25s steps(2) both; }
@keyframes blink { 50% { opacity:0; } }
.cursor.tl { animation: tl .25s steps(2) both, blink 1.05s steps(1) 2.9s infinite; }
"""
    return frame(W, H, "\n".join(p), css, "Let's build data people can trust. Fastest replies on LinkedIn or email.")


if __name__ == "__main__":
    for name, fn in [("hero", hero), ("about", about), ("stack", stack), ("id-card", idcard), ("connect", connect)]:
        svg = fn()
        (OUT / f"{name}.svg").write_text(svg, encoding="utf-8")
        print(f"wrote {name}.svg  {len(svg)/1024:.0f} KB")
