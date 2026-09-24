"""Sequence-diagram primitives built on svgkit."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from svgkit import Doc, Actor, LINE, INK, lines, text   # noqa

HEAD_F, HEAD_S = "#E8F1FB", "#2C5A8C"
ACT_F, ACT_S = "#BFD6EC", "#2C5A8C"
FRAG_S = "#7A8896"


def head(x, top, w, h, label, size=14.5):
    """Lifeline head box (object)."""
    return (f'<rect x="{x - w / 2:.1f}" y="{top}" width="{w}" height="{h}" '
            f'rx="3" fill="{HEAD_F}" stroke="{HEAD_S}" stroke-width="1.6"/>\n'
            + lines(x, top + h / 2, label, size, weight="bold",
                    fill="#173A5E", lh=size + 3))


def lifeline(x, y1, y2):
    return (f'<line x1="{x}" y1="{y1}" x2="{x}" y2="{y2}" stroke="#8795A3" '
            f'stroke-width="1.3" stroke-dasharray="7 6"/>')


def act(x, y1, y2, w=12):
    """Activation (execution occurrence) bar."""
    return (f'<rect x="{x - w / 2:.1f}" y="{y1}" width="{w}" '
            f'height="{y2 - y1}" fill="{ACT_F}" stroke="{ACT_S}" '
            f'stroke-width="1.3"/>')


def msg(x1, x2, y, label, ret=False, size=14.5, off=6, ldy=None):
    """Horizontal message. ret=True renders a dashed reply arrow."""
    s = 1 if x2 > x1 else -1
    ax1, ax2 = x1 + s * off, x2 - s * off
    dash = ' stroke-dasharray="7 5"' if ret else ""
    out = (f'<line x1="{ax1:.1f}" y1="{y}" x2="{ax2:.1f}" y2="{y}" '
           f'stroke="{LINE}" stroke-width="1.5"{dash} '
           f'marker-end="url(#{"arwo" if ret else "arw"})"/>')
    if label:
        ls = [label] if isinstance(label, str) else list(label)
        dy = ldy if ldy is not None else -(8 + (len(ls) - 1) * (size + 2))
        out += "\n" + lines((ax1 + ax2) / 2, y + dy, ls, size,
                            fill="#222", lh=size + 2, halo=True)
    return out


def selfmsg(x, y, label, w=46, h=26, size=14, off=6, side="right"):
    """Self-call loop; `side` puts the loop and its label left or right."""
    sg = 1 if side == "right" else -1
    x0 = x + sg * off
    ls = [label] if isinstance(label, str) else list(label)
    return (f'<polyline points="{x0},{y} {x0 + sg * w},{y} '
            f'{x0 + sg * w},{y + h} {x0 + sg * 2},{y + h}" fill="none" '
            f'stroke="{LINE}" stroke-width="1.5" marker-end="url(#arw)"/>\n'
            + lines(x0 + sg * (w + 10), y + h / 2, ls, size,
                    anchor="start" if sg > 0 else "end",
                    fill="#222", lh=size + 2, halo=True))


def frag(x1, y1, x2, y2, kind, branches, size=14, tab_w=58):
    """Combined fragment (alt / loop / opt) with guard-condition branches."""
    out = (f'<rect x="{x1}" y="{y1}" width="{x2 - x1}" height="{y2 - y1}" '
           f'fill="none" stroke="{FRAG_S}" stroke-width="1.4"/>\n'
           f'<path d="M {x1} {y1} L {x1 + tab_w} {y1} L {x1 + tab_w} '
           f'{y1 + 16} L {x1 + tab_w - 12} {y1 + 24} L {x1} {y1 + 24} z" '
           f'fill="#F2F5F8" stroke="{FRAG_S}" stroke-width="1.4"/>\n'
           + text(x1 + (tab_w - 8) / 2, y1 + 18, kind, size,
                  weight="bold", fill="#4A5763") + "\n")
    for i, (by, cond) in enumerate(branches):
        if i:
            out += (f'<line x1="{x1}" y1="{by - 16}" x2="{x2}" y2="{by - 16}" '
                    f'stroke="{FRAG_S}" stroke-width="1.2" '
                    f'stroke-dasharray="7 5"/>\n')
        # the first guard sits beside the operator tab, later ones below the
        # divider that introduces them
        gx = x1 + tab_w + 14 if i == 0 else x1 + 12
        out += text(gx, by, cond, size, anchor="start",
                    fill="#3A4652", italic=True) + "\n"
    return out
