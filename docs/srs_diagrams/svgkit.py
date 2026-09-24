"""Tiny declarative SVG kit for the KMRL SRS diagrams."""
import html
import math
import subprocess
from pathlib import Path

FONT = "Helvetica Neue, Helvetica, Arial, sans-serif"
HERE = Path(__file__).resolve().parent

INK = "#1c1c1c"
LINE = "#3a3a3a"

# palettes
UC_F, UC_S = "#E8F1FB", "#2C5A8C"          # use cases
PR_F, PR_S = "#FFF1DF", "#B9762A"          # DFD processes
DS_F, DS_S = "#EFEFEF", "#555555"          # data stores
EX_F, EX_S = "#E7F3E9", "#3C7A47"          # external entities
CL_H, CL_B, CL_S = "#D7E5F4", "#FFFFFF", "#2C5A8C"   # classes
LL_F, LL_S = "#E8F1FB", "#2C5A8C"          # sequence lifelines


def esc(s):
    return html.escape(str(s), quote=True)


HALO = ('paint-order="stroke" stroke="#ffffff" stroke-width="3.6" '
        'stroke-linejoin="round"')


def text(x, y, s, size=13, anchor="middle", weight="normal",
         fill=INK, style="", italic=False, halo=False):
    it = ' font-style="italic"' if italic else ""
    if halo:
        style = HALO + " " + style
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" '
            f'text-anchor="{anchor}" font-weight="{weight}" fill="{fill}"'
            f'{it} {style}>{esc(s)}</text>')


def lines(x, y, ls, size=13, anchor="middle", weight="normal",
          fill=INK, lh=None, italic=False, halo=False):
    """Vertically centred block of text lines around y."""
    if isinstance(ls, str):
        ls = [ls]
    lh = lh or size + 3
    y0 = y - (len(ls) - 1) * lh / 2 + size * 0.35
    return "\n".join(text(x, y0 + i * lh, l, size, anchor, weight, fill,
                          italic=italic, halo=halo)
                     for i, l in enumerate(ls))


class Shape:
    cx = cy = 0

    def edge(self, tx, ty):
        return self.cx, self.cy

    def svg(self):
        return ""


class Ell(Shape):
    """Ellipse — use-case bubble."""

    def __init__(self, cx, cy, rx, ry, label, size=12.5,
                 fill=UC_F, stroke=UC_S, sw=1.6, italic=False):
        self.cx, self.cy, self.rx, self.ry = cx, cy, rx, ry
        self.label, self.size, self.fill = label, size, fill
        self.stroke, self.sw, self.italic = stroke, sw, italic

    def edge(self, tx, ty):
        dx, dy = tx - self.cx, ty - self.cy
        d = math.hypot(dx / self.rx, dy / self.ry)
        if d == 0:
            return self.cx, self.cy
        return self.cx + dx / d, self.cy + dy / d

    def svg(self):
        return (f'<ellipse cx="{self.cx}" cy="{self.cy}" rx="{self.rx}" '
                f'ry="{self.ry}" fill="{self.fill}" stroke="{self.stroke}" '
                f'stroke-width="{self.sw}"/>\n'
                + lines(self.cx, self.cy, self.label, self.size,
                        italic=self.italic))


class Circ(Ell):
    """Circle — DFD process (Yourdon / DeMarco notation)."""

    def __init__(self, cx, cy, r, num, label, size=12, fill=PR_F,
                 stroke=PR_S, sw=1.8):
        Ell.__init__(self, cx, cy, r, r, label, size, fill, stroke, sw)
        self.num = num
        self.r = r

    def svg(self):
        ls = list(self.label) if not isinstance(self.label, str) else [self.label]
        block = lines(self.cx, self.cy + 8, ls, self.size, lh=self.size + 2)
        return (f'<circle cx="{self.cx}" cy="{self.cy}" r="{self.r}" '
                f'fill="{self.fill}" stroke="{self.stroke}" '
                f'stroke-width="{self.sw}"/>\n'
                f'<line x1="{self.cx - self.r * .86:.1f}" y1="{self.cy - 14}" '
                f'x2="{self.cx + self.r * .86:.1f}" y2="{self.cy - 14}" '
                f'stroke="{self.stroke}" stroke-width="1"/>\n'
                + text(self.cx, self.cy - 20, self.num, self.size + 1,
                       weight="bold", fill=self.stroke) + "\n" + block)


