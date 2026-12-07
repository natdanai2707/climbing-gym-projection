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
# step risers (7 Dec 2026, Surf: the edge (+3.6) and central (+4.2) parts did not connect): at y 95.5 each edge member of the
# upper part is welded to the one of the lower part by a vertical RHS (same section, rigid corners) -> one continuous kinked
# edge beam grid bracket 92.95 -> grid 5 (4.5 m < the 6.9 m span checked for RIB_E); the trimmers close the riser box
for fx, side in ((xw, 'outer'), (xe, 'inner')):
    x_ = fx(95.5) + (0.025 if side == 'outer' else -0.025)
    mem('B', 'RIB', 'RIB-S', 3, [x_, 95.5, 3.6 - RIB_BOARD - dE_ / 2], [x_, 95.5, 4.2 - RIB_BOARD - dE_ / 2], S_RIB_E,
        f'ribbon step riser {side} y95.50', note='full-penetration welded to the upper and lower edge members (rigid corners)', web=[0, 1, 0])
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

ECO_MEZZ = r'''
# eco co-working mezz +4.2 (Surf 6 Dec 2026: columns inside the ground-floor walls, shortest spans, least steel).
# E-W beams on 4 lines: grid 4, the WC/locker wall y 91.67, the shower wall y 94.85, grid 5. SHS columns stand inside the
# 100 mm walls (x 8.56 / 10.66 full-length partitions, WC walls). N-S joists framed between the lines (span <= 3.22 m),
# top flush with the beams (joists x 12.57 / 14.49 on the 5.6 m beams). West edge open to the lobby: the beam lines cantilever 2.29 m past the x 8.56 wall.
# West edge joist x 6.27 (7 Dec 2026): the model/eco mezz slab runs to x 6.22, so the edge joist carries the slab edge (was x 6.81, 0.5 m short).
CMW = 6.27
S_CM_J = G('CM_J', H(200, 100, 5.5, 8)); S_CM_E = G('CM_E', H(150, 75, 5, 7)); S_CM_N = G('CM_N', H(300, 150, 6.5, 9))
S_CM_K = G('CM_K', H(250, 125, 6, 9)); S_CM_K1 = G('CM_K1', H(250, 125, 6, 9)); S_CM_CS = G('CM_CS', SHS(100, 4.5))
# columns only in the x 8.56 / 10.66 full-length partitions (where the lines cross them) + the east end x 16.30 of the
# WC wall y 91.67 and the shower wall y 94.85 (Surf rates 6 Dec 2026: cost study 4 / 10 / 16 columns incl. piles ->
# 10 columns cheapest; the x 12.57 / 14.49 columns cost a pile each, more than the deeper 5.6 m beam). Grid 4 and grid 5
# span x 10.66 -> column B.
CM_LINES = [(GY[3], [8.56, 10.66], 'grid 4'), (91.67, [8.56, 10.66, 16.30], 'y91.67'),
            (94.85, [8.56, 10.66, 16.30], 'y94.85'), (GY[4], [8.56, 10.66], 'grid 5')]
CM_JX = [CMW, 8.56, 10.66, 12.57, 14.49, 16.30]   # east joist clear of the column B flange (fin plate)
def _cm_sec(lab, xa=99):   # cantilever + first back span (x < 10): CM_K on the lines that carry the bridge ends, CM_K1 on the others
    if xa < 10.0: return S_CM_K if lab in ('y94.85', 'grid 5') else S_CM_K1
    return S_CM_N if lab == 'grid 5' else S_CM_E
for y_, cols, lab in CM_LINES:
    if lab.startswith('grid'):
        fr = 'STEP' if lab == 'grid 4' else 'LO_MEZZ'
        xend = xcol(FSEC[fr][0], 'B') - SEC[FSEC[fr][0]]['h'] / 2000
    else:
        xend = 16.30 + SEC[S_CM_J]['b'] / 2000 + 0.005
    pts = [CMW - SEC[S_CM_J]['b'] / 2000] + cols + ([xend] if xend - cols[-1] > 0.05 else [])
    for xa, xb in zip(pts[:-1], pts[1:]):
        sb = _cm_sec(lab, xa); dE = SEC[sb]['h'] / 1000
        nt = 'cantilever 2.29 m past the x 8.56 wall column, continuous over the cap' if xa < CMW else \
             ('end plate to the deeper beam end over the x 10.66 column cap' if abs(xa - 10.66) < 0.01 and _cm_sec(lab, 9.0) != sb else None) or \
             ('end plate to column B inner flange' if xb > 16.42 and lab.startswith('grid') else 'continuous over the column caps')
        kind = ' cantilever' if xa < 10.0 else ''
        mem('B', 'CM', f'CM-{lab}', 4, [xa, y_, tc - dE / 2], [xb, y_, tc - dE / 2], sb, f'mezz beam {lab}{kind}', note=nt)
    for i, x in enumerate(cols):
        j = pts.index(x); dE = max(SEC[_cm_sec(lab, pts[j - 1])]['h'], SEC[_cm_sec(lab, x)]['h'] if j + 1 < len(pts) else 0) / 1000   # cap under the deeper beam
        mem('C', 'CM', f'CM-{lab}', 4, [x, y_, FFL], [x, y_, tc - dE - 0.012], S_CM_CS, f'mezz column in wall {lab} x{x:.2f}', web=[1, 0, 0],
            note='mezz column inside the 100 mm wall; base plate on a single-pile cap; cap plate under the beam')
for (ya, _, la), (yb, _, lb) in zip(CM_LINES[:-1], CM_LINES[1:]):
    dJ = SEC[S_CM_J]['h'] / 1000
    for x in CM_JX:
        ha = SEC[_cm_sec(la, x - 0.01)]['b'] / 2000 + 0.01; hb = SEC[_cm_sec(lb, x - 0.01)]['b'] / 2000 + 0.01
        mem('J', 'CM', 'CM', 4, [x, ya + ha, tc - dJ / 2], [x, yb - hb, tc - dJ / 2], S_CM_J, f'mezz joist x{x:.2f} {la} -> {lb}',
            note='fin plates to the beam webs, top flush', web=[0, 0, 1])
'''

