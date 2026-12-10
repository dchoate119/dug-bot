"""
Dug robot - parametric mechanical model (CadQuery)
Units: mm. Axes: +X forward, +Y left, +Z up. Ground is Z=0.

Edit the PARAMETERS section, then run:
    python dug.py
Outputs:
    out/laser/*.dxf   - 3 mm plywood parts for the laser cutter
    out/print/*.stl   - PLA parts for the Prusa (orient/split in PrusaSlicer)
    out/viewer_data.json - meshes for the 3D viewer page

Values marked  # VERIFY  are placeholders until measured.
"""
import json, base64, os
import cadquery as cq

# =====================================================================
# PARAMETERS
# =====================================================================
PLY = 3.0                      # plywood thickness

# --- Wheels + TT gear motors -----------------------------------------
WHEEL_D, WHEEL_W = 66.0, 25.0  # measured; press fit on motor shaft
WHEEL_GAP = 1.0                # gap between motor face and wheel
# TT gear motor, measured from Gear_Motor.STEP
TT_T = 18.9                    # thickness along shaft
TT_H = 22.5                    # height (mounted vertical)
TT_FRONT = 11.4                # gearbox front end ahead of shaft
TT_BACK = 54.3                 # motor can end behind shaft
TT_SHAFT_STICKOUT = 10.1
TT_HOLE_BACK = 21.5            # rear hole pair: behind shaft ...
TT_HOLE_DZ = 8.8               # ... at +/- this above/below shaft
TT_HOLE_FRONT = 13.9           # front tab hole, ahead of shaft at shaft height
TT_HOLE_D = 2.6                # holes in motor (M2.5, or M3 if it passes)
MOTOR_STEP = "ref/gear_motor.step"
AXLE_X = 55.0                  # drive axle position (head pivot sits over it)

# --- Lower deck (laser) ----------------------------------------------
LD_L, LD_W, LD_R = 220.0, 150.0, 15.0
LD_X0 = 0.0                    # deck centre X

# --- Upper deck (laser) ----------------------------------------------
STANDOFF_H = 40.0              # printed column height between decks
COL_D = 10.0                   # column diameter
UD_L, UD_W, UD_R = 180.0, 130.0, 12.0
UD_X0 = -5.0
STANDOFF_XY = [(-87, 57), (-87, -57), (79, 54), (79, -54)]   # placed to clear motors, latch and trays

# --- Rear caster -----------------------------------------------------
CASTER_X = -90.0
CASTER_H = 32.0                # VERIFY caster height (top of its base to floor)
CASTER_PLATE = (24.0, 30.0)    # VERIFY base size
CASTER_HOLE_SPACING = 16.0     # two M3 holes, measured

# --- Electronics (placeholder blocks, L x W x H) ---------------------
# Lower-deck parts: (length along X, width along Y, height), centre (x, y)
UNOQ_BATT = (101.6, 28.6, 25.4)      # 4 x 1.125 x 1 in, lying flat
UNOQ_BATT_XY = (-35.0, -35.0)
MOTOR_PACK = (48.5, 63.0, 12.7)      # measured
MOTOR_PACK_XY = (65.0, 0.0)          # just ahead of the drive axle
ADAPTER = (120.0, 28.0, 16.0)        # UNO Q / camera power adapter, measured
ADAPTER_XY = (-30.0, 25.0)
ADAPTER_WIRE_END = -1               # wire end faces the rear (-X)
# Motor pack + UNO Q battery: trays (walls all round, screw tab off each end)
TRAY_WALL, TRAY_FLOOR, TRAY_CLEAR = 2.0, 1.6, 0.5
TRAY_WALL_H = {"Motor pack": 9.0, "UNO Q battery": 12.0}
PACK_GAP_W, PACK_GAP_FROM_EDGE = 5.0, 7.0   # wire opening in the left short wall, measured from its rear end
# Adapter: your latch over the top + a 3 mm L piece on the rear-outer corner
LATCH = dict(len=53.34, width=12.7, hole_span=45.72, inner=28.58, foot_t=3.0, top_z=19.05, top_t=3.17, leg_t=4.76)
LATCH_FROM_FRONT = 12.7          # 0.5 in from the adapter's wire end
LPIECE_T, LPIECE_H, LPIECE_SIDE_LEG = 3.0, 10.0, 28.0
# --- Upper deck ----------------------------------------------------------
# Arduino UNO Q, measured from unoq.stl (STL frame: board centre (0, -15.33), PCB bottom z=8.5, USB-C at -X edge)
UNOQ_STL = "ref/unoq.stl"
UNOQ = (68.58, 53.34, 1.5)
UNOQ_STL_CENTER = (0.0, -15.33)
UNOQ_STL_PCB_Z = 8.5
UNOQ_HOLES_STL = [(31.74, -34.38), (31.74, -6.44), (-20.33, -39.46), (-19.06, 8.80)]
UNOQ_SPACER = 5.0                    # no spacer: board rests on its own under-board connectors (5 mm)
UNOQ_XY = (-95 + 2 + UNOQ[0] / 2, 0.0)   # USB-C edge 2 mm in from the deck's rear edge
DRIVER = (43.0, 35.0, 14.0)          # Cytron Maker Drive
DRIVER_HOLES = (38.1, 30.16)         # measured: 1.5 in x 1-3/16 in centres
DRIVER_XY = (45.0, 42.5)             # front-left, beside the servo tower
DRIVER_SPACER = 0.0                  # mounted straight to the deck
MPU = (21.0, 16.0, 1.6)              # GY-521 breakout (approx.)
MPU_XY = (AXLE_X, -45.0)             # front-right, on the drive axle line
MPU_HOLE_SPAN = 14.8                 # measured, centre to centre (along the board's long side)

# --- MG995 servo (head pan) ------------------------------------------
SV_L, SV_W, SV_H = 40.7, 19.7, 42.9  # body
SV_TAB_L, SV_TAB_T = 54.5, 2.5       # mounting tab span / thickness
SV_TAB_Z = 27.5                      # tab underside height from servo bottom
SV_SHAFT_FROM_END = 10.2             # shaft axis from front end of body
SV_HOLE_SPAN = (49.5, 10.0)          # tab hole spacing (x, y)

# --- Webcam (placeholder) --------------------------------------------
CAM = (19.0, 68.3, 25.4)       # depth(x) .75in, width(y) 2-11/16in, height(z) 1in
CAM_RISER = 32.0               # stand height: the clip's leg hangs 1.1 in below the camera (+2 for the groove)
CAM_LIP_T = 6.0                # lip the webcam clip hooks over (VERIFY clip opening)

# --- Body shell (print, split front/rear) ----------------------------
SH_L, SH_W = 240.0, 230.0
SH_Z0, SH_Z1 = 30.0, 125.0     # bottom edge / top of back
SH_WALL = 2.4
SH_R_SIDE, SH_R_TOP = 55.0, 30.0
ARCH_R = 41.0                  # wheel-arch radius
NECK_R = 42.0                  # hole in back for servo
MAGNET_D, MAGNET_T = 10.2, 3.2 # 10x3 mm disc magnets

