"""KOReader Button v2 enclosure (build123d).

Edit the values below, then run  python build_outputs.py  to regenerate the STL files,
the print-ready 3MF and ../viewer.html.

Coordinates (assembled): origin at the centre of the footprint, z = 0 on the bottom face.
+x points from the USB end towards the button, -y is the front wall with the power slider.
"""

from __future__ import annotations

import math
from pathlib import Path

from build123d import (
    Align, Axis, Box, Circle, Cylinder, Plane, Polygon, Pos, Rot, RectangleRounded,
    SlotOverall, Sphere, chamfer, extrude, fillet,
)

# ---------------------------------------------------------------- overall
L, W = 59.0, 30.0          # footprint (v1: 54 x 29)
H = 17.4                   # total height with lid (v1: 16)
R = 5.0                    # plan-view corner radius
WALL = 2.2
FLOOR = 1.2
TOP = 1.6                  # lid plate thickness
EDGE = 1.2                 # 45 deg chamfer on the bottom/top edges (printable on the bed)
EDGE_BLEND = 1.5           # fillet blending that chamfer into the side wall

# ---------------------------------------------------------------- lid + snap fit
SPLIT = H - 3.0            # parting line height
SHELL = 1.0                # outer skin of the body wall that stays above the rabbet
LIP_H = 3.4                # lid lip depth below the parting line
LIP_LEAD = 0.5             # chamfer on the lip's bottom outer edge, guides it into the body
CLR = 0.12                 # sliding clearance lip <-> body
SNAP_Z = SPLIT - 1.9       # height of the snap bead / groove
SNAP_BEAD = 0.4            # bead interference with the body skin
SNAP_GROOVE = 0.6          # groove depth in the body skin
BEAD_LONG, BEAD_SHORT = 20.0, 10.0   # bead lengths on the long / short walls
KEY_Y, KEY_W = 8.0, 4.0    # rib at the button end that only lets the lid on one way round

INNER_L, INNER_W, INNER_R = L - 2 * WALL, W - 2 * WALL, R - WALL
RAB_L, RAB_W, RAB_R = L - 2 * SHELL, W - 2 * SHELL, R - SHELL

# ---------------------------------------------------------------- XIAO ESP32-C6, components up
XIAO_L, XIAO_W = 21.0, 17.8
XIAO_PCB_T = 1.2           # measured boards are 1.0-1.2; 1.2 leaves a little play
XIAO_LEDGE = 1.2           # gap under the board for the wires on the BAT pads
END_LEDGE = 1.6            # the board rests on its two short ends only (no pins there)
CORNER_FREE = 1.9          # pin-free strip at each end of the board's long edges
POST_T = 0.8               # far-end posts: thin enough to spring aside
HOOK = 0.25                # how far their hooks reach over the board
RIB = 0.2                  # crush ribs: 0.05 mm press fit against the board edge
USB_RX_H = 3.26            # USB-C receptacle height on top of the board
USB_WALL = 1.2             # wall thickness in front of the USB-C plug (rest of wall is WALL)
USB_W, USB_H = 9.4, 3.6    # stadium opening the receptacle sits in
PCB_BOT = FLOOR + XIAO_LEDGE
PCB_TOP = PCB_BOT + XIAO_PCB_T
USB_Z = PCB_TOP + USB_RX_H / 2
RAIL_TOP = PCB_TOP + USB_RX_H + 0.3   # battery shelf, just above the USB-C receptacle
BATT_END = -L / 2 + WALL + 30.8   # far end of the 30 mm battery (pushed off the rounded corners)

# ---------------------------------------------------------------- power slide switch SS12D00G4
SW_X = -L / 2 + 39.8      # centre of the switch along x, just past the battery
SW_L, SW_D, SW_H = 8.6, 3.6, 3.6   # body: along travel, handle->pins depth, height
SW_CLR = 0.15
HANDLE_LEN = 4.0           # "G4"
HANDLE_HOLE = 1.9          # width of the slider's socket for the handle
FUNNEL = 0.8               # socket widens by this much each side at its mouth
TRAVEL = 2.0
SW_Z = 7.0                 # handle centre height = slider centre on the side wall
GRIP_X, GRIP_Z = 4.0, 2.8  # slider knob that shows through the wall
GRIP_PROUD = 0.9           # how far the knob stands off the wall
FLANGE_X, FLANGE_T = 8.7, 1.6   # captive plate behind the wall (covers the slot)
ON_TOWARD = -1             # -1: ON when slid towards the USB end (towards the logo), +1: towards the button
FLAG_T = 0.36              # coloured ON flag on the slider plate: shows in the slot only when ON

