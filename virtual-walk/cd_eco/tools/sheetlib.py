"""Sheet scene graph in paper millimetres (A3 landscape 420 x 297, y up), written to DXF (ezdxf), SVG and a JSON dump
that check_all.py reads. Text widths are measured with the same Sarabun font that the PDF embeds (PIL + raqm shaping)."""
import os, json, math, html
from PIL import ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_R = os.path.join(HERE, 'fonts', 'Sarabun-Regular.ttf')
FONT_B = os.path.join(HERE, 'fonts', 'Sarabun-Bold.ttf')
W, H = 420.0, 297.0
FRAME = (20.0, 10.0, 410.0, 287.0)          # binding margin 20 mm on the left
TB_X = 348.0                                 # title block strip x 348..410
DRAW = (22.0, 12.0, TB_X - 2.0, 285.0)       # drawing area
EM = 1.40                                    # font em size / nominal text height (cap height of Sarabun ~0.70 em)

# layer: (lineweight mm, ACI colour, linetype, svg dash)
LAYERS = {
    'FRAME': (0.50, 7, 'CONTINUOUS', None), 'TB': (0.25, 7, 'CONTINUOUS', None),
    'THICK': (0.50, 7, 'CONTINUOUS', None), 'MED': (0.35, 7, 'CONTINUOUS', None), 'THIN': (0.18, 8, 'CONTINUOUS', None),
    'XTHIN': (0.09, 8, 'CONTINUOUS', None),
    'HIDDEN': (0.18, 8, 'DASHED', '1.6 0.8'), 'CENTER': (0.13, 1, 'CENTER', '4 0.8 0.8 0.8'),
    'GRID': (0.13, 1, 'CENTER', '5 1 1 1'), 'DIM': (0.13, 3, 'CONTINUOUS', None), 'TEXT': (0.18, 7, 'CONTINUOUS', None),
    'TAG': (0.18, 5, 'CONTINUOUS', None), 'HATCH': (0.0, 9, 'CONTINUOUS', None), 'BYOWNER': (0.25, 6, 'DASHED', '2 1'),
    'POWER': (0.25, 1, 'CONTINUOUS', None), 'LIGHT': (0.25, 2, 'CONTINUOUS', None), 'WIRE': (0.18, 4, 'DASHED', '1.2 0.6'),
    'WATER': (0.35, 5, 'CONTINUOUS', None), 'WASTE': (0.35, 30, 'CONTINUOUS', None), 'SOIL': (0.45, 1, 'CONTINUOUS', None),
    'STORM': (0.35, 3, 'DASHED', '3 1'), 'VENT': (0.18, 8, 'DASHED', '1 0.6'), 'FIRE': (0.25, 1, 'CONTINUOUS', None),
}
_fcache = {}
def font(h, bold=False):
    k = (round(h * EM * 20), bold)
    if k not in _fcache: _fcache[k] = ImageFont.truetype(FONT_B if bold else FONT_R, k[0], layout_engine=ImageFont.Layout.RAQM)   # 20 px per mm
    return _fcache[k]

def text_size(s, h, bold=False):
    """(advance width, nominal height) in mm for text of nominal (cap) height h."""
    return font(h, bold).getlength(s or ' ') / 20.0, h

def ink(s, h, bold=False):
    """Ink box relative to the left end of the baseline, mm, y up: (x0, y0, x1, y1)."""
    if not s.strip(): return (0, 0, 0, 0)
    l, t, r, b = font(h, bold).getbbox(s, anchor='ls')
    return (l / 20.0, -b / 20.0, r / 20.0, -t / 20.0)


