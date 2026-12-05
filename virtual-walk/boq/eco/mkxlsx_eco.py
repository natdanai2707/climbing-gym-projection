# Workbooks for the economy-plan BOQ (reads boq/eco/INTERNAL/boq_eco.json from boq_eco.py).
#   INTERNAL/ActiveSpace_BOQ_eco_cost.xlsx : S-2000 internal cost, price sources, 3-plan comparison, top-10, investors, stages
#   ActiveSpace_BOQ_eco_JV.xlsx            : JV quote only (unit rates x (1 + OH&P)), no cost columns, no internal codes
import json, os, re, collections
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
H = os.path.dirname(os.path.abspath(__file__)); INT = os.path.join(H, 'INTERNAL')
D = json.load(open(os.path.join(INT, 'boq_eco.json'))); P = D['plans']; STEPS = D['steps']; INV = D['investors']; TR = D['trades']
OHP, CONT, VAT = 0.10, 0.05, 0.07
BOLD = Font(bold=True); RED = Font(color='C00000'); HDR = PatternFill('solid', fgColor='DDE6F0'); CATF = PatternFill('solid', fgColor='F2F2F2')
NUM = '#,##0.00'; INT0 = '#,##0'; PLN = {'full': 'แบบเต็ม mz19', 'pre': 'eco ก่อน lean', 'eco': 'eco lean'}
DATE = '5 ธ.ค. 2569'
def widths(ws, w):
    for i, v in enumerate(w, 1): ws.column_dimensions[get_column_letter(i)].width = v
def hdr(ws):
    for c in ws[ws.max_row]: c.font = BOLD; c.fill = HDR
def tot(rows, f=lambda r: True): return sum(r['total'] for r in rows if f(r))
def clean(s):   # public text: no internal rate codes / prior-job references / cost basis
    s = s or ''
    if 'S-2000' in s or s.startswith('BOQ mz19') or 'ค่าเผื่อ' in s and 'Surf' in s:
        s = 'ราคาผู้รับเหมา' + (' [ASSUMED]' if 'ASSUMED' in s else '')
    s = re.sub(r'\b(HQ|L)-[A-Z0-9.\-]+', '', s); s = re.sub(r'\bHQ\b', '', s); s = re.sub(r'\bP\d{1,2}\b', '', s); s = re.sub(r'CB\[\d+\]', '', s)
    s = re.sub(r'ต้นทุน\S*|ขาย', '', s)
    return re.sub(r'\s{2,}', ' ', s).strip(' ·;')

E = P['eco']; byE = {r['id']: r for r in E}; byF = {r['id']: r for r in P['full']}; byP = {r['id']: r for r in P['pre']}
ids = []
for plan in ('full', 'pre', 'eco'):
    for r in P[plan]:
        if r['id'] not in ids: ids.append(r['id'])
ids.sort(key=lambda i: (i[:2], i))
def T(plan, i): r = {'full': byF, 'pre': byP, 'eco': byE}[plan].get(i); return r['total'] if r else 0.0