# ---------------------------------------------------------------- button: 6x6 tact switch + printed cap
BTN_X = L / 2 - 12.0       # cap edge sits 6 mm from the end
TACT_H = 5.0               # 6x6 switch height to top of plunger (kit has 4.3 ... 13)
TACT_PIN_A, TACT_PIN_B = 6.5, 4.5
CAP_D = 12.0
CAP_CLR = 0.2              # radial clearance in the lid bore
CAP_PROUD = 1.2            # cap top above the lid top
CAP_EDGE = 0.6             # chamfer round the cap's flat top
SLEEVE_DEPTH = 2.0         # guide sleeve below the lid plate
TAB_T, TAB_REACH, TAB_W = 1.0, 7.6, 5.0
CAP_SOCKET_D, CAP_SOCKET_H = 3.9, 0.6
PRELOAD = 0.05

# ---------------------------------------------------------------- optional screw (v1 style, from below)
SCREW = False
SCREW_XY = (SW_X - 2.0, 8.0)



def rrect(l, w, r, h, z0=0.0):
    return Pos(0, 0, z0) * extrude(RectangleRounded(l, w, r), h)


def soften_bed_edge(part, z_edge, z_face):
    """45 deg chamfer on the loop at z_face, blended with fillets (prints without supports)."""
    part = chamfer(part.edges().group_by(Axis.Z)[0 if z_face < z_edge else -1], EDGE)
    blend = part.edges().filter_by_position(Axis.Z, z_edge - 1e-3, z_edge + 1e-3)
    part = fillet(blend, EDGE_BLEND)
    face_loop = part.edges().group_by(Axis.Z)[0 if z_face < z_edge else -1]
    return fillet(face_loop, 0.5)


def diamond_rod(length, half_diag, along_x=True):
    """Square rod turned 45 deg: a bead/groove with 45 deg flanks, printable and reversible."""
    s = half_diag * math.sqrt(2)
    return Rot(45, 0, 0) * Box(length, s, s) if along_x else Rot(0, 45, 0) * Box(s, length, s)


def snap_ring(y_face, x_face, half_diag, long_len, short_len, z):
    """One bead/groove centred on each of the four walls."""
    out = None
    for sy in (-1, 1):
        rod = Pos(0, sy * y_face, z) * diamond_rod(long_len, half_diag, True)
        out = rod if out is None else out + rod
    for sx in (-1, 1):
        out += Pos(sx * x_face, 0, z) * diamond_rod(short_len, half_diag, False)
    return out


# derived switch geometry -----------------------------------------------------------------
Y_IN = -W / 2 + WALL                      # inner face of the front wall
# the socket runs through the plate and the part of the knob inside the wall, open on top,
# so the switch drops in from above and its handle slides down into it
SOCKET_LEN = FLANGE_T + WALL - 0.1
SW_FACE_Y = Y_IN + FLANGE_T + max(0.3, HANDLE_LEN - SOCKET_LEN + 0.1)   # switch handle face
SLOT_X, SLOT_Z = GRIP_X + TRAVEL + 0.3, GRIP_Z + 0.3
CHANNEL_X = FLANGE_X + TRAVEL + 0.3
SW_BOT = SW_Z - SW_H / 2                  # pocket floor (switch and slider share it)
FLANGE_BOT = SW_BOT + 0.1
FLANGE_TOP = SW_Z + SLOT_Z / 2 + 1.2

# derived button geometry -----------------------------------------------------------------
LID_UNDER = H - TOP
SLEEVE_BOT = LID_UNDER - SLEEVE_DEPTH
CAP_BOT = SLEEVE_BOT - TAB_T
PLUNGER_TOP = CAP_BOT + CAP_SOCKET_H - PRELOAD
TACT_BASE = PLUNGER_TOP - TACT_H
PED_TOP = TACT_BASE + 0.5                  # 0.5 mm locating pocket for the switch body
assert PED_TOP - 3.5 > FLOOR + 1.0, "tact switch legs would hit the floor: use a taller TACT_H"