# --- Head ------------------------------------------------------------
HEAD_PLATE_D, HEAD_PLATE_T = 70.0, 5.0
# MG995 cross horn (stock plastic): typical sizes; screws go through radial slots so exact hole spots don't matter
HORN_SPAN, HORN_ARM_W, HORN_ARM_T, HORN_TOP = 40.0, 7.0, 2.0, 4.0   # tip-to-tip, arm width, arm thickness, horn top above servo
HORN_POCKET = 2.0              # cross-shaped pocket under the plate the horn nests into
HORN_SLOT = (7.0, 19.0, 2.4)   # radial slot from r=7 to r=19, 2.4 wide (servo's own small horn screws)
# Webcam clip, measured: front lip + base under camera + hinged back leg (clamps like a monitor)
CLIP_GAP = 24.1                # 0.95 in: inside of front lip to inside of leg
CLIP_DROP = 27.9               # 1.1 in: bottom of base to leg tip
CLIP_BASE_T = 4.0              # base under the camera (estimated from photo)
CLIP_LIP_T = 3.0               # front lip thickness (estimated)
CLIP_LEG_T, CLIP_LEG_W, CLIP_NECK_W = 5.1, 63.5, 21.0
CLIP_BASE_W = 14.0             # measured: width of the clip base that sits on the stand (widens to 21 at the hinge)
STAND_D = CLIP_GAP - 0.5       # slips between lip and leg
STAND_W = 60.0
STAND_CX_OFF = 2.0             # stand centre just ahead of the rotation axis
GROOVE_D = 2.0                 # groove across the stand top for the clip base (stops side sliding)
GROOVE_W = 15.0                # groove width (14 mm base + clearance)
HEAD = (100.0, 110.0, 90.0)    # depth, width, height
SNOUT = (35.0, 60.0, 34.0)
EAR = (34.0, 62.0, 2.4)        # width, length, thickness
COLLAR = (68.0, 88.0, 10.0)    # inner dia, outer dia, height
TAIL_LEN, TAIL_ANGLE = 60.0, 65.0

# =====================================================================
# DERIVED HEIGHTS
# =====================================================================
AXLE_Z = WHEEL_D / 2
LD_Z0 = AXLE_Z + TT_H / 2               # lower deck underside = motor top
MOTOR_OUT_Y = LD_W / 2                  # shaft-side face of motor flush with deck edge
LD_Z1 = LD_Z0 + PLY
UD_Z0 = LD_Z1 + STANDOFF_H
UD_Z1 = UD_Z0 + PLY
SH_IN_TOP = SH_Z1 - SH_WALL
SV_TAB_TOP_Z = SH_IN_TOP - 2.0          # servo tabs just under shell ceiling
TOWER_H = SV_TAB_TOP_Z - SV_TAB_T - UD_Z1
SV_Z0 = SV_TAB_TOP_Z - SV_TAB_T - SV_TAB_Z
SV_TOP = SV_Z0 + SV_H
HEAD_X = AXLE_X
HP_Z0 = SV_TOP + HORN_TOP - HORN_POCKET    # plate bottom (horn nests 2 mm into it)
HEAD_Z0 = HP_Z0 + HEAD_PLATE_T
SV_CX = HEAD_X - (SV_L / 2 - SV_SHAFT_FROM_END)   # servo body centre X
WHEEL_Y = MOTOR_OUT_Y + WHEEL_GAP + WHEEL_W / 2
MAGNET_POST_TOP = SH_IN_TOP - 6.0

# =====================================================================
# HELPERS
# =====================================================================
def box(l, w, h, x=0, y=0, z=0):
    """Box with min-Z at z, centred in X/Y."""
    return cq.Workplane("XY").box(l, w, h, centered=(True, True, False)).translate((x, y, z))

def rrect_plate(l, w, r, t):
    return cq.Workplane("XY").sketch().rect(l, w).vertices().fillet(r).finalize().extrude(t)

def holes(wp, pts, d):
    for (x, y) in pts:
        wp = wp.cut(cq.Workplane("XY").circle(d / 2).extrude(50).translate((x, y, -10)))
    return wp

def slot(wp, x, y, l, w, angle=0):
    s = cq.Workplane("XY").sketch().slot(l - w, w, angle=angle).finalize().extrude(50).translate((x, y, -10))
    return wp.cut(s)

M3 = 3.3

def inner_fillet(a, b, d1, d2, r):
    """Concave fillet strip along the corner line a->b. d1, d2: unit vectors along the two
    faces, pointing away from the corner into the open space."""
    import numpy as np
    a, b, d1, d2 = (np.array(v, float) for v in (a, b, d1, d2))
    n = np.cross(d1, d2)
    L = float(np.linalg.norm(b - a))
    p0 = a if np.dot(n, b - a) > 0 else b
    pl = cq.Plane(origin=tuple(p0), xDir=tuple(d1), normal=tuple(n))
    sq = cq.Workplane(pl).center(r / 2, r / 2).rect(r, r).extrude(L)
    cyl = cq.Workplane(pl).center(r, r).circle(r).extrude(L)
    return sq.cut(cyl)

# =====================================================================
# LASER PARTS (built flat at Z=0, local coords = world XY)
# =====================================================================
BR_PLATE_T, BR_FLANGE_W, BR_FLANGE_T = 3.0, 14.0, 4.0
BR_X0 = AXLE_X - TT_HOLE_BACK - 9      # bracket rear end
BR_X1 = AXLE_X + TT_HOLE_FRONT + 6     # bracket front end
BR_FLANGE_X0 = AXLE_X - TT_HOLE_BACK + 6   # flange starts ahead of the upper rear nut
MOTOR_IN_Y = MOTOR_OUT_Y - TT_T        # inboard face of motor (abs)
MOTOR_BOLT_L = 25.0                    # M3x25 button head, head on wheel side
DECK_BOLT_L = 10.0                     # M3x10, head on top of deck, plain nut under flange

def motor_bolt_pts():
    return [(AXLE_X - TT_HOLE_BACK, AXLE_Z + TT_HOLE_DZ), (AXLE_X - TT_HOLE_BACK, AXLE_Z - TT_HOLE_DZ),
            (AXLE_X + TT_HOLE_FRONT, AXLE_Z)]

def motor_bracket_flange_holes():
    pts = []
    for s in (1, -1):
        y = s * (MOTOR_IN_Y - BR_PLATE_T - BR_FLANGE_W / 2)
        for x in (BR_FLANGE_X0 + 6, BR_X1 - 6):
            pts.append((x, y))
    return pts

def caster_holes():
    # hole pair runs front-to-back so the bolt heads stay on the deck centreline
    return [(CASTER_X + sx * CASTER_HOLE_SPACING / 2, 0.0) for sx in (1, -1)]

