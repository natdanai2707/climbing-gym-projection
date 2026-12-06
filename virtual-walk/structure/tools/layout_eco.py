# Economy plan (PLAN=eco) members, exec'd inside layout.py (shares its namespace: mem, SEC, G, GY, xe, ...).
# Part 1 runs at section 4 (in place of the front L2): the front ribbon as a light steel frame under 12 mm painted gypsum.
# ECO_BRIDGE / ECO_STAIRS run at sections 6 / 7.
#
# Ribbon (model/eco, design/tools/ribbon_eco.py): zig-zag plan = PLAN (x_west, x_east), top of board by y = RIB_TOP,
# board 12 mm, frame depth 150, joists 50x100 @ 1.2. Not a floor: dead load + maintenance only (no access, see basis).
# Supports (eco, lean): one post per grid on the glass line side + a bracket from the main column A on the grid.
RIB_TOP = [(66.10, 3.4), (74.88, 3.4), (80.88, 3.8), (82.38, 3.8), (88.38, 4.2), (95.50, 4.2), (95.501, 3.6), (97.60, 3.6),
           (103.60, 3.2), (105.10, 3.2), (111.10, 2.8), (119.10, 2.8)]
RIB_Y0, RIB_Y1 = 66.10, 119.10
RIB_BOARD, RIB_D = 0.012, 0.150
xw = lambda y: float(np.interp(y, [p[0] for p in PLAN], [p[1] for p in PLAN]))
rtop = lambda y: float(np.interp(y, [p[0] for p in RIB_TOP], [p[1] for p in RIB_TOP]))
S_RIB_E = G('RIB_E', RHS(150, 50, 3.2))      # max depth 150 = ribbon edge      # perimeter edge member (exposed face 150)
S_RIB_J = G('RIB_J', RHS(100, 50, 2.3))      # cross joist 50x100 @ 1.2
S_RIB_X = G('RIB_X', RHS(150, 50, 3.2))      # grid bracket column A -> post -> inner edge
S_RIB_P = G('RIB_P', SHS(100, 3.2))          # post on the glass line
RIB_BASE = {92.95: 1.0, 67.75: 0.2, 74.65: 0.2, 81.55: 1.0, 88.45: 1.1, 97.45: 1.0, 104.05: 1.0, 110.65: 0.0, 117.25: 0.0}
dE_ = SEC[S_RIB_E]['h'] / 1000; dJ_ = SEC[S_RIB_J]['h'] / 1000; dX_ = SEC[S_RIB_X]['h'] / 1000
zc = lambda y, d: rtop(y) - RIB_BOARD - d / 2          # member centreline under the board
# edge members (outer + inner), split at the zig-zag vertices, the 95.5 step and the grids
cuts = sorted(set([round(p[0], 3) for p in PLAN] + [95.50, 92.95] + [round(g, 3) for g in GY]))
cuts = [c for c in cuts if RIB_Y0 <= c <= RIB_Y1]
for ya, yb in zip(cuts[:-1], cuts[1:]):
    yb_ = yb - (0.002 if abs(yb - 95.50) < 1e-6 else 0)                 # step: lower level starts at 95.501
    for fx, side in ((xw, 'outer'), (xe, 'inner')):
        mem('B', 'RIB', f'RIB-{side[0].upper()}', 3, [fx(ya) + (0.025 if side == 'outer' else -0.025), ya, zc(ya + 1e-3, dE_)],
            [fx(yb_) + (0.025 if side == 'outer' else -0.025), yb_, zc(yb_ - 1e-3, dE_)], S_RIB_E, f'ribbon {side} edge y{ya:.2f}-{yb:.2f}', web=[0, 0, 1])
# step trimmer at y 95.5 (top 4.2 -> 3.6)
for z_ in (4.2, 3.6):
    mem('B', 'RIB', 'RIB-S', 3, [xw(95.5) + 0.05, 95.5, z_ - RIB_BOARD - dE_ / 2], [xe(95.5) - 0.05, 95.5, z_ - RIB_BOARD - dE_ / 2], S_RIB_E,
        f'ribbon step trimmer +{z_}')
# no steel joists: the ribbon box (top, sides, underside) is gypsum on a light-gauge ceiling frame between the edge beams
# (Surf 5 Dec 2026: "ทำเป็นงานยิปซัมให้หมด คิดแค่น้ำหนักตัวเองเหมือนงานฝ้า") -> priced in the BOQ as ceiling work, not steel
# grid supports: post (glass-line side, inside the ribbon) + bracket from column A face over the post to the inner edge
RIB_POSTS = []
for g in GY + [92.95]:                                                          # 92.95: mid post of the 9.0 m entrance bay
    xin = xe(g); xp = -2.10 if xin < -1.5 else -1.85                         # -2.10: outside the glass (-1.97); -1.85: inside
    zb = zc(g, dX_)
    xa_face = XFACE_A + SEC[FSEC[FG[y_name(g)]][0]]['h'] / 1000 + 0.005 if g in GY else xw(g) + 0.05   # actual column A at this grid
    mem('B', 'RIB', f'RIB-{y_name(g)}', 3, [xa_face, g, zb], [xin - 0.05, g, zb], S_RIB_X, f'ribbon grid bracket {y_name(g)}',
        note='end plate to column A inner flange; continuous over the post; edge members seated on top' if g in GY else 'cross beam on the mid post', web=[0, 1, 0])
    mem('C', 'RIB', f'RIB-{y_name(g)}', 3, [xp, g, RIB_BASE[g]], [xp, g, zb - dX_ / 2], S_RIB_P, f'ribbon post {y_name(g)}', web=[1, 0, 0],
        note='base plate + 4 anchors on the slab / footing')
    RIB_POSTS.append((xp, g))