def make_body():
    body = soften_bed_edge(rrect(L, W, R, SPLIT), EDGE, 0.0)

    body -= rrect(INNER_L, INNER_W, INNER_R, SPLIT, FLOOR)
    body -= rrect(RAB_L, RAB_W, RAB_R, LIP_H + 0.2, SPLIT - LIP_H - 0.2)
    body -= snap_ring(W / 2 - SHELL, L / 2 - SHELL, SNAP_GROOVE, BEAD_LONG + 4, BEAD_SHORT + 4, SNAP_Z)
    # key rib in the rabbet at the button end
    rab_bot = SPLIT - LIP_H - 0.2
    body += Pos(L / 2 - SHELL - (WALL - SHELL) / 2, KEY_Y, (rab_bot + SPLIT - 0.3) / 2) * Box(
        WALL - SHELL + 0.02, KEY_W, SPLIT - 0.3 - rab_bot)

    # --- XIAO cradle: board sits component side up on two end ledges, open underneath and
    # at the sides so the BAT-pad wires and pin solder have room; the USB end wall is thinned
    x0 = -L / 2 + USB_WALL
    x_end = x0 + XIAO_L + 0.2
    half_w = XIAO_W / 2 + 0.15
    body -= Pos(x0 + (WALL - USB_WALL) / 2, 0, (FLOOR + RAIL_TOP) / 2) * Box(
        WALL - USB_WALL + 0.01, 2 * half_w, RAIL_TOP - FLOOR)
    for xl in (x0 + END_LEDGE / 2, x_end - END_LEDGE / 2):
        body += Pos(xl, 0, (FLOOR + PCB_BOT) / 2) * Box(END_LEDGE, 2 * half_w, XIAO_LEDGE + 0.01)
    # Corner posts beside the board's pin-free corners, each with a crush rib that grips the
    # board's edge. The USB end is held down by the receptacle in its opening; at the far end
    # the posts are thin and carry a small hook, so that end clicks in when pressed down.
    for sy in (-1, 1):
        for x_post, x_rib, t in ((-L / 2 + WALL + 1.4, -L / 2 + WALL + 0.5, 0.9),   # fused into the wall
                                 (x_end - 1.5, x_end - 1.2, POST_T)):
            p_top = RAIL_TOP if t > POST_T else PCB_TOP + 1.4
            body += Pos(x_post, sy * (half_w + t / 2), (FLOOR + p_top) / 2) * Box(3.2, t + 0.01, p_top - FLOOR)
            body += Pos(x_rib, sy * (half_w - RIB / 2 + 0.005), (PCB_BOT + p_top) / 2) * Box(
                0.6, RIB + 0.01, p_top - PCB_BOT)
        # hook: flat underside over the board, 45 degree lead-in above
        prof = Polygon((sy * 0.1, 0), (-sy * HOOK, 0), (-sy * HOOK, 0.1), (sy * 0.1, 0.2 + HOOK), align=None)
        body += extrude(Plane(origin=(x_end - CORNER_FREE, sy * half_w, PCB_TOP + 0.05),
                              x_dir=(0, 1, 0), z_dir=(1, 0, 0)) * prof, CORNER_FREE - 0.2)
        # end stop at the far end
        ys = sy * (3.0 + (half_w + 1.0 - 3.0) / 2)
        body += Pos(x_end + 0.5, ys, (FLOOR + RAIL_TOP) / 2) * Box(1.0, half_w + 1.0 - 3.0, RAIL_TOP - FLOOR + 0.01)
        body += Pos(BATT_END - 2.0, sy * 9.0, (FLOOR + RAIL_TOP) / 2) * Box(2.0, 2.0, RAIL_TOP - FLOOR)  # battery posts
    usb_plane = Plane(origin=(-L / 2 - 0.01, 0, USB_Z), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
    body -= extrude(usb_plane * SlotOverall(USB_W, USB_H), USB_WALL + 0.2)

    # --- slide switch: captive slider channel + snug pocket with snap lips
    pocket_back = SW_FACE_Y + SW_D + SW_CLR
    blk_x = CHANNEL_X + 2.0
    blk_top = FLANGE_TOP + 0.2
    body += Pos(SW_X, (Y_IN + pocket_back + 1.0) / 2, (FLOOR + blk_top) / 2) * Box(
        blk_x, pocket_back + 1.0 - Y_IN + 0.01, blk_top - FLOOR)
    # flange channel, open on top: the slider drops into the empty switch bay, slides out
    # through the slot, then the switch goes in behind it and keeps it captive
    body -= Pos(SW_X, (Y_IN + SW_FACE_Y) / 2, (SW_BOT + H) / 2) * Box(
        CHANNEL_X, SW_FACE_Y - Y_IN + 0.01, H - SW_BOT)
    # switch body pocket
    body -= Pos(SW_X, (SW_FACE_Y + pocket_back) / 2, (SW_BOT + H) / 2) * Box(
        SW_L + 2 * SW_CLR, pocket_back - SW_FACE_Y, H - SW_BOT)
    # slot in the back wall for the pins / wires
    body -= Pos(SW_X, pocket_back + 0.5, (SW_Z - 1.0 + H) / 2) * Box(SW_L - 1.6, 1.2, H)
    # snap lips holding the switch down (flat underside, sloped top)
    for sx in (-1, 1):
        xw = SW_X + sx * (SW_L / 2 + SW_CLR)
        prof = Polygon((0, 0), (-sx * 0.35, 0), (0, 0.7), align=None)
        lip = extrude(Plane(origin=(xw, pocket_back - 0.4, SW_BOT + SW_H + 0.05),
                            x_dir=(1, 0, 0), z_dir=(0, -1, 0)) * prof, pocket_back - SW_FACE_Y - 0.8)
        body += lip
    # slot through the wall
    body -= Pos(SW_X, -W / 2 + WALL / 2, SW_Z) * Box(SLOT_X, WALL + 0.4, SLOT_Z)

    # --- button pedestal for a 6x6 tact switch (legs go through the top plate)
    ped = Pos(BTN_X, 0, (FLOOR + PED_TOP) / 2) * Box(8.6, 8.6, PED_TOP - FLOOR + 0.01)
    ped -= Pos(BTN_X, 0, (FLOOR + PED_TOP - 1.2) / 2) * Box(6.6, 6.6, PED_TOP - 1.2 - FLOOR + 0.02)
    ped -= Pos(BTN_X - 4.3, 0, FLOOR + 2.0) * Box(3.0, 5.0, 4.0)        # wire window (-x side)
    ped -= Pos(BTN_X, 0, PED_TOP - 0.25) * Box(6.3, 6.3, 0.51)          # locating pocket
    for a, b in ((TACT_PIN_A, TACT_PIN_B), (TACT_PIN_B, TACT_PIN_A)):
        for sx in (-1, 1):
            for sy in (-1, 1):
                ped -= Pos(BTN_X + sx * a / 2, sy * b / 2, PED_TOP - 0.6) * Cylinder(0.65, 2.0)
    body += ped

    # --- optional screw post (screw from the bottom into the lid boss)
    if SCREW:
        sx, sy = SCREW_XY
        body += Pos(sx, sy, FLOOR) * Cylinder(3.0, 9.0 - FLOOR, align=(Align.CENTER, Align.CENTER, Align.MIN))
        body -= Pos(sx, sy, 0) * Cylinder(1.0, 10, align=(Align.CENTER, Align.CENTER, Align.MIN))
        body -= Pos(sx, sy, -0.01) * Cylinder(1.9, 6.5, align=(Align.CENTER, Align.CENTER, Align.MIN))

    return body



def make_lid():
    lid = soften_bed_edge(rrect(L, W, R, H - SPLIT, SPLIT), H - EDGE, H)
    lid -= rrect(INNER_L, INNER_W, INNER_R, LID_UNDER - SPLIT + 0.01, SPLIT - 0.01)

    lip = rrect(RAB_L - 2 * CLR, RAB_W - 2 * CLR, RAB_R - CLR, LIP_H + 0.01, SPLIT - LIP_H)
    lip = chamfer(lip.edges().group_by(Axis.Z)[0], LIP_LEAD)
    lip -= rrect(INNER_L + 2 * CLR, INNER_W + 2 * CLR, INNER_R + CLR, LIP_H + 0.02, SPLIT - LIP_H - 0.01)
    lip += snap_ring(W / 2 - SHELL - CLR, L / 2 - SHELL - CLR, SNAP_BEAD + CLR, BEAD_LONG, BEAD_SHORT, SNAP_Z)
    # gap for the body's key rib
    lip -= Pos(L / 2 - SHELL, KEY_Y, SPLIT - LIP_H / 2) * Box(3.0, KEY_W + 0.6, LIP_H + 0.2)
    lid += lip

    # button bore + guide sleeve
    r_bore = CAP_D / 2 + CAP_CLR
    lid += Pos(BTN_X, 0, SLEEVE_BOT) * Cylinder(r_bore + 1.0, LID_UNDER - SLEEVE_BOT + 0.01,
                                                 align=(Align.CENTER, Align.CENTER, Align.MIN))
    lid -= Pos(BTN_X, 0, SLEEVE_BOT - 0.01) * Cylinder(r_bore, H, align=(Align.CENTER, Align.CENTER, Align.MIN))
    lid -= extrude(Plane(origin=(BTN_X, 0, H + 0.01), z_dir=(0, 0, -1)) * Circle(r_bore + 0.51), 0.52, taper=45)

    # battery hold-down ribs
    for sy in (-1, 1):
        lid += Pos(BATT_END - 15.0, sy * 6.0, LID_UNDER - 0.3) * Box(26.0, 1.2, 0.61)

    if SCREW:
        sx, sy = SCREW_XY
        lid += Pos(sx, sy, 9.1) * Cylinder(2.5, LID_UNDER - 9.1 + 0.01, align=(Align.CENTER, Align.CENTER, Align.MIN))
        lid -= Pos(sx, sy, 9.0) * Cylinder(0.7, 5.8, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return lid


def make_cap():
    """Flat top with a chamfered rim, and a socket that centres it on the plunger.

    Printed top face down, so the top comes out bed-smooth.
    """
    top = H + CAP_PROUD
    cap = Pos(BTN_X, 0, CAP_BOT) * Cylinder(CAP_D / 2, top - CAP_BOT, align=(Align.CENTER, Align.CENTER, Align.MIN))
    cap = chamfer(cap.edges().group_by(Axis.Z)[-1], CAP_EDGE)
    cap += Pos(BTN_X, 0, CAP_BOT + TAB_T / 2) * Box(TAB_W, 2 * TAB_REACH, TAB_T)
    cap -= Pos(BTN_X, 0, CAP_BOT - 0.01) * Cylinder(CAP_SOCKET_D / 2, CAP_SOCKET_H + 0.01,
                                                    align=(Align.CENTER, Align.CENTER, Align.MIN))
    return cap


def make_slider():
    """Captive cap over the slide switch's handle, after the one in spotify-thing.

    Its plate sits behind the wall, too big to pass the slot; the rounded knob stands
    out through the slot. The handle's socket is open on top and funnels out at the
    mouth, but only inside the case, so the switch drops onto it from above.
    """
    flange = Pos(SW_X, Y_IN + FLANGE_T / 2, (FLANGE_BOT + FLANGE_TOP) / 2) * Box(
        FLANGE_X, FLANGE_T, FLANGE_TOP - FLANGE_BOT)
    flange = fillet(flange.edges().filter_by(Axis.Y), 0.6)
    grip_plane = Plane(origin=(SW_X, Y_IN, SW_Z), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
    grip = extrude(grip_plane * RectangleRounded(GRIP_X, GRIP_Z, 0.9), WALL + GRIP_PROUD)
    grip = fillet(grip.edges().group_by(Axis.Y)[0], 0.6)
    s = flange + grip
    y_back = Y_IN + FLANGE_T
    sock_bot = SW_Z - HANDLE_HOLE / 2
    s -= Pos(SW_X, y_back - SOCKET_LEN / 2 + 0.005, (sock_bot + FLANGE_TOP + 1) / 2) * Box(
        HANDLE_HOLE, SOCKET_LEN + 0.01, FLANGE_TOP + 1 - sock_bot)
    # funnel at the top of the plate
    funnel = Polygon((-HANDLE_HOLE / 2, 0), (HANDLE_HOLE / 2, 0),
                     (HANDLE_HOLE / 2 + FUNNEL, FUNNEL), (-HANDLE_HOLE / 2 - FUNNEL, FUNNEL), align=None)
    s -= extrude(Plane(origin=(SW_X, y_back + 0.01, FLANGE_TOP - FUNNEL), x_dir=(1, 0, 0), z_dir=(0, -1, 0)) * funnel,
                 FLANGE_T + 0.02)
    return s - make_flag()


def make_flag():
    """Coloured patch on the slider plate beside the knob, on the side away from ON.

    When the knob is pushed to ON, this part of the plate lines up with the open end of the
    slot and shows; at OFF it is hidden behind the wall and the slot looks dark.
    """
    side = -ON_TOWARD
    x_in = GRIP_X / 2 + 0.2                 # clear of the knob's running gap
    x_out = FLANGE_X / 2
    return Pos(SW_X + side * (x_in + x_out) / 2, Y_IN + FLAG_T / 2, (FLANGE_BOT + FLANGE_TOP) / 2) * Box(
        x_out - x_in, FLAG_T, FLANGE_TOP - FLANGE_BOT)