def lower_deck():
    d = rrect_plate(LD_L, LD_W, LD_R, PLY).translate((LD_X0, 0, 0))
    d = holes(d, STANDOFF_XY, M3)
    d = holes(d, motor_bracket_flange_holes(), M3)
    d = holes(d, caster_holes(), M3)
    # relief so the upper-rear motor nut clears the deck underside
    for s in (1, -1):
        d = d.cut(box(9, 5, 50, AXLE_X - TT_HOLE_BACK, s * (MOTOR_IN_Y - BR_PLATE_T - 1.2), -10))
    for (_, part, xy) in TRAYS:
        d = holes(d, tray_tab_pts(part, xy), M3)
    d = holes(d, latch_holes(), M3)
    d = holes(d, lpiece_holes(), M3)
    # wiring pass-throughs: motor wires (front centre), battery/adapter cables (rear centre)
    d = slot(d, 19.5, -7, 16, 8, angle=90)
    d = slot(d, -35, 0, 50, 10)
    return d

def unoq_holes():
    ox = UNOQ_XY[0] - UNOQ_STL_CENTER[0]
    oy = UNOQ_XY[1] - UNOQ_STL_CENTER[1]
    return [(x + ox, y + oy) for (x, y) in UNOQ_HOLES_STL]

def driver_holes():
    dx, dy = DRIVER_HOLES
    return [(DRIVER_XY[0] + sx * dx / 2, DRIVER_XY[1] + sy * dy / 2) for sx in (1, -1) for sy in (1, -1)]

def imu_holes():
    return [(MPU_XY[0] + s * MPU_HOLE_SPAN / 2, MPU_XY[1] + MPU[1] / 2 - 2.5) for s in (1, -1)]

def upper_deck():
    d = rrect_plate(UD_L, UD_W, UD_R, PLY).translate((UD_X0, 0, 0))
    d = holes(d, STANDOFF_XY, M3)
    d = holes(d, tower_base_holes(), M3)
    d = holes(d, unoq_holes(), M3)
    d = holes(d, driver_holes(), M3)
    d = holes(d, imu_holes(), M3)
    d = slot(d, 14, 40, 24, 8, angle=90)     # motor + battery wires up to the driver
    d = slot(d, 0, -35, 24, 8)               # servo / IMU wires
    return d

def spacers(pts, h, z0):
    out = None
    for (x, y) in pts:
        s = cq.Workplane("XY").circle(3.5).circle(M3 / 2).extrude(h).translate((x, y, z0))
        out = s if out is None else out.union(s)
    return out

def upper_deck_fasteners():
    out = None
    def add(p):
        nonlocal out
        out = p if out is None else out.union(p)
    flip = lambda b: b.rotate((0, 0, 0), (1, 0, 0), 180)
    for (x, y) in unoq_holes():       # M3x25 up from under the deck, nut on top of the board (snug, not tight)
        add(flip(bolt_z(25.0, 5.5, 3.0)).translate((x, y, UD_Z0)))
        add(_hex(5.5, 2.4).translate((x, y, UD_Z1 + UNOQ_SPACER + UNOQ[2])))
    for (x, y) in driver_holes():     # M3x10 up from under the deck
        add(flip(bolt_z(10.0, 5.5, 3.0)).translate((x, y, UD_Z0)))
        add(_hex(5.5, 2.4).translate((x, y, UD_Z1 + 1.6)))
    for (x, y) in imu_holes():        # M3x10 up from under the deck
        add(flip(bolt_z(10.0, 5.5, 3.0)).translate((x, y, UD_Z0)))
        add(_hex(5.5, 2.4).translate((x, y, UD_Z1 + 1.6)))
    return out

# =====================================================================
# PRINTED PARTS (world-placed; export re-bases to Z=0)
# =====================================================================
def motor_bracket(side):
    """L-bracket inboard of a TT motor: vertical plate bolts through motor,
    flange screws to underside of lower deck."""
    s = side
    y_face = s * MOTOR_IN_Y
    l, cx = BR_X1 - BR_X0, (BR_X0 + BR_X1) / 2
    fl, fcx = BR_X1 - BR_FLANGE_X0, (BR_X1 + BR_FLANGE_X0) / 2
    fy = y_face - s * (BR_PLATE_T + BR_FLANGE_W / 2)
    plate = box(l, BR_PLATE_T, TT_H, cx, y_face - s * BR_PLATE_T / 2, LD_Z0 - TT_H).edges("|Y").fillet(3)
    flange = box(fl, BR_FLANGE_W, BR_FLANGE_T, fcx, fy, LD_Z0 - BR_FLANGE_T).edges("|Z").fillet(2)
    gusset = box(4, BR_FLANGE_W, TT_H - BR_FLANGE_T, AXLE_X + 2, fy, LD_Z0 - TT_H)
    b = plate.union(flange).union(gusset.edges("|X").chamfer(1))
    # inside fillet where the plate meets the flange
    yc, zc = y_face - s * BR_PLATE_T, LD_Z0 - BR_FLANGE_T
    b = b.union(inner_fillet((BR_FLANGE_X0 + 2, yc, zc), (BR_X1 - 2, yc, zc), (0, -s, 0), (0, 0, -1), 3.0))
    for (x, z) in motor_bolt_pts():
        b = b.cut(cq.Workplane("XZ").circle(M3 / 2).extrude(80, both=True).translate((x, 0, z)))
    for (x, y) in motor_bracket_flange_holes():
        if y * s > 0:
            b = b.cut(cq.Workplane("XY").circle(M3 / 2).extrude(20).translate((x, y, LD_Z0 - 10)))
    return b


# --- lower-deck trays ---------------------------------------------------
TRAYS = [("Motor pack", MOTOR_PACK, MOTOR_PACK_XY),
         ("Adapter", ADAPTER, ADAPTER_XY),
         ("UNO Q battery", UNOQ_BATT, UNOQ_BATT_XY)]
TRAYS = [("Motor pack", MOTOR_PACK, MOTOR_PACK_XY),
         ("UNO Q battery", UNOQ_BATT, UNOQ_BATT_XY)]

def tray_tab_pts(part, xy):
    o = part[0] / 2 + TRAY_CLEAR + TRAY_WALL + 5
    return [(xy[0] - o, xy[1]), (xy[0] + o, xy[1])]