ECO_BRIDGE = r'''
# eco: walkway +4.2 from the old spiral head (x ~2.0) to the mezz edge (x 6.76), y 95.55-97.45. West end on the spiral
# centre column (south) and one post (north). No front L2 to bear on.
dBr = SEC[S_BR_B]['h'] / 1000
XW0 = 2.10
mem('B', 'BR', 'BR', 4, [XW0, GY[4], tc - dBr / 2], [CMW, GY[4], tc - dBr / 2], S_BR_B, 'bridge north beam (grid 5)', note='on mezz primary beam cantilever tip')
mem('B', 'BR', 'BR', 4, [XW0, 95.55, tc - dBr / 2], [CMW, 95.55, tc - dBr / 2], S_BR_B, 'bridge south beam (y 95.55)', note='west end on the spiral centre column cap')
mem('B', 'BR', 'BR', 4, [XW0, 95.55, tc - dBr / 2], [XW0, GY[4], tc - dBr / 2], S_BR_B, 'bridge west end beam (x 2.10)')
mem('C', 'BR', 'BR', 4, [XW0, GY[4], FFL], [XW0, GY[4], tc - dBr - 0.016], S_STP, 'bridge NW post', web=[1, 0, 0])
for x in (3.6, 5.2):
    mem('J', 'BR', 'BR', 4, [x, 95.6, tc - SEC[S_BR_J]['h'] / 2000], [x, GY[4] - 0.05, tc - SEC[S_BR_J]['h'] / 2000], S_BR_J, 'bridge joist')
# guards stand on the beam tops: walkway south edge full length, mezz west edge (open to the ground floor) to the corner
guard_run('HR-BR', [XW0 + 0.05, 95.55], [CMW, 95.55], tc, CM_TOP + 1.1 - tc, 'walkway guard south')
guard_run('HR-CM', [CMW, GY[3] + 0.15], [CMW, 95.55], tc, CM_TOP + 1.1 - tc, 'mezz guard west', skip=(-1,))
'''

ECO_STAIRS = r'''
def spiral(tag, cx, cy, r, z0, z1, a0, sweep, n, ctop, note):
    mem('SC', 'STAIR', tag, 5, [cx, cy, FFL], [cx, cy, ctop], S_SPC, f'spiral centre column {tag}', web=[1, 0, 0], note=note)
    d_ = sweep / n
    for i in range(n):
        a = a0 + (i + 0.5) * d_; z = z0 + (i + 1) * (z1 - z0) / n - 0.03
        mem('TR', 'STAIR', tag, 5, [cx + 0.11 * math.cos(a), cy + 0.11 * math.sin(a), z], [cx + r * math.cos(a), cy + r * math.sin(a), z], S_SPA,
            f'spiral tread arm {tag} {i+1}', note='folded PL tread on arm')
    # balusters on every tread tip (arm top, r - 0.05), top rail through the baluster heads 0.90 above the tread (rail span = one tread)
    dA = SEC[S_SPA]['h'] / 1000; tops = []
    for i in range(n):
        a = a0 + (i + 0.5) * d_; zt = z0 + (i + 1) * (z1 - z0) / n - 0.03 + dA / 2
        p = (cx + (r - 0.05) * math.cos(a), cy + (r - 0.05) * math.sin(a))
        mem('HP', 'MISC', f'HR-{tag}', 6, [p[0], p[1], zt], [p[0], p[1], zt + 0.90], S_POST, f'spiral baluster {tag} {i+1}', web=[1, 0, 0],
            note='welded to the tread arm tip; rail continuous over the balusters')
        tops.append((p[0], p[1], zt + 0.90))
    for p, q in zip(tops[:-1], tops[1:]):
        mem('HR', 'MISC', f'HR-{tag}', 6, p, q, S_RAIL, f'spiral helical rail {tag}')
# SP1: climbing-zone spiral (model/eco: centre -0.5/75.5, R 1.3, +1.0 -> +6.3 L2 bouldering, ~560 deg ccw, 26 treads)
spiral('SP1', -0.50, 75.50, 1.30, FFL, 6.3, math.radians(75), math.radians(560), 26, 6.35, 'head tied to the deck girder; base plate on slab')
# SP1 head tie: column -> deck north girder web (girder centreline level), props the column top
S_SPT = G('SP_TIE', SHS(100, 4.5)); zt_ = tb - dG / 2
mem('ST', 'STAIR', 'SP1', 5, [-0.50, 75.50 - SEC[S_SPC]['h'] / 2000 - 0.005, zt_], [-0.50, BDN + SEC[S_BD_G]['tw'] / 2000 + 0.01, zt_], S_SPT,
    'spiral head tie SP1 (column -> deck girder)', note='end plate to the girder web stiffener; fin plate welded to the column')
# SP2: co-working spiral (model/eco: centre 2.0/95.6, R 1.9, +1.0 -> +4.2, 180 deg cw from south through west, 16 treads)
spiral('SP2', 2.00, 95.60, 1.90, FFL, 4.2, math.radians(-90), -math.radians(180), 16, 4.2 - 0.016 - SEC[S_BR_B]['h'] / 1000,
       'column cap carries the bridge south beam')
'''
