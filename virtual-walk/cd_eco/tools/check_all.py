"""Automatic review of the built set (build/json/*.json + calc/*.json). Prints and returns a list of issues.
usage: python3 check_all.py [--quiet]"""
import sys; sys.dont_write_bytecode = True
import os, json, glob, re, subprocess
from fontTools.ttLib import TTFont
import proj
from sheetlib import FRAME, TB_X, DRAW, FONT_R, FONT_B

CD = proj.CD; B = os.path.join(CD, 'build', 'json')
EPS = 0.15

def inter(a, b, e=EPS):
    return min(a[2], b[2]) - max(a[0], b[0]) > e and min(a[3], b[3]) - max(a[1], b[1]) > e

def seg_hits_box(p, q, bx, e=0.25):
    x0, y0, x1, y1 = bx[0] + e, bx[1] + e, bx[2] - e, bx[3] - e
    if x0 >= x1 or y0 >= y1: return False
    # Liang-Barsky
    dx, dy = q[0] - p[0], q[1] - p[1]; t0, t1 = 0.0, 1.0
    for pp, qq in ((-dx, p[0] - x0), (dx, x1 - p[0]), (-dy, p[1] - y0), (dy, y1 - p[1])):
        if abs(pp) < 1e-12:
            if qq < 0: return False
        else:
            t = qq / pp
            if pp < 0: t0 = max(t0, t)
            else: t1 = min(t1, t)
            if t0 > t1: return False
    return True

def segs(it):
    if it['t'] == 'line': return [it['p']]
    if it['t'] == 'pline':
        p = it['p']; out = list(zip(p[:-1], p[1:]))
        if it.get('closed'): out.append((p[-1], p[0]))
        return out
    if it['t'] == 'circle':
        import math
        c, r = it['c'], it['r']; pts = [(c[0] + r * math.cos(k * math.pi / 12), c[1] + r * math.sin(k * math.pi / 12)) for k in range(25)]
        return list(zip(pts[:-1], pts[1:]))
    return []

def check_sheet(d, issues):
    no = d['no']; texts = [i for i in d['items'] if i['t'] == 'text']
    lines = [i for i in d['items'] if i['t'] in ('line', 'pline', 'circle')]
    fx0, fy0, fx1, fy1 = FRAME
    for t in texts:
        if t['h'] < 1.99: issues.append((no, 'text', f"ตัวอักษรสูง {t['h']} < 2.0 มม.: '{t['s']}'"))
        bx = t['bbox']
        if t.get('kind') in ('tb', 'status', 'sheetno'):
            if bx[0] < TB_X - 0.01 or bx[2] > fx1 + 0.01: issues.append((no, 'frame', f"ข้อความกรอบชื่อแบบล้น: '{t['s']}'"))
        else:
            if bx[0] < DRAW[0] - 0.5 or bx[2] > DRAW[2] + 0.5 or bx[1] < DRAW[1] - 0.5 or bx[3] > DRAW[3] + 0.5:
                issues.append((no, 'frame', f"ข้อความออกนอกพื้นที่เขียนแบบ: '{t['s']}' {bx}"))
        if re.search(r'\bTBD\b|XXX|\?\?|placeholder|PLACEHOLDER|lorem', t['s']): issues.append((no, 'placeholder', t['s']))
    # text vs text
    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            a, b = texts[i], texts[j]
            if a.get('allow_over') or b.get('allow_over'): continue
            if inter(a['bbox'], b['bbox']): issues.append((no, 'overlap', f"ข้อความซ้อน: '{a['s']}' / '{b['s']}'"))
    # text vs lines (masked texts are drawn on a white box: they may sit on lines)
    wc = [l for l in lines if l['t'] == 'circle' and l.get('fillc') == '#fff']
    for t in texts:
        if t.get('mask') or t.get('allow_over'): continue
        bx = t['bbox']; hit = None
        cx, cy = (bx[0] + bx[2]) / 2, (bx[1] + bx[3]) / 2
        cover = [(c.get('top', 0), c['id']) for c in wc if (cx - c['c'][0]) ** 2 + (cy - c['c'][1]) ** 2 < c['r'] ** 2]
        cover = max(cover) if cover else (0, 0)
        for l in lines:
            if l['lay'] in ('HATCH',): continue
            if l.get('grp') and l.get('grp') == t.get('grp'): continue
            if (l.get('top', 0), l['id']) < cover: continue
            for p, q in segs(l):
                if seg_hits_box(p, q, bx): hit = l; break
            if hit: break
        if hit: issues.append((no, 'text-line', f"ข้อความทับเส้น ({hit['lay']}): '{t['s']}'"))
    # dimension chains
    ch = {}
    for dm in d['dims']:
        if dm.get('chain') and dm.get('value') is not None: ch.setdefault(dm['chain'], []).append(dm['value'])
    for k, v in ch.items():
        if k.endswith('_total'):
            base = ch.get(k[:-6])
            if base and abs(sum(base) - v[0]) > 0.011: issues.append((no, 'dim', f"มิติย่อยรวม {sum(base):.2f} ไม่เท่ามิติรวม {v[0]:.2f} ({k[:-6]})"))
    # dim text must match the value it claims
    for dm in d['dims']:
        if dm.get('value') is not None and dm.get('txt') and re.fullmatch(r'[\d.]+', dm['txt']) and abs(float(dm['txt']) - dm['value']) > 0.006:
            issues.append((no, 'dim', f"ข้อความมิติ {dm['txt']} ไม่ตรงค่า {dm['value']:.3f}"))

