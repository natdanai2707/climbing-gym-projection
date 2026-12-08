"""Sanitary design: fixture count (MR 39 table 2), water demand, storage tank, booster pump, WSFU / DFU pipe sizing,
soil pipe slopes (MR 39 ข้อ 9(5): >= 100 mm, >= 1:10), septic tank, rainwater gutters and downpipes. Writes calc/SN_calc.json + .md."""
import sys; sys.dont_write_bytecode = True
import os, json, math
import proj

WSFU = {'WC': 10, 'UR': 5, 'LAV': 2, 'SH': 4, 'MS': 3, 'HB': 2}      # public, WC / UR on flush valves (SN-001 WC1 WC2 UR1) (IPC table E103.3(2))
DFU = {'WC': 4, 'UR': 2, 'LAV': 1, 'SH': 2, 'MS': 3, 'FD': 2}
# Hunter curves WSFU -> gpm (IPC E103.3(3)): flush valve systems (HUNTER_FV) and flush tank (HUNTER, hose bibs only)
HUNTER_FV = [(10, 27), (20, 35), (30, 41), (40, 46), (50, 51), (60, 55), (80, 62), (100, 68), (120, 73.5), (140, 77.5), (160, 81), (180, 85.5), (200, 90), (250, 101), (300, 108), (400, 127), (500, 143)]
HUNTER = [(6, 5), (10, 8), (20, 14), (30, 20), (40, 24.8), (50, 29), (60, 32), (80, 38), (100, 43.5), (120, 48), (140, 52.5), (160, 57), (180, 61), (200, 65), (250, 75), (300, 85)]
PIPE_V = 2.0          # m/s max water velocity
PVC = [(15, 0.0167), (20, 0.0218), (25, 0.0274), (32, 0.0351), (40, 0.0408), (50, 0.0508), (65, 0.0646), (80, 0.0782), (100, 0.1004)]   # nominal, ID m (PVC 13.5)
# building drain capacity (DFU) at 1:50 (IPC 710.1(1) 1/4"/ft): 100 mm 216, 150 mm 720; horizontal branch 100 mm 160
DRAIN_DFU = {(100, 50): 216, (150, 50): 720, (100, 100): 180, (150, 100): 700}

def gpm(w, fv=True):
    H = HUNTER_FV if fv else HUNTER
    for (a, qa), (b, qb) in zip(H[:-1], H[1:]):
        if a <= w <= b: return qa + (qb - qa) * (w - a) / (b - a)
    return H[-1][1] if w > H[-1][0] else H[0][1]

def pipe_for(q_ls, min_nom=15):
    for nom, d in PVC:
        if nom < min_nom: continue
        v = q_ls / 1000 / (math.pi * d * d / 4)
        if v <= PIPE_V: return nom, round(v, 2)
    return 100, None