def tray(name, part, xy):
    l, w, _ = part
    il, iw = l + 2 * TRAY_CLEAR, w + 2 * TRAY_CLEAR
    ol, ow = il + 2 * TRAY_WALL, iw + 2 * TRAY_WALL
    h = TRAY_FLOOR + TRAY_WALL_H[name]
    t = box(ol, ow, h, 0, 0, 0).edges("|Z").fillet(2)
    t = t.cut(box(il, iw, h, 0, 0, TRAY_FLOOR))
    if name == "Motor pack":
        # 5 mm opening in the left (+Y) short wall, starting 7 mm from its rear end
        gx = -il / 2 + PACK_GAP_FROM_EDGE + PACK_GAP_W / 2
        t = t.cut(box(PACK_GAP_W, TRAY_WALL * 3, h, gx, iw / 2 + TRAY_WALL / 2, TRAY_FLOOR))
    if name == "UNO Q battery":
        # front end fully open for the USB plug
        t = t.cut(box(TRAY_WALL * 3, iw, h, il / 2 + TRAY_WALL / 2, 0, TRAY_FLOOR))
    for (tx, ty) in tray_tab_pts(part, (0, 0)):
        sx = 1 if tx > 0 else -1
        t = t.union(box(12, 12, 3, sx * (ol / 2 + 4), 0, 0).edges("|Z").fillet(3))
        t = t.cut(cq.Workplane("XY").circle(M3 / 2).extrude(10).translate((tx, 0, -1)))
    return t.translate((xy[0], xy[1], LD_Z1))

# --- adapter hold-down ---------------------------------------------------
def _latch_cx():
    e = ADAPTER_WIRE_END
    return ADAPTER_XY[0] + e * (ADAPTER[0] / 2 - LATCH_FROM_FRONT - LATCH["width"] / 2)

def latch_holes():
    return [(_latch_cx(), ADAPTER_XY[1] + s * LATCH["hole_span"] / 2) for s in (1, -1)]

def latch():
    """Your Adapter_latch.stl, rebuilt from its measured dimensions (reference)."""
    L = LATCH
    cx, cy, z0 = _latch_cx(), ADAPTER_XY[1], LD_Z1
    half_in = L["inner"] / 2
    w = L["width"]
    out = box(w, L["inner"] + 2 * L["leg_t"], L["top_t"], cx, cy, z0 + L["top_z"] - L["top_t"])
    for s in (1, -1):
        leg = box(w, L["leg_t"], L["top_z"], cx, cy + s * (half_in + L["leg_t"] / 2), z0)
        foot_len = L["len"] / 2 - half_in - L["leg_t"]
        foot = box(w, foot_len, L["foot_t"], cx, cy + s * (L["len"] / 2 - foot_len / 2), z0)
        out = out.union(leg).union(foot)
    for (x, y) in latch_holes():
        out = out.cut(cq.Workplane("XY").circle(1.6).extrude(10).translate((x, y, z0 - 1)))
    return out

def _lp_local():
    """L piece for the corner opposite the wire end, outer (+Y) side.
    Local frame: end wall inside face at x=0 (adapter toward -x), outer wall inside face at y=0."""
    T, H, S = LPIECE_T, LPIECE_H, LPIECE_SIDE_LEG
    w = ADAPTER[1] + TRAY_CLEAR
    end = box(T, w + T, H, T / 2, -(w + T) / 2 + T, 0)
    side = box(S + T, T, H, -(S + T) / 2 + T, T / 2, 0)
    flange = box(S + T, 11, 3, -(S + T) / 2 + T, T + 5.5, 0).edges("|Z").fillet(2)
    p = end.union(side).union(flange)
    p = p.union(inner_fillet((-S + 2, T, 3), (T, T, 3), (0, 1, 0), (0, 0, 1), 2.0))
    for x in lp_screw_x_local():
        p = p.cut(cq.Workplane("XY").circle(M3 / 2).extrude(10).translate((x, T + 5.5, -1)))
    return p

def lp_screw_x_local():
    return [-6.0, -LPIECE_SIDE_LEG + 5.0]

def _lp_origin():
    e = -ADAPTER_WIRE_END
    return (ADAPTER_XY[0] + e * (ADAPTER[0] / 2 + TRAY_CLEAR), ADAPTER_XY[1] + ADAPTER[1] / 2 + TRAY_CLEAR), e

def lpiece_holes():
    (ox, oy), e = _lp_origin()
    return [(ox + e * x, oy + LPIECE_T + 5.5) for x in lp_screw_x_local()]

def lpiece():
    (ox, oy), e = _lp_origin()
    p = _lp_local()
    if e < 0:
        p = p.mirror("YZ")
    return p.translate((ox, oy, LD_Z1))

def tray_part(part, xy, floor=True):
    return box(*part, xy[0], xy[1], LD_Z1 + (TRAY_FLOOR if floor else 0))

# Servo "table": shelf on two side legs, foot rails on the deck
TB_SHELF = (62.0, 40.0, 4.0)       # x, y, thickness
TB_LEG_L, TB_LEG_T = 30.0, 4.0     # leg length along X (centred), wall thickness
TB_FOOT_L, TB_FOOT_W, TB_FOOT_T = 80.0, 8.0, 4.0
TB_FOOT_HOLE_X = 35.0              # foot holes this far either side of the servo centre (outside the shelf)

def tower_base_holes():
    yl = TB_SHELF[1] / 2 - TB_LEG_T / 2
    return [(SV_CX + sx * TB_FOOT_HOLE_X, sy * yl) for sx in (1, -1) for sy in (1, -1)]

def servo_tab_holes():
    hx, hy = SV_HOLE_SPAN
    return [(SV_CX + sx * hx / 2, sy * hy / 2) for sx in (1, -1) for sy in (1, -1)]

def servo_tower():
    top = UD_Z1 + TOWER_H
    sx_, sy_, st = TB_SHELF
    shelf = box(sx_, sy_, st, SV_CX, 0, top - st).edges("|Z").fillet(4)
    shelf = shelf.cut(box(SV_L + 0.6, SV_W + 0.6, 50, SV_CX, 0, top - 25))
    t = shelf
    yl = sy_ / 2 - TB_LEG_T / 2
    zs, zf = top - st, UD_Z1 + TB_FOOT_T            # shelf underside, foot top
    x0, x1 = SV_CX - TB_LEG_L / 2, SV_CX + TB_LEG_L / 2
    for s in (1, -1):
        leg = box(TB_LEG_L, TB_LEG_T, TOWER_H - st, SV_CX, s * yl, UD_Z1)
        foot = box(TB_FOOT_L, TB_FOOT_W, TB_FOOT_T, SV_CX, s * yl, UD_Z1).edges("|Z").fillet(3)
        t = t.union(leg).union(foot)
        yi, yo = s * (yl - TB_LEG_T / 2), s * (yl + TB_LEG_T / 2)
        # leg -> shelf (inner face, along X) and leg ends -> shelf
        t = t.union(inner_fillet((x0, yi, zs), (x1, yi, zs), (0, -s, 0), (0, 0, -1), 3.0))
        for ex, dx in ((x0, -1), (x1, 1)):
            t = t.union(inner_fillet((ex, yi, zs), (ex, yo, zs), (dx, 0, 0), (0, 0, -1), 3.0))
            t = t.union(inner_fillet((ex, yi, zf), (ex, yo, zf), (dx, 0, 0), (0, 0, 1), 3.0))
        # leg -> foot rail, both faces (rail sticks out 2 mm each side)
        t = t.union(inner_fillet((x0, yi, zf), (x1, yi, zf), (0, -s, 0), (0, 0, 1), 2.0))
        t = t.union(inner_fillet((x0, yo, zf), (x1, yo, zf), (0, s, 0), (0, 0, 1), 2.0))
    for (x, y) in servo_tab_holes() + tower_base_holes():
        t = t.cut(cq.Workplane("XY").circle(M3 / 2).extrude(TOWER_H + 2).translate((x, y, UD_Z1 - 1)))
    return t