ECO_BRIDGE = r'''
# eco: walkway +4.2 from the old spiral head (x ~2.0) to the mezz edge (x 6.27), y 95.55-97.45. West end on the spiral
# centre column (south) and one post (north). No front L2 to bear on.
dBr = SEC[S_BR_B]['h'] / 1000
XW0 = 2.10
mem('B', 'BR', 'BR', 4, [XW0, GY[4], tc - dBr / 2], [CMW, GY[4], tc - dBr / 2], S_BR_B, 'bridge north beam (grid 5)', note='on the mezz grid 5 beam cantilever tip')
mem('B', 'BR', 'BR', 4, [XW0, 95.55, tc - dBr / 2], [CMW, 95.55, tc - dBr / 2], S_BR_B, 'bridge south beam (y 95.55)', note='west end on the spiral centre column cap')
mem('B', 'BR', 'BR', 4, [XW0, 95.55, tc - dBr / 2], [XW0, GY[4], tc - dBr / 2], S_BR_B, 'bridge west end beam (x 2.10)')
mem('C', 'BR', 'BR', 4, [XW0, GY[4], FFL], [XW0, GY[4], tc - dBr - 0.016], S_STP, 'bridge NW post', web=[1, 0, 0])
for x in (3.6, 5.2):
    mem('J', 'BR', 'BR', 4, [x, 95.6, tc - SEC[S_BR_J]['h'] / 2000], [x, GY[4] - 0.05, tc - SEC[S_BR_J]['h'] / 2000], S_BR_J, 'bridge joist')
# guards stand on the beam tops: walkway south edge full length, mezz west edge (open to the ground floor) to the corner,
# mezz south edge on the grid 4 beam (open to the ground floor, 7 Dec 2026), walkway west end beside the SP2 arrival
guard_run('HR-BR', [XW0 + 0.05, 95.55], [CMW, 95.55], tc, CM_TOP + 1.1 - tc, 'walkway guard south')
guard_run('HR-CM', [CMW, GY[3]], [16.55, GY[3]], tc, CM_TOP + 1.1 - tc, 'mezz guard south (grid 4)')
guard_run('HR-CM', [CMW, GY[3]], [CMW, 95.55], tc, CM_TOP + 1.1 - tc, 'mezz guard west', skip=(0, -1))
guard_run('HR-BR', [XW0, 95.65], [XW0, 96.35], tc, CM_TOP + 1.1 - tc, 'walkway guard west end', skip=(0,))
# roof of the WC block north of grid 5 (existing concrete slab top +4.08, finish +4.2, open to the mezz): guards on the slab
guard_run('HR-CM', [10.70, 97.70], [10.70, 101.95], 4.08, CM_TOP + 1.1 - 4.08, 'WC roof guard west')
guard_run('HR-CM', [10.70, 101.95], [14.81, 101.95], 4.08, CM_TOP + 1.1 - 4.08, 'WC roof guard north', skip=(0,))
'''