class Rct(Shape):
    """Plain rectangle — external entity, note, generic node."""

    def __init__(self, cx, cy, w, h, label, size=12.5, fill=EX_F,
                 stroke=EX_S, sw=1.6, rx=3, weight="normal", double=False):
        self.cx, self.cy, self.w, self.h = cx, cy, w, h
        self.label, self.size, self.fill = label, size, fill
        self.stroke, self.sw, self.rx = stroke, sw, rx
        self.weight, self.double = weight, double

    @property
    def x(self):
        return self.cx - self.w / 2

    @property
    def y(self):
        return self.cy - self.h / 2

    def edge(self, tx, ty):
        dx, dy = tx - self.cx, ty - self.cy
        if dx == 0 and dy == 0:
            return self.cx, self.cy
        sx = (self.w / 2 / abs(dx)) if dx else 1e9
        sy = (self.h / 2 / abs(dy)) if dy else 1e9
        t = min(sx, sy)
        return self.cx + dx * t, self.cy + dy * t

    def svg(self):
        s = (f'<rect x="{self.x:.1f}" y="{self.y:.1f}" width="{self.w}" '
             f'height="{self.h}" rx="{self.rx}" fill="{self.fill}" '
             f'stroke="{self.stroke}" stroke-width="{self.sw}"/>\n')
        if self.double:
            s += (f'<rect x="{self.x + 4:.1f}" y="{self.y + 4:.1f}" '
                  f'width="{self.w - 8}" height="{self.h - 8}" rx="{self.rx}" '
                  f'fill="none" stroke="{self.stroke}" stroke-width="1"/>\n')
        return s + lines(self.cx, self.cy, self.label, self.size,
                         weight=self.weight)


class Store(Shape):
    """Open-ended data store (Gane-Sarson): D-tag box + open right side."""

    def __init__(self, cx, cy, w, h, tag, label, size=12):
        self.cx, self.cy, self.w, self.h = cx, cy, w, h
        self.tag, self.label, self.size = tag, label, size

    @property
    def x(self):
        return self.cx - self.w / 2

    @property
    def y(self):
        return self.cy - self.h / 2

    def edge(self, tx, ty):
        return Rct.edge(self, tx, ty)

    def svg(self):
        x, y, w, h = self.x, self.y, self.w, self.h
        tw = 34
        return (f'<path d="M {x + w:.1f} {y:.1f} L {x:.1f} {y:.1f} '
                f'L {x:.1f} {y + h:.1f} L {x + w:.1f} {y + h:.1f}" '
                f'fill="{DS_F}" stroke="{DS_S}" stroke-width="1.6"/>\n'
                f'<line x1="{x + tw:.1f}" y1="{y:.1f}" x2="{x + tw:.1f}" '
                f'y2="{y + h:.1f}" stroke="{DS_S}" stroke-width="1.6"/>\n'
                + text(x + tw / 2, self.cy + 4, self.tag, self.size,
                       weight="bold", fill="#333") + "\n"
                + lines(x + tw + (w - tw) / 2, self.cy, self.label,
                        self.size, lh=self.size + 2))


class Actor(Shape):
    """UML stick-figure actor. cy is the figure's vertical centre."""

    def __init__(self, cx, cy, label, size=12.5, stroke=LINE):
        self.cx, self.cy, self.label, self.size = cx, cy, label, size
        self.stroke = stroke

    def edge(self, tx, ty):
        dx, dy = tx - self.cx, ty - self.cy
        d = math.hypot(dx, dy) or 1
        return self.cx + dx / d * 26, self.cy + dy / d * 26

    def svg(self):
        c = self.cx
        t = self.cy - 30
        return (f'<g stroke="{self.stroke}" stroke-width="2" fill="none" '
                f'stroke-linecap="round">'
                f'<circle cx="{c}" cy="{t + 9}" r="9" fill="#fff"/>'
                f'<line x1="{c}" y1="{t + 18}" x2="{c}" y2="{t + 42}"/>'
                f'<line x1="{c - 15}" y1="{t + 26}" x2="{c + 15}" y2="{t + 26}"/>'
                f'<line x1="{c}" y1="{t + 42}" x2="{c - 13}" y2="{t + 62}"/>'
                f'<line x1="{c}" y1="{t + 42}" x2="{c + 13}" y2="{t + 62}"/>'
                f'</g>\n'
                + lines(c, self.cy + 48, self.label, self.size, weight="bold"))