def servo_fasteners():
    """M3x10 down through servo tab + shelf (nut under shelf) and down through foot + deck (nut under deck)."""
    out = None
    top = UD_Z1 + TOWER_H
    for (x, y) in servo_tab_holes():
        for p in (bolt_z(10.0, 5.5, 3.0).translate((x, y, top + SV_TAB_T)),
                  _hex(5.5, 2.4).translate((x, y, top - TB_SHELF[2] - 2.4))):
            out = p if out is None else out.union(p)
    for (x, y) in tower_base_holes():
        for p in (bolt_z(10.0, 5.5, 3.0).translate((x, y, UD_Z1 + TB_FOOT_T)),
                  _hex(5.5, 2.4).translate((x, y, UD_Z0 - 2.4))):
            out = out.union(p)
    return out

def caster_spacer():
    h = LD_Z0 - CASTER_H
    s = box(CASTER_HOLE_SPACING + 12, 12, h, CASTER_X, 0, CASTER_H).edges("|Z").fillet(3)
    for (x, y) in caster_holes():
        s = s.cut(cq.Workplane("XY").circle(M3 / 2).extrude(100).translate((x, y, 0)))
    return s

NUT_AF, NUT_T = 5.5, 2.4
COL_NUT_BOT = 3.5          # bottom nut slot starts this far up (M3x10 up through lower deck)
COL_NUT_TOP = 3.5          # top nut slot starts this far below the top (M3x10 down through upper deck)
MP_FLOOR = 3.0             # magnet post floor the top bolt clamps

def _nut_slot(z0, side=1):
    """Hex pocket + slot to the side, at height z0 (local)."""
    hexp = cq.Workplane("XY").polygon(6, (NUT_AF + 0.3) / 0.866).extrude(NUT_T + 0.3).translate((0, 0, z0))
    slot = box(COL_D, NUT_AF + 0.3, NUT_T + 0.3, side * COL_D / 2, 0, z0)
    return hexp.union(slot)

def column_local():
    h = STANDOFF_H
    c = cq.Workplane("XY").circle(COL_D / 2).extrude(h)
    c = c.cut(cq.Workplane("XY").circle(M3 / 2).extrude(h + 2).translate((0, 0, -1)))
    c = c.cut(_nut_slot(COL_NUT_BOT))
    c = c.cut(_nut_slot(h - COL_NUT_TOP - NUT_T - 0.3))
    return c

def columns():
    out = None
    for (x, y) in STANDOFF_XY:
        # nut slots face the robot centre-line
        c = column_local().rotate((0, 0, 0), (0, 0, 1), 90 if y < 0 else -90).translate((x, y, LD_Z1))
        out = c if out is None else out.union(c)
    return out

def magnet_post(x, y):
    h = MAGNET_POST_TOP - UD_Z1
    p = cq.Workplane("XY").circle(7).extrude(h).translate((x, y, UD_Z1))
    p = p.cut(cq.Workplane("XY").circle(M3 / 2).extrude(10).translate((x, y, UD_Z1 - 1)))
    # bore so a screwdriver reaches the bolt head on the floor
    p = p.cut(cq.Workplane("XY").circle(3.3).extrude(h).translate((x, y, UD_Z1 + MP_FLOOR)))
    p = p.cut(cq.Workplane("XY").circle(MAGNET_D / 2).extrude(MAGNET_T).translate((x, y, MAGNET_POST_TOP - MAGNET_T)))
    return p

def column_fasteners():
    out = None
    for (x, y) in STANDOFF_XY:
        b1 = bolt_z(10.0, 5.5, 3.0).rotate((0, 0, 0), (1, 0, 0), 180).translate((x, y, LD_Z0))      # up from below
        b2 = bolt_z(10.0, 5.5, 3.0).translate((x, y, UD_Z1))                                          # down through upper deck
        for p in (b1, b2):
            out = p if out is None else out.union(p)
    return out

def shell_full():
    h = SH_Z1 - SH_Z0
    outer = box(SH_L, SH_W, h, 0, 0, SH_Z0).edges("|Z").fillet(SH_R_SIDE).edges(">Z").fillet(SH_R_TOP)
    w = SH_WALL
    inner = (box(SH_L - 2 * w, SH_W - 2 * w, h - w + 1, 0, 0, SH_Z0 - 1)
             .edges("|Z").fillet(SH_R_SIDE - w).edges(">Z").fillet(SH_R_TOP - w))
    s = outer.cut(inner)
    # wheel arches
    arch = cq.Workplane("XZ").circle(ARCH_R).extrude(SH_W, both=True).translate((AXLE_X, 0, WHEEL_D / 2))
    s = s.cut(arch)
    # neck hole
    s = s.cut(cq.Workplane("XY").circle(NECK_R).extrude(50).translate((HEAD_X, 0, SH_Z1 - 20)))
    return s

def shell_half(front=True):
    s = shell_full()
    keep = box(SH_L, SH_W + 20, 200, (SH_L / 4 if front else -SH_L / 4), 0, 0)
    return s.intersect(keep)

def collar():
    ri, ro, h = COLLAR[0] / 2, COLLAR[1] / 2, COLLAR[2]
    c = cq.Workplane("XY").circle(ro).circle(ri).extrude(h).translate((HEAD_X, 0, SH_Z1 - 1))
    tag = cq.Workplane("YZ").circle(7).extrude(2.5).translate((HEAD_X + ro - 0.5, 0, SH_Z1 - 6))
    return c.union(tag)

def head_screw_pts():
    return [(HEAD_X - 12, 42.0), (HEAD_X - 12, -42.0), (HEAD_X - 44, 0.0)]

STAND_CX = HEAD_X + STAND_CX_OFF
STAND_FRONT = STAND_CX + STAND_D / 2
STAND_BACK = STAND_CX - STAND_D / 2
CAM_FRONT = STAND_FRONT + CLIP_LIP_T
CAM_X = CAM_FRONT - CAM[0] / 2
CAM_Z0 = None   # set after HEAD_Z0 is known (see camera_block)