def glyph_check(sheets, issues):
    cm = {}
    for f in (FONT_R, FONT_B): cm[f] = set(TTFont(f).getBestCmap().keys())
    for d in sheets:
        for t in d['items']:
            if t['t'] != 'text': continue
            f = FONT_B if t.get('bold') else FONT_R
            miss = {c for c in t['s'] if ord(c) not in cm[f] and c not in ' \n'}
            if miss: issues.append((d['no'], 'glyph', f"ไม่มีอักขระในฟอนต์ {''.join(sorted(miss))}: '{t['s']}'"))

def cross(sheets, issues):
    nos = {d['no'] for d in sheets}
    idx = [l.split('|')[2].strip() for l in open(os.path.join(CD, 'SHEET_INDEX.md')).read().splitlines()[4:] if l.startswith('|')] if os.path.exists(os.path.join(CD, 'SHEET_INDEX.md')) else []
    if idx and set(idx) != nos: issues.append(('ALL', 'index', f"SHEET_INDEX ไม่ตรงกับแผ่นที่สร้าง: ขาด {sorted(nos - set(idx))} เกิน {sorted(set(idx) - nos)}"))
    for d in sheets:
        for r in d['refs']:
            if r['to'] not in nos: issues.append((d['no'], 'ref', f"อ้างแผ่น {r['to']} ที่ไม่มี ({r['what']})"))
    # tags vs schedules: schedules registered in notes['schedule'] = {kind: [codes]}
    sched = {}
    for d in sheets:
        for k, v in (d.get('notes', {}).get('schedule') or {}).items():
            if len(v) != len(set(v)): issues.append((d['no'], 'schedule', f"รหัสซ้ำในตาราง {k}: {sorted({x for x in v if v.count(x) > 1})}"))
            sched.setdefault(k, set()).update(v)
    used = {}
    for d in sheets:
        for t in d['tags']: used.setdefault(t['kind'], set()).add(t['code'])
    for k, codes in sched.items():
        u = used.get(k, set())
        for c in sorted(u - codes): issues.append(('ALL', 'tag', f"{k} {c} อยู่ในแบบแต่ไม่มีในตาราง"))
        for c in sorted(codes - u): issues.append(('ALL', 'tag', f"{k} {c} อยู่ในตารางแต่ไม่มีในแบบ"))

