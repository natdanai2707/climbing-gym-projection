"""Architectural sheets A-xxx."""
import sys; sys.dont_write_bytecode = True
import math
import numpy as np
import proj, draw_common as D
from sheetlib import Sheet, text_size, DRAW

def lv(z): return D.fmt_lv(z)

def legend_owner(s, x, y):
    s.text(x, y, 'ผู้รับผิดชอบงบ', 2.2, bold=True, kind='legend')
    for i, (k, v) in enumerate(D.OWN.items()): s.text(x, y - 4.0 - i * 3.6, f'{k} = {v}', 2.0, kind='legend')
    s.line((x, y - 4.0 - 3 * 3.6 - 0.8), (x + 10, y - 4.0 - 3 * 3.6 - 0.8), 'BYOWNER')
    s.text(x + 12, y - 4.0 - 3 * 3.6 - 1.6, 'เส้นประ = งานบริษัทยิม / ผู้เช่า (ไม่อยู่ในงานก่อสร้างนี้)', 2.0, kind='legend')

def a101(P):
    s = Sheet('A-101', 'ผังพื้นชั้นล่าง', 'A', '1:200')
    V = D.plan_view(s, 200, oy=250, x_top=-7.6)
    D.plan_base(s, V, 'ffl', P)
    D.tenant(s, V, P, 'ffl'); D.mezz_outline(s, V, P)
    D.grid_dims(s, V)
    # tenant labels
    b = P['tenant']['counter']['box']; q = V.P((b[0] - 0.4, (b[1] + b[3]) / 2))
    s.text(q[0], q[1], 'เคาน์เตอร์ (งานบริษัทยิม)', 2.0, ha='r', va='m', mask=True, kind='note')
    cw = P['tenant']['climbing_walls'][0]; q = V.P((cw['a'][0] - 0.4, (cw['a'][1] + cw['b'][1]) / 2))
    s.text(q[0], q[1] + 1.2, 'ผนังปีนผา CW1 (งานบริษัทยิม)', 2.0, ha='c', va='b', mask=True, kind='note')
    cw = P['tenant']['climbing_walls'][1]; q = V.P(((cw['a'][0] + cw['b'][0]) / 2 - 1.5, cw['a'][1] + 0.3))
    s.text(q[0], q[1], 'CW2 (งานบริษัทยิม)', 2.0, ha='c', va='m', mask=True, kind='note')
    # levels
    for p, z, left in (((-3.0, 70.0), 1.0, False), ((-5.2, 70.0), 0.2, False), ((3.0, 82.0), 1.0, False), ((5.0, 110.0), 1.0, False), ((14.0, 103.0), 1.0 - 0.02, False)):
        D.level_mark(s, V.P(p), ('FFL ' if z >= 0.9 else 'ลาน ') + lv(z), left=left)
    # section marks
    s.section_mark(V.P((-7.3, 80.0)), V.P((18.0, 80.0)), '1', 'A-301')
    s.section_mark(V.P((-7.3, 100.0)), V.P((18.0, 100.0)), '2', 'A-302')
    s.section_mark(V.P((3.0, 66.3)), V.P((3.0, 118.9)), '3', 'A-303')
    # callouts
    s.callout(V.P((13.5, 86.0)), 'A', 'A-401'); s.callout(V.P((11.0, 106.0)), 'B', 'A-402')
    s.callout(V.P((-0.5, 78.4)), 'C', 'A-501'); s.callout(V.P((-6.2, 106.0)), 'D', 'A-502')
    D.elev_marks(s, V)
    D.x_chain(s, V, 118.2, [-4.99, -4.00, -1.97, 6.26, 8.56, 10.66, 16.81, 17.01], off=10.0, chain='xA101')
    s.view_title(26, 104, 'ผังพื้นชั้นล่าง', '1:200', num='1')
    s.north(330, 100, ang=-90)
    s.scale_bar(26, 92, 200)
    legend_owner(s, 26, 80)
    notes = ['หมายเหตุ', '1. มิติเป็นเมตร ระดับอ้างอิงถนนหน้าโครงการ ±0.00 (ดู G-002)', '2. ผนัง ประตู ห้อง ดูตาราง A-701 / A-702',
             '3. ห้องน้ำขยาย ดู A-401, A-402 บันได/ทางลาด ดู A-501, A-502', '4. เส้นประบาง = ขอบชั้นลอย/ลาน bouldering ด้านบน',
             '5. ห้องส้วมหญิงส่วนต่อ R11 และย้ายห้องเก็บของ Edge = แก้จากดีไซน์ F2 (ASSUMPTIONS)']
    for i, n in enumerate(notes): s.text(150, 104 - i * 4.6, n, 2.2 if i == 0 else 2.0, bold=i == 0, kind='note')
    s.ref('G-002'); s.ref('A-701'); s.ref('A-702')
    return s

def plan():
    return [('A-101', 'ผังพื้นชั้นล่าง', a101)]