def head_plate():
    p = cq.Workplane("XY").circle(HEAD_PLATE_D / 2).extrude(HEAD_PLATE_T).translate((HEAD_X, 0, HP_Z0))
    # cross pocket underneath so the horn can't twist
    for ang in (0, 90):
        arm = box(HORN_SPAN + 2, HORN_ARM_W + 1, HORN_POCKET, 0, 0, 0).rotate((0, 0, 0), (0, 0, 1), ang)
        p = p.cut(arm.translate((HEAD_X, 0, HP_Z0)))
    p = p.cut(cq.Workplane("XY").circle(6).extrude(HORN_POCKET).translate((HEAD_X, 0, HP_Z0)))
    # screwdriver access to the horn's centre screw
    p = p.cut(cq.Workplane("XY").circle(3.5).extrude(20).translate((HEAD_X, 0, HP_Z0 - 5)))
    # radial slots along each arm for the horn screws
    r0, r1, w = HORN_SLOT
    for ang in (0, 90, 180, 270):
        s = cq.Workplane("XY").sketch().slot(r1 - r0, w).finalize().extrude(20).translate(((r0 + r1) / 2, 0, -5))
        p = p.cut(s.rotate((0, 0, 0), (0, 0, 1), ang).translate((HEAD_X, 0, HP_Z0)))
    # camera stand = the "monitor": clip's front lip hooks the front edge, its leg presses the back face
    p = p.union(box(STAND_D, STAND_W, CAM_RISER, STAND_CX, 0, HEAD_Z0).edges("|Z").fillet(2))
    p = p.cut(box(STAND_D + 10, GROOVE_W, GROOVE_D + 1, STAND_CX, 0, HEAD_Z0 + CAM_RISER - GROOVE_D))
    # keep the slots / centre hole open through the stand
    p = p.cut(cq.Workplane("XY").circle(3.5).extrude(60).translate((HEAD_X, 0, HP_Z0 - 5)))
    for ang in (0, 90, 180, 270):
        s = cq.Workplane("XY").sketch().slot(r1 - r0 + 4, 6).finalize().extrude(60).translate(((r0 + r1) / 2, 0, HORN_POCKET + 1.5))
        p = p.cut(s.rotate((0, 0, 0), (0, 0, 1), ang).translate((HEAD_X, 0, HP_Z0)))
    return p

def horn_ref():
    h = None
    for ang in (0, 90):
        arm = box(HORN_SPAN, HORN_ARM_W, HORN_ARM_T, 0, 0, HORN_TOP - HORN_ARM_T).rotate((0, 0, 0), (0, 0, 1), ang)
        h = arm if h is None else h.union(arm)
    h = h.union(cq.Workplane("XY").circle(5).extrude(HORN_TOP))
    return h.translate((HEAD_X, 0, SV_TOP))

def camera_clip_ref():
    """Webcam's own clip, closed on the stand: base under the camera, front lip, hinged leg."""
    top = HEAD_Z0 + CAM_RISER - GROOVE_D            # groove floor = bottom of the clip base
    leg_x = STAND_BACK - CLIP_LEG_T / 2
    base = box(CAM_FRONT - STAND_BACK, CLIP_BASE_W, CLIP_BASE_T, (CAM_FRONT + STAND_BACK) / 2, 0, top)
    base = base.union(box(CLIP_LEG_T, CLIP_NECK_W, CLIP_BASE_T, leg_x, 0, top))   # widens to 21 mm at the hinge
    lip = box(CLIP_LIP_T, 30.0, 5.0 + CLIP_BASE_T, CAM_FRONT - CLIP_LIP_T / 2, 0, top - 5.0)
    neck = box(CLIP_LEG_T, CLIP_NECK_W, CLIP_DROP * 0.4, leg_x, 0, top - CLIP_DROP * 0.4)
    pad = box(CLIP_LEG_T, CLIP_LEG_W, CLIP_DROP * 0.6, leg_x, 0, top - CLIP_DROP)
    hinge = cq.Workplane("XZ").circle(2.5).extrude(CLIP_NECK_W / 2, both=True).translate((leg_x, 0, top))
    return base.union(lip).union(neck).union(pad).union(hinge)

def camera_block():
    return box(*CAM, CAM_X, 0, HEAD_Z0 + CAM_RISER - GROOVE_D + CLIP_BASE_T)

def lens_z():
    return HEAD_Z0 + CAM_RISER - GROOVE_D + CLIP_BASE_T + CAM[2] / 2

def head_shell():
    d, w, h = HEAD
    w_ = 2.4
    outer = box(d, w, h, HEAD_X, 0, HEAD_Z0).edges("|Z").fillet(38).edges(">Z").fillet(30)
    inner = box(d - 2 * w_, w - 2 * w_, h - w_ + 1, HEAD_X, 0, HEAD_Z0 - 1).edges("|Z").fillet(36).edges(">Z").fillet(28)
    hd = outer.cut(inner)
    sd, sw, sh = SNOUT
    snout = box(sd + 20, sw, sh, HEAD_X + d / 2 + sd / 2 - 10, 0, HEAD_Z0 + 4).edges().fillet(12)
    hd = hd.union(snout)
    hd = hd.cut(box(sd + 20 - 4, sw - 4, sh - 2, HEAD_X + d / 2 + sd / 2 - 12, 0, HEAD_Z0 + 2))
    # screw bosses (bottom edge), bridged to the wall
    for (x, y) in head_screw_pts():
        ang = __import__("math").atan2(y, x - HEAD_X)
        bx = box(14, 10, 12, 0, 0, 0).translate((7, 0, 0)).rotate((0, 0, 0), (0, 0, 1), __import__("math").degrees(ang))
        boss = cq.Workplane("XY").circle(5).extrude(12).union(bx).translate((x, y, HEAD_Z0))
        hd = hd.union(boss.intersect(outer))
        hd = hd.cut(cq.Workplane("XY").circle(1.3).extrude(10).translate((x, y, HEAD_Z0 - 1)))
    # lens hole
    hd = hd.cut(cq.Workplane("YZ").circle(11).extrude(80).translate((HEAD_X, 0, lens_z())))
    # ear screw holes
    for s in (1, -1):
        hd = hd.cut(cq.Workplane("XZ").circle(1.6).extrude(20, both=True).translate((HEAD_X - 10, s * w / 2, HEAD_Z0 + h - 22)))
    return hd

def nose():
    sd = SNOUT[0]
    return cq.Workplane("XY").sphere(9).translate((HEAD_X + HEAD[0] / 2 + sd - 2, 0, HEAD_Z0 + SNOUT[2] - 2))

def eyes():
    out = None
    for s in (1, -1):
        e = cq.Workplane("XY").sphere(7).translate((HEAD_X + HEAD[0] / 2 - 9, s * 28, lens_z() + 4))
        out = e if out is None else out.union(e)
    return out

def ear(side):
    w, l, t = EAR
    e = cq.Workplane("XZ").sketch().rect(w, l).vertices().fillet(14).finalize().extrude(t)
    e = e.cut(cq.Workplane("XY").circle(1.8).extrude(20, both=True).rotate((0, 0, 0), (1, 0, 0), 90).translate((0, 0, l / 2 - 7)))
    # hang from top-side of skull, tilted outward
    e = e.translate((0, 0, -l / 2 + 7)).rotate((0, 0, 0), (1, 0, 0), side * -12)
    return e.translate((HEAD_X - 10, side * (HEAD[1] / 2 + t), HEAD_Z0 + HEAD[2] - 22))