ECO_STAIRS = r'''
def spiral(tag, cx, cy, r, z0, z1, a0, sweep, n, ctop, note):
    # n risers, n - 1 treads: the last riser lands on the floor (no tread at floor level). Tread = PL6 chequer folded,
    # seated on the arm top: arm top = tread level - 6 mm (Surf 6 Dec 2026: the arms stood above the mezz floor).
    mem('SC', 'STAIR', tag, 5, [cx, cy, FFL], [cx, cy, ctop], S_SPC, f'spiral centre column {tag}', web=[1, 0, 0], note=note)
    d_ = sweep / n; dA = SEC[S_SPA]['h'] / 1000; rise = (z1 - z0) / n; tops = []
    for i in range(n - 1):
        a = a0 + (i + 0.5) * d_; zs = z0 + (i + 1) * rise; z = zs - 0.006 - dA / 2
        mem('TR', 'STAIR', tag, 5, [cx + 0.11 * math.cos(a), cy + 0.11 * math.sin(a), z], [cx + r * math.cos(a), cy + r * math.sin(a), z], S_SPA,
            f'spiral tread arm {tag} {i+1}', note='RHS arm welded to the column, folded PL6 chequer tread on top', web=[0, 0, 1])
        # baluster on the arm tip, rail 0.90 above the tread nosing line
        p = (cx + (r - 0.05) * math.cos(a), cy + (r - 0.05) * math.sin(a)); zt = zs - 0.006
        mem('HP', 'MISC', f'HR-{tag}', 6, [p[0], p[1], zt], [p[0], p[1], zt + 0.90], S_POST, f'spiral baluster {tag} {i+1}', web=[1, 0, 0],
            note='welded to the tread arm tip; rail continuous over the balusters')
        tops.append((p[0], p[1], zt + 0.90))
    for p, q in zip(tops[:-1], tops[1:]):
        mem('HR', 'MISC', f'HR-{tag}', 6, p, q, S_RAIL, f'spiral helical rail {tag}')
# SP1: climbing-zone spiral (model/eco: centre -0.5/75.5, R 1.3, +1.0 -> +6.3 L2 bouldering, ~560 deg ccw, 26 treads)
spiral('SP1', -0.50, 75.50, 1.30, FFL, 6.3, math.radians(75), math.radians(560), 26, 6.18, 'head tied to the deck girder; top carries the head landing; base plate on slab')
# SP1 head tie: column -> deck north girder web (girder centreline level), props the column top
S_SPT = G('SP_TIE', SHS(100, 4.5)); zt_ = tb - dG / 2
mem('ST', 'STAIR', 'SP1', 5, [-0.50, 75.50 - SEC[S_SPC]['h'] / 2000 - 0.005, zt_], [-0.50, BDN + SEC[S_BD_G]['tw'] / 2000 + 0.01, zt_], S_SPT,
    'spiral head tie SP1 (column -> deck girder)', note='end plate to the girder web stiffener; fin plate welded to the column')
# SP1 head landing (model/eco plate x -0.58..0.63, y 74.15..75.5, +6.3, 7 Dec 2026): SHS bearers top +6.18 under the landing plate.
# A: chord edge, cantilever from the column top (guard on it); B: column -> deck girder; C: east edge, deck girder -> tip of A.
S_SPL = G('SP_LND', SHS(100, 4.5)); dL_ = SEC[S_SPL]['h'] / 1000; zl_ = 6.18 - dL_ / 2; rc_ = SEC[S_SPC]['h'] / 2000 + 0.005
yg_ = BDN + SEC[S_BD_G]['b'] / 2000 + 0.005; uA = np.array([1.10, -0.62]) / np.hypot(1.10, -0.62); LTIP = (0.58, 74.88)
mem('LN', 'STAIR', 'SP1', 5, [-0.50 + uA[0] * rc_, 75.50 + uA[1] * rc_, zl_], [LTIP[0], LTIP[1], zl_], S_SPL, 'spiral head landing SP1 edge bearer A (cantilever)',
    note='welded to the column top (cap plate PL12), guard posts on top', web=[0, 0, 1])
mem('LN', 'STAIR', 'SP1', 5, [-0.50, 75.50 - rc_, zl_], [-0.50, yg_, zl_], S_SPL, 'spiral head landing SP1 bearer B (column -> deck girder)',
    note='end plate to a PL12 bracket welded to the girder flange tip + web stiffener', web=[0, 0, 1])
mem('LN', 'STAIR', 'SP1', 5, [LTIP[0], yg_, zl_], [LTIP[0], LTIP[1] - dL_ / 2, zl_], S_SPL, 'spiral head landing SP1 bearer C (deck girder -> A tip)',
    note='end plate to a PL12 bracket on the girder; fin plate to bearer A', web=[0, 0, 1])
# landing guards (0.84, same rail line +7.14 as the deck): east edge on C (first post on the deck girder), chord edge on A
guard_run('HR-SP1', [LTIP[0], BDN], [LTIP[0], 74.86], 6.18, BD_TOP + 0.84 - 6.18, 'spiral head landing guard east (0.84)', skip=(0,))
guard_run('HR-SP1', [LTIP[0], 74.86], [-0.50 + uA[0] * rc_, 75.50 + uA[1] * rc_], 6.18, BD_TOP + 0.84 - 6.18, 'spiral head landing guard chord (0.84)', skip=(0,))
# SP2: co-working spiral (model/eco: centre 2.0/95.6, R 1.9, +1.0 -> +4.2, 180 deg cw from south through west, 16 treads)
spiral('SP2', 2.00, 95.60, 1.90, FFL, 4.2, math.radians(-90), -math.radians(180), 16, 4.2 - 0.016 - SEC[S_BR_B]['h'] / 1000,
       'column cap carries the bridge south beam')
'''