def shrink(p1, p2, g1=0.0, g2=0.0):
    (x1, y1), (x2, y2) = p1, p2
    dx, dy = x2 - x1, y2 - y1
    d = math.hypot(dx, dy) or 1
    return ((x1 + dx / d * g1, y1 + dy / d * g1),
            (x2 - dx / d * g2, y2 - dy / d * g2))


STYLES = {
    # kind: (dashed, marker-end, marker-start, width)
    "assoc":  (False, None, None, 1.5),
    "arrow":  (False, "arw", None, 1.5),
    "dep":    (True, "arwo", None, 1.4),
    "depline": (True, None, None, 1.4),
    "gen":    (False, "tri", None, 1.5),
    "comp":   (False, None, "dia", 1.5),
    "aggr":   (False, None, "diao", 1.5),
    "msg":    (False, "arw", None, 1.5),
    "ret":    (True, "arwo", None, 1.3),
    "flow":   (False, "arw", None, 1.6),
    "biflow": (False, "arw", "arws", 1.6),
}


def link(a, b, kind="assoc", label=None, g1=2, g2=2, lpos=0.5, ldy=-7,
         lsize=10.5, lfill="#333", lanchor="middle", stroke=LINE, ldx=0,
         label2=None):
    """Straight connector between two shapes, trimmed to their edges."""
    p1 = a.edge(b.cx, b.cy)
    p2 = b.edge(a.cx, a.cy)
    (x1, y1), (x2, y2) = shrink(p1, p2, g1, g2)
    dash, me, ms, sw = STYLES[kind]
    d = f' stroke-dasharray="6 4"' if dash else ""
    m1 = f' marker-start="url(#{ms})"' if ms else ""
    m2 = f' marker-end="url(#{me})"' if me else ""
    s = (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
         f'stroke="{stroke}" stroke-width="{sw}"{d}{m1}{m2}/>')
    if label:
        lx = x1 + (x2 - x1) * lpos + ldx
        ly = y1 + (y2 - y1) * lpos + ldy
        ls = [label] if isinstance(label, str) else list(label)
        s += "\n" + lines(lx, ly, ls, lsize, anchor=lanchor, fill=lfill,
                          lh=lsize + 2, halo=True)
    return s


def poly(points, kind="flow", label=None, lat=None, ldy=-8, ldx=0,
         lsize=10.5, lanchor="middle", stroke=LINE):
    """Orthogonal / multi-point connector through explicit points."""
    dash, me, ms, sw = STYLES[kind]
    d = ' stroke-dasharray="6 4"' if dash else ""
    m1 = f' marker-start="url(#{ms})"' if ms else ""
    m2 = f' marker-end="url(#{me})"' if me else ""
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    s = (f'<polyline points="{pts}" fill="none" stroke="{stroke}" '
         f'stroke-width="{sw}"{d}{m1}{m2} stroke-linejoin="round"/>')
    if label:
        if lat is None:
            i = len(points) // 2
            lx, ly = points[i]
        else:
            lx, ly = lat
        ls = [label] if isinstance(label, str) else list(label)
        s += "\n" + lines(lx + ldx, ly + ldy, ls, lsize, anchor=lanchor,
                          lh=lsize + 2, halo=True)
    return s


class Doc:
    def __init__(self, w, h, title=None, tsize=19):
        self.w, self.h, self.parts = w, h, []
        if title:
            self.parts.append(text(w / 2, 34, title, tsize, weight="bold"))

    def add(self, *objs):
        for o in objs:
            self.parts.append(o.svg() if isinstance(o, Shape) else o)
        return self

    def render(self):
        body = "\n".join(self.parts)
        return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}" font-family="{FONT}">
