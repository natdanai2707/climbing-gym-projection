"""One command: calcs -> sheets -> DXF / PDF / JSON dumps / previews / SHEET_INDEX.md.
usage: python3 build_all.py [--only A-101,...] [--nopdf] [--png]"""
import sys; sys.dont_write_bytecode = True
import os, json, argparse, shutil
import proj, sheetlib as L, render as R

HERE = os.path.dirname(os.path.abspath(__file__)); CD = proj.CD
BUILD = os.path.join(CD, 'build')
DISC = [('G', 'ทั่วไป'), ('A', 'สถาปัตยกรรม'), ('S', 'โครงสร้าง'), ('E', 'ไฟฟ้า'), ('SN', 'สุขาภิบาล')]

def collect():
    import calc_s, calc_e, calc_sn
    calc_s.run(); calc_sn.run(); calc_e.run()
    P = proj.load(); P['S'] = json.load(open(os.path.join(CD, 'calc', 'S_calc.json'))); P['E'] = json.load(open(os.path.join(CD, 'calc', 'E_calc.json'))); P['SN'] = json.load(open(os.path.join(CD, 'calc', 'SN_calc.json')))
    import sheets_g, sheets_a, sheets_s, sheets_e, sheets_sn
    mods = [sheets_g, sheets_a, sheets_s, sheets_e, sheets_sn]
    plan = []
    for m in mods: plan += m.plan()        # [(no, title, builder)]
    return plan

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--only', default=''); ap.add_argument('--nopdf', action='store_true'); ap.add_argument('--png', action='store_true')
    a = ap.parse_args()
    P = proj.load()
    plan = collect()
    P['sheet_list'] = [(no, title) for no, title, _ in plan]
    os.makedirs(BUILD, exist_ok=True); os.makedirs(os.path.join(CD, 'dxf'), exist_ok=True); os.makedirs(os.path.join(CD, 'pdf'), exist_ok=True)
    os.makedirs(os.path.join(BUILD, 'json'), exist_ok=True)
    only = set(x for x in a.only.split(',') if x)
    sheets = []
    for i, (no, title, fn) in enumerate(plan):
        if only and no not in only: continue
        s = fn(P); s._idx = i + 1; s._tot = len(plan)
        s.frame(P)
        sheets.append(s)
        json.dump(s.dump(), open(os.path.join(BUILD, 'json', no + '.json'), 'w'), ensure_ascii=False)
        L.to_dxf(s, os.path.join(CD, 'dxf', no + '.dxf'))
    if not a.nopdf:
        jobs = []
        if not only:
            jobs.append(([L.to_svg(s) for s in sheets], os.path.join(CD, 'pdf', 'Active-Space-HDY_CD-eco_ALL.pdf'), os.path.join(BUILD, 'all.html')))
            for d, _ in DISC:
                ss = [x for x in sheets if x.disc == d]
                if ss: jobs.append(([L.to_svg(x) for x in ss], os.path.join(CD, 'pdf', f'Active-Space-HDY_CD-eco_{d}.pdf'), os.path.join(BUILD, f'{d}.html')))
        else:
            jobs.append(([L.to_svg(s) for s in sheets], os.path.join(BUILD, 'partial.pdf'), os.path.join(BUILD, 'partial.html')))
        R.to_pdf(jobs)
        if a.png:
            src = jobs[0][1]; out = os.path.join(BUILD, 'png')
            shutil.rmtree(out, ignore_errors=True); R.previews(src, out, 110)
            names = [s.no for s in sheets]
            for i, n in enumerate(sorted(os.listdir(out))): os.rename(os.path.join(out, n), os.path.join(out, f'{names[i]}.png'))
    if not only: write_index(plan)
    print('sheets:', len(sheets))

def write_index(plan):
    lines = ['# SHEET_INDEX (สร้างอัตโนมัติจาก tools/build_all.py)', '', '| ลำดับ | แผ่นที่ | ชื่อแผ่น |', '|---|---|---|']
    for i, (no, title, _) in enumerate(plan): lines.append(f'| {i + 1} | {no} | {title} |')
    open(os.path.join(CD, 'SHEET_INDEX.md'), 'w').write('\n'.join(lines) + '\n')

if __name__ == '__main__': main()