def eng(issues):
    S = json.load(open(os.path.join(CD, 'calc', 'S_calc.json'))); E = json.load(open(os.path.join(CD, 'calc', 'E_calc.json'))); N = json.load(open(os.path.join(CD, 'calc', 'SN_calc.json')))
    for s in S['steel']:
        if s['ur'] > 1.0: issues.append(('S', 'UR', f"{s['group']} UR {s['ur']}"))
    for i in S['f4']['items']:
        if i['ur'] > 1.0: issues.append(('S', 'UR', f"{i['id']} UR {i['ur']}"))
    fd = S['fdn']
    for t in fd['types']:
        if t['ur_pile'] > 1.0 or t['design']['ur'] > 1.0: issues.append(('S', 'UR', f"ฐาน {t['mark']} UR เข็ม {t['ur_pile']} ฐาน {t['design']['ur']}"))
    for p in fd['pads']:
        if p['ur'] > 1.0: issues.append(('S', 'UR', f"ฐานแผ่ {p['size']} UR {p['ur']}"))
    for g in fd['grade_beams']:
        if g['ur'] > 1.0: issues.append(('S', 'UR', f"{g['id']} UR {g['ur']}"))
    if fd['slab']['ur'] > 1.0: issues.append(('S', 'UR', 'slab'))
    for b in S['bases']:
        if b['ur'] > 1.0: issues.append(('S', 'UR', f"base {b['id']} UR {b['ur']}"))
    # electrical
    for c in E['circuits']:
        if c['amp'] < c['brk']: issues.append(('E', 'cable', f"{c['db']}-{c['no']} สาย {c['cable']} มม.² {c['amp']} A < เบรกเกอร์ {c['brk']} A"))
        if c['vd'] is None or c['vd'] > 3.0: issues.append(('E', 'VD', f"{c['db']}-{c['no']} VD {c['vd']}"))
    for f in E['feeders']:
        if f['amp'] < f['brk'] or (f['vd'] or 9) > 2.0: issues.append(('E', 'feeder', f"{f['db']} สาย/VD"))
        if max(f['phase_kw']) > 1.25 * (sum(f['phase_kw']) / 3) + 0.5: issues.append(('E', 'balance', f"{f['db']} เฟสไม่สมดุล {f['phase_kw']}"))
    if E['vd_total'] > 5.0: issues.append(('E', 'VD', f"แรงดันตกรวม {E['vd_total']} %"))
    if E['fe_max_dist'] > 45: issues.append(('E', 'FE', f"ระยะถังดับเพลิง {E['fe_max_dist']} ม."))
    for r in E['lighting']:
        if r['E'] < r['lux']: issues.append(('E', 'lux', f"{r['room']} {r['E']} < {r['lux']} lx"))
    s = E['service']
    # sanitary
    for f in N['fixture_check']:
        if not f['ok']: issues.append(('SN', 'fixture', f"{f['item']} มี {f['have']} ต้อง {f['req']}"))
    for r in N['soil']:
        if r['slope'] != '1:10': issues.append(('SN', 'slope', r['run']))
    if N['septic']['n'] * N['septic']['each'] < N['septic']['V_req']: issues.append(('SN', 'septic', 'ถังบำบัดเล็กไป'))
    for r in N['rain']:
        if r['ur'] > 1.0: issues.append(('SN', 'rain', f"{r['face']} UR {r['ur']}"))
    if N['storm']['ur'] > 1.0: issues.append(('SN', 'storm', f"UR {N['storm']['ur']}"))
    for b in N['branches']:
        if b['v'] is None or b['v'] > 2.0: issues.append(('SN', 'pipe', f"{b['group']} v {b['v']}"))

def pdf_fonts(issues):
    pdf = os.path.join(CD, 'pdf', 'Active-Space-HDY_CD-eco_ALL.pdf')
    if not os.path.exists(pdf): return
    out = subprocess.run(['pdffonts', pdf], capture_output=True, text=True).stdout
    if 'Sarabun' not in out: issues.append(('PDF', 'font', 'ไม่พบฟอนต์ Sarabun ฝังใน PDF'))
    for ln in out.splitlines()[2:]:
        if ln.split() and 'Sarabun' not in ln: issues.append(('PDF', 'font', 'ฟอนต์อื่นใน PDF: ' + ln.split()[0]))

def run(quiet=False):
    sheets = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(B, '*.json')))]
    issues = []
    for d in sheets: check_sheet(d, issues)
    glyph_check(sheets, issues); cross(sheets, issues); eng(issues); pdf_fonts(issues)
    if not quiet:
        for i in issues: print(' | '.join(i))
        print('issues:', len(issues), 'sheets:', len(sheets))
    return issues, sheets

if __name__ == '__main__': run('--quiet' in sys.argv)