def tail():
    t = cq.Workplane("XY").circle(7).workplane(offset=TAIL_LEN).circle(4).loft()
    t = t.union(cq.Workplane("XY").sphere(4).translate((0, 0, TAIL_LEN)))
    t = t.union(cq.Workplane("XY").box(20, 20, 3, centered=(True, True, False)).translate((0, 0, -3)))
    t = t.rotate((0, 0, 0), (0, 1, 0), -(90 - TAIL_ANGLE))
    return t.rotate((0, 0, 0), (0, 0, 1), 180).translate((-SH_L / 2 + 6, 0, SH_Z1 - 30))


# --- fasteners (reference) ---------------------------------------------
def _hex(af, t):
    return cq.Workplane("XY").polygon(6, af / 0.866).extrude(t)

def bolt_z(length, head_d, head_h, button=False):
    """Bolt pointing -Z, head underside at z=0."""
    shank = cq.Workplane("XY").circle(1.5).extrude(-length)
    head = cq.Workplane("XY").circle(head_d / 2).extrude(head_h)
    if button:
        head = head.faces(">Z").edges().fillet(head_h * 0.6)
    return shank.union(head)

def motor_fasteners(side):
    s = side
    out = None
    for (x, z) in motor_bolt_pts():
        b = bolt_z(MOTOR_BOLT_L, 5.7, 1.65, button=True)
        # rotate so the shank points inboard (-s*Y), head on wheel side
        b = b.rotate((0, 0, 0), (1, 0, 0), -90 if s > 0 else 90).translate((x, s * MOTOR_OUT_Y, z))
        n = _hex(5.5, 2.4).rotate((0, 0, 0), (1, 0, 0), 90 if s > 0 else -90)
        n = n.translate((x, s * (MOTOR_IN_Y - BR_PLATE_T), z))
        for p in (b, n):
            out = p if out is None else out.union(p)
    return out

def deck_fasteners():
    out = None
    for (x, y) in motor_bracket_flange_holes():
        b = bolt_z(DECK_BOLT_L, 5.5, 3.0).translate((x, y, LD_Z1))
        n = _hex(5.5, 2.4).translate((x, y, LD_Z0 - BR_FLANGE_T - 2.4))
        for p in (b, n):
            out = p if out is None else out.union(p)
    return out

def lower_deck_fasteners():
    out = None
    pts = [(x, y, LD_Z1 + 3) for (_, part, xy) in TRAYS for (x, y) in tray_tab_pts(part, xy)]
    pts += [(x, y, LD_Z1 + LATCH["foot_t"]) for (x, y) in latch_holes()]
    pts += [(x, y, LD_Z1 + 3) for (x, y) in lpiece_holes()]
    for (x, y, z) in pts:
        b = bolt_z(10.0, 5.5, 3.0).translate((x, y, z))
        n = _hex(5.5, 2.4).translate((x, y, LD_Z0 - 2.4))
        for p in (b, n):
            out = p if out is None else out.union(p)
    return out

def caster_fasteners():
    out = None
    for (x, y) in caster_holes():
        b = bolt_z(25.0, 5.5, 3.0).translate((x, y, LD_Z1))
        out = b if out is None else out.union(b)
    return out

# --- reference (not printed) ----------------------------------------
_MOTOR_CACHE = {}
def tt_motor(side):
    """Reference motor from the STEP file. STEP frame: shaft along +Y at (x=0, z=-7.6),
    body length along +Z, width along X."""
    if "m" not in _MOTOR_CACHE:
        here = os.path.dirname(os.path.abspath(__file__))
        m = cq.importers.importStep(os.path.join(here, MOTOR_STEP))
        m = cq.Workplane("XY").add(cq.Compound.makeCompound(m.solids().vals()))
        # STEP X -> world Z, STEP Z -> world -X
        m = m.rotate((0, 0, 0), (0, 1, 0), -90)
        m = m.translate((AXLE_X - 7.6, MOTOR_OUT_Y - 9.45, AXLE_Z))
        _MOTOR_CACHE["m"] = m
    m = _MOTOR_CACHE["m"]
    return m if side > 0 else m.mirror("XZ")

def wheel(side):
    return cq.Workplane("XZ").circle(WHEEL_D / 2).circle(9).extrude(WHEEL_W / 2, both=True).translate((AXLE_X, side * WHEEL_Y, WHEEL_D / 2))

def caster_ref():
    c = box(CASTER_PLATE[1], CASTER_PLATE[0], 3, CASTER_X, 0, CASTER_H - 3)
    c = c.union(box(12, 22, max(CASTER_H - 3 - 22, 1), CASTER_X - 6, 0, 22))
    return c.union(cq.Workplane("XZ").circle(11).extrude(8, both=True).translate((CASTER_X - 12, 0, 11)))

def standoffs():
    out = None
    for (x, y) in STANDOFF_XY:
        s = cq.Workplane("XY").polygon(6, 6.4).extrude(STANDOFF_H).translate((x, y, LD_Z1))
        out = s if out is None else out.union(s)
    return out

class MeshPart:
    """Reference mesh from an STL (viewer only)."""
    def __init__(self, path, offset):
        self.path, self.offset = path, offset

def unoq_ref():
    here = os.path.dirname(os.path.abspath(__file__))
    return MeshPart(os.path.join(here, UNOQ_STL),
                    (UNOQ_XY[0] - UNOQ_STL_CENTER[0], UNOQ_XY[1] - UNOQ_STL_CENTER[1], UD_Z1 + UNOQ_SPACER - UNOQ_STL_PCB_Z))

def servo_ref():
    b = box(SV_L, SV_W, SV_H, SV_CX, 0, SV_Z0)
    b = b.union(box(SV_TAB_L, SV_W, SV_TAB_T, SV_CX, 0, SV_Z0 + SV_TAB_Z))
    return b.union(cq.Workplane("XY").circle(3).extrude(4).translate((HEAD_X, 0, SV_TOP)))

# =====================================================================
# BUILD
# =====================================================================
GOLD, DARK, PLYC, RED = "#d9a441", "#2b2b2b", "#c8a77a", "#c0392b"