def run():
    P = proj.load(); S = P['sanitary']; F = P['sanitary_fixtures']
    cnt = dict(WC_men=len(F['WC']['men']), WC_acc=len(F['WC']['acc']), WC_women=len(F['WC']['women']) + len(F['WC']['women_annex']),
               UR=len(F['UR']['men']) + len(F['UR']['men_add']), LAV_men=len(F['LAV']['men']), LAV_acc=len(F['LAV']['acc']),
               LAV_women=len(F['LAV']['women']) + len(F['LAV']['women_add']), SH=len(F['SH']['men']) + len(F['SH']['women']), MS=len(F['MS']['maid']))
    area = P['areas']['gf'] + P['areas']['mezz'] + P['areas']['deck']
    units = math.ceil(area / 200)
    req = dict(WC_men=1 * units, UR=2 * units, LAV_men=1 * units, WC_women=3 * units, LAV_women=1 * units)
    have = dict(WC_men=cnt['WC_men'] + cnt['WC_acc'], UR=cnt['UR'], LAV_men=cnt['LAV_men'] + cnt['LAV_acc'], WC_women=cnt['WC_women'], LAV_women=cnt['LAV_women'])
    fixture_check = [dict(item=k, req=req[k], have=have[k], ok=have[k] >= req[k]) for k in req]
    # demand / storage
    Qd = S['water_lpcd'] * S['peak_users_day'] / 1000
    tank_req = Qd * S['storage_days']
    tank_n = math.ceil(tank_req / 10.0); tank = dict(n=tank_n, each_m3=10.0, total=tank_n * 10.0, type='ถังเก็บน้ำ PE บนดิน 10,000 ลิตร', at=[19.6, 93.2])
    # WSFU / peak flow
    nWC = cnt['WC_men'] + cnt['WC_acc'] + cnt['WC_women']; nLAV = cnt['LAV_men'] + cnt['LAV_acc'] + cnt['LAV_women']
    W = nWC * WSFU['WC'] + cnt['UR'] * WSFU['UR'] + nLAV * WSFU['LAV'] + cnt['SH'] * WSFU['SH'] + cnt['MS'] * WSFU['MS'] + 2 * WSFU['HB']
    q = gpm(W) * 0.0631
    main_nom, main_v = pipe_for(q)
    # pump: static (tank low level +0.30 -> highest pipe run +3.30 between the wet-room ceilings +3.20 and the lowest beam soffit +3.46) + friction (main ~ 45 m equiv x 1.3, Hazen-Williams C 150) + residual 15 m (flush valve, 1.5 bar)
    d = dict(PVC)[main_nom]; Lp = 45 * 1.3
    hf = 10.67 * Lp * (q / 1000) ** 1.852 / (150 ** 1.852 * d ** 4.87)
    H = (3.30 - 0.30) + hf + 15.0
    kw = 9.81 * q / 1000 * H / 0.55
    pump = dict(q_ls=round(q, 2), q_lpm=round(q * 60), H=round(H, 1), kw=round(kw, 2), motor=next(m for m in (0.37, 0.55, 0.75, 1.1, 1.5, 2.2, 3.0, 3.7, 4.0, 5.5) if m >= kw * 1.15),
                type='ปั๊มน้ำอัตโนมัติแบบแรงดันคงที่ + ถังแรงดัน (1 ชุด) + ปั๊มสำรอง 1 ชุด สลับทำงาน', at=[20.4, 89.65])
    supply = dict(meter='มาตรวัดน้ำ กปภ. 1 นิ้ว (25 มม.) ที่แนวเขตด้านหน้า', meter_pipe=25, feed=f'ท่อ PE 100 PN10 Ø 32 มม. มาตรวัด → ถังเก็บน้ำ ฝังดินลึก 0.50 ม.',
                  main=f'ท่อ PVC ชั้น 13.5 Ø {main_nom} มม. จากปั๊มเข้าห้องน้ำ (ขนาดคำนวณจากรูใน PVC 13.5 ห้ามเปลี่ยนชนิดท่อโดยไม่คำนวณใหม่)', v=main_v, main_nom=main_nom)
    # branches: each toilet group gets its own branch sized by its own WSFU
    nSH = len(F['SH']['men'])
    groups = {'ชาย (R09)': (cnt['WC_men'] * WSFU['WC'] + cnt['UR'] * WSFU['UR'] + cnt['LAV_men'] * WSFU['LAV'] + nSH * WSFU['SH'], True),
              'หญิง (R10 + R11)': (cnt['WC_women'] * WSFU['WC'] + cnt['LAV_women'] * WSFU['LAV'] + (cnt['SH'] - nSH) * WSFU['SH'], True),
              'ผู้พิการ + แม่บ้าน (R06 R07)': (cnt['WC_acc'] * WSFU['WC'] + cnt['LAV_acc'] * WSFU['LAV'] + cnt['MS'] * WSFU['MS'], True),
              'ก๊อกสนาม 2 จุด (หลังอาคาร)': (2 * WSFU['HB'], False)}
    branches = []
    for k, (w, fv) in groups.items():   # branch serving a flush valve >= 25 mm
        qq = gpm(w, fv) * 0.0631; nom, v = pipe_for(qq, 25 if fv else 15); branches.append(dict(group=k, wsfu=w, q_ls=round(qq, 2), nom=nom, v=v))
    # drainage DFU, soil pipes 100 mm at 1:10 (MR 39), waste 1:50
    dfu_soil = nWC * DFU['WC'] + cnt['UR'] * DFU['UR']
    dfu_waste = nLAV * DFU['LAV'] + cnt['SH'] * DFU['SH'] + cnt['MS'] * DFU['MS'] + 7 * DFU['FD']
    septic_at = [19.9, 99.5]
    ffl = P['levels']['ffl']['z']; inv0 = ffl - 0.35
    ud_x = 17.50                       # rear U-drain centreline (0.30 + 2 x 0.10 walls = x 17.25-17.75) clear of the grid-B pedestals (to x 17.2)
    ic = [18.2, septic_at[1]]          # inspection / junction chamber IC-1 (x 17.90-18.50) clear of the drain and the LPS ring x 17.81 outside the rear U-drain; 4 soil runs drop in separately
    ic_max = -0.45                     # soil runs pass under the U-drain (invert about -0.12, base -0.22): crown <= -0.25 at the crossing
    runs = [('ส้วมผู้พิการ R07', (6.79, 92.87)), ('ส้วมชาย R09', (12.64, 91.24)), ('ส้วมหญิง R10', (12.64, 98.06)), ('ส้วมหญิงส่วนต่อ R11', (13.11, 108.0))]
    soil = []
    for k, (x, y) in runs:
        L = abs(ic[0] - x) + abs(ic[1] - y); inv = min(inv0 - L / 10, ic_max); i0 = inv + L / 10
        soil.append(dict(run=k, at=[x, y], L=round(L, 1), slope='1:10', inv_start=round(i0, 2), inv_tank=round(inv, 2), depth_below_site=round(P['levels']['site']['z'] - inv, 2)))
    deepest = min(s['inv_tank'] for s in soil)
    ic_out = round(deepest - 0.05, 2); tank_in = round(ic_out - (septic_at[0] - 1.0 - ic[0]) / 10, 2)
    Qww = 0.8 * Qd
    sept_req = max(Qww * 1.0, 4.0)        # aerobic packaged: HRT >= 24 h on average flow
    sept_n = math.ceil(sept_req / 8.0)
    septic = dict(Q=round(Qww, 1), V_req=round(sept_req, 1), n=sept_n, each=8.0, inlet_inv=tank_in, ic=dict(id='IC-1', at=ic, size='0.60 x 0.60 ม. ค.ส.ล. ฝาเหล็กหล่อ', out_inv=ic_out, bottom=round(ic_out - 0.10, 2)), outlet_inv=round(tank_in - 0.10, 2), at=septic_at, type=S['septic']['type'],
                  effluent=f"BOD ออก ≤ {S['septic']['bod_out_limit']} มก./ล. (ประกาศ ทส. มาตรฐานน้ำทิ้งอาคาร)",
                  outlet='น้ำทิ้งหลังบำบัด ท้องท่อต่ำกว่ารางระบายน้ำ: ใช้ถังรุ่นมีปั๊มน้ำทิ้งในช่องสุดท้าย 0.4 kW ส่งท่อ PE Ø 50 ขึ้นรางระบายน้ำหลังอาคาร → รางระบายน้ำสาธารณะ')
    # rainwater: 4 roof faces, eaves at A (front, behind the parapet: box gutter) and B (rear eave gutter)
    i = S['rain']['intensity_mm_h']; gx = P['gx']; gy = P['gy']; rx = P['grid']['ridge_x']
    faces = [('หลังคาสูง ด้านหน้า (box gutter หลัง parapet แนว A)', gy['4'] - P['grid']['envelope']['y0'], rx - P['grid']['envelope']['x0']),
             ('หลังคาสูง ด้านหลัง (box gutter หลัง parapet แนว B)', gy['4'] - P['grid']['envelope']['y0'], P['grid']['envelope']['x1'] - rx),
             ('หลังคาต่ำ ด้านหน้า (box gutter หลัง parapet แนว A)', P['grid']['envelope']['y1'] - gy['4'], rx - P['grid']['envelope']['x0']),
             ('หลังคาต่ำ ด้านหลัง (box gutter หลัง parapet แนว B)', P['grid']['envelope']['y1'] - gy['4'], P['grid']['envelope']['x1'] - rx)]
    rain = []
    for name, Lg, w in faces:
        A = Lg * w; Q = i / 1000 * A / 3600 * 1000
        ndp = max(2, math.ceil(Q / 6.0))       # 100 mm PVC downpipe 6.0 L/s (half-full gravity, inlet controlled)
        qseg = Q / ndp
        # gutter 300 x 150 steel box: Manning n 0.012, flowing at 0.10 m depth, slope 1:200 -> capacity
        b, h, n, s = 0.30, 0.10, 0.012, S['rain']['gutter_slope']; Ar = b * h; R = Ar / (b + 2 * h); cap = Ar * R ** (2 / 3) * s ** 0.5 / n * 1000
        side = 'A' if 'แนว A' in name else 'B'; ys = [v for k, v in gy.items() if (float(v) <= gy['4'] + 0.01) == ('สูง' in name)]
        if 'ต่ำ' in name: ys = [v for k, v in gy.items() if float(v) >= gy['4'] + 0.01]
        pick = [ys[round(i * (len(ys) - 1) / max(ndp - 1, 1))] for i in range(ndp)]
        dps = [[gx[side] + (-0.45 if side == 'A' else 0.64), y] for y in pick]      # B side: over the U-drain channel centre x 17.50
        dps = [[(-4.60 if (side == 'A' and 103.5 <= p[1] <= 118.2) else p[0]), p[1]] for p in dps]   # beside RP1: downpipe in the planter strip, not on the ramp
        rain.append(dict(dps=dps, side=side, face=name, A=round(A, 1), Q=round(Q, 2), dp=ndp, dp_nom=100, q_dp=round(qseg, 2), gutter='รางเหล็กอาบสังกะสี 0.8 มม. 300 x 150 มม. ลาด 1:200',
                         cap=round(cap, 2), ur=round(max(qseg / 6.0, qseg / 2 / cap * 2), 3)))
    # open U-channel around the sides and rear (cheaper than a 150 mm pipe ring, which is too small): Manning n 0.013, 1:300, 0.25 m water depth
    b, h, n, s_ = 0.30, 0.25, 0.013, 1 / 300; Ar = b * h; R = Ar / (b + 2 * h); cap = Ar * R ** (2 / 3) * s_ ** 0.5 / n * 1000
    Qt = sum(r['Q'] for r in rain if r['side'] == 'B')
    # front downpipes (line A): PVC Ø 200 collector under the front apron x -7.10 (clear of the grid-A caps, x -6.34..-3.34), high point at mid length,
    # 1:200 to the corner catch pits; sized on the worse side (downpipes are not split evenly)
    fr = [p for r in rain if r['side'] == 'A' for p in r['dps']]
    ymid = (P['grid']['envelope']['y0'] + P['grid']['envelope']['y1']) / 2
    qsd = [sum(r['q_dp'] for r in rain if r['side'] == 'A' for p in r['dps'] if (p[1] < ymid) == lo) for lo in (True, False)]
    d200 = 0.192; Af = math.pi * d200 ** 2 / 4; capf = Af * (d200 / 4) ** (2 / 3) * (1 / 200) ** 0.5 / 0.010 * 1000
    front = dict(x=-7.10, nom=200, slope='1:200', Q_side=[round(q_, 2) for q_ in qsd], Q_half=round(max(qsd), 2), cap=round(capf, 1), ur=round(max(qsd) / capf, 3), il_start=-0.35, il_end=round(-0.35 - 25.5 / 200, 2), n_dp=len(fr),
                 desc='ท่อรวมน้ำฝนหน้าอาคาร PVC 8.5 Ø 200 มม. แนว x -7.10 นอกฐานราก F1 และนอกขอบทางลาด RP1 (x -6.59) ดินกลบ ≥ 0.30 ม. จุดสูงกลางอาคาร ลาด 1:200 ลงบ่อพักมุมอาคาร x -7.10 → ท่อ Ø 200 ลอดลานหน้า')
    storm = dict(ud_x=ud_x, front=front, pipe='รางระบายน้ำ ค.ส.ล. รูปตัวยู กว้าง 0.30 ม. ลึก 0.25-0.45 ม. ฝาตะแกรงเหล็ก ลาด 1:300 (ช่วงข้ามฐานราก: พื้นรางหล่อชนหลังฐานราก -0.25 โดยตรง ไม่มีคอนกรีตหยาบ) รอบด้านข้างและด้านหลัง (ด้านหลัง แนว x 17.50 พ้นตอม่อกริด B) ต่อท่อ PVC Ø 200 มม. ลอดทางเดินหน้า 2 จุด',
                 cap_ls=round(cap, 1), Q_total=round(Qt, 1), outfall=P['site']['utilities']['drain'], ur=round(Qt / cap, 3))
    out = dict(units=units, area=round(area, 1), fixture_count=cnt, fixture_check=fixture_check, demand_m3d=Qd, tank=tank, wsfu=W, peak=round(q, 2),
               pump=pump, supply=supply, branches=branches, dfu=dict(soil=dfu_soil, waste=dfu_waste, building_drain_nom=100 if dfu_soil <= 216 else 150),
               soil=soil, septic=septic, rain=rain, storm=storm, vent='ท่ออากาศ PVC Ø 50 มม. ทุกกลุ่มส้วม (≥ 25 มม. ตามกฎกระทรวง) ต่อขึ้นเหนือหลังคา 0.30 ม.',
               water_heater='ไม่มี (ประหยัด, ไม่ใช่ข้อบังคับ)')
    os.makedirs(os.path.join(proj.CD, 'calc'), exist_ok=True)
    json.dump(out, open(os.path.join(proj.CD, 'calc', 'SN_calc.json'), 'w'), ensure_ascii=False, indent=1)
    md(out); P['SN'] = out
    return out