class View:
    """World (metres) to paper (mm) mapping. axes: ('y','-x') means paper u = world y, paper v = -world x."""
    def __init__(self, sheet, ox, oy, scale, w0=(0, 0), axes=('y', '-x'), name=None):
        self.s, self.ox, self.oy, self.k, self.w0, self.axes, self.name = sheet, ox, oy, 1000.0 / scale, w0, axes, name
        self.scale = scale
    def _c(self, p, ax):
        sg = -1 if ax[0] == '-' else 1; a = ax[-1]
        return sg * {'x': p[0], 'y': p[1], 'z': p[2] if len(p) > 2 else 0}[a]
    def P(self, p):
        u = self._c(p, self.axes[0]) - self.w0[0]; v = self._c(p, self.axes[1]) - self.w0[1]
        return (self.ox + u * self.k, self.oy + v * self.k)
    def m(self, d): return d * self.k
    # world-space helpers
    def line(self, a, b, lay='THIN', **kw): self.s.line(self.P(a), self.P(b), lay, **kw)
    def pline(self, pts, lay='THIN', closed=False, **kw): self.s.pline([self.P(p) for p in pts], lay, closed, **kw)
    def fill(self, pts, gray=0.8, lay='HATCH', **kw): self.s.fill([self.P(p) for p in pts], gray, lay, **kw)
    def circle(self, c, r, lay='THIN', **kw): self.s.circle(self.P(c), r * self.k, lay, **kw)
    def text(self, p, s, h=2.0, **kw): return self.s.text(*self.P(p), s, h, **kw)