def build(path, internal):
    k = 1.0 if internal else 1 + OHP
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = 'BOQ eco'
    ws.append([f'Active Space Hat Yai · BOQ แผน eco (lean V12) · ' + ('ต้นทุนภายใน S-2000 + ราคาตลาด (ไม่รวม OH&P)' if internal else f'ราคาเสนอ JV (ราคาต่อหน่วยรวม OH&P {OHP:.0%})') + f' · ไม่รวม VAT · {DATE}'])
    ws['A1'].font = BOLD; ws.append(['สีแดง = [ASSUMED] / รอยืนยัน · รายการ "ตัด" แสดงไว้เทียบกับแบบเต็ม'])
    ws['A2'].font = RED
    H_ = ['ลำดับ', 'หมวด', 'รายการ', 'รายละเอียด', 'ปริมาณ', 'หน่วย', 'วัสดุ/หน่วย', 'ค่าแรง/หน่วย', 'จำนวนเงิน', 'ผู้ลงทุน', 'ขั้นตอน', 'สถานะ', 'เปลี่ยนจากแบบเต็ม', 'สเปคเดิม', 'แหล่งราคา', 'หมายเหตุ']
    ws.append(H_); hdr(ws)
    for t in sorted(TR):
        rr = [r for r in E if r['t'] == t]
        if not rr: continue
        ws.append([t, TR[t]]); rr0 = ws.max_row
        for j in range(1, len(H_) + 1): ws.cell(rr0, j).fill = CATF
        ws.cell(rr0, 1).font = BOLD; ws.cell(rr0, 2).font = BOLD; first = rr0 + 1
        for r in rr:
            n = ws.max_row + 1
            src = r.get('psrc') or ''
            ws.append([r['id'], TR[t], r['item'], r['spec'], r['qty'], r['unit'], round((r['mat'] or 0) * k, 2), round((r['lab'] or 0) * k, 2), f'=E{n}*(G{n}+H{n})',
                       r['investor'], r['step'], r['status'], r['chg'], r.get('old_spec', ''), src if internal else clean(src), r.get('note', '') if internal else clean(r.get('note', ''))])
            for j in (5, 7, 8, 9): ws.cell(n, j).number_format = NUM
            if r.get('assumed') or r['status'] != 'ตามที่ตกลง':
                for j in (7, 8, 12): ws.cell(n, j).font = RED
        ws.append(['', '', f'รวม {TR[t]}', '', '', '', '', '', f'=SUM(I{first}:I{ws.max_row})']); ws.cell(ws.max_row, 9).font = BOLD; ws.cell(ws.max_row, 9).number_format = NUM
        ws.cell(ws.max_row, 3).font = BOLD
    widths(ws, [7, 16, 46, 38, 10, 8, 11, 11, 14, 14, 7, 10, 10, 34, 40, 50]); ws.freeze_panes = 'E4'

    # ---- summary: 3 plans by trade
    s = wb.create_sheet('เทียบ 3 แผน')
    s.append(['เทียบ 3 แผน (' + ('ต้นทุน' if internal else 'ราคาเสนอ JV') + ' ไม่รวม VAT)']); s['A1'].font = BOLD
    s.append(['หมวด', PLN['full'], PLN['pre'], PLN['eco'], 'eco lean - แบบเต็ม', '%']); hdr(s)
    for t in sorted(TR):
        a, b, c = (tot(P[p], lambda r, t=t: r['t'] == t) * k for p in ('full', 'pre', 'eco'))
        if a or b or c: s.append([f'{t} {TR[t]}', a, b, c, c - a, (c - a) / a if a else None])
    a, b, c = (tot(P[p]) * k for p in ('full', 'pre', 'eco'))
    s.append(['รวมก่อน contingency และ VAT', a, b, c, c - a, (c - a) / a]); [setattr(x, 'font', BOLD) for x in s[s.max_row]]
    f = (1 + CONT) * (1 + VAT)
    s.append([f'รวม + contingency {CONT:.0%} + VAT {VAT:.0%}', a * f, b * f, c * f, (c - a) * f, (c - a) / a]); [setattr(x, 'font', BOLD) for x in s[s.max_row]]
    s.append(['บาท / ตร.ม. (1,100 ตร.ม.) รวม contingency + VAT', a * f / 1100, b * f / 1100, c * f / 1100, (c - a) * f / 1100, None])
    for row in s.iter_rows(min_row=3):
        for j in (1, 2, 3, 4): row[j].number_format = INT0
        row[5].number_format = '0.0%'
    s.append([]); s.append(['เหล็กโครงสร้าง', 'ตัน']); s[f'A{s.max_row}'].font = BOLD
    for p in ('full', 'pre', 'eco'):
        kgs = sum(r['qty'] for r in P[p] if r['id'].startswith('05.6') and r['unit'] == 'กก.')
        s.append([PLN[p], round(kgs / 1000, 2)])
    widths(s, [52, 16, 16, 16, 18, 8])

    # ---- top 10 savings (eco lean vs full)
    t10 = wb.create_sheet('Top-10 ประหยัด')
    t10.append(['10 รายการที่ประหยัดมากที่สุด: eco lean เทียบแบบเต็ม']); t10['A1'].font = BOLD
    t10.append(['ลำดับ', 'รายการ', PLN['full'], PLN['eco'], 'ประหยัด', 'เหตุผล']); hdr(t10)
    diff = []
    for i in ids:
        a, c = T('full', i), T('eco', i)
        if a - c > 0: r = byE.get(i) or byF.get(i) or byP.get(i); diff.append((a - c, i, r['item'], a, c, r.get('note', '') or r['chg']))
    for n, (d, i, it, a, c, why) in enumerate(sorted(diff, reverse=True)[:10], 1):
        t10.append([n, f'{i} {it}', a * k, c * k, d * k, why if internal else clean(why)])
        for j in (3, 4, 5): t10.cell(t10.max_row, j).number_format = INT0
    widths(t10, [6, 60, 16, 16, 16, 60])

    # ---- investors
    iv = wb.create_sheet('ผู้ลงทุน')
    iv.append(['แยกตามผู้ลงทุน (ไม่รวม VAT ก่อน contingency)']); iv['A1'].font = BOLD
    iv.append(['ผู้ลงทุน', PLN['full'], PLN['pre'], PLN['eco'], 'eco lean - แบบเต็ม', 'สัดส่วน eco lean']); hdr(iv)
    ce = tot(E)
    for code, name in INV.items():
        a, b, c = (tot(P[p], lambda r, code=code: r['inv'] == code) * k for p in ('full', 'pre', 'eco'))
        iv.append([name, a, b, c, c - a, c / k / ce])
        for j in (2, 3, 4, 5): iv.cell(iv.max_row, j).number_format = INT0
        iv.cell(iv.max_row, 6).number_format = '0.0%'
    iv.append(['หมายเหตุ', 'ไฟฟ้าส่วนเจ้าของที่ดินคิดเป็นค่าเผื่อ 15% ของงบเจ้าของที่ดิน (15.00) · ชั้น 2 bouldering นับเป็นงานอาคาร (เจ้าของที่ดิน) รอยืนยัน'])
    widths(iv, [22, 16, 16, 16, 18, 14])

    # ---- 20 construction stages
    sg = wb.create_sheet('งบตามขั้นตอน')
    sg.append(['งบตามขั้นตอนก่อสร้าง 20 ขั้น (eco lean)']); sg['A1'].font = BOLD
    sg.append(['ขั้น', 'ชื่อ', 'เจ้าของที่ดิน', 'บริษัทยิมผา', 'ผู้เช่า Edge', 'รวม', 'สะสม', '% สะสม']); hdr(sg)
    cum = 0.0
    for st in STEPS:
        n = st['n']; v = {c: tot(E, lambda r, c=c, n=n: r['inv'] == c and r['step'] == n) * k for c in INV}
        sm = sum(v.values()); cum += sm
        name = {8: 'ชั้นลอย co-working ชั้น 2 bouldering บันไดวน ราวกันตก', 13: 'โครงริบบิ้นหน้า + งานยิปซัมริบบิ้น'}.get(n, st['name'])
        sg.append([n, name, v['L'], v['G'], v['E'], sm, cum, cum / (ce * k)])
        for j in range(3, 8): sg.cell(sg.max_row, j).number_format = INT0
        sg.cell(sg.max_row, 8).number_format = '0.0%'
    widths(sg, [6, 52, 16, 16, 16, 16, 16, 10])

    # ---- changed items (old spec / new spec / cost difference)
    ch = wb.create_sheet('รายการที่เปลี่ยน')
    ch.append(['รายการที่เปลี่ยนจากแบบเต็ม: สเปคเดิม / สเปคใหม่ / ส่วนต่าง [รอยืนยัน]']); ch['A1'].font = BOLD
    ch.append(['ลำดับ', 'สถานะ', 'สเปคเดิม (แบบเต็ม)', 'สเปคใหม่ (eco lean)', PLN['full'], PLN['eco'], 'ส่วนต่าง', 'สถานะยืนยัน']); hdr(ch)
    for i in ids:
        a, c = T('full', i), T('eco', i); re_ = byE.get(i); rf = byF.get(i)
        if abs(a - c) < 1 and (not re_ or re_['chg'] in ('คงเดิม',)): continue
        old = f"{rf['item']} | {rf['spec']} | {rf['qty']} {rf['unit']}" if rf else '-'
        new = f"{re_['item']} | {re_['spec']} | {re_['qty']} {re_['unit']}" if re_ and re_['chg'] != 'ตัด' else 'ตัดออก'
        ch.append([i, re_['chg'] if re_ else 'ตัด', old, new, a * k, c * k, (c - a) * k, re_['status'] if re_ else 'รอยืนยัน'])
        for j in (5, 6, 7): ch.cell(ch.max_row, j).number_format = INT0
    widths(ch, [7, 8, 60, 60, 14, 14, 14, 12])

    if internal:
        sp = wb.create_sheet('ฐานราก')
        sp.append(['ฐานรากจากแรงปฏิกิริยา (structure/tools/fdn.py)']); sp['A1'].font = BOLD
        sp.append(['รายการ'] + [PLN[p] for p in ('full', 'pre', 'eco')]); hdr(sp)
        for key in ('n_main', 'piles_main', 'n_sec_piled', 'n_sec_pad', 'piles', 'cap_m3', 'ped_m3', 'form_m2', 'exc_m3', 'rebar_kg'):
            sp.append([key] + [D['fdn'][p][key] for p in ('full', 'pre', 'eco')])
        widths(sp, [20, 16, 16, 16])
    wb.save(path)

build(os.path.join(INT, 'ActiveSpace_BOQ_eco_cost.xlsx'), True)
build(os.path.join(H, 'ActiveSpace_BOQ_eco_JV.xlsx'), False)
a, b, c = (tot(P[p]) for p in ('full', 'pre', 'eco'))
print(f'full {a:,.0f} pre {b:,.0f} eco {c:,.0f} saving {a - c:,.0f} ({(a - c) / a:.1%})')