def parts():
    P = []   # (name, group, colour, shape, export_kind)
    P.append(("Lower deck", "Chassis", PLYC, lower_deck().translate((0, 0, LD_Z0)), "laser"))
    P.append(("Upper deck", "Chassis", PLYC, upper_deck().translate((0, 0, UD_Z0)), "laser"))
    P.append(("Motor bracket L", "Chassis", "#7f8c8d", motor_bracket(1), "print"))
    P.append(("Motor bracket R", "Chassis", "#7f8c8d", motor_bracket(-1), "print"))
    P.append(("Caster spacer", "Chassis", "#7f8c8d", caster_spacer(), "print"))
    P.append(("Servo tower", "Chassis", "#7f8c8d", servo_tower(), "print"))
    P.append(("Columns (40 mm)", "Chassis", "#7f8c8d", columns(), None))
    P.append(("Column (print x4)", "Print only", "#7f8c8d", column_local(), "print"))
    P.append(("Column bolts (M3x10)", "Fasteners", "#9aa3ab", column_fasteners(), None))
    P.append(("TT motor L", "Hardware", "#f1c40f", tt_motor(1), None))
    P.append(("TT motor R", "Hardware", "#f1c40f", tt_motor(-1), None))
    P.append(("Motor bolts L (M3x25)", "Fasteners", "#9aa3ab", motor_fasteners(1), None))
    P.append(("Motor bolts R (M3x25)", "Fasteners", "#9aa3ab", motor_fasteners(-1), None))
    P.append(("Bracket-deck bolts (M3x10)", "Fasteners", "#9aa3ab", deck_fasteners(), None))
    P.append(("Tray/latch/L bolts (M3x10)", "Fasteners", "#9aa3ab", lower_deck_fasteners(), None))
    P.append(("Wheel L", "Hardware", DARK, wheel(1), None))
    P.append(("Wheel R", "Hardware", DARK, wheel(-1), None))
    P.append(("Caster", "Hardware", "#95a5a6", caster_ref(), None))
    P.append(("MG995 servo", "Hardware", "#34495e", servo_ref(), None))
    for name, part, xy in TRAYS:
        P.append((f"Tray: {name}", "Chassis", "#7f8c8d", tray(name, part, xy), "print"))
    P.append(("Adapter latch (yours)", "Chassis", "#5d6d7e", latch(), None))
    P.append(("Adapter L piece", "Chassis", "#7f8c8d", lpiece(), "print"))
    P.append(("UNO Q battery", "Electronics", "#2980b9", tray_part(UNOQ_BATT, UNOQ_BATT_XY), None))
    P.append(("Motor battery pack", "Electronics", "#1f618d", tray_part(MOTOR_PACK, MOTOR_PACK_XY), None))
    P.append(("Power adapter", "Electronics", "#e67e22", tray_part(ADAPTER, ADAPTER_XY, floor=False), None))
    P.append(("Arduino UNO Q", "Electronics", "#16a085", unoq_ref(), None))
    P.append(("Motor driver", "Electronics", "#c0392b", box(*DRIVER, *DRIVER_XY, UD_Z1 + DRIVER_SPACER), None))
    P.append(("MPU-6050", "Electronics", "#8e44ad", box(*MPU, *MPU_XY, UD_Z1), None))
    P.append(("Upper deck bolts", "Fasteners", "#9aa3ab", upper_deck_fasteners(), None))
    P.append(("Servo + tower bolts (M3x10)", "Fasteners", "#9aa3ab", servo_fasteners(), None))
    P.append(("Webcam", "Electronics", "#111111", camera_block(), None))
    P.append(("Webcam clip (closed on stand)", "Electronics", "#e67e22", camera_clip_ref(), None))
    P.append(("Shell front", "Shell", GOLD, shell_half(True), "print"))
    P.append(("Shell rear", "Shell", "#cf9836", shell_half(False), "print"))
    P.append(("Tail", "Shell", GOLD, tail(), "print"))
    P.append(("Collar", "Shell", RED, collar(), "print"))
    P.append(("Head plate", "Head", "#7f8c8d", head_plate(), "print"))
    P.append(("Cross horn", "Head", "#ecf0f1", horn_ref(), None))
    P.append(("Head shell", "Head", GOLD, head_shell(), "print"))
    P.append(("Ear L", "Head", "#8a5a2b", ear(1), "print"))
    P.append(("Ear R", "Head", "#8a5a2b", ear(-1), None))
    P.append(("Nose", "Head", DARK, nose(), "print"))
    P.append(("Eyes", "Head", "#f5f5f5", eyes(), None))
    return P

def mesh(shape, tol=0.4):
    verts, tris = shape.val().tessellate(tol, 0.3) if hasattr(shape, "val") else shape.tessellate(tol, 0.3)
    import array
    pos = array.array("f", [c for v in verts for c in (v.x, v.y, v.z)])
    idx = array.array("I", [i for t in tris for i in t])
    return base64.b64encode(pos.tobytes()).decode(), base64.b64encode(idx.tobytes()).decode()

def main():
    os.makedirs("out/laser", exist_ok=True)
    os.makedirs("out/print", exist_ok=True)
    P = parts()
    data = []
    for name, group, col, shp, kind in P:
        if isinstance(shp, MeshPart):
            import trimesh, numpy as np
            m = trimesh.load(shp.path); m.apply_scale(1000.0); m.apply_translation(shp.offset)
            pos = base64.b64encode(m.vertices.astype("float32").tobytes()).decode()
            idx = base64.b64encode(m.faces.astype("uint32").tobytes()).decode()
            ext = m.extents
            data.append(dict(name=name, group=group, color=col, pos=pos, idx=idx, size=[round(float(e), 1) for e in ext]))
            continue
        solid = shp.combine() if len(shp.vals()) > 1 else shp
        if group == "Print only":
            fn = name.lower().split(" (")[0].replace(" ", "_")
            cq.exporters.export(solid, f"out/print/{fn}.stl")
            continue
        pos, idx = mesh(solid)
        bb = solid.val().BoundingBox()
        data.append(dict(name=name, group=group, color=col, pos=pos, idx=idx,
                         size=[round(bb.xlen, 1), round(bb.ylen, 1), round(bb.zlen, 1)]))
        fn = name.lower().replace(":", "").replace(" ", "_").replace("(", "").replace(")", "")
        if kind == "laser":
            flat = solid.translate((0, 0, -bb.zmin))
            sec = flat.section(PLY / 2)
            cq.exporters.export(sec, f"out/laser/{fn}.dxf")
        elif kind == "print":
            cq.exporters.export(solid.translate((-bb.center.x, -bb.center.y, -bb.zmin)), f"out/print/{fn}.stl")
    # overall extents
    allbb = None
    for (_, g, _, shp, _) in [q for q in P if q[1] != "Print only" and not isinstance(q[3], MeshPart)]:
        b = shp.val().BoundingBox() if len(shp.vals()) == 1 else shp.combine().val().BoundingBox()
        allbb = b if allbb is None else allbb.add(b)
    meta = dict(head_axis=[HEAD_X, 0], extents=[round(allbb.xlen, 1), round(allbb.ylen, 1), round(allbb.zlen, 1)],
                limit=12 * 25.4)
    js = json.dumps(dict(meta=meta, parts=data))
    open("out/viewer_data.json", "w").write(js)
    tpl = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "viewer_template.html")).read()
    open("out/dug_viewer.html", "w").write(tpl.replace("__DATA__", js.replace("</", "<\\/")))
    print("Extents (mm) L x W x H:", meta["extents"], " limit:", meta["limit"])
    print("Heights: lower deck", round(LD_Z0, 1), "upper deck", round(UD_Z0, 1), "tower", round(TOWER_H, 1), "head base", round(HEAD_Z0, 1))

if __name__ == "__main__":
    main()