class Sheet:
    def __init__(self, no, title, disc, scale='ตามระบุ', title_en=''):
        self.no, self.title, self.disc, self.scale, self.title_en = no, title, disc, scale, title_en
        self.items, self.refs, self.tags, self.dims, self.views, self.notes = [], [], [], [], [], {}
        self.uid = 0; self.grp = None; self.top = False; self.clip = None; self._inframe = False

    # primitives
    def clip_view(self, V, xr, yr, pad=0.0):
        """Clip window = paper box of world rect xr x yr (pad in mm). None clears."""
        if V is None: self.clip = None; return
        ps = [V.P((x, y)) for x in xr for y in yr]
        self.clip = (min(p[0] for p in ps) - pad, min(p[1] for p in ps) - pad, max(p[0] for p in ps) + pad, max(p[1] for p in ps) + pad)

    def _inside(self, p):
        c = self.clip; return c[0] - 1e-6 <= p[0] <= c[2] + 1e-6 and c[1] - 1e-6 <= p[1] <= c[3] + 1e-6

    def _cliseg(self, a, b):
        x0, y0, x1, y1 = self.clip; dx, dy = b[0] - a[0], b[1] - a[1]; t0, t1 = 0.0, 1.0
        for pp, q in ((-dx, a[0] - x0), (dx, x1 - a[0]), (-dy, a[1] - y0), (dy, y1 - a[1])):
            if abs(pp) < 1e-12:
                if q < 0: return None
            else:
                r = q / pp
                if pp < 0: t0 = max(t0, r)
                else: t1 = min(t1, r)
        if t0 > t1: return None
        return [[a[0] + t0 * dx, a[1] + t0 * dy], [a[0] + t1 * dx, a[1] + t1 * dy]]

    def _add(self, it):
        explicit = self.clip is not None
        if not explicit and not self._inframe: self.clip = (FRAME[0] + 0.5, FRAME[1] + 0.5, TB_X - 0.5, FRAME[3] - 0.5)
        try: return self._add_c(it, explicit)
        finally:
            if not explicit: self.clip = None

    def _add_c(self, it, explicit):
        if self.clip is not None:
            t = it['t']
            if t == 'text' and not explicit: pass
            elif t == 'text':
                b = it['bbox']
                if not (self._inside((b[0], b[1])) and self._inside((b[2], b[3]))): return it
            elif t == 'circle':
                if not self._inside(it['c']): return it
            elif t == 'fill':
                if not all(self._inside(p) for p in it['p']): return it
            elif t == 'line':
                seg = self._cliseg(*it['p'])
                if seg is None: return it
                it['p'] = seg
            elif t == 'pline':
                pts = it['p'] + ([it['p'][0]] if it['closed'] else [])
                if not all(self._inside(p) for p in pts):
                    for a, b in zip(pts[:-1], pts[1:]):
                        seg = self._cliseg(a, b)
                        if seg: self._add_raw(dict(it, t='line', p=seg))
                    return it
        return self._add_raw(it)

    def _add_raw(self, it):
        self.uid += 1; it['id'] = self.uid
        if self.grp is not None and 'grp' not in it: it['grp'] = self.grp
        if self.top: it['top'] = 1
        self.items.append(it); return it
    def group(self, name=None):
        """Start (name) or end (None) a symbol group: texts never count as 'over a line' of their own group."""
        self.grp = name if name is None else f'{name}#{self.uid}'
    def line(self, a, b, lay='THIN', **kw): return self._add(dict(t='line', p=[list(a), list(b)], lay=lay, **kw))
    def pline(self, pts, lay='THIN', closed=False, **kw): return self._add(dict(t='pline', p=[list(p) for p in pts], lay=lay, closed=closed, **kw))
    def rect(self, x, y, w, h, lay='THIN', **kw): return self.pline([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], lay, True, **kw)
    def fill(self, pts, gray=0.8, lay='HATCH', **kw): return self._add(dict(t='fill', p=[list(p) for p in pts], gray=gray, lay=lay, **kw))
    def circle(self, c, r, lay='THIN', fillc=None, **kw): return self._add(dict(t='circle', c=list(c), r=r, lay=lay, fillc=fillc, **kw))
    def arc(self, c, r, a0, a1, lay='THIN', **kw):
        n = max(6, int(abs(a1 - a0) / 8)); pts = [(c[0] + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), c[1] + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
        return self.pline(pts, lay, False, **kw)

    def text(self, x, y, s, h=2.0, lay='TEXT', ha='l', va='b', rot=0, bold=False, mask=False, allow_over=False, kind=None):
        """ha l/c/r, va b (y = baseline) / m (y = middle of the cap height) / t (y = cap top). rot 0 or 90.
        bbox = ink box united with the nominal box (baseline-0.25h .. baseline+h), in paper mm."""
        s = str(s); adv, _ = text_size(s, h, bold)
        ix0, iy0, ix1, iy1 = ink(s, h, bold)
        bdy = {'b': 0.0, 'm': -h / 2, 't': -h}[va]
        bx = {'l': 0.0, 'c': -adv / 2, 'r': -adv}[ha]
        lx0, lx1 = bx + min(ix0, 0.0), bx + max(ix1, adv)
        ly0, ly1 = bdy + min(iy0, -0.25 * h), bdy + max(iy1, h)
        if rot == 90: box = [x - ly1, y + lx0, x - ly0, y + lx1]
        else: box = [x + lx0, y + ly0, x + lx1, y + ly1]
        return self._add(dict(t='text', x=x, y=y, s=s, h=h, lay=lay, ha=ha, va=va, rot=rot, bold=bold, mask=mask,
                              bbox=[round(v, 3) for v in box], base_dy=bdy, allow_over=allow_over, kind=kind))

    def mtext(self, x, y, lines, h=2.0, lh=1.6, **kw):
        out = []
        for i, s in enumerate(lines):
            if s is None: continue
            out.append(self.text(x, y - i * h * lh, s, h, va='t', **kw))
        return out

    def wrap(self, s, width, h=2.0, bold=False):
        """Greedy wrap on spaces (Thai words are separated by spaces in our notes)."""
        words, out, cur = s.split(' '), [], ''
        for wd in words:
            t = (cur + ' ' + wd).strip()
            if text_size(t, h, bold)[0] <= width or not cur: cur = t
            else: out.append(cur); cur = wd
        if cur: out.append(cur)
        return out

    def para(self, x, y, s, width, h=2.0, lh=2.3, **kw):
        lines = []
        for part in s.split('\n'): lines += self.wrap(part, width, h, kw.get('bold', False))
        self.mtext(x, y, lines, h, lh, **kw); return y - len(lines) * h * lh

    # references between sheets and tags (checked by check_all)
    def ref(self, sheet_no, what=''): self.refs.append(dict(to=sheet_no, what=what))
    def tag(self, kind, code): self.tags.append(dict(kind=kind, code=code))

    # annotation symbols
    def section_mark(self, a, b, label, sheet_no, h=2.5, lay='MED'):
        """Cut line a->b with circled labels at both ends; arrow heads drawn as short ticks to the viewing side."""
        self.line(a, b, 'CENTER')
        for p in (a, b):
            self.group('sec'); self.top = True
            self.circle(p, 4.4, 'MED', fillc='#fff'); self.line((p[0] - 4.4, p[1]), (p[0] + 4.4, p[1]), 'THIN')
            self.text(p[0], p[1] + 0.5, label, h, ha='c', va='b', bold=True, kind='sym')
            self.text(p[0], p[1] - 0.5, sheet_no, 2.0, ha='c', va='t', kind='sym')
            self.group(); self.top = False
        self.ref(sheet_no, 'section ' + label)

    def callout(self, p, label, sheet_no, r=4.6):
        self.group('call'); self.top = True
        self.circle(p, r, 'MED', fillc='#fff'); self.line((p[0] - r, p[1]), (p[0] + r, p[1]), 'THIN')
        self.text(p[0], p[1] + 0.5, label, 2.2, ha='c', va='b', bold=True, kind='sym')
        self.text(p[0], p[1] - 0.5, sheet_no, 2.0, ha='c', va='t', kind='sym')
        self.group(); self.top = False
        self.ref(sheet_no, 'detail ' + label)

    def view_title(self, x, y, title, scale, num=None, ref_sheet=None, h=3.0):
        """Underlined view title at (x, y) = left end of the underline."""
        self.group('vt')
        t = self.text(x + (9 if num else 0), y + 1.0, title, h, bold=True, kind='title')
        w = t['bbox'][2] - x
        if num:
            self.circle((x + 4, y + 2.4), 4.0, 'MED'); self.text(x + 4, y + 2.4, num, 2.6, ha='c', va='m', bold=True, kind='sym')
        self.line((x + (9 if num else 0), y), (x + w + 2, y), 'THICK')
        self.text(x + (9 if num else 0), y - 1.2, 'ไม่ตามมาตราส่วน' if scale in ('-', 'ไม่ตามสเกล') else f'มาตราส่วน {scale}', 2.0, va='t', kind='title')
        self.group()
        return t

    def north(self, x, y, ang=0.0, r=7.0):
        """North arrow; ang = paper angle of north in degrees (0 = up, -90 = right)."""
        self.group('north')
        a = math.radians(90 + ang)
        tip = (x + r * math.cos(a), y + r * math.sin(a)); l = (x + 0.45 * r * math.cos(a + 2.5), y + 0.45 * r * math.sin(a + 2.5))
        rr = (x + 0.45 * r * math.cos(a - 2.5), y + 0.45 * r * math.sin(a - 2.5))
        self.circle((x, y), r, 'THIN'); self.fill([tip, l, (x, y)], 0.0); self.pline([tip, rr, (x, y)], 'MED', True)
        self.text(x + (r + 2.5) * math.cos(a), y + (r + 2.5) * math.sin(a), 'N', 2.5, ha='c', va='m', bold=True, kind='sym')
        self.group()

    def scale_bar(self, x, y, scale, length_m=None, h=2.0):
        self.group('sbar'); k = 1000.0 / scale
        if length_m is None: length_m = {20: 2, 25: 2, 50: 5, 100: 10, 150: 10, 200: 20, 250: 20, 300: 30, 400: 40, 500: 50}.get(scale, 10)
        n = 5 if length_m in (5, 10) else 4; st = length_m / n
        for i in range(n):
            self.rect(x + i * st * k, y, st * k, 1.2, 'THIN')
            if i % 2 == 0: self.fill([(x + i * st * k, y), (x + (i + 1) * st * k, y), (x + (i + 1) * st * k, y + 1.2), (x + i * st * k, y + 1.2)], 0.0)
        for i in (0, n):
            self.text(x + i * st * k, y - 0.8, f'{i * st:g}', h, ha='c', va='t', kind='scale')
        self.text(x + n * st * k + 2.5, y - 0.8, 'ม.', h, va='t', kind='scale'); self.group()

    def dim(self, a, b, off, txt=None, h=2.0, value=None, chain=None, tick=1.2):
        """Linear dimension between paper points a, b (horizontal or vertical), offset off mm (perpendicular, signed).
        value: real length (m) written, chain: name to group sub-dims for the sum check."""
        self.group('dim')
        ax = 'h' if abs(a[1] - b[1]) < 1e-6 or abs(a[0] - b[0]) > abs(a[1] - b[1]) else 'v'
        if ax == 'h':
            y = a[1] + off if abs(a[1] - b[1]) < 1e-6 else (max(a[1], b[1]) + off if off > 0 else min(a[1], b[1]) + off)
            p, q = (a[0], y), (b[0], y)
            self.line((a[0], a[1] + (0.8 if off > 0 else -0.8)), (a[0], y + (1 if off > 0 else -1)), 'DIM')
            self.line((b[0], b[1] + (0.8 if off > 0 else -0.8)), (b[0], y + (1 if off > 0 else -1)), 'DIM')
        else:
            x = a[0] + off if abs(a[0] - b[0]) < 1e-6 else (max(a[0], b[0]) + off if off > 0 else min(a[0], b[0]) + off)
            p, q = (x, a[1]), (x, b[1])
            self.line((a[0] + (0.8 if off > 0 else -0.8), a[1]), (x + (1 if off > 0 else -1), a[1]), 'DIM')
            self.line((b[0] + (0.8 if off > 0 else -0.8), b[1]), (x + (1 if off > 0 else -1), b[1]), 'DIM')
        self.line(p, q, 'DIM')
        for c in (p, q): self.line((c[0] - tick / 2, c[1] - tick / 2), (c[0] + tick / 2, c[1] + tick / 2), 'MED')
        s = txt if txt is not None else (f'{value:.2f}' if value is not None else '')
        mid = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        t = None
        if s:
            tw = text_size(s, h)[0]; L = abs(q[0] - p[0]) if ax == 'h' else abs(q[1] - p[1])
            if tw + 1.0 > L:      # does not fit: put it past the far end
                if ax == 'h': mid = (max(p[0], q[0]) + tw / 2 + 1.2, mid[1])
                else: mid = (mid[0], max(p[1], q[1]) + tw / 2 + 1.2)
            if ax == 'h': t = self.text(mid[0], mid[1] + 0.5, s, h, ha='c', va='b', kind='dim')
            else: t = self.text(mid[0] - 0.5, mid[1], s, h, ha='c', va='b', rot=90, kind='dim')
        self.group()
        self.dims.append(dict(value=value, chain=chain, txt=s, a=list(a), b=list(b)))
        return t

    def table(self, x, y, cols, rows, h=2.0, rh=None, head_h=None, lay='THIN', bold_head=True, wrap=False):
        """cols = [(header, width mm, align)], rows = list of lists of str. Draws from top-left (x, y). Returns bottom y."""
        rh = rh or h * 2.6; head_h = head_h or rh
        tw = sum(c[1] for c in cols)
        self.line((x, y), (x + tw, y), 'MED')
        cx = x
        for hd, wdt, al in cols:
            lines = hd.split('\n')
            for i, ln in enumerate(lines):
                self.text(cx + wdt / 2, y - head_h / 2 + (len(lines) - 1) * h * 0.8 - i * h * 1.6, ln, h, ha='c', va='m', bold=bold_head, kind='table')
            cx += wdt
        yy = y - head_h; self.line((x, yy), (x + tw, yy), 'MED')
        for r in rows:
            cells = []
            nl = 1
            for (hd, wdt, al), v in zip(cols, r):
                v = '' if v is None else str(v)
                ls = self.wrap(v, wdt - 1.6, h) if wrap else [v]
                cells.append(ls); nl = max(nl, len(ls))
            rhh = rh + (nl - 1) * h * 2.3
            cx = x
            for (hd, wdt, al), ls in zip(cols, cells):
                for i, ln in enumerate(ls):
                    if not ln: continue
                    tx = {'l': cx + 0.8, 'c': cx + wdt / 2, 'r': cx + wdt - 0.8}[al]
                    self.text(tx, yy - rh / 2 - i * h * 2.3, ln, h, ha=al, va='m', kind='table')
                cx += wdt
            yy -= rhh; self.line((x, yy), (x + tw, yy), lay)
        cx = x
        for hd, wdt, al in cols + [('', 0, 'l')]:
            self.line((cx, y), (cx, yy), lay if 0 < cx - x < tw else 'MED'); cx += wdt
        return yy

    # ---------- frame + title block ----------
    def frame(self, P, index_title=None):
        self.clip = None; self.grp = None; self.top = False; self._inframe = True
        x0, y0, x1, y1 = FRAME
        self.rect(x0, y0, x1 - x0, y1 - y0, 'FRAME')
        self.line((TB_X, y0), (TB_X, y1), 'FRAME')
        tx, tw = TB_X, x1 - TB_X
        y = y1
        def hl(yy, lay='TB'): self.line((tx, yy), (x1, yy), lay)
        # company
        self.text(tx + 2, y - 6.0, 'S-2000 Steel Fabricated Co., Ltd.', 2.6, bold=True, va='m', kind='tb')
        self.text(tx + 2, y - 10.5, 'บริษัท เอส-2000 สตีล แฟบริเคท จำกัด', 2.0, va='m', kind='tb')
        y -= 14; hl(y)
        self.text(tx + 2, y - 3.2, 'โครงการ', 2.0, va='m', kind='tb')
        self.text(tx + 2, y - 7.4, P['project']['name'], 3.0, bold=True, va='m', kind='tb')
        for i, ln in enumerate(P['project']['address_lines']): self.text(tx + 2, y - 11.8 - i * 3.6, ln, 2.0, va='m', kind='tb')
        y -= 12.8 + 3.6 * len(P['project']['address_lines']); hl(y)
        self.text(tx + 2, y - 3.2, 'เจ้าของโครงการ', 2.0, va='m', kind='tb')
        self.text(tx + 2, y - 7.8, P['project']['owner'], 2.2, va='m', kind='tb')
        y -= 11; hl(y)
        # status
        self.fill([(tx, y), (x1, y), (x1, y - 10), (tx, y - 10)], 0.0)
        self.text(tx + tw / 2, y - 5.0, 'FOR CONSTRUCTION', 3.6, bold=True, ha='c', va='m', lay='TB', kind='status')
        self.items[-1]['color'] = 'white'
        y -= 10; hl(y)
        # revisions
        self.text(tx + 2, y - 3.0, 'การแก้ไข', 2.0, bold=True, va='m', kind='tb')
        y -= 5.5; hl(y)
        cw = [8, 18, tw - 26]
        for i, hd in enumerate(('REV', 'วันที่', 'รายการ')):
            self.text(tx + sum(cw[:i]) + 1, y - 2.8, hd, 2.0, va='m', kind='tb')
        y -= 5; hl(y)
        revs = P['project']['revisions']
        for k in range(3):
            if k < len(revs):
                r = revs[k]
                for i, v in enumerate((r['rev'], r['date'], r['desc'])): self.text(tx + sum(cw[:i]) + 1, y - 2.8, v, 2.0, va='m', kind='tb')
            y -= 5; hl(y, 'XTHIN')
        ytab = y
        for i in (1, 2): self.line((tx + sum(cw[:i]), y + 20), (tx + sum(cw[:i]), y), 'XTHIN')
        # signatures (left blank by rule: no names, no licence numbers)
        roles = [('ผู้ออกแบบ / เขียนแบบ', ''), ('ผู้ตรวจ', ''), ('สถาปนิก', 'ใบอนุญาตเลขที่'), ('วิศวกรโครงสร้าง', 'ใบอนุญาตเลขที่'),
                 ('วิศวกรไฟฟ้า', 'ใบอนุญาตเลขที่'), ('วิศวกรสุขาภิบาล', 'ใบอนุญาตเลขที่')]
        y -= 0.5
        for r, lic in roles:
            self.text(tx + 2, y - 2.8, r, 2.0, va='m', kind='tb')
            self.text(tx + 2, y - 7.6, 'ลงชื่อ', 2.0, va='m', kind='tb')
            self.line((tx + 12, y - 9.0), (x1 - 2, y - 9.0), 'XTHIN')
            if lic:
                self.text(tx + 2, y - 12.0, lic, 2.0, va='m', kind='tb'); self.line((tx + 23, y - 13.2), (x1 - 2, y - 13.2), 'XTHIN')
                y -= 15
            else: y -= 11
            hl(y, 'XTHIN')
        hl(y)
        # sheet title + number
        self.text(tx + 2, y - 3.0, 'ชื่อแผ่น', 2.0, va='m', kind='tb')
        ty = y - 8.8
        for ln in self.wrap(self.title, tw - 4, 2.8, True)[:3]:
            self.text(tx + 2, ty, ln, 2.8, bold=True, va='m', kind='tb'); ty -= 5.4
        y = 40.0; hl(y)
        self.text(tx + 2, y - 3.0, 'มาตราส่วน (A3)', 2.0, va='m', kind='tb'); self.text(x1 - 2, y - 3.0, self.scale, 2.0, ha='r', va='m', kind='tb')
        self.text(tx + 2, y - 7.6, 'วันที่', 2.0, va='m', kind='tb'); self.text(x1 - 2, y - 7.6, P['project']['date'], 2.0, ha='r', va='m', kind='tb')
        self.text(tx + 2, y - 12.2, 'REV', 2.0, va='m', kind='tb'); self.text(x1 - 2, y - 12.2, revs[-1]['rev'], 2.0, ha='r', va='m', kind='tb')
        y -= 15; hl(y)
        self.text(tx + 2, y - 2.6, 'แผ่นที่', 2.0, va='m', kind='tb')
        self.text(tx + tw / 2, y - 8.2, self.no, 7.0, bold=True, ha='c', va='m', kind='sheetno')
        self.text(x1 - 2, y0 + 2.0, f'{self._idx} / {self._tot}' if hasattr(self, '_idx') else '', 2.0, ha='r', va='b', kind='tb')

    # ---------- output ----------
    def dump(self):
        return dict(no=self.no, title=self.title, disc=self.disc, scale=self.scale, items=self.items, refs=self.refs, tags=self.tags,
                    dims=self.dims, notes=self.notes)


def _svg_item(it):
    lay = it['lay']; lw, aci, lt, dash = LAYERS.get(lay, (0.18, 7, 'CONTINUOUS', None))
    da = f' stroke-dasharray="{dash}"' if dash else ''
    col = it.get('color', '#000')
    if it['t'] == 'line':
        (a, b) = it['p']
        return f'<line x1="{a[0]:.3f}" y1="{H - a[1]:.3f}" x2="{b[0]:.3f}" y2="{H - b[1]:.3f}" stroke="{col}" stroke-width="{lw}"{da} stroke-linecap="round"/>'
    if it['t'] == 'pline':
        pts = ' '.join(f'{p[0]:.3f},{H - p[1]:.3f}' for p in it['p'])
        tag = 'polygon' if it['closed'] else 'polyline'
        fc = it.get('fillc') or 'none'
        return f'<{tag} points="{pts}" fill="{fc}" stroke="{col}" stroke-width="{lw}"{da} stroke-linejoin="round"/>'
    if it['t'] == 'fill':
        g = int(255 * it['gray']); pts = ' '.join(f'{p[0]:.3f},{H - p[1]:.3f}' for p in it['p'])
        op = it.get('opacity', 1.0)
        return f'<polygon points="{pts}" fill="rgb({g},{g},{g})" fill-opacity="{op}" stroke="none"/>'
    if it['t'] == 'circle':
        fc = it.get('fillc') or 'none'
        return f'<circle cx="{it["c"][0]:.3f}" cy="{H - it["c"][1]:.3f}" r="{it["r"]:.3f}" fill="{fc}" stroke="{col}" stroke-width="{lw}"{da}/>'
    if it['t'] == 'text':
        x, y = it['x'], it['y']; h = it['h']; fs = h * EM
        anchor = {'l': 'start', 'c': 'middle', 'r': 'end'}[it['ha']]
        dy = it['base_dy']
        wgt = '700' if it['bold'] else '400'
        s = html.escape(it['s'])
        out = ''
        if it.get('mask'):
            b = it['bbox']; out += f'<rect x="{b[0] - 0.3:.3f}" y="{H - b[3] - 0.2:.3f}" width="{b[2] - b[0] + 0.6:.3f}" height="{b[3] - b[1] + 0.4:.3f}" fill="white"/>'
        if it['rot'] == 90:
            out += (f'<text transform="translate({x:.3f},{H - y:.3f}) rotate(-90)" x="0" y="{-dy:.3f}" font-size="{fs:.3f}" font-weight="{wgt}" '
                    f'text-anchor="{anchor}" fill="{col}">{s}</text>')
        else:
            out += f'<text x="{x:.3f}" y="{H - y - dy:.3f}" font-size="{fs:.3f}" font-weight="{wgt}" text-anchor="{anchor}" fill="{col}">{s}</text>'
        return out
    return ''


def to_svg(sheet):
    body = []
    # fills first, then lines, then masked texts, then texts
    order = {'fill': 0, 'pline': 1, 'circle': 1, 'line': 1, 'text': 3}
    for it in sorted(sheet.items, key=lambda i: (i.get('top', 0), order.get(i['t'], 2), i['id'])):
        body.append(_svg_item(it))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}mm" height="{H}mm" viewBox="0 0 {W} {H}" '
            f'font-family="Sarabun">' + '\n'.join(body) + '</svg>')