def md(o):
    L = ['# รายการคำนวณสุขาภิบาล Active Space Hat Yai eco lean', '', 'อ้างอิง: กฎกระทรวงฉบับที่ 39 (2537) แก้ไข 2563 ตารางที่ 2 (17) สถานกีฬาในร่ม, IPC 2021 (WSFU/DFU), วสท. ระบบสุขาภิบาล', '',
         f"พื้นที่อาคารรวม {o['area']} ตร.ม. → {o['units']} หน่วย (ต่อ 200 ตร.ม.)", '', '| รายการ | ต้องมี | มี | ผล |', '|---|---|---|---|']
    for f in o['fixture_check']: L.append(f"| {f['item']} | {f['req']} | {f['have']} | {'ผ่าน' if f['ok'] else 'ไม่ผ่าน'} |")
    p = o['pump']; t = o['tank']; s = o['septic']
    L += ['', f"น้ำใช้ {o['demand_m3d']} ลบ.ม./วัน ถังเก็บ {t['n']} x {t['each_m3']:.0f} ลบ.ม.; WSFU {o['wsfu']} → {o['peak']} ล./วินาที; ปั๊ม {p['q_lpm']} ล./นาที @ {p['H']} ม. มอเตอร์ {p['motor']} kW",
          f"ส้วม DFU {o['dfu']['soil']}, ท่อน้ำทิ้ง DFU {o['dfu']['waste']}; ท่อส้วม 100 มม. ลาด 1:10 ตามกฎกระทรวง", '', '| แนวท่อส้วม | ยาว (ม.) | ท้องท่อต้น | ท้องท่อที่ถัง | ลึกจากลาน |', '|---|---|---|---|---|']
    for r in o['soil']: L.append(f"| {r['run']} | {r['L']} | {r['inv_start']:+.2f} | {r['inv_tank']:+.2f} | {r['depth_below_site']} |")
    L += ['', f"ถังบำบัด {s['type']} {s['n']} x {s['each']:.0f} ลบ.ม. (ต้องการ ≥ {s['V_req']} ลบ.ม., น้ำเสีย {s['Q']} ลบ.ม./วัน) {s['effluent']}", '',
          '| หลังคา | พื้นที่ | Q (ล./วินาที) | ท่อลง 100 มม. | UR |', '|---|---|---|---|---|']
    for r in o['rain']: L.append(f"| {r['face']} | {r['A']} | {r['Q']} | {r['dp']} | {r['ur']} |")
    L += ['', f"ท่อระบายน้ำฝนรอบอาคาร {o['storm']['pipe']} UR {o['storm']['ur']}", '']
    open(os.path.join(proj.CD, 'calc', 'SN_calc.md'), 'w').write('\n'.join(L))

if __name__ == '__main__':
    o = run()
    print(o['fixture_check']); print(o['tank'], o['wsfu'], o['peak']); print(o['pump']); print(o['branches']); print(o['soil']); print(o['septic']); print(o['rain']); print(o['storm'])
