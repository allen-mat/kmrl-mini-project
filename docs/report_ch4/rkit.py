"""Chapter 4 report figures: svgkit shapes, no baked-in title (the
report's \\caption names each figure), PNGs written next to this file."""
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent / "srs_diagrams"))
import svgkit            # noqa: E402
from svgkit import *     # noqa: E402,F401,F403

svgkit.HERE = OUT


class RDoc(svgkit.Doc):
    """Untitled figure; `top` px are cropped off scripts laid out under a
    title bar."""

    def __init__(self, w, h, title=None, tsize=19, top=0):
        super().__init__(w, h - top, None)
        self.top = top

    def render(self):
        s = super().render()
        return s.replace(f'viewBox="0 0 {self.w} {self.h}"',
                         f'viewBox="0 {self.top} {self.w} {self.h}"', 1)

    def save(self, name, scale=3):
        png = super().save(name, scale)
        for ext in (".svg", ".html"):
            (OUT / f"{name}{ext}").unlink(missing_ok=True)
        return png


svgkit.Doc = RDoc
Doc = RDoc


ENT_F, ENT_S = "#D7E5F4", "#2C5A8C"
REL_F, REL_S = "#FFF1DF", "#B9762A"
ATT_F, ATT_S = "#FFFFFF", "#5A6B7C"


class Entity(Rct):
    """Chen entity; weak=True draws the double border."""

    def __init__(self, cx, cy, name, w=190, h=56, weak=False):
        Rct.__init__(self, cx, cy, w, h, name, 15, fill=ENT_F, stroke=ENT_S,
                     sw=1.8, rx=2, weight="bold", double=weak)


class Rel(Shape):
    """Chen relationship diamond; ident=True draws the double border."""

    def __init__(self, cx, cy, label, hw=78, hh=40, ident=False, size=13.5):
        self.cx, self.cy, self.hw, self.hh = cx, cy, hw, hh
        self.label, self.ident, self.size = label, ident, size

    def edge(self, tx, ty):
        dx, dy = tx - self.cx, ty - self.cy
        if dx == 0 and dy == 0:
            return self.cx, self.cy
        t = 1 / (abs(dx) / self.hw + abs(dy) / self.hh)
        return self.cx + dx * t, self.cy + dy * t

    def _poly(self, k, fill):
        c, y, w, h = self.cx, self.cy, self.hw - k, self.hh - k * .55
        return (f'<polygon points="{c},{y - h} {c + w},{y} {c},{y + h} '
                f'{c - w},{y}" fill="{fill}" stroke="{REL_S}" '
                f'stroke-width="1.6"/>\n')

    def svg(self):
        s = self._poly(0, REL_F)
        if self.ident:
            s += self._poly(9, "none")
        return s + lines(self.cx, self.cy, self.label, self.size,
                         lh=self.size + 2)


class Attr(Shape):
    """Chen attribute oval; key=True underlines (partial=True dashes it)."""

    def __init__(self, cx, cy, name, key=False, partial=False, size=14):
        self.cx, self.cy, self.name, self.size = cx, cy, name, size
        self.key, self.partial = key, partial
        self.rx = max(42, len(name) * size * 0.31 + 18)
        self.ry = 19

    def edge(self, tx, ty):
        return Ell.edge(self, tx, ty)

    def svg(self):
        s = (f'<ellipse cx="{self.cx}" cy="{self.cy}" rx="{self.rx:.1f}" '
             f'ry="{self.ry}" fill="{ATT_F}" stroke="{ATT_S}" '
             f'stroke-width="1.3"/>\n'
             + text(self.cx, self.cy + 4.5, self.name, self.size,
                    weight="bold" if self.key else "normal"))
        if self.key:
            hw = len(self.name) * self.size * 0.29
            dash = ' stroke-dasharray="4 3"' if self.partial else ""
            s += (f'\n<line x1="{self.cx - hw:.1f}" y1="{self.cy + 8}" '
                  f'x2="{self.cx + hw:.1f}" y2="{self.cy + 8}" stroke="{INK}" '
                  f'stroke-width="1.2"{dash}/>')
        return s


# ---- UML activity / state primitives -----------------------------------
ACT_F, ACT_S = "#E8F1FB", "#2C5A8C"


def action(cx, cy, label, w=220, h=50, size=13.5, fill=ACT_F, stroke=ACT_S):
    """Rounded action / state box."""
    return Rct(cx, cy, w, h, label, size, fill=fill, stroke=stroke, rx=16)


def decision(cx, cy, label, hw=95, hh=38, size=12.5):
    return (f'<polygon points="{cx},{cy - hh} {cx + hw},{cy} {cx},{cy + hh} '
            f'{cx - hw},{cy}" fill="#FFF1DF" stroke="#B9762A" '
            f'stroke-width="1.6"/>\n' + lines(cx, cy, label, size, lh=size + 2))


def start(cx, cy, r=13):
    return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{INK}"/>'


def final(cx, cy, r=15):
    return (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#fff" stroke="{INK}" '
            f'stroke-width="2"/><circle cx="{cx}" cy="{cy}" r="{r - 6}" '
            f'fill="{INK}"/>')


def flow_final(cx, cy, r=12):
    k = r * 0.7
    return (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#fff" stroke="{INK}" '
            f'stroke-width="2"/><path d="M {cx - k} {cy - k} L {cx + k} '
            f'{cy + k} M {cx - k} {cy + k} L {cx + k} {cy - k}" '
            f'stroke="{INK}" stroke-width="2"/>')


def bar(x1, x2, y, t=7):
    return (f'<rect x="{x1}" y="{y - t / 2}" width="{x2 - x1}" height="{t}" '
            f'fill="{INK}"/>')


def guard(x, y, s, anchor="middle"):
    return text(x, y, s, 13, anchor=anchor, fill="#7A4A12", italic=True,
                halo=True)


class Obj(Shape):
    """UML object: underlined `name : Class` over `attr = value` slots."""

    ROW = 19
    HEAD = 36

    def __init__(self, cx, top, w, name, slots, size=13.5):
        self.cx, self.top, self.w, self.name = cx, top, w, name
        self.slots, self.size = list(slots), size
        self.h = self.HEAD + 10 + len(self.slots) * self.ROW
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
        x, y, w = self.x, self.top, self.w
        nw = len(self.name) * 15 * 0.255
        s = (f'<rect x="{x:.1f}" y="{y}" width="{w}" height="{self.h}" '
             f'rx="3" fill="#FFFFFF" stroke="{CL_S}" stroke-width="1.6"/>\n'
             f'<rect x="{x:.1f}" y="{y}" width="{w}" height="{self.HEAD}" '
             f'rx="3" fill="{CL_H}" stroke="{CL_S}" stroke-width="1.6"/>\n'
             + text(self.cx, y + 23, self.name, 15, weight="bold",
                    fill="#173A5E")
             + f'\n<line x1="{self.cx - nw:.1f}" y1="{y + 27}" '
               f'x2="{self.cx + nw:.1f}" y2="{y + 27}" stroke="#173A5E" '
               f'stroke-width="1.2"/>\n')
        for i, sl in enumerate(self.slots):
            s += text(x + 10, y + self.HEAD + 20 + i * self.ROW,
                      sl.replace("    ", "\u00a0" * 6),
                      self.size, anchor="start", fill="#2b2b2b") + "\n"
        return s