VALID_LW = (0, 5, 9, 13, 15, 18, 20, 25, 30, 35, 40, 50, 53, 60, 70, 80, 90, 100)
def to_dxf(sheet, path):
    import ezdxf
    doc = ezdxf.new('R2018', setup=True); doc.units = 4   # mm
    doc.header['$INSUNITS'] = 4
    st = doc.styles.new('SARABUN', dxfattribs={'font': 'Sarabun-Regular.ttf'})
    doc.styles.new('SARABUN_B', dxfattribs={'font': 'Sarabun-Bold.ttf'})
    for n, (lw, aci, lt, dash) in LAYERS.items():
        if n in doc.layers: continue
        doc.layers.add(n, color=aci, linetype=lt if lt in doc.linetypes else 'CONTINUOUS', lineweight=min(VALID_LW, key=lambda v: abs(v - lw * 100)) if lw else 0)
    msp = doc.modelspace()
    for it in sheet.items:
        lay = it['lay'] if it['lay'] in LAYERS else 'THIN'
        if it['t'] == 'line': msp.add_line(it['p'][0], it['p'][1], dxfattribs={'layer': lay})
        elif it['t'] == 'pline': msp.add_lwpolyline(it['p'], close=it['closed'], dxfattribs={'layer': lay})
        elif it['t'] == 'circle': msp.add_circle(it['c'], it['r'], dxfattribs={'layer': lay})
        elif it['t'] == 'fill':
            hh = msp.add_hatch(color=7 if it['gray'] < 0.5 else 8, dxfattribs={'layer': 'HATCH'}); hh.paths.add_polyline_path(it['p'], is_closed=True)
        elif it['t'] == 'text':
            from ezdxf.enums import TextEntityAlignment as A
            al = {('l', 'b'): A.BOTTOM_LEFT, ('c', 'b'): A.BOTTOM_CENTER, ('r', 'b'): A.BOTTOM_RIGHT, ('l', 'm'): A.MIDDLE_LEFT,
                  ('c', 'm'): A.MIDDLE_CENTER, ('r', 'm'): A.MIDDLE_RIGHT, ('l', 't'): A.TOP_LEFT, ('c', 't'): A.TOP_CENTER, ('r', 't'): A.TOP_RIGHT}[(it['ha'], it['va'])]
            t = msp.add_text(it['s'], height=it['h'], rotation=it['rot'], dxfattribs={'layer': lay, 'style': 'SARABUN_B' if it['bold'] else 'SARABUN'})
            t.set_placement((it['x'], it['y']), align=al)
    doc.saveas(path)