<defs>
<marker id="arw" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{LINE}"/></marker>
<marker id="arwo" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="10" markerHeight="10" orient="auto"><path d="M1,1 L11,6 L1,11" fill="none" stroke="{LINE}" stroke-width="1.5"/></marker>
<marker id="tri" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="11" markerHeight="11" orient="auto"><path d="M0.5,0.5 L11.5,6 L0.5,11.5 z" fill="#fff" stroke="{LINE}" stroke-width="1.3"/></marker>
<marker id="dia" viewBox="0 0 16 10" refX="1" refY="5" markerWidth="13" markerHeight="9" orient="auto"><path d="M0,5 L8,0 L16,5 L8,10 z" fill="{LINE}"/></marker>
<marker id="arws" viewBox="0 0 10 10" refX="1" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M10,0 L0,5 L10,10 z" fill="{LINE}"/></marker>
<marker id="diao" viewBox="0 0 16 10" refX="1" refY="5" markerWidth="13" markerHeight="9" orient="auto"><path d="M0,5 L8,0 L16,5 L8,10 z" fill="#fff" stroke="{LINE}" stroke-width="1.3"/></marker>
</defs>
<rect width="100%" height="100%" fill="#ffffff"/>
{body}
</svg>'''

    def save(self, name, scale=3):
        svg = HERE / f"{name}.svg"
        htm = HERE / f"{name}.html"
        png = HERE / f"{name}.png"
        svg.write_text(self.render())
        htm.write_text('<!doctype html><meta charset="utf-8">'
                       '<style>html,body{margin:0;padding:0;background:#fff}'
                       'svg{display:block}</style>' + self.render())
        subprocess.run([
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "--headless", "--disable-gpu", "--hide-scrollbars",
            f"--screenshot={png}", f"--window-size={self.w},{self.h}",
            f"--force-device-scale-factor={scale}", f"file://{htm}"],
            capture_output=True)
        print(f"  {name}.png  {png.stat().st_size // 1024} KB")
        return png


class UClass(Shape):
    """UML class box: name / attributes / operations compartments."""

    ROW = 16.5
    HEAD = 34

    def __init__(self, cx, top, w, name, attrs=(), ops=(), size=13,
                 nsize=15.5):
        self.cx, self.top, self.w = cx, top, w
        self.name, self.size, self.nsize = name, size, nsize
        self.attrs, self.ops = list(attrs), list(ops)
        self._ah = 8 + len(self.attrs) * self.ROW + 4
        self._oh = 8 + len(self.ops) * self.ROW + 4
        self.h = self.HEAD + self._ah + self._oh
        self.cy = top + self.h / 2

    @property
    def x(self):
        return self.cx - self.w / 2

    @property
    def y(self):
        return self.top

    def edge(self, tx, ty):
        return Rct.edge(self, tx, ty)

    def svg(self):
        x, y, w, h = self.x, self.top, self.w, self.h
        p = 10
        s = (f'<rect x="{x:.1f}" y="{y:.1f}" width="{w}" height="{h}" '
             f'fill="{CL_B}" stroke="{CL_S}" stroke-width="1.6"/>\n'
             f'<path d="M {x:.1f} {y + self.HEAD:.1f} L {x:.1f} {y:.1f} '
             f'L {x + w:.1f} {y:.1f} L {x + w:.1f} {y + self.HEAD:.1f} z" '
             f'fill="{CL_H}" stroke="{CL_S}" stroke-width="1.6"/>\n'
             + text(self.cx, y + 21, self.name, self.nsize, weight="bold",
                    fill="#173A5E") + "\n")
        ya = y + self.HEAD
        s += (f'<line x1="{x:.1f}" y1="{ya + self._ah:.1f}" x2="{x + w:.1f}" '
              f'y2="{ya + self._ah:.1f}" stroke="{CL_S}" stroke-width="1.2"/>\n')
        for i, a in enumerate(self.attrs):
            s += text(x + p, ya + 17 + i * self.ROW, a, self.size,
                      anchor="start", fill="#2b2b2b") + "\n"
        yo = ya + self._ah
        for i, o in enumerate(self.ops):
            s += text(x + p, yo + 17 + i * self.ROW, o, self.size,
                      anchor="start", fill="#2b2b2b") + "\n"
        return s


def hop(x, y, r=8, axis="h", angle=None):
    """Line-jump: the crossing line arcs over the one underneath it."""
    if angle is None:
        angle = 0 if axis == "h" else 90
    arc = f"M {-r} 0 A {r} {r} 0 0 1 {r} 0"
    g = f'transform="translate({x},{y}) rotate({angle})"'
    return (f'<g {g}><path d="{arc}" fill="#ffffff" stroke="none"/>'
            f'<path d="{arc}" fill="none" stroke="{LINE}" '
            f'stroke-width="1.6"/></g>')
