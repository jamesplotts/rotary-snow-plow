"""Builds a museum-grade 3D model of Union Pacific Rotary Snow Plow #03005 / #074 / #900074
(built December 1922 by ALCO / Cooke Works, c/n 58636, Leslie-patent 10-scoop steam rotary)
from the UtahRails.net UP #074 folio elevation drawing and surviving ALCO-Cooke Leslie prototypes
(D&RGW OM / OY close-up construction details).

    blender -b --python-exit-code 1 -P rotary_up900074.py -- <out_dir> [--tex-dir <dir>] [--save-blend <file.blend>] [--no-preview]

Key blueprint dimensions (UP Diagram ~074):
  - Total length (rear end sill to rotor nose cone tip): 39'-10 3/4" (12.160 m)
  - Rear end sill to rear truck centre:                  12'-0 3/4"  ( 3.677 m)
  - Truck centres:                                       17'-6"      ( 5.334 m)
  - Front truck centre to front of scoop hood:            9'-1 1/2"  ( 2.781 m)
  - Rotor nose cone projection ahead of hood lip:           14 1/2"  ( 0.368 m)
  - Wheelbases: rear 4'-8" (1.422 m), front 4'-6" (1.372 m), 33" wheels
  - Rail top to rotor shaft centre:                       6'-1 1/8"  ( 1.857 m)
  - Rail top to top of scoop hood opening:               11'-10 7/8" ( 3.629 m)
  - Rail top to top of pilot house (overall height):     16'-3 1/2"  ( 4.966 m)

Coordinate system: metres, +Y forward (toward rotary wheel), +Z up, rail top z = 0,
Y = 0 midway between the two truck centres (20.8125 ft ahead of the rear end sill).

Exports Railroader-ready triangulated Wavefront OBJs with UVs, normals and materials:
  - up900074-body.obj   : steel frame, flanger, wood boiler house, pilot house, exposed cylindrical
                          rotor drum + flared rounded-corner scoop cowl + tubular brace struts,
                          headlight, smokestack, whistle/valves, ladders, handrails & glass
  - up900074-rotor.obj  : 10-scoop ALCO-Cooke Leslie cutting wheel centred at (0,0,0) for spinning
  - up900074-chute.obj  : top snow discharge chute & deflector centred at drum pivot (0,0,0)
  - up900074-trucks.obj : heavy 4-wheel rotary trucks (preview / optional custom trucks)
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

ARGS = sys.argv[sys.argv.index("--") + 1:]
OUT = ARGS[0]
TEX_DIR = None
SAVE_BLEND = None
DO_PREVIEW = True

idx = 1
while idx < len(ARGS):
    if ARGS[idx] == "--tex-dir" and idx + 1 < len(ARGS):
        TEX_DIR = ARGS[idx + 1]
        idx += 1
    elif ARGS[idx] == "--save-blend" and idx + 1 < len(ARGS):
        SAVE_BLEND = ARGS[idx + 1]
        idx += 1
    elif ARGS[idx] == "--no-preview":
        DO_PREVIEW = False
    idx += 1

os.makedirs(OUT, exist_ok=True)

FT = 0.3048
IN = FT / 12.0

# Blueprint horizontal stations (feet from rear end sill -> metres centred between trucks)
REAR_TRUCK_FT = 12.0 + 0.75 / 12.0          # 12'-0 3/4"
TRUCK_SEP_FT = 17.5                          # 17'-6"
FRONT_TRUCK_FT = REAR_TRUCK_FT + TRUCK_SEP_FT  # 29'-6 3/4"
MID_FT = 0.5 * (REAR_TRUCK_FT + FRONT_TRUCK_FT)  # 20.8125 ft
HOOD_FRONT_FT = FRONT_TRUCK_FT + 9.0 + 1.5 / 12.0  # 38'-8 1/4"
CONE_TIP_FT = HOOD_FRONT_FT + 14.5 / 12.0          # 39'-10 3/4" EXACT!


def Y(ft_from_rear):
    return (ft_from_rear - MID_FT) * FT


def Z(ft):
    return ft * FT


# Vertical & lateral blueprint constants (metres)
DECK_Z = Z(4.65)                    # top of steel underframe deck (1.417 m)
SILL_BOT_Z = Z(3.05)                # bottom of side sills (0.930 m)
HOUSE_HW = 0.5 * (9.0 * FT + 8.0 * IN)    # 9'-8" wide wooden boiler house (hw = 1.473 m)
HOUSE_EAVE_Z = Z(11.95)             # 3.642 m
HOUSE_CROWN_Z = Z(13.68)            # 4.170 m

CAB_HW = 0.5 * (10.0 * FT + 2.0 * IN)     # 10'-2" wide elevated pilot house (hw = 1.549 m)
CAB_EAVE_Z = Z(15.42)               # 4.700 m
CAB_CROWN_Z = 16.0 * FT + 3.5 * IN  # 16'-3 1/2" = 4.966 m EXACT!

HUB_Z = 6.0 * FT + 1.125 * IN       # 6'-1 1/8" = 1.8574 m EXACT!
HOOD_TOP_Z = 11.0 * FT + 10.875 * IN  # 11'-10 7/8" = 3.6290 m EXACT!
HOOD_BOT_Z = Z(0.45)                # 0.137 m (just above railhead!)
HOOD_HW = 0.5 * (11.0 * FT + 4.0 * IN)  # 11'-4" wide scoop cowl (hw = 1.727 m)
DRUM_R_OUT = 1.66                   # outer cylindrical steel rotor drum radius
DRUM_R_IN = 1.60                    # inner drum cavity radius
ROTOR_R = 1.56                      # 10'-3" cutting wheel radius inside drum

HOUSE_REAR_Y = Y(0.0)
HOUSE_FRONT_Y = Y(26.7)
CAB_REAR_Y = Y(26.7)
CAB_FRONT_Y = Y(33.75)
DRUM_REAR_Y = Y(33.58)
COWL_REAR_Y = Y(36.15)              # exposed cylindrical drum from 33.58 to 36.15 ft!
HOOD_FRONT_Y = Y(HOOD_FRONT_FT)     # +5.448 m (flared cowl 36.15 .. 38.69 ft = ~0.77 m deep!)
ROTOR_PIVOT_Y = Y(36.85)            # rotor hub plane cleanly inside cowl & drum
CHUTE_PIVOT_Y = Y(35.35)            # drum centreline under snow discharge chute
CHUTE_PIVOT_Z = HUB_Z + DRUM_R_OUT - 0.06  # horizontal flip-pivot pin on top of cylindrical drum (3.4574 m)
CONE_TIP_Y = Y(CONE_TIP_FT)         # +5.817 m

RNG = random.Random(900074)
MAT_NAMES = (
    "paint_body", "wood_trim", "paint_steel", "rotor_steel", "roof",
    "brass", "glass", "glass_lit", "dark_int",
    "cab_green", "red_lever", "fire_glow",
)


# ==============================================================================
# BMESH GEOMETRY KERNEL
# ==============================================================================
class MeshGroup:
    def __init__(self, name):
        self.name = name
        self.bms = {}
        self.uvs = {}
        for m in MAT_NAMES:
            bm = bmesh.new()
            self.bms[m] = bm
            self.uvs[m] = bm.loops.layers.uv.new("UVMap")

    def apply_uv(self, mat, faces, grain="Z", scale=0.65, offset=(0.0, 0.0)):
        uv_layer = self.uvs[mat]
        ou, ov = offset
        for f in faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for loop in f.loops:
                co = loop.vert.co
                if grain == "Y":
                    u, v = (co.y, co.z) if ax >= ay and ax >= az else ((co.y, co.x) if az >= ax and az >= ay else (co.x, co.z))
                elif grain == "X":
                    u, v = (co.x, co.z) if ay >= ax and ay >= az else ((co.x, co.y) if az >= ax and az >= ay else (co.y, co.z))
                else:
                    u, v = (co.y, co.z) if ax >= ay and ax >= az else ((co.x, co.z) if ay >= ax and ay >= az else (co.x, co.y))
                loop[uv_layer].uv = (u * scale + ou, v * scale + ov)

    def box(self, mat, x0, x1, y0, y1, z0, z1, bevel=0.0, grain="Z", uv_scale=0.65, uv_off=(0.0, 0.0), smooth=False):
        x0, x1 = (x0, x1) if x0 <= x1 else (x1, x0)
        y0, y1 = (y0, y1) if y0 <= y1 else (y1, y0)
        z0, z1 = (z0, z1) if z0 <= z1 else (z1, z0)
        dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
        if dx < 1e-5 or dy < 1e-5 or dz < 1e-5:
            return
        bm = self.bms[mat]
        M = Matrix.Translation((0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1))) @ Matrix.Diagonal((dx, dy, dz, 1.0))
        ret = bmesh.ops.create_cube(bm, size=1.0, matrix=M)
        vset = set(ret["verts"])
        faces = [f for f in bm.faces if all(v in vset for v in f.verts)]
        if bevel > 0.0:
            b = min(bevel, dx * 0.28, dy * 0.28, dz * 0.28)
            if b > 0.0005:
                edges = list({e for f in faces for e in f.edges})
                bev = bmesh.ops.bevel(bm, geom=edges, offset=b, offset_type="OFFSET", segments=1,
                                      profile=0.5, affect="EDGES", clamp_overlap=True)
                faces = list({f for v in bev["verts"] if v.is_valid for f in v.link_faces if f.is_valid})
        bmesh.ops.recalc_face_normals(bm, faces=faces)
        for f in faces:
            f.smooth = smooth
        self.apply_uv(mat, faces, grain=grain, scale=uv_scale, offset=uv_off)

    def quad_extrude(self, mat, pts_2d, axis, a0, a1, bevel=0.0, grain="Y", uv_scale=0.65, smooth=False):
        a0, a1 = (a0, a1) if a0 <= a1 else (a1, a0)
        bm = self.bms[mat]
        n = len(pts_2d)
        area = sum(pts_2d[k][0] * pts_2d[(k + 1) % n][1] - pts_2d[(k + 1) % n][0] * pts_2d[k][1] for k in range(n))
        if area < 0:
            pts_2d = list(reversed(pts_2d))

        def to3(p, a):
            if axis == "X":
                return (a, p[0], p[1])
            elif axis == "Y":
                return (p[0], a, p[1])
            return (p[0], p[1], a)

        v0 = [bm.verts.new(to3(p, a0)) for p in pts_2d]
        v1 = [bm.verts.new(to3(p, a1)) for p in pts_2d]
        faces = [bm.faces.new(tuple(reversed(v0))), bm.faces.new(tuple(v1))]
        for k in range(n):
            kn = (k + 1) % n
            faces.append(bm.faces.new((v0[k], v0[kn], v1[kn], v1[k])))
        if bevel > 0.0:
            edges = list({e for f in faces for e in f.edges})
            bev = bmesh.ops.bevel(bm, geom=edges, offset=bevel, offset_type="OFFSET", segments=1,
                                  profile=0.5, affect="EDGES", clamp_overlap=True)
            faces = list({f for v in bev["verts"] if v.is_valid for f in v.link_faces if f.is_valid})
        bmesh.ops.recalc_face_normals(bm, faces=faces)
        for f in faces:
            f.smooth = smooth
        self.apply_uv(mat, faces, grain=grain, scale=uv_scale)

    def cylinder(self, mat, p0, p1, r0, r1=None, segs=16, cap0=True, cap1=True, smooth=True, uv_scale=1.0):
        if r1 is None:
            r1 = r0
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        if d.length < 1e-5:
            return
        bm = self.bms[mat]
        axis = d.normalized()
        up = Vector((0, 0, 1)) if abs(axis.z) < 0.9 else Vector((1, 0, 0))
        t1 = axis.cross(up).normalized()
        t2 = axis.cross(t1).normalized()
        ring0, ring1 = [], []
        for k in range(segs):
            ang = 2.0 * math.pi * k / segs
            n = t1 * math.cos(ang) + t2 * math.sin(ang)
            ring0.append(bm.verts.new(p0 + n * r0))
            ring1.append(bm.verts.new(p1 + n * r1))
        side_f, cap_f = [], []
        for k in range(segs):
            kn = (k + 1) % segs
            side_f.append(bm.faces.new((ring0[k], ring0[kn], ring1[kn], ring1[k])))
        if cap0 and r0 > 1e-5:
            cap_f.append(bm.faces.new(tuple(reversed(ring0))))
        if cap1 and r1 > 1e-5:
            cap_f.append(bm.faces.new(tuple(ring1)))
        bmesh.ops.recalc_face_normals(bm, faces=side_f + cap_f)
        uv_layer = self.uvs[mat]
        for f in side_f:
            f.smooth = smooth
            for loop in f.loops:
                rel = loop.vert.co - p0
                u = rel.dot(axis) * uv_scale
                ang = math.atan2(rel.dot(t2), rel.dot(t1)) / (2.0 * math.pi)
                loop[uv_layer].uv = (u, ang * max(r0, r1) * 6.0 * uv_scale)
        for f in cap_f:
            f.smooth = False
            for loop in f.loops:
                rel = loop.vert.co - p0
                loop[uv_layer].uv = (rel.dot(t1) * uv_scale, rel.dot(t2) * uv_scale)

    def hollow_cylinder(self, mat, p0, p1, r_in, r_out, segs=36, smooth=True, uv_scale=0.6):
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        if d.length < 1e-5:
            return
        bm = self.bms[mat]
        axis = d.normalized()
        up = Vector((0, 0, 1)) if abs(axis.z) < 0.9 else Vector((1, 0, 0))
        t1 = axis.cross(up).normalized()
        t2 = axis.cross(t1).normalized()
        o0, o1, i0, i1 = [], [], [], []
        for k in range(segs):
            ang = 2.0 * math.pi * k / segs
            n = t1 * math.cos(ang) + t2 * math.sin(ang)
            o0.append(bm.verts.new(p0 + n * r_out))
            o1.append(bm.verts.new(p1 + n * r_out))
            i0.append(bm.verts.new(p0 + n * r_in))
            i1.append(bm.verts.new(p1 + n * r_in))
        side_f, end_f = [], []
        for k in range(segs):
            kn = (k + 1) % segs
            side_f.append(bm.faces.new((o0[k], o0[kn], o1[kn], o1[k])))
            side_f.append(bm.faces.new((i0[kn], i0[k], i1[k], i1[kn])))
            end_f.append(bm.faces.new((o0[kn], o0[k], i0[k], i0[kn])))
            end_f.append(bm.faces.new((o1[k], o1[kn], i1[kn], i1[k])))
        bmesh.ops.recalc_face_normals(bm, faces=side_f + end_f)
        uv_layer = self.uvs[mat]
        for f in side_f:
            f.smooth = smooth
            for loop in f.loops:
                rel = loop.vert.co - p0
                ang = math.atan2(rel.dot(t2), rel.dot(t1)) / (2.0 * math.pi)
                loop[uv_layer].uv = (rel.dot(axis) * uv_scale, ang * r_out * 6.28 * uv_scale)
        for f in end_f:
            f.smooth = False
            for loop in f.loops:
                rel = loop.vert.co - p0
                loop[uv_layer].uv = (rel.dot(t1) * uv_scale, rel.dot(t2) * uv_scale)

    def tube(self, mat, pts, radius, segs=10, cap=True, smooth=True):
        pts = [Vector(p) for p in pts]
        if len(pts) < 2:
            return
        expanded = [pts[0]]
        for k in range(1, len(pts) - 1):
            p_prev, p_cur, p_next = pts[k - 1], pts[k], pts[k + 1]
            d1, d2 = p_prev - p_cur, p_next - p_cur
            fillet = min(radius * 2.2, d1.length * 0.35, d2.length * 0.35)
            if fillet > 1e-4:
                pin = p_cur + d1.normalized() * fillet
                pout = p_cur + d2.normalized() * fillet
                pmid = (pin + pout) * 0.25 + p_cur * 0.5
                expanded.extend([pin, pmid, pout])
            else:
                expanded.append(p_cur)
        expanded.append(pts[-1])
        bm = self.bms[mat]
        rings = []
        prev_t1 = None
        for idx_p, p in enumerate(expanded):
            if idx_p == 0:
                tan = (expanded[1] - expanded[0]).normalized()
            elif idx_p == len(expanded) - 1:
                tan = (expanded[-1] - expanded[-2]).normalized()
            else:
                tan = (expanded[idx_p] - expanded[idx_p - 1]).normalized() + (expanded[idx_p + 1] - expanded[idx_p]).normalized()
                tan = tan.normalized() if tan.length > 1e-5 else Vector((0, 0, 1))
            if prev_t1 is None:
                up = Vector((0, 0, 1)) if abs(tan.z) < 0.9 else Vector((1, 0, 0))
                t1 = tan.cross(up).normalized()
            else:
                t1 = prev_t1 - tan * prev_t1.dot(tan)
                t1 = t1.normalized() if t1.length > 1e-5 else tan.cross(Vector((1, 0, 0))).normalized()
            t2 = tan.cross(t1).normalized()
            prev_t1 = t1
            rings.append([bm.verts.new(p + (t1 * math.cos(2 * math.pi * k / segs) + t2 * math.sin(2 * math.pi * k / segs)) * radius)
                          for k in range(segs)])
        side_f, cap_f = [], []
        for idx_r in range(len(rings) - 1):
            r0, r1 = rings[idx_r], rings[idx_r + 1]
            for k in range(segs):
                kn = (k + 1) % segs
                side_f.append(bm.faces.new((r0[k], r0[kn], r1[kn], r1[k])))
        if cap:
            cap_f.append(bm.faces.new(tuple(reversed(rings[0]))))
            cap_f.append(bm.faces.new(tuple(rings[-1])))
        bmesh.ops.recalc_face_normals(bm, faces=side_f + cap_f)
        uv_layer = self.uvs[mat]
        for f in side_f:
            f.smooth = smooth
            for loop in f.loops:
                co = loop.vert.co
                loop[uv_layer].uv = (co.y * 2.0, (co.x + co.z) * 2.0)
        for f in cap_f:
            f.smooth = False
            for loop in f.loops:
                loop[uv_layer].uv = (0.5, 0.5)

    def torus(self, mat, center, normal_axis, major_r, minor_r, maj_segs=28, min_segs=8):
        bm = self.bms[mat]
        center = Vector(center)
        axis = Vector(normal_axis).normalized()
        up = Vector((0, 0, 1)) if abs(axis.z) < 0.9 else Vector((1, 0, 0))
        t1 = axis.cross(up).normalized()
        t2 = axis.cross(t1).normalized()
        rings = []
        for i in range(maj_segs):
            th = 2.0 * math.pi * i / maj_segs
            rd = t1 * math.cos(th) + t2 * math.sin(th)
            rc = center + rd * major_r
            rings.append([bm.verts.new(rc + (rd * math.cos(2 * math.pi * j / min_segs) + axis * math.sin(2 * math.pi * j / min_segs)) * minor_r)
                          for j in range(min_segs)])
        faces = []
        for i in range(maj_segs):
            inext = (i + 1) % maj_segs
            for j in range(min_segs):
                jnext = (j + 1) % min_segs
                faces.append(bm.faces.new((rings[i][j], rings[inext][j], rings[inext][jnext], rings[i][jnext])))
        bmesh.ops.recalc_face_normals(bm, faces=faces)
        uv_layer = self.uvs[mat]
        for f in faces:
            f.smooth = True
            for loop in f.loops:
                loop[uv_layer].uv = (0.5, 0.5)

    def rivet(self, mat, pos, normal, radius=0.013, height=0.009, segs=6):
        p, n = Vector(pos), Vector(normal).normalized()
        p_mid = p + n * (height * 0.55)
        p_top = p + n * height
        up = Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))
        t1 = n.cross(up).normalized()
        t2 = n.cross(t1).normalized()
        bm = self.bms[mat]
        r0 = [bm.verts.new(p + (t1 * math.cos(2 * math.pi * k / segs) + t2 * math.sin(2 * math.pi * k / segs)) * radius) for k in range(segs)]
        r1 = [bm.verts.new(p_mid + (t1 * math.cos(2 * math.pi * k / segs) + t2 * math.sin(2 * math.pi * k / segs)) * (radius * 0.7)) for k in range(segs)]
        vt = bm.verts.new(p_top)
        faces = []
        for k in range(segs):
            kn = (k + 1) % segs
            faces.append(bm.faces.new((r0[k], r0[kn], r1[kn], r1[k])))
            faces.append(bm.faces.new((r1[k], r1[kn], vt)))
        bmesh.ops.recalc_face_normals(bm, faces=faces)
        uv_layer = self.uvs[mat]
        for f in faces:
            f.smooth = True
            for loop in f.loops:
                loop[uv_layer].uv = (0.5, 0.5)

    def grab_iron(self, mat, p0, p1, normal, standoff=0.06, radius=0.012):
        p0, p1, n = Vector(p0), Vector(p1), Vector(normal).normalized()
        for pt in (p0, p1):
            self.rivet(mat, pt, n, radius=0.018, height=0.010, segs=6)
        self.tube(mat, [p0 + n * 0.005, p0 + n * standoff, p1 + n * standoff, p1 + n * 0.005], radius=radius, segs=8)

    def arched_roof_with_gables(self, roof_mat, gable_mat, half_w, y0, y1, z_eave, z_crown,
                                thick=0.075, segs=20, overhang_x=0.13, overhang_y0=0.08, overhang_y1=0.08):
        """Smooth locomotive barrel roof PLUS solid arched wooden gable fill walls at y0 & y1
        so no sky gap ever appears under the curved roof arch."""
        bm = self.bms[roof_mat]
        hw = half_w + overhang_x
        rise = z_crown - z_eave
        ys0, ys1 = y0 - overhang_y0, y1 + overhang_y1
        top_pts, bot_pts = [], []
        for k in range(segs + 1):
            t = -1.0 + 2.0 * k / segs
            px = t * hw
            pz = z_eave + rise * (1.0 - t * t)
            top_pts.append((px, pz))
            bot_pts.append((px, pz - thick))
        poly = top_pts + list(reversed(bot_pts))
        v0 = [bm.verts.new((p[0], ys0, p[1])) for p in poly]
        v1 = [bm.verts.new((p[0], ys1, p[1])) for p in poly]
        n = len(poly)
        side_f, end_f = [], []
        for k in range(n):
            kn = (k + 1) % n
            side_f.append(bm.faces.new((v0[k], v0[kn], v1[kn], v1[k])))
        end_f.append(bm.faces.new(tuple(reversed(v0))))
        end_f.append(bm.faces.new(tuple(v1)))
        bmesh.ops.recalc_face_normals(bm, faces=side_f + end_f)
        for f in side_f:
            f.smooth = True
        for f in end_f:
            f.smooth = False
        self.apply_uv(roof_mat, side_f + end_f, grain="Y", scale=0.5)

        # Solid arched gable walls closing y0 and y1 tightly up to underside of roof arch
        gable_pts = [(-half_w, z_eave - 0.05)]
        for k in range(segs + 1):
            t = -1.0 + 2.0 * k / segs
            px = t * half_w
            t_roof = px / hw
            pz = z_eave + rise * (1.0 - t_roof * t_roof) - thick * 0.5
            gable_pts.append((px, pz))
        gable_pts.append((half_w, z_eave - 0.05))
        self.quad_extrude(gable_mat, gable_pts, "Y", y0, y0 + 0.08, grain="Z", uv_scale=0.55)
        self.quad_extrude(gable_mat, gable_pts, "Y", y1 - 0.08, y1, grain="Z", uv_scale=0.55)

    def to_blender_object(self, mats_dict, location=(0, 0, 0)):
        obs = []
        for mname in MAT_NAMES:
            bm = self.bms[mname]
            if len(bm.verts) == 0:
                bm.free()
                continue
            me = bpy.data.meshes.new(f"{self.name}_{mname}")
            bm.to_mesh(me)
            bm.free()
            me.materials.append(mats_dict[mname])
            ob = bpy.data.objects.new(f"{self.name}_{mname}", me)
            bpy.context.collection.objects.link(ob)
            obs.append(ob)
        bpy.ops.object.select_all(action="DESELECT")
        for ob in obs:
            ob.select_set(True)
        bpy.context.view_layer.objects.active = obs[0]
        if len(obs) > 1:
            bpy.ops.object.join()
        obj = bpy.context.active_object
        obj.name = self.name
        obj.location = location
        return obj


# ==============================================================================
# 1. HEAVY STEEL UNDERFRAME, FLANGER, AIR TANKS & REAR COUPLER GEAR
# ==============================================================================
def build_underframe(G):
    y_rear = HOUSE_REAR_Y
    y_front = Y(33.4)
    sill_hw = HOUSE_HW + 0.035

    for sx in (-1, 1):
        xo = sx * sill_hw
        xi = sx * (sill_hw - 0.14)
        G.box("paint_steel", xo, xi, y_rear, y_front, DECK_Z - 0.055, DECK_Z, bevel=0.004, grain="Y")
        G.box("paint_steel", xo, xi, y_rear, y_front, SILL_BOT_Z, SILL_BOT_Z + 0.055, bevel=0.004, grain="Y")
        G.box("paint_steel", sx * (sill_hw - 0.015), sx * (sill_hw - 0.055), y_rear, y_front, SILL_BOT_Z + 0.05, DECK_Z - 0.05, grain="Y")
        for ty_ft in (REAR_TRUCK_FT, FRONT_TRUCK_FT):
            ty = Y(ty_ft)
            G.box("paint_steel", xo, xi, ty - 0.85, ty + 0.85, SILL_BOT_Z - 0.16, SILL_BOT_Z + 0.02, bevel=0.005, grain="Y")
        yr = y_rear + 0.25
        while yr < y_front - 0.20:
            G.rivet("paint_steel", (xo, yr, DECK_Z - 0.12), (sx, 0, 0), radius=0.012, height=0.008)
            G.rivet("paint_steel", (xo, yr, SILL_BOT_Z + 0.12), (sx, 0, 0), radius=0.012, height=0.008)
            yr += 0.34

    G.box("paint_steel", -sill_hw + 0.12, sill_hw - 0.12, y_rear + 0.08, y_front, DECK_Z - 0.12, DECK_Z, bevel=0.004, grain="Y")
    G.box("paint_steel", -0.32, 0.32, y_rear, Y(34.6), SILL_BOT_Z - 0.18, DECK_Z - 0.10, bevel=0.005, grain="Y")
    for ty_ft in (REAR_TRUCK_FT, FRONT_TRUCK_FT):
        ty = Y(ty_ft)
        G.box("paint_steel", -sill_hw + 0.05, sill_hw - 0.05, ty - 0.28, ty + 0.28, SILL_BOT_Z - 0.14, DECK_Z - 0.10, bevel=0.004, grain="X")
        G.cylinder("paint_steel", (0, ty, SILL_BOT_Z - 0.14), (0, ty, SILL_BOT_Z - 0.24), 0.24, 0.22, segs=16)

    # Rear End Sill, Coupler Pocket, Poling Pockets & Cut Lever
    G.box("paint_steel", -sill_hw - 0.02, sill_hw + 0.02, y_rear - 0.12, y_rear + 0.14, SILL_BOT_Z - 0.08, DECK_Z + 0.02, bevel=0.005, grain="X")
    G.box("paint_steel", -0.38, 0.38, y_rear - 0.28, y_rear, 0.72, 1.18, bevel=0.006, grain="X")
    for sx in (-1, 1):
        px = sx * (sill_hw - 0.14)
        G.cylinder("paint_steel", (px, y_rear - 0.12, 1.05), (px, y_rear - 0.19, 1.05), 0.06, 0.048, segs=12)
        G.torus("paint_steel", (px, y_rear - 0.19, 1.05), (0, -1, 0), 0.038, 0.011, maj_segs=14, min_segs=6)
    G.tube("paint_steel", [
        (-sill_hw + 0.10, y_rear - 0.18, 0.72),
        (-sill_hw + 0.10, y_rear - 0.18, 1.02),
        (-0.22, y_rear - 0.18, 1.02),
        (0.0, y_rear - 0.28, 0.96),
    ], radius=0.013, segs=8)

    # Under-frame Twin Air Brake Reservoirs & Piping
    for sx in (-1, 1):
        G.cylinder("paint_steel", (sx * 0.78, Y(15.2), SILL_BOT_Z - 0.14), (sx * 0.78, Y(20.4), SILL_BOT_Z - 0.14), 0.24, 0.24, segs=16)
        for sy_ft in (16.0, 17.8, 19.6):
            G.torus("paint_steel", (sx * 0.78, Y(sy_ft), SILL_BOT_Z - 0.14), (0, 1, 0), 0.245, 0.016, maj_segs=16, min_segs=6)
        G.tube("paint_steel", [(sx * 0.42, y_rear - 0.10, SILL_BOT_Z - 0.08), (sx * 0.42, Y(32.5), SILL_BOT_Z - 0.08)], radius=0.018, segs=8)

    # Under-Frame Snow Flanger & Air-Cylinder Drop Mechanism (Blueprint exact 22.3..25.6 ft!)
    fl_y0, fl_y1 = Y(22.4), Y(25.2)
    fl_bot = Z(0.32)
    for sx in (-1, 1):
        pts = [(sx * 0.06, fl_y1), (sx * 1.18, fl_y0 + 0.10), (sx * 1.18, fl_y0), (sx * 0.06, fl_y1 - 0.10)]
        G.quad_extrude("paint_steel", pts, "Z", fl_bot, fl_bot + 0.42, bevel=0.005, grain="X")
        G.box("paint_steel", sx * 0.88, sx * 0.96, fl_y0, fl_y1, fl_bot + 0.05, fl_bot + 0.56, bevel=0.008, grain="Y")
        G.cylinder("paint_steel", (sx * 0.70, fl_y0 + 0.18, fl_bot + 0.45), (sx * 0.70, Y(21.2), SILL_BOT_Z - 0.04), 0.032, 0.032, segs=8)
    G.cylinder("paint_steel", (0.0, Y(23.8), fl_bot + 0.40), (0.0, Y(23.8), SILL_BOT_Z + 0.05), 0.13, 0.13, segs=12)
    G.cylinder("paint_steel", (0.0, Y(23.8), fl_bot + 0.12), (0.0, Y(23.8), fl_bot + 0.45), 0.045, 0.045, segs=10)

    # Front Rail-Clearing Ice-Cutter Shoes
    for sx in (-1, 1):
        rx = sx * 0.72
        G.box("paint_steel", rx - 0.08, rx + 0.08, Y(32.9), Y(33.7), 0.12, 0.52, bevel=0.006, grain="Y")
        G.cylinder("paint_steel", (rx, Y(33.2), 0.48), (rx, Y(32.5), SILL_BOT_Z), 0.035, 0.035, segs=8)


# ==============================================================================
# 2. HOLLOW WOODEN BOILER HOUSE & PILOT HOUSE + SEAFOAM-GREEN INTERIOR & BOILER
# ==============================================================================
def add_side_wall_with_openings(G, sx, wall_x, y0, y1, z0, z1, openings):
    """Builds a true hollow 2-layer side wall (exterior vertical siding `paint_body`,
    interior seafoam-green vertical siding `cab_green`) with clean rectangular cutouts
    for every window/door opening [(oy0, oy1, oz0, oz1), ...] sorted by oy0."""
    t_ext = 0.055
    t_int = 0.040
    xe0, xe1 = sorted((sx * (wall_x - t_ext), sx * wall_x))
    xi0, xi1 = sorted((sx * (wall_x - t_ext - t_int), sx * (wall_x - t_ext)))

    ops = sorted(openings, key=lambda o: o[0])
    iy_min, iy_max = y0 + 0.06, y1 - 0.06

    def int_box(ay0, ay1, az0, az1):
        by0, by1 = max(ay0, iy_min), min(ay1, iy_max)
        if by1 > by0 + 1e-4 and az1 > az0 + 1e-4:
            G.box("cab_green", xi0, xi1, by0, by1, az0, az1, grain="Z", uv_scale=0.65)

    cur_y = y0
    for oy0, oy1, oz0, oz1 in ops:
        if oy0 > cur_y + 1e-4:
            G.box("paint_body", xe0, xe1, cur_y, oy0, z0, z1, grain="Z", uv_scale=0.55)
            int_box(cur_y, oy0, z0, z1)
        # Below opening
        if oz0 > z0 + 1e-4:
            G.box("paint_body", xe0, xe1, oy0, oy1, z0, oz0, grain="Z", uv_scale=0.55)
            int_box(oy0, oy1, z0, oz0)
        # Above opening
        if z1 > oz1 + 1e-4:
            G.box("paint_body", xe0, xe1, oy0, oy1, oz1, z1, grain="Z", uv_scale=0.55)
            int_box(oy0, oy1, oz1, z1)
        cur_y = oy1
    if y1 > cur_y + 1e-4:
        G.box("paint_body", xe0, xe1, cur_y, y1, z0, z1, grain="Z", uv_scale=0.55)
        int_box(cur_y, y1, z0, z1)


def add_end_wall_with_openings(G, sy, wall_y, x0, x1, z0, z1, openings):
    """Builds a true hollow 2-layer front/rear end wall (exterior `paint_body`,
    interior `cab_green` recessed safely inside side walls) with clean cutouts [(ox0, ox1, oz0, oz1), ...]."""
    t_ext = 0.055
    t_int = 0.040
    ye0, ye1 = sorted((wall_y - sy * t_ext, wall_y))
    yi0, yi1 = sorted((wall_y - sy * (t_ext + t_int), wall_y - sy * t_ext))
    ix_min, ix_max = x0 + 0.06, x1 - 0.06

    def int_box(ax0, ax1, az0, az1):
        bx0, bx1 = max(ax0, ix_min), min(ax1, ix_max)
        if bx1 > bx0 + 1e-4 and az1 > az0 + 1e-4:
            G.box("cab_green", bx0, bx1, yi0, yi1, az0, az1, grain="Z", uv_scale=0.65)

    ops = sorted(openings, key=lambda o: o[0])
    cur_x = x0
    for ox0, ox1, oz0, oz1 in ops:
        if ox0 > cur_x + 1e-4:
            G.box("paint_body", cur_x, ox0, ye0, ye1, z0, z1, grain="Z", uv_scale=0.55)
            int_box(cur_x, ox0, z0, z1)
        if oz0 > z0 + 1e-4:
            G.box("paint_body", ox0, ox1, ye0, ye1, z0, oz0, grain="Z", uv_scale=0.55)
            int_box(ox0, ox1, z0, oz0)
        if z1 > oz1 + 1e-4:
            G.box("paint_body", ox0, ox1, ye0, ye1, oz1, z1, grain="Z", uv_scale=0.55)
            int_box(ox0, ox1, oz1, z1)
        cur_x = ox1
    if x1 > cur_x + 1e-4:
        G.box("paint_body", cur_x, x1, ye0, ye1, z0, z1, grain="Z", uv_scale=0.55)
        int_box(cur_x, x1, z0, z1)


def add_framed_window(G, sx, wall_x, yc, z0, z1, width, cols=2, rows=2, awning=True):
    """True see-through multi-pane railroad window set inside a real wall cutout,
    with exterior smooth wood_trim casing, interior cab_green trim, thin transparent
    glass pane, non-overlapping mullions, projecting sill, and sheet-metal awning."""
    y0, y1 = yc - width / 2, yc + width / 2
    cw = 0.052
    # Thin see-through glass pane recessed inside the real wall aperture!
    G.box("glass", sx * (wall_x - 0.042), sx * (wall_x - 0.032), y0 + 0.01, y1 - 0.01, z0 + 0.01, z1 - 0.01)
    # Exterior smooth wood_trim casing + deep jamb lining through wall thickness
    G.box("wood_trim", sx * (wall_x - 0.095), sx * (wall_x + 0.036), y0 - cw, y1 + cw, z1 - 0.015, z1 + cw, bevel=0.004, grain="Y")
    G.box("wood_trim", sx * (wall_x - 0.095), sx * (wall_x + 0.036), y0 - cw, y0 + 0.018, z0 + 0.01, z1 - 0.015, bevel=0.004, grain="Z")
    G.box("wood_trim", sx * (wall_x - 0.095), sx * (wall_x + 0.036), y1 - 0.018, y1 + cw, z0 + 0.01, z1 - 0.015, bevel=0.004, grain="Z")
    G.box("wood_trim", sx * (wall_x - 0.095), sx * (wall_x + 0.058), y0 - cw - 0.025, y1 + cw + 0.025, z0 - 0.052, z0 + 0.015, bevel=0.004, grain="Y")
    # Inner sash mullions (cleanly offset -> zero Z-fighting!)
    for r in range(1, rows):
        mz = z0 + (z1 - z0) * (r / rows)
        G.box("wood_trim", sx * (wall_x - 0.048), sx * (wall_x - 0.024), y0 + 0.015, y1 - 0.015, mz - 0.015, mz + 0.015, bevel=0.002, grain="Y")
    for c in range(1, cols):
        my = y0 + width * (c / cols)
        G.box("wood_trim", sx * (wall_x - 0.050), sx * (wall_x - 0.020), my - 0.015, my + 0.015, z0 + 0.015, z1 - 0.015, bevel=0.002, grain="Z")
    if awning:
        pts_aw = [
            (sx * (wall_x + 0.005), z1 + cw + 0.06),
            (sx * (wall_x + 0.16), z1 + cw - 0.04),
            (sx * (wall_x + 0.16), z1 + cw - 0.06),
            (sx * (wall_x + 0.005), z1 + cw + 0.035),
        ]
        G.quad_extrude("paint_steel", pts_aw, "Y", y0 - cw - 0.02, y1 + cw + 0.02, bevel=0.002)


def add_front_window(G, xc, wall_y, z0, z1, width, cols=2):
    """True see-through forward observation window in the elevated pilot-house front wall."""
    x0, x1 = xc - width / 2, xc + width / 2
    cw = 0.052
    G.box("glass", x0 + 0.01, x1 - 0.01, wall_y - 0.042, wall_y - 0.032, z0 + 0.01, z1 - 0.01)
    G.box("wood_trim", x0 - cw, x1 + cw, wall_y - 0.095, wall_y + 0.036, z1 - 0.015, z1 + cw, bevel=0.004, grain="X")
    G.box("wood_trim", x0 - cw, x0 + 0.018, wall_y - 0.095, wall_y + 0.036, z0 + 0.01, z1 - 0.015, bevel=0.004, grain="Z")
    G.box("wood_trim", x1 - 0.018, x1 + cw, wall_y - 0.095, wall_y + 0.036, z0 + 0.01, z1 - 0.015, bevel=0.004, grain="Z")
    G.box("wood_trim", x0 - cw - 0.02, x1 + cw + 0.02, wall_y - 0.095, wall_y + 0.058, z0 - 0.052, z0 + 0.015, bevel=0.004, grain="X")
    for c in range(1, cols):
        mx = x0 + width * (c / cols)
        G.box("wood_trim", mx - 0.015, mx + 0.015, wall_y - 0.050, wall_y - 0.020, z0 + 0.015, z1 - 0.015, bevel=0.002, grain="Z")
    pts_aw = [(wall_y + 0.005, z1 + cw + 0.06), (wall_y + 0.18, z1 + cw - 0.05),
              (wall_y + 0.18, z1 + cw - 0.07), (wall_y + 0.005, z1 + cw + 0.035)]
    G.quad_extrude("paint_steel", pts_aw, "X", x0 - cw - 0.02, x1 + cw + 0.02, bevel=0.002)


def add_cab_door(G, sx, wall_x, yc, z0, z1, width):
    """Sliding wooden cab door on steel overhead rolling track (Page 45!) with real see-through upper window pane."""
    y0, y1 = yc - width / 2, yc + width / 2
    zm = z0 + (z1 - z0) * 0.56
    G.box("wood_trim", sx * (wall_x - 0.09), sx * (wall_x + 0.032), y0 - 0.045, y0 + 0.018, z0, z1 + 0.01, bevel=0.004, grain="Z")
    G.box("wood_trim", sx * (wall_x - 0.09), sx * (wall_x + 0.032), y1 - 0.018, y1 + 0.045, z0, z1 + 0.01, bevel=0.004, grain="Z")
    G.box("wood_trim", sx * (wall_x - 0.09), sx * (wall_x + 0.032), y0 - 0.045, y1 + 0.045, z1 + 0.01, z1 + 0.055, bevel=0.004, grain="Y")
    # Overhead steel sliding-door rolling track & twin wheel hangers (Page 45!)
    G.box("paint_steel", sx * (wall_x + 0.018), sx * (wall_x + 0.048), y0 - 0.14, y1 + width * 0.72, z1 + 0.075, z1 + 0.120, bevel=0.003, grain="Y")
    for hy in (y0 + 0.10, y1 - 0.10):
        G.box("paint_steel", sx * (wall_x + 0.012), sx * (wall_x + 0.045), hy - 0.024, hy + 0.024, z1 - 0.04, z1 + 0.095, bevel=0.002)
        G.cylinder("paint_steel", (sx * (wall_x + 0.015), hy, z1 + 0.095), (sx * (wall_x + 0.055), hy, z1 + 0.095), 0.026, 0.026, segs=10)
    # Lower solid door leaf + upper stiles/rail around transparent door window
    G.box("wood_trim", sx * (wall_x - 0.045), sx * (wall_x + 0.010), y0 + 0.015, y1 - 0.015, z0 + 0.01, zm + 0.06, bevel=0.004, grain="Z")
    G.box("wood_trim", sx * (wall_x - 0.045), sx * (wall_x + 0.010), y0 + 0.015, y0 + 0.095, zm + 0.06, z1 - 0.10, bevel=0.003, grain="Z")
    G.box("wood_trim", sx * (wall_x - 0.045), sx * (wall_x + 0.010), y1 - 0.095, y1 - 0.015, zm + 0.06, z1 - 0.10, bevel=0.003, grain="Z")
    G.box("wood_trim", sx * (wall_x - 0.045), sx * (wall_x + 0.010), y0 + 0.015, y1 - 0.015, z1 - 0.10, z1 + 0.01, bevel=0.003, grain="Y")
    for pz0, pz1 in ((z0 + 0.14, z0 + 0.48), (z0 + 0.56, zm - 0.06)):
        G.box("wood_trim", sx * (wall_x + 0.008), sx * (wall_x + 0.022), y0 + 0.09, y1 - 0.09, pz0, pz1, bevel=0.004, grain="Z")
    # Transparent upper door glass pane + 4-pane mullions
    G.box("glass", sx * (wall_x - 0.032), sx * (wall_x - 0.022), y0 + 0.09, y1 - 0.09, zm + 0.06, z1 - 0.10)
    G.box("wood_trim", sx * (wall_x - 0.038), sx * (wall_x - 0.016), yc - 0.012, yc + 0.012, zm + 0.06, z1 - 0.10, bevel=0.002)
    z_mid_g = 0.5 * (zm + 0.06 + z1 - 0.10)
    G.box("wood_trim", sx * (wall_x - 0.036), sx * (wall_x - 0.018), y0 + 0.09, y1 - 0.09, z_mid_g - 0.012, z_mid_g + 0.012, bevel=0.002)
    # Brass sliding-door pull handle
    G.grab_iron("brass", (sx * (wall_x + 0.010), y1 - 0.075, z0 + 0.78), (sx * (wall_x + 0.010), y1 - 0.075, z0 + 0.98), (sx, 0, 0), standoff=0.042, radius=0.010)


def add_spoked_wheel(G, center, axis_x, radius, rim_r=0.018, spokes=6, mat="paint_steel"):
    """Spoked cast-iron handwheel oriented perpendicular to X (mounted on interior cab side wall)."""
    cx, cy, cz = center
    G.torus(mat, center, (axis_x, 0, 0), radius, rim_r, maj_segs=24, min_segs=8)
    G.cylinder(mat, (cx - 0.035, cy, cz), (cx + 0.035, cy, cz), 0.055, 0.055, segs=12)
    for k in range(spokes):
        a = 2.0 * math.pi * k / spokes
        G.cylinder(mat, (cx, cy + 0.045 * math.cos(a), cz + 0.045 * math.sin(a)),
                   (cx, cy + (radius - 0.01) * math.cos(a), cz + (radius - 0.01) * math.sin(a)), 0.014, 0.011, segs=6)


def add_toothed_gear(G, center, axis_x, radius, thick=0.055, teeth=28, mat="paint_steel"):
    """Spoked cast-iron toothed spur gear wheel (iconic chute-turning gear inside pilot house!)."""
    cx, cy, cz = center
    G.hollow_cylinder(mat, (cx - thick / 2, cy, cz), (cx + thick / 2, cy, cz), radius - 0.055, radius, segs=28)
    G.cylinder(mat, (cx - thick * 0.7, cy, cz), (cx + thick * 0.7, cy, cz), 0.075, 0.075, segs=12)
    for k in range(6):
        a = 2.0 * math.pi * k / 6.0
        G.cylinder(mat, (cx, cy + 0.06 * math.cos(a), cz + 0.06 * math.sin(a)),
                   (cx, cy + (radius - 0.04) * math.cos(a), cz + (radius - 0.04) * math.sin(a)), 0.020, 0.016, segs=6)
    for k in range(teeth):
        a = 2.0 * math.pi * k / teeth
        ty = cy + (radius + 0.014) * math.cos(a)
        tz = cz + (radius + 0.014) * math.sin(a)
        G.box(mat, cx - thick / 2, cx + thick / 2, ty - 0.016, ty + 0.016, tz - 0.016, tz + 0.016, bevel=0.002)


def build_interior(G):
    """Authentic seafoam-green ALCO-Cooke Rotary interior (matching BHI Quick Pic Book of OY!):
      - Arched seafoam-green ceiling planks & curved wooden carline roof ribs
      - Full riveted locomotive steam boiler, firebox backhead with glowing ember crack,
        massive riveted steam dome with brass/copper pipes & gauges, smokebox
      - Elevated pilot-house deck, giant spoked chute-turning handwheel + toothed gear wheel,
        bright red Johnson-bar reverse lever & quadrant, throttle, brake valve stand & seats!"""
    # 1. Arched Seafoam-Green Ceiling Lining + Curved Wooden Roof Carlines (Ribs) in BOTH Houses!
    for hw, y0, y1, z_eave, z_crown in (
        (HOUSE_HW - 0.095, HOUSE_REAR_Y + 0.08, HOUSE_FRONT_Y - 0.02, HOUSE_EAVE_Z - 0.06, HOUSE_CROWN_Z - 0.09),
        (CAB_HW - 0.095, CAB_REAR_Y + 0.02, CAB_FRONT_Y - 0.08, CAB_EAVE_Z - 0.06, CAB_CROWN_Z - 0.09),
    ):
        rise = z_crown - z_eave
        segs = 14
        # Thin interior arched seafoam-green ceiling liner
        top_p, bot_p = [], []
        for k in range(segs + 1):
            t = -1.0 + 2.0 * k / segs
            px = t * hw
            pz = z_eave + rise * (1.0 - t * t)
            top_p.append((px, pz))
            bot_p.append((px, pz - 0.025))
        G.quad_extrude("cab_green", top_p + list(reversed(bot_p)), "Y", y0, y1, grain="Y", smooth=True)
        # Curved wooden roof carlines (ribs) every 0.62 m (iconic green ribbed ceiling!)
        yr = y0 + 0.30
        while yr < y1 - 0.15:
            rib_t, rib_b = [], []
            for k in range(segs + 1):
                t = -1.0 + 2.0 * k / segs
                px = t * hw
                pz = z_eave + rise * (1.0 - t * t) - 0.02
                rib_t.append((px, pz))
                rib_b.append((px, pz - 0.095))
            G.quad_extrude("cab_green", rib_t + list(reversed(rib_b)), "Y", yr - 0.032, yr + 0.032, bevel=0.004, grain="X")
            yr += 0.62

    # 2. Planked Boiler-House Floor & Elevated Pilot-House Deck + Bull-Gear Floor Access Hatch (Page 45!)
    G.box("wood_trim", -(HOUSE_HW - 0.10), HOUSE_HW - 0.10, HOUSE_REAR_Y + 0.08, CAB_FRONT_Y - 0.08, DECK_Z, DECK_Z + 0.05)
    # Elevated upper pilot-house floor platform (sits at z = 11.45 ft so operator looks right out the upper bay windows!)
    pil_floor = Z(11.45)
    G.box("wood_trim", -(CAB_HW - 0.10), CAB_HW - 0.10, CAB_REAR_Y + 0.06, CAB_FRONT_Y - 0.09, pil_floor - 0.07, pil_floor, bevel=0.004)
    # Bull-gear / bull-wheel floor access hatch ridge & plank seams in pilot-house floor (Page 45!)
    G.cylinder("paint_steel", (-0.52, Y(32.55), pil_floor - 0.02), (0.52, Y(32.55), pil_floor - 0.02), 0.12, 0.12, segs=14)
    G.box("wood_trim", -0.56, 0.56, Y(30.4), Y(32.2), pil_floor, pil_floor + 0.024, bevel=0.004, grain="Y")
    # Angled wooden crew access ladder descending from pilot-house rear edge down to engine-room floor (Page 45!)
    for lx in (-0.82, -0.42):
        G.cylinder("wood_trim", (lx, Y(27.0), DECK_Z + 0.05), (lx, Y(28.3), pil_floor + 0.12), 0.024, 0.024, segs=8)
    for k in range(6):
        t = (k + 0.5) / 6.0
        ly = Y(27.0) + t * (Y(28.3) - Y(27.0))
        lz = (DECK_Z + 0.05) + t * (pil_floor - DECK_Z - 0.05)
        G.box("wood_trim", -0.82, -0.42, ly - 0.025, ly + 0.025, lz - 0.015, lz + 0.015, bevel=0.002)
    # Interior green rear partition wall above boiler house separating boiler roof from upper pilot house
    G.box("cab_green", -(CAB_HW - 0.10), CAB_HW - 0.10, CAB_REAR_Y + 0.05, CAB_REAR_Y + 0.12, HOUSE_CROWN_Z - 0.12, CAB_EAVE_Z, grain="Z")
    # Interior green front bulkhead below front bay windows
    G.box("cab_green", -(CAB_HW - 0.10), CAB_HW - 0.10, CAB_FRONT_Y - 0.14, CAB_FRONT_Y - 0.08, DECK_Z, Z(12.35), grain="Z")

    # 3. FULL INTERNAL LOCOMOTIVE STEAM BOILER, STAYBOLT BACKHEAD, OVERHEAD AIR TANK & STEAM DOME (Pages 24 & 53!)
    boil_z = Z(8.45)  # 2.576 m boiler centreline (clearly visible through ALL 5 side windows!)
    boil_r = 0.72
    # Riveted Firebox Backhead facing rear coal gangway (Y(3.8) .. Y(8.6))
    G.box("paint_steel", -0.73, 0.73, Y(3.82), Y(8.6), DECK_Z + 0.05, boil_z + 0.02, grain="Y")
    G.cylinder("paint_steel", (0, Y(3.8), boil_z), (0, Y(8.6), boil_z), boil_r + 0.02, boil_r + 0.02, segs=22)
    # Staybolt rivet grid across backhead face (exact detail from Page 24!)
    for sz_off in (-0.42, -0.18, 0.06, 0.30, 0.50):
        for sx_off in (-0.54, -0.36, -0.18, 0.0, 0.18, 0.36, 0.54):
            if math.hypot(sx_off, max(0.0, sz_off)) < 0.66:
                G.rivet("paint_steel", (sx_off, Y(3.8) - 0.005, boil_z + sz_off), (0, -1, 0), radius=0.015, height=0.012)
    # Two interior rectangular fireman's lookout windows mounted in bulkhead header right above boiler backhead (Page 24!)
    for sx in (-0.42, 0.42):
        G.box("wood_trim", sx - 0.28, sx + 0.28, Y(3.82), Y(3.92), boil_z + 0.78, boil_z + 1.18, bevel=0.004)
        G.box("glass", sx - 0.22, sx + 0.22, Y(3.80), Y(3.94), boil_z + 0.84, boil_z + 1.12)
    # Circular cast-iron firebox door with warm glowing ember crack & latch visible from rear gangway!
    G.cylinder("paint_steel", (0, Y(3.8) - 0.05, DECK_Z + 0.62), (0, Y(3.8) + 0.02, DECK_Z + 0.62), 0.25, 0.25, segs=16)
    G.torus("paint_steel", (0, Y(3.8) - 0.05, DECK_Z + 0.62), (0, -1, 0), 0.22, 0.025, maj_segs=16, min_segs=6)
    G.cylinder("fire_glow", (0, Y(3.8) - 0.055, DECK_Z + 0.62), (0, Y(3.8) - 0.042, DECK_Z + 0.62), 0.16, 0.16, segs=12)
    # Backhead brass gauges, try-cocks, water sight glass & wall-mounted steam pressure gauge (Page 24!)
    for sx in (-0.36, 0.0, 0.36):
        G.cylinder("brass", (sx, Y(3.76), boil_z + 0.35), (sx, Y(3.70), boil_z + 0.35), 0.085, 0.085, segs=12)
        G.cylinder("glass_lit", (sx, Y(3.70), boil_z + 0.35), (sx, Y(3.69), boil_z + 0.35), 0.068, 0.068, segs=12)
    for cz in (boil_z - 0.12, boil_z + 0.02, boil_z + 0.16):
        G.cylinder("brass", (-0.52, Y(3.78), cz), (-0.52, Y(3.64), cz), 0.018, 0.015, segs=8)
        G.torus("brass", (-0.52, Y(3.63), cz), (0, -1, 0), 0.032, 0.008, maj_segs=10, min_segs=5)
    G.tube("brass", [(-0.42, Y(3.75), boil_z + 0.10), (-0.42, Y(3.75), boil_z + 0.65), (0.0, Y(3.75), boil_z + 0.72)], radius=0.016, segs=6)

    # Main Cylindrical Locomotive Boiler Barrel + Brass/Steel Jacket Bands (Y(8.6) .. Y(25.2))
    G.cylinder("paint_steel", (0, Y(8.6), boil_z), (0, Y(25.2), boil_z), boil_r, boil_r, segs=24)
    for by_ft in (10.5, 13.5, 16.5, 19.5, 22.5):
        G.torus("paint_steel", (0, Y(by_ft), boil_z), (0, 1, 0), boil_r + 0.015, 0.018, maj_segs=24, min_segs=6)
    # Massive Riveted Steam Dome atop Boiler Barrel (top-left photo of Quick Pic Book!)
    sy_dome = Y(16.4)
    G.cylinder("paint_steel", (0, sy_dome, boil_z + 0.48), (0, sy_dome, HOUSE_CROWN_Z - 0.05), 0.44, 0.42, segs=20)
    G.torus("paint_steel", (0, sy_dome, boil_z + 0.78), (0, 1, 0), 0.44, 0.024, maj_segs=20, min_segs=6)

    # Overhead Horizontal Cylindrical Main Air Reservoir Tank suspended high along ceiling beside boiler (Page 53!)
    air_x = 0.88
    air_z = HOUSE_EAVE_Z - 0.24
    G.cylinder("paint_steel", (air_x, Y(7.5), air_z), (air_x, Y(16.8), air_z), 0.23, 0.23, segs=18)
    for ay_ft in (9.0, 12.2, 15.4):
        G.torus("paint_steel", (air_x, Y(ay_ft), air_z), (0, 1, 0), 0.242, 0.016, maj_segs=18, min_segs=6)
        G.cylinder("paint_steel", (air_x, Y(ay_ft), air_z + 0.23), (air_x, Y(ay_ft), HOUSE_EAVE_Z + 0.06), 0.014, 0.014, segs=6)
    # Twin curved black air hoses & brass globe valves crossing over the overhead air tank (Page 53!)
    for hy_off in (0.0, 0.35):
        G.tube("paint_steel", [
            (0.45, Y(13.0) + hy_off, boil_z + 0.60),
            (0.70, Y(13.0) + hy_off, air_z + 0.28),
            (air_x + 0.24, Y(13.0) + hy_off, air_z - 0.05),
            (air_x + 0.24, Y(13.0) + hy_off, boil_z - 0.10),
        ], radius=0.024, segs=8)
    for vy_ft in (11.2, 12.0, 14.5):
        G.torus("brass", (0.64, Y(vy_ft), boil_z + 0.38), (1, 0, 0), 0.052, 0.010, maj_segs=12, min_segs=5)

    # Copper/brass steam pipes & dry-pipe manifolds sweeping forward from dome to engine room
    for sx in (-1, 1):
        G.tube("brass", [
            (sx * 0.34, sy_dome, boil_z + 0.88),
            (sx * 0.62, sy_dome + 0.25, boil_z + 0.80),
            (sx * 0.62, Y(27.5), boil_z + 0.65),
            (sx * 0.52, Y(27.5), DECK_Z + 0.85),
        ], radius=0.032, segs=8)
    # Smokebox & Exhaust Flue rising to Smokestack (Y(24.3))
    G.cylinder("paint_steel", (0, Y(24.3), boil_z + 0.50), (0, Y(24.3), HOUSE_CROWN_Z), 0.28, 0.26, segs=16)

    # Lower Engine Room Twin Horizontal Steam Cylinders, Large Cast-Iron Bull Gear & Rotor Drive Shaft (Pages 38-39 & 45!)
    for sx in (-1, 1):
        G.cylinder("paint_steel", (sx * 0.68, Y(26.8), HUB_Z + 0.25), (sx * 0.68, Y(30.6), HUB_Z + 0.25), 0.36, 0.36, segs=16)
        G.cylinder("brass", (sx * 0.68, Y(27.6), HUB_Z + 0.65), (sx * 0.68, Y(29.8), HUB_Z + 0.65), 0.14, 0.14, segs=12)
        G.cylinder("rotor_steel", (sx * 0.68, Y(30.6), HUB_Z + 0.25), (sx * 0.42, Y(32.5), HUB_Z + 0.10), 0.055, 0.055, segs=8)
    G.cylinder("rotor_steel", (0, Y(28.5), HUB_Z), (0, Y(34.0), HUB_Z), 0.14, 0.14, segs=14)
    # Massive cast-iron bull gear wheel mounted on main rotor shaft right below pilot-house floor hatch!
    G.hollow_cylinder("paint_steel", (0, Y(32.35), HUB_Z), (0, Y(32.70), HUB_Z), 0.52, 0.88, segs=24)

    # 4. ELEVATED PILOT HOUSE MACHINERY & CONTROLS (Quick Pic Book Cover + Page 45!)
    # Giant Spoked Chute-Turning Handwheel + Meshing Large Toothed Spur Gear Wheel on right cab wall (+X)
    gear_x = CAB_HW - 0.26
    add_toothed_gear(G, (gear_x, Y(31.2), pil_floor + 0.52), 1.0, radius=0.36, thick=0.055, teeth=28, mat="paint_steel")
    add_spoked_wheel(G, (gear_x - 0.09, Y(30.7), pil_floor + 0.92), 1.0, radius=0.32, rim_r=0.018, spokes=6, mat="paint_steel")
    # Overhead chute-drive shaft & bevel bracket running forward from gear into snow chute
    G.tube("paint_steel", [
        (gear_x, Y(31.2), pil_floor + 0.52),
        (gear_x, Y(31.2), pil_floor + 1.15),
        (0.0, Y(33.4), pil_floor + 1.15),
    ], radius=0.026, segs=8)

    # Bright Red Johnson-Bar Reverse Lever & Notched Quadrant (exact detail from top-center photo!)
    G.box("paint_steel", gear_x - 0.24, gear_x - 0.16, Y(31.4), Y(32.1), pil_floor, pil_floor + 0.42, bevel=0.005)
    G.cylinder("red_lever", (gear_x - 0.20, Y(31.7), pil_floor + 0.15), (gear_x - 0.20, Y(31.5), pil_floor + 1.18), 0.022, 0.018, segs=8)
    G.cylinder("brass", (gear_x - 0.20, Y(31.5), pil_floor + 1.18), (gear_x - 0.20, Y(31.48), pil_floor + 1.28), 0.026, 0.020, segs=8)

    # Engineer's Brass Brake Valve Stand, Throttle Lever, Cylindrical Air Drum & Gauge Cluster (Page 45!)
    G.cylinder("paint_steel", (-0.55, Y(32.2), pil_floor), (-0.55, Y(32.2), pil_floor + 0.72), 0.085, 0.070, segs=12)
    G.cylinder("brass", (-0.55, Y(32.2), pil_floor + 0.72), (-0.55, Y(32.2), pil_floor + 0.88), 0.095, 0.085, segs=12)
    G.cylinder("brass", (-0.55, Y(32.2), pil_floor + 0.86), (-0.34, Y(32.05), pil_floor + 0.90), 0.016, 0.012, segs=8)
    # Cylindrical auxiliary air/governor drum next to seat box (Page 45 bottom-right!)
    G.cylinder("paint_steel", (-0.98, Y(31.3), pil_floor + 0.22), (-0.98, Y(31.85), pil_floor + 0.22), 0.18, 0.18, segs=14)
    # Front central brass gauge console (visible through front bay windows!)
    G.box("paint_steel", -0.32, 0.32, Y(33.1), Y(33.45), pil_floor + 0.55, pil_floor + 0.98, bevel=0.01)
    for gx in (-0.16, 0.0, 0.16):
        G.cylinder("brass", (gx, Y(33.08), pil_floor + 0.80), (gx, Y(33.04), pil_floor + 0.80), 0.068, 0.068, segs=12)
        G.cylinder("glass_lit", (gx, Y(33.04), pil_floor + 0.80), (gx, Y(33.03), pil_floor + 0.80), 0.052, 0.052, segs=12)

    # Twin Boxy Wooden Crew Seat Chests with Dark Padded Cushion Tops (exact detail from Page 45 bottom-right!)
    for sx in (-0.88, 0.88):
        G.box("wood_trim", sx - 0.24, sx + 0.24, Y(29.55), Y(30.35), pil_floor, pil_floor + 0.48, bevel=0.008, grain="Z")
        G.box("paint_steel", sx - 0.25, sx + 0.25, Y(29.52), Y(30.38), pil_floor + 0.47, pil_floor + 0.56, bevel=0.022)


def build_superstructure(G):
    # --- A. HOLLOW WOODEN BOILER & ENGINE HOUSE (0.0 .. 26.7 ft) ---
    house_win_ys = (5.8, 8.6, 11.4, 19.3, 22.1)
    house_openings = [(Y(1.35) - 0.34, Y(1.35) + 0.34, DECK_Z + 0.05, Z(10.85))]
    for wy_ft in house_win_ys:
        house_openings.append((Y(wy_ft) - 0.33, Y(wy_ft) + 0.33, Z(7.35), Z(10.55)))

    for sx in (-1, 1):
        add_side_wall_with_openings(G, sx, HOUSE_HW, HOUSE_REAR_Y, HOUSE_FRONT_Y, DECK_Z, HOUSE_EAVE_Z, house_openings)
        # Smooth horizontal waist rail & upper eave fascia
        G.box("wood_trim", sx * (HOUSE_HW - 0.005), sx * (HOUSE_HW + 0.028), HOUSE_REAR_Y, HOUSE_FRONT_Y, Z(7.02), Z(7.28), bevel=0.004, grain="Y")
        G.box("wood_trim", sx * (HOUSE_HW - 0.005), sx * (HOUSE_HW + 0.032), HOUSE_REAR_Y, HOUSE_FRONT_Y, HOUSE_EAVE_Z - 0.16, HOUSE_EAVE_Z + 0.02, bevel=0.004, grain="Y")
        G.box("paint_steel", sx * (HOUSE_HW - 0.02), sx * (HOUSE_HW + 0.026), HOUSE_REAR_Y - 0.01, HOUSE_REAR_Y + 0.10, DECK_Z, HOUSE_EAVE_Z, bevel=0.003, grain="Z")

        # External Diagonal Iron Truss Tie-Rod along wooden carbody side
        G.cylinder("paint_steel", (sx * (HOUSE_HW + 0.032), Y(13.2), Z(11.65)),
                   (sx * (HOUSE_HW + 0.032), Y(18.6), DECK_Z + 0.06), 0.016, 0.016, segs=8)
        G.box("paint_steel", sx * (HOUSE_HW + 0.01), sx * (HOUSE_HW + 0.055), Y(15.7), Y(16.1), Z(8.05), Z(8.22), bevel=0.003)

        # Rear side entrance door + vertical grab irons + stirrup step
        add_cab_door(G, sx, HOUSE_HW, Y(1.35), DECK_Z + 0.05, Z(10.85), 0.68)
        G.grab_iron("paint_steel", (sx * HOUSE_HW, Y(0.28), DECK_Z + 0.15), (sx * HOUSE_HW, Y(0.28), DECK_Z + 1.15), (sx, 0, 0), standoff=0.065)
        G.grab_iron("paint_steel", (sx * HOUSE_HW, Y(2.55), DECK_Z + 0.15), (sx * HOUSE_HW, Y(2.55), DECK_Z + 1.15), (sx, 0, 0), standoff=0.065)
        st_x = sx * (HOUSE_HW + 0.02)
        G.box("paint_steel", st_x - 0.012, st_x + 0.012, Y(0.85), Y(0.95), 0.56, SILL_BOT_Z + 0.08, bevel=0.003)
        G.box("paint_steel", st_x - 0.012, st_x + 0.012, Y(1.75), Y(1.85), 0.56, SILL_BOT_Z + 0.08, bevel=0.003)
        G.box("paint_steel", st_x - 0.025, st_x + 0.025, Y(0.85), Y(1.85), 0.56, 0.585, bevel=0.003)

        # 5 True See-Through Multi-Pane Boiler-House Windows
        for wy_ft in house_win_ys:
            add_framed_window(G, sx, HOUSE_HW, Y(wy_ft), Z(7.35), Z(10.55), 0.66, cols=2, rows=2, awning=True)

        # Smooth wooden lettering panel between window groups
        G.box("wood_trim", sx * HOUSE_HW, sx * (HOUSE_HW + 0.022), Y(13.1), Y(17.7), Z(8.45), Z(9.45), bevel=0.004, grain="Y")

        # Two Hinged Lower Cylinder Access Hatches along lower carbody wall (Pages 38-39!)
        for hy_ft in (23.6, 25.4):
            hy = Y(hy_ft)
            G.box("wood_trim", sx * (HOUSE_HW - 0.004), sx * (HOUSE_HW + 0.024), hy - 0.30, hy + 0.30, DECK_Z + 0.08, Z(6.85), bevel=0.004, grain="Z")
            # Top strap hinges
            for h_off in (-0.18, 0.18):
                G.box("paint_steel", sx * (HOUSE_HW + 0.018), sx * (HOUSE_HW + 0.032), hy + h_off - 0.022, hy + h_off + 0.022, Z(6.55), Z(6.92), bevel=0.002)
            # Wide black steel grab straps + center latch handle
            for hz in (DECK_Z + 0.24, Z(6.40)):
                G.box("paint_steel", sx * (HOUSE_HW + 0.020), sx * (HOUSE_HW + 0.042), hy - 0.20, hy + 0.20, hz - 0.024, hz + 0.024, bevel=0.002)
            G.grab_iron("paint_steel", (sx * (HOUSE_HW + 0.022), hy - 0.08, DECK_Z + 0.44), (sx * (HOUSE_HW + 0.022), hy + 0.08, DECK_Z + 0.44), (sx, 0, 0), standoff=0.038, radius=0.009)

    # Hollow Rear End Wall with REAL OPEN Gangway Doorway looking straight onto the firebox & green ceiling!
    add_end_wall_with_openings(G, -1, HOUSE_REAR_Y, -HOUSE_HW, HOUSE_HW, DECK_Z, HOUSE_EAVE_Z,
                               [(-0.58, 0.58, DECK_Z + 0.04, Z(10.75))])
    G.box("wood_trim", -0.66, -0.56, HOUSE_REAR_Y - 0.032, HOUSE_REAR_Y + 0.09, DECK_Z, Z(10.72), bevel=0.004, grain="Z")
    G.box("wood_trim", 0.56, 0.66, HOUSE_REAR_Y - 0.032, HOUSE_REAR_Y + 0.09, DECK_Z, Z(10.72), bevel=0.004, grain="Z")
    G.box("wood_trim", -0.66, 0.66, HOUSE_REAR_Y - 0.032, HOUSE_REAR_Y + 0.09, Z(10.72), Z(10.90), bevel=0.004, grain="X")
    G.box("paint_steel", -0.68, 0.68, HOUSE_REAR_Y - 0.34, HOUSE_REAR_Y, DECK_Z - 0.03, DECK_Z + 0.015, bevel=0.004, grain="X")
    for sx in (-1, 1):
        G.grab_iron("paint_steel", (sx * 0.85, HOUSE_REAR_Y, DECK_Z + 0.25), (sx * 0.85, HOUSE_REAR_Y, DECK_Z + 1.35), (0, -1, 0), standoff=0.07)

    # Boiler-House Arched Barrel Roof + Gables + Rear Canopy Overhang
    G.arched_roof_with_gables("roof", "paint_body", HOUSE_HW, HOUSE_REAR_Y, HOUSE_FRONT_Y, HOUSE_EAVE_Z, HOUSE_CROWN_Z,
                              thick=0.08, segs=22, overhang_x=0.14, overhang_y0=1.25 * FT, overhang_y1=0.0)
    for sx in (-1, 1):
        pts_brk = [(HOUSE_REAR_Y, HOUSE_EAVE_Z - 0.45), (HOUSE_REAR_Y, HOUSE_EAVE_Z),
                   (HOUSE_REAR_Y - 1.15 * FT, HOUSE_EAVE_Z), (HOUSE_REAR_Y - 1.15 * FT, HOUSE_EAVE_Z - 0.10)]
        G.quad_extrude("paint_steel", pts_brk, "X", sx * HOUSE_HW - 0.02, sx * HOUSE_HW + 0.02, bevel=0.003)

    # Boiler-House Roof Appliances
    sy_stk = Y(24.3)
    G.cylinder("paint_steel", (0, sy_stk, HOUSE_CROWN_Z - 0.15), (0, sy_stk, HOUSE_CROWN_Z + 0.08), 0.34, 0.26, segs=20)
    G.hollow_cylinder("paint_steel", (0, sy_stk, HOUSE_CROWN_Z + 0.04), (0, sy_stk, Z(16.15)), 0.20, 0.245, segs=22)
    G.torus("paint_steel", (0, sy_stk, Z(16.15)), (0, 0, 1), 0.255, 0.038, maj_segs=22, min_segs=8)
    G.cylinder("dark_int", (0, sy_stk, HOUSE_CROWN_Z + 0.05), (0, sy_stk, Z(15.6)), 0.195, 0.195, segs=16)

    sy_dome = Y(16.4)
    G.cylinder("paint_steel", (0, sy_dome, HOUSE_CROWN_Z - 0.12), (0, sy_dome, HOUSE_CROWN_Z + 0.18), 0.44, 0.40, segs=20)
    G.torus("paint_steel", (0, sy_dome, HOUSE_CROWN_Z + 0.18), (0, 0, 1), 0.39, 0.028, maj_segs=20, min_segs=8)
    wy = Y(15.95)
    G.cylinder("brass", (0, wy, HOUSE_CROWN_Z + 0.16), (0, wy, HOUSE_CROWN_Z + 0.30), 0.036, 0.036, segs=10)
    G.cylinder("brass", (0, wy, HOUSE_CROWN_Z + 0.30), (0, wy, Z(15.85)), 0.078, 0.074, segs=14)
    G.cylinder("brass", (0, wy, Z(15.85)), (0, wy, Z(15.98)), 0.074, 0.022, segs=14)
    G.tube("paint_steel", [(0.08, wy, HOUSE_CROWN_Z + 0.26), (0.08, CAB_REAR_Y + 0.05, HOUSE_CROWN_Z + 0.36)], radius=0.009, segs=6)
    for sx_v in (-0.16, 0.16):
        vy = Y(17.15)
        G.cylinder("brass", (sx_v, vy, HOUSE_CROWN_Z + 0.12), (sx_v, vy, HOUSE_CROWN_Z + 0.42), 0.044, 0.038, segs=10)
        G.cylinder("brass", (sx_v, vy, HOUSE_CROWN_Z + 0.42), (sx_v, vy, HOUSE_CROWN_Z + 0.48), 0.052, 0.048, segs=10)

    for sx in (-1, 1):
        G.box("wood_trim", sx * 0.56, sx * 0.88, HOUSE_REAR_Y + 0.15, CAB_REAR_Y, HOUSE_CROWN_Z - 0.12, HOUSE_CROWN_Z - 0.07, bevel=0.004, grain="Y")
        G.tube("paint_steel", [
            (sx * 1.15, HOUSE_REAR_Y + 0.25, HOUSE_EAVE_Z + 0.15),
            (sx * 1.15, HOUSE_REAR_Y + 0.25, HOUSE_EAVE_Z + 0.82),
            (sx * 1.15, CAB_REAR_Y + 0.02, HOUSE_EAVE_Z + 0.82),
        ], radius=0.013, segs=8)
        for py_ft in (6.0, 13.0, 20.0):
            G.cylinder("paint_steel", (sx * 1.15, Y(py_ft), HOUSE_EAVE_Z + 0.12), (sx * 1.15, Y(py_ft), HOUSE_EAVE_Z + 0.82), 0.012, 0.012, segs=8)

    # --- B. HOLLOW ELEVATED FORWARD PILOT HOUSE / OPERATOR CAB (26.7 .. 33.75 ft) ---
    # Split vertically at Z(11.95) so lower 6-pane window and upper twin lookout windows have zero overlap!
    cab_lo_ops = [(Y(29.2) - 0.39, Y(29.2) + 0.39, Z(7.35), Z(11.35))]
    cab_hi_ops = [
        (Y(28.2) - 0.33, Y(28.2) + 0.33, Z(12.35), Z(14.65)),
        (Y(30.8) - 0.33, Y(30.8) + 0.33, Z(12.35), Z(14.65)),
    ]
    for sx in (-1, 1):
        add_side_wall_with_openings(G, sx, CAB_HW, CAB_REAR_Y, CAB_FRONT_Y, DECK_Z, Z(11.95), cab_lo_ops)
        add_side_wall_with_openings(G, sx, CAB_HW, CAB_REAR_Y, CAB_FRONT_Y, Z(11.95), CAB_EAVE_Z, cab_hi_ops)
        # Narrow rear-facing vertical filler strip where wider pilot house steps out past boiler house
        G.box("paint_body", sx * HOUSE_HW, sx * CAB_HW, CAB_REAR_Y, CAB_REAR_Y + 0.09, DECK_Z, HOUSE_EAVE_Z, grain="Z")
        G.box("wood_trim", sx * (CAB_HW - 0.005), sx * (CAB_HW + 0.028), CAB_REAR_Y, CAB_FRONT_Y, Z(11.82), Z(12.08), bevel=0.004, grain="Y")
        G.box("wood_trim", sx * (CAB_HW - 0.005), sx * (CAB_HW + 0.028), CAB_REAR_Y, CAB_FRONT_Y, Z(7.02), Z(7.28), bevel=0.004, grain="Y")
        add_framed_window(G, sx, CAB_HW, Y(29.2), Z(7.35), Z(11.35), 0.78, cols=2, rows=3, awning=True)
        add_framed_window(G, sx, CAB_HW, Y(28.2), Z(12.35), Z(14.65), 0.66, cols=2, rows=2, awning=False)
        add_framed_window(G, sx, CAB_HW, Y(30.8), Z(12.35), Z(14.65), 0.66, cols=2, rows=2, awning=False)

        # Bull-Gear / Bull-Wheel Hinged Lower Side Access Hatch with Wide Black Ladder Straps & Latch (Pages 38-39!)
        bhy = Y(29.2)
        G.box("wood_trim", sx * (CAB_HW - 0.004), sx * (CAB_HW + 0.025), bhy - 0.36, bhy + 0.36, DECK_Z + 0.08, Z(6.92), bevel=0.004, grain="Z")
        for h_off in (-0.22, 0.22):
            G.box("paint_steel", sx * (CAB_HW + 0.020), sx * (CAB_HW + 0.034), bhy + h_off - 0.024, bhy + h_off + 0.024, Z(6.62), Z(6.98), bevel=0.002)
        # Wide black steel cab-access ladder straps bolted across hatch + center latch handle
        for bz in (DECK_Z + 0.22, Z(6.48)):
            G.box("paint_steel", sx * (CAB_HW + 0.022), sx * (CAB_HW + 0.048), bhy - 0.26, bhy + 0.26, bz - 0.028, bz + 0.028, bevel=0.003)
        G.grab_iron("paint_steel", (sx * (CAB_HW + 0.024), bhy - 0.10, DECK_Z + 0.44), (sx * (CAB_HW + 0.024), bhy + 0.10, DECK_Z + 0.44), (sx, 0, 0), standoff=0.042, radius=0.010)
        # Flanking side grab irons framing the bull-gear hatch
        for gy_off in (-0.42, 0.42):
            G.grab_iron("paint_steel", (sx * CAB_HW, bhy + gy_off, DECK_Z + 0.15), (sx * CAB_HW, bhy + gy_off, Z(7.10)), (sx, 0, 0), standoff=0.055, radius=0.011)

        # Full-Height Vertical Pilot-House Side Ladder (32.45 .. 33.48 ft)
        ly0, ly1 = Y(32.45), Y(33.48)
        lx0, lx1 = sx * (CAB_HW + 0.065), sx * (CAB_HW + 0.095)
        for ly in (ly0, ly1):
            G.box("paint_steel", lx0, lx1, ly - 0.018, ly + 0.018, SILL_BOT_Z + 0.05, CAB_EAVE_Z + 0.12, bevel=0.003, grain="Z")
            for bz in (Z(4.2), Z(7.5), Z(11.0), Z(14.5)):
                G.box("paint_steel", sx * (CAB_HW - 0.01), lx0, ly - 0.016, ly + 0.016, bz - 0.022, bz + 0.022, bevel=0.002)
                G.rivet("paint_steel", (lx1, ly, bz), (sx, 0, 0), radius=0.009, height=0.006)
        n_rungs = 11
        for k in range(n_rungs):
            rz = Z(3.6) + (CAB_EAVE_Z - Z(3.9)) * (k / (n_rungs - 1))
            G.cylinder("paint_steel", (sx * (CAB_HW + 0.080), ly0, rz), (sx * (CAB_HW + 0.080), ly1, rz), 0.012, 0.012, segs=8)
        for ly in (ly0, ly1):
            G.tube("paint_steel", [
                (sx * (CAB_HW + 0.080), ly, CAB_EAVE_Z + 0.08),
                (sx * (CAB_HW + 0.080), ly, CAB_EAVE_Z + 0.46),
                (sx * (CAB_HW - 0.18), ly, CAB_EAVE_Z + 0.46),
                (sx * (CAB_HW - 0.18), ly, CAB_EAVE_Z + 0.16),
            ], radius=0.013, segs=8)
        G.box("paint_steel", sx * (CAB_HW + 0.01), sx * (CAB_HW + 0.04), ly0, ly0 + 0.025, 0.56, SILL_BOT_Z + 0.08, bevel=0.002)
        G.box("paint_steel", sx * (CAB_HW + 0.01), sx * (CAB_HW + 0.04), ly1 - 0.025, ly1, 0.56, SILL_BOT_Z + 0.08, bevel=0.002)
        G.box("paint_steel", sx * (CAB_HW + 0.01), sx * (CAB_HW + 0.055), ly0, ly1, 0.56, 0.585, bevel=0.002)

    # Hollow Front Wall of Pilot House with REAL Cutouts for Forward Observation Bay Windows + Upper Storm Lookout (Page 45!)
    add_end_wall_with_openings(G, 1, CAB_FRONT_Y, -CAB_HW, CAB_HW, DECK_Z, CAB_EAVE_Z, [
        (-0.94 - 0.42, -0.94 + 0.42, Z(12.45), Z(14.75)),
        (-0.20, 0.20, Z(14.50), Z(15.18)),
        (0.94 - 0.42, 0.94 + 0.42, Z(12.45), Z(14.75)),
    ])
    # Solid rear upper wall of pilot house above boiler-house roof
    G.box("paint_body", -CAB_HW, CAB_HW, CAB_REAR_Y, CAB_REAR_Y + 0.06, HOUSE_EAVE_Z - 0.05, CAB_EAVE_Z, grain="Z")
    for sx in (-1, 1):
        add_front_window(G, sx * 0.94, CAB_FRONT_Y, Z(12.45), Z(14.75), 0.84, cols=2)
        G.box("paint_steel", sx * (CAB_HW - 0.06), sx * (CAB_HW + 0.025), CAB_FRONT_Y - 0.05, CAB_FRONT_Y + 0.025, DECK_Z, CAB_EAVE_Z, bevel=0.003, grain="Z")
    # Small centered upper storm-lookout window above the two main front windows (Page 45!)
    add_front_window(G, 0.0, CAB_FRONT_Y, Z(14.50), Z(15.18), 0.40, cols=1)

    # Pilot House Arched Barrel Roof + Gables
    G.arched_roof_with_gables("roof", "paint_body", CAB_HW, CAB_REAR_Y, CAB_FRONT_Y, CAB_EAVE_Z, CAB_CROWN_Z,
                              thick=0.08, segs=22, overhang_x=0.14, overhang_y0=0.12, overhang_y1=0.28)
    G.box("paint_steel", -0.24, 0.24, Y(28.6), Y(29.8), CAB_CROWN_Z - 0.02, CAB_CROWN_Z + 0.12, bevel=0.01, grain="Y")
    G.box("paint_steel", -0.30, 0.30, Y(28.5), Y(29.9), CAB_CROWN_Z + 0.11, CAB_CROWN_Z + 0.15, bevel=0.005, grain="Y")

    # Build the Complete Seafoam-Green Interior, Steam Boiler & Pilot-House Machinery!
    build_interior(G)


# ==============================================================================
# 3. AUTHENTIC ALCO-COOKE EXPOSED CYLINDRICAL ROTOR DRUM, SWEPT ROUNDED-CORNER
#    SCOOP COWL, ICONIC EXTERNAL TUBULAR PIPE BRACES, DRUM LADDER & HEADLIGHT
# ==============================================================================
def rounded_rect_point(ang, hw, z_bot, z_top, corner_r):
    """Map polar angle `ang` around (0, HUB_Z) onto a square-with-rounded-corners scoop cowl profile."""
    z_mid = 0.5 * (z_bot + z_top)
    hh = 0.5 * (z_top - z_bot)
    ca, sa = math.cos(ang), math.sin(ang)
    # Ray intersection with outer rectangle [-hw, hw] x [-hh, hh]
    tx = hw / max(abs(ca), 1e-6)
    tz = hh / max(abs(sa), 1e-6)
    t = min(tx, tz)
    px, pz_rel = ca * t, sa * t
    # Clamp into rounded corners of radius `corner_r`
    ix, iz = hw - corner_r, hh - corner_r
    if abs(px) > ix and abs(pz_rel) > iz:
        cx = math.copysign(ix, px)
        cz = math.copysign(iz, pz_rel)
        dx, dz = px - cx, pz_rel - cz
        d = math.hypot(dx, dz)
        if d > 1e-6:
            px = cx + dx / d * corner_r
            pz_rel = cz + dz / d * corner_r
    return px, z_mid + pz_rel


def build_hood_and_drum(G):
    # --- 1. EXPOSED HEAVY RIVETED CYLINDRICAL STEEL ROTOR DRUM (33.10 .. 36.20 ft, CTS-02-610!) ---
    G.hollow_cylinder("paint_steel", (0, DRUM_REAR_Y, HUB_Z), (0, COWL_REAR_Y + 0.06, HUB_Z),
                      DRUM_R_IN, DRUM_R_OUT, segs=48, smooth=True, uv_scale=0.5)
    # Riveted rear steel bulkhead closing the back of the drum
    G.cylinder("paint_steel", (0, DRUM_REAR_Y - 0.08, HUB_Z), (0, DRUM_REAR_Y + 0.06, HUB_Z),
               DRUM_R_OUT + 0.03, DRUM_R_OUT + 0.03, segs=48, smooth=True)
    # Structural saddle cradle under drum
    G.box("paint_steel", -1.30, 1.30, DRUM_REAR_Y - 0.08, COWL_REAR_Y + 0.12, HOOD_BOT_Z + 0.10, HUB_Z - 1.18, bevel=0.008, grain="X")

    # 3 Heavy Riveted Circumferential Flanges wrapping the exposed cylindrical drum!
    for by in (DRUM_REAR_Y + 0.10, 0.5 * (DRUM_REAR_Y + COWL_REAR_Y), COWL_REAR_Y - 0.04):
        G.hollow_cylinder("paint_steel", (0, by - 0.045, HUB_Z), (0, by + 0.045, HUB_Z),
                          DRUM_R_OUT - 0.005, DRUM_R_OUT + 0.038, segs=48, smooth=True)
        for k in range(36):
            ang = 2.0 * math.pi * k / 36.0
            nx, nz = math.cos(ang), math.sin(ang)
            G.rivet("paint_steel", (nx * (DRUM_R_OUT + 0.038), by, HUB_Z + nz * (DRUM_R_OUT + 0.038)),
                    (nx, 0, nz), radius=0.013, height=0.009)

    # --- 2. SMOOTHLY LOFTED FLARED ROUNDED-CORNER SHEET-STEEL SCOOP COWL (CTS-02-610 & CTS-02-611!) ---
    # Transitions seamlessly from circular drum at COWL_REAR_Y forward to rounded-corner square mouth at HOOD_FRONT_Y!
    bm = G.bms["paint_steel"]
    uv_l = G.uvs["paint_steel"]
    n_seg = 56
    n_st = 7
    cowl_t = 0.032  # realistic heavy sheet-steel cowl plate (~1.25" visual thickness with rolled lip)
    rings_out, rings_in = [], []

    for ist in range(n_st):
        u = ist / (n_st - 1)  # 0 at circular drum -> 1 at front cutting lip
        py = COWL_REAR_Y + (HOOD_FRONT_Y - COWL_REAR_Y) * u
        # Smooth S-curve flare from circle -> rounded-corner square mouth
        blend = u * u * (3.0 - 2.0 * u)
        ro, ri = [], []
        for k in range(n_seg):
            ang = 2.0 * math.pi * k / n_seg
            cx_o, cz_o = DRUM_R_OUT * math.cos(ang), HUB_Z + DRUM_R_OUT * math.sin(ang)
            cx_i, cz_i = DRUM_R_IN * math.cos(ang), HUB_Z + DRUM_R_IN * math.sin(ang)
            rx_o, rz_o = rounded_rect_point(ang, HOOD_HW, HOOD_BOT_Z, HOOD_TOP_Z, corner_r=0.22)
            rx_i, rz_i = rounded_rect_point(ang, HOOD_HW - cowl_t, HOOD_BOT_Z + cowl_t, HOOD_TOP_Z - cowl_t, corner_r=0.20)
            px_o = cx_o * (1.0 - blend) + rx_o * blend
            pz_o = cz_o * (1.0 - blend) + rz_o * blend
            px_i = cx_i * (1.0 - blend) + rx_i * blend
            pz_i = cz_i * (1.0 - blend) + rz_i * blend
            ro.append(bm.verts.new((px_o, py, pz_o)))
            ri.append(bm.verts.new((px_i, py, pz_i)))
        rings_out.append(ro)
        rings_in.append(ri)

    cowl_side_f = []
    for ist in range(n_st - 1):
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            cowl_side_f.append(bm.faces.new((rings_out[ist][k], rings_out[ist][kn], rings_out[ist + 1][kn], rings_out[ist + 1][k])))
            cowl_side_f.append(bm.faces.new((rings_in[ist][kn], rings_in[ist][k], rings_in[ist + 1][k], rings_in[ist + 1][kn])))
    # Close front beveled cutting lip & rear rim
    lip_f = []
    for k in range(n_seg):
        kn = (k + 1) % n_seg
        lip_f.append(bm.faces.new((rings_out[-1][k], rings_out[-1][kn], rings_in[-1][kn], rings_in[-1][k])))
        lip_f.append(bm.faces.new((rings_out[0][kn], rings_out[0][k], rings_in[0][k], rings_in[0][kn])))
    bmesh.ops.recalc_face_normals(bm, faces=cowl_side_f + lip_f)
    for f in cowl_side_f:
        f.smooth = True
        for loop in f.loops:
            co = loop.vert.co
            loop[uv_l].uv = (co.y * 0.6, math.atan2(co.z - HUB_Z, co.x) * 1.4)
    for f in lip_f:
        f.smooth = False
        for loop in f.loops:
            co = loop.vert.co
            loop[uv_l].uv = (co.x * 0.6, co.z * 0.6)

    # Rivet line along the front flared cowl side cheeks & top/bottom lips + 4 wing-hinge bolt pins per side!
    for sx in (-1, 1):
        zr = HOOD_BOT_Z + 0.25
        while zr < HOOD_TOP_Z - 0.22:
            G.rivet("paint_steel", (sx * HOOD_HW, HOOD_FRONT_Y - 0.14, zr), (sx, 0, 0), radius=0.012, height=0.008)
            zr += 0.22
        # 4 Wing-mount hinge pins / clamp bolts + Horizontal Wing Adjustment Slot Tracks along front cowl sides (Page 9 & CTS-02-610!)
        for hz in (HOOD_BOT_Z + 0.55, HUB_Z - 0.55, HUB_Z + 0.55, HOOD_TOP_Z - 0.45):
            G.box("paint_steel", sx * (HOOD_HW - 0.01), sx * (HOOD_HW + 0.035), HOOD_FRONT_Y - 0.24, HOOD_FRONT_Y - 0.08, hz - 0.032, hz + 0.032, bevel=0.003)
            G.cylinder("paint_steel", (sx * (HOOD_HW + 0.025), HOOD_FRONT_Y - 0.16, hz - 0.08),
                       (sx * (HOOD_HW + 0.025), HOOD_FRONT_Y - 0.16, hz + 0.08), 0.018, 0.018, segs=8)
            # Horizontal recessed wing-extension adjustment slot + clamp bolt (Page 9!)
            G.box("dark_int", sx * (HOOD_HW - 0.036), sx * (HOOD_HW + 0.004), HOOD_FRONT_Y - 0.56, HOOD_FRONT_Y - 0.26, hz - 0.016, hz + 0.016)
            G.box("paint_steel", sx * (HOOD_HW - 0.004), sx * (HOOD_HW + 0.022), HOOD_FRONT_Y - 0.58, HOOD_FRONT_Y - 0.24, hz + 0.016, hz + 0.042, bevel=0.002)
            G.box("paint_steel", sx * (HOOD_HW - 0.004), sx * (HOOD_HW + 0.022), HOOD_FRONT_Y - 0.58, HOOD_FRONT_Y - 0.24, hz - 0.042, hz - 0.016, bevel=0.002)
            G.cylinder("paint_steel", (sx * (HOOD_HW - 0.01), HOOD_FRONT_Y - 0.40, hz), (sx * (HOOD_HW + 0.040), HOOD_FRONT_Y - 0.40, hz), 0.016, 0.016, segs=8)

    # --- 3. ICONIC ALCO-COOKE EXTERNAL TUBULAR BRACE STRUTS ON DRUM SIDES (CTS-02-610 & CTS-00-157!) ---
    for sx in (-1, 1):
        # A. Heavy horizontal mid-height tubular pipe strut (rear of drum -> front cowl lip!)
        p_mid_r = (sx * (DRUM_R_OUT + 0.055), DRUM_REAR_Y + 0.16, HUB_Z + 0.04)
        p_mid_f = (sx * (HOOD_HW + 0.055), HOOD_FRONT_Y - 0.14, HUB_Z + 0.04)
        G.cylinder("paint_steel", p_mid_r, p_mid_f, 0.038, 0.038, segs=10)
        for ep in (p_mid_r, p_mid_f):
            G.cylinder("paint_steel", (ep[0] - sx * 0.055, ep[1], ep[2]), (ep[0] + sx * 0.022, ep[1], ep[2]), 0.085, 0.075, segs=12)

        # B. Lower diagonal pipe strut (lower-rear drum side -> lower front cutting shoe!)
        p_lo_r = (sx * (DRUM_R_OUT * 0.90 + 0.05), DRUM_REAR_Y + 0.18, HUB_Z - DRUM_R_OUT * 0.44)
        p_lo_f = (sx * (HOOD_HW + 0.055), HOOD_FRONT_Y - 0.14, HOOD_BOT_Z + 0.55)
        G.cylinder("paint_steel", p_lo_r, p_lo_f, 0.036, 0.036, segs=10)
        for ep in (p_lo_r, p_lo_f):
            G.cylinder("paint_steel", (ep[0] - sx * 0.055, ep[1], ep[2]), (ep[0] + sx * 0.020, ep[1], ep[2]), 0.075, 0.068, segs=12)

        # C. Steep lower frame-to-shoe diagonal brace strut (front frame corner -> very bottom scoop lip!)
        G.cylinder("paint_steel", (sx * (CAB_HW + 0.04), Y(32.3), SILL_BOT_Z + 0.06),
                   (sx * (HOOD_HW + 0.04), HOOD_FRONT_Y - 0.08, HOOD_BOT_Z + 0.12), 0.034, 0.034, segs=10)

        # D. Upper diagonal stay-rod + 4-bolt steel gusset bracket bracing top corner of scoop cowl to pilot house (Page 13!)
        gx0 = sx * (HOOD_HW - 0.04)
        G.box("paint_steel", sx * (HOOD_HW - 0.05), sx * (HOOD_HW + 0.025), HOOD_FRONT_Y - 0.34, HOOD_FRONT_Y - 0.06, HOOD_TOP_Z - 0.24, HOOD_TOP_Z - 0.02, bevel=0.004)
        for by_o in (-0.28, -0.12):
            for bz_o in (-0.20, -0.06):
                G.rivet("paint_steel", (sx * (HOOD_HW + 0.025), HOOD_FRONT_Y + by_o, HOOD_TOP_Z + bz_o), (sx, 0, 0), radius=0.014, height=0.012)
        G.cylinder("paint_steel", (gx0, HOOD_FRONT_Y - 0.16, HOOD_TOP_Z - 0.10),
                   (sx * (CAB_HW + 0.04), CAB_FRONT_Y - 0.18, CAB_EAVE_Z - 0.12), 0.028, 0.028, segs=10)
        # Secondary curved grab/pipe bracing along upper drum shoulder (Page 13!)
        G.tube("paint_steel", [
            (sx * (HOOD_HW - 0.12), HOOD_FRONT_Y - 0.20, HOOD_TOP_Z + 0.02),
            (sx * (DRUM_R_OUT - 0.22), COWL_REAR_Y, HUB_Z + DRUM_R_OUT - 0.04),
            (sx * (CAB_HW - 0.24), CAB_FRONT_Y + 0.02, HUB_Z + DRUM_R_OUT - 0.06),
        ], radius=0.018, segs=8)

        # E. Curved Steel Drum-Side Access Ladder / Grab Bars wrapping the circular drum! (CTS-02-610!)
        for rz_off in (-0.42, 0.42, 0.85, 1.24):
            z_r = HUB_Z + rz_off
            if abs(rz_off) < DRUM_R_OUT - 0.15:
                rx_surf = math.sqrt(DRUM_R_OUT * DRUM_R_OUT - rz_off * rz_off)
                G.grab_iron("paint_steel", (sx * rx_surf, DRUM_REAR_Y + 0.12, z_r),
                            (sx * rx_surf, COWL_REAR_Y - 0.14, z_r), (sx * rx_surf / DRUM_R_OUT, 0, rz_off / DRUM_R_OUT),
                            standoff=0.065, radius=0.012)

        # F. Oval/Circular Cast Brass-Accented ALCO-Cooke Builder's Plate on the side of the circular drum! (CTS-02-610!)
        bp_y = DRUM_REAR_Y + 0.42
        bp_z = HUB_Z + 0.22
        bp_x = sx * math.sqrt(DRUM_R_OUT * DRUM_R_OUT - 0.22 * 0.22)
        G.cylinder("brass", (bp_x - sx * 0.01, bp_y, bp_z), (bp_x + sx * 0.018, bp_y, bp_z), 0.11, 0.105, segs=16)
        G.torus("paint_steel", (bp_x + sx * 0.016, bp_y, bp_z), (sx, 0, 0), 0.105, 0.012, maj_segs=16, min_segs=6)

    # --- 4. HIGH-MOUNTED PYLE-NATIONAL LOCOMOTIVE HEADLIGHT + MARKER LAMPS (Blueprint exact!) ---
    hl_z = HOOD_TOP_Z + 0.28
    hl_y0 = HOOD_FRONT_Y - 0.34
    hl_y1 = HOOD_FRONT_Y + 0.12
    G.box("paint_steel", -0.34, 0.34, hl_y0 - 0.04, hl_y1 - 0.04, HOOD_TOP_Z - 0.01, HOOD_TOP_Z + 0.045, bevel=0.004, grain="X")
    G.cylinder("paint_steel", (0, hl_y0, hl_z), (0, hl_y1, hl_z), 0.23, 0.23, segs=24, smooth=True)
    G.hollow_cylinder("paint_steel", (0, hl_y1 - 0.02, hl_z), (0, hl_y1 + 0.10, hl_z), 0.20, 0.235, segs=24, smooth=True)
    G.torus("brass", (0, hl_y1 + 0.02, hl_z), (0, 1, 0), 0.215, 0.024, maj_segs=24, min_segs=8)
    G.cylinder("glass_lit", (0, hl_y1 - 0.01, hl_z), (0, hl_y1 + 0.025, hl_z), 0.195, 0.175, segs=22, smooth=True)
    for sx in (-1, 1):
        G.box("paint_steel", sx * 0.20, sx * 0.34, hl_y0 + 0.06, hl_y1 - 0.04, hl_z - 0.10, hl_z + 0.10, bevel=0.004, grain="Y")
        G.box("glass_lit", sx * 0.335, sx * 0.348, hl_y0 + 0.09, hl_y1 - 0.07, hl_z - 0.075, hl_z + 0.075)
    G.tube("paint_steel", [(0, hl_y0, hl_z - 0.12), (0, hl_y0 - 0.24, HOOD_TOP_Z + 0.06), (0.62, CAB_FRONT_Y, HOOD_TOP_Z + 0.06)], radius=0.014, segs=8)

    for sx in (-1, 1):
        mx = sx * (HOOD_HW - 0.22)
        mz = HOOD_TOP_Z + 0.26
        my = HOOD_FRONT_Y - 0.18
        G.cylinder("paint_steel", (mx, my, HOOD_TOP_Z - 0.01), (mx, my, mz - 0.06), 0.018, 0.018, segs=8)
        G.cylinder("paint_steel", (mx, my, mz - 0.07), (mx, my, mz + 0.12), 0.065, 0.065, segs=12)
        G.cylinder("paint_steel", (mx, my, mz + 0.12), (mx, my, mz + 0.18), 0.072, 0.025, segs=12)
        G.cylinder("glass_lit", (mx, my + 0.055, mz + 0.02), (mx, my + 0.072, mz + 0.02), 0.042, 0.036, segs=10)

    # --- 5. STATIONARY DRUM-TOP SNOW DISCHARGE THROAT & HORIZONTAL CHUTE PIVOT BRACKETS ---
    cy0, cy1 = CHUTE_PIVOT_Y - 0.48, CHUTE_PIVOT_Y + 0.48
    # Heavy bolted steel collar ring wrapping the drum under the reversible chute
    G.hollow_cylinder("paint_steel", (0, cy0, HUB_Z), (0, cy1, HUB_Z), DRUM_R_OUT - 0.01, DRUM_R_OUT + 0.036, segs=40, smooth=True)
    # Dark open snow discharge throat recessed across the top arc of the drum
    throat_pts = []
    for k in range(13):
        a = math.radians(48.0 + 84.0 * k / 12.0)  # top arc across +/-42 deg of drum crown
        throat_pts.append(((DRUM_R_OUT + 0.042) * math.cos(a), HUB_Z + (DRUM_R_OUT + 0.042) * math.sin(a)))
    for k in range(12, -1, -1):
        a = math.radians(48.0 + 84.0 * k / 12.0)
        throat_pts.append(((DRUM_R_OUT - 0.04) * math.cos(a), HUB_Z + (DRUM_R_OUT - 0.04) * math.sin(a)))
    G.quad_extrude("dark_int", throat_pts, "Y", cy0 + 0.05, cy1 - 0.05)
    # Front & rear cast-iron hinge trunnion brackets + longitudinal pivot pin at (0, CHUTE_PIVOT_Y, CHUTE_PIVOT_Z)
    for py_b in (cy0 - 0.01, cy1 + 0.01):
        G.box("paint_steel", -0.14, 0.14, py_b - 0.035, py_b + 0.035, CHUTE_PIVOT_Z - 0.14, CHUTE_PIVOT_Z + 0.07, bevel=0.005)
        G.cylinder("paint_steel", (0, py_b - 0.05, CHUTE_PIVOT_Z), (0, py_b + 0.05, CHUTE_PIVOT_Z), 0.072, 0.072, segs=16)
    G.cylinder("rotor_steel", (0, cy0 - 0.08, CHUTE_PIVOT_Z), (0, cy1 + 0.08, CHUTE_PIVOT_Z), 0.036, 0.036, segs=12)


# ==============================================================================
# 4. AUTHENTIC REVERSIBLE SINGLE-FLAT-PLATE TRIANGULAR-CHEEK SNOW DISCHARGE CHUTE
#    (Centred at horizontal hinge pin (0, 0, 0) -> flips +/-48 deg around +Y/+Z!)
# ==============================================================================
def build_chute(G):
    """True ALCO-Cooke Leslie reversible flip-over deflector chute!
    One single straight flat rectangular steel deflector plate supported by pure
    triangular front & rear cheek plates pivoting on a horizontal pin at (0, 0, 0):
      - Flip -48 deg (Blender Y) / +48 deg (Unity Z) => left edge kisses left drum collar,
        single flat slanted ramp rises cleanly up-and-right to sharp peak, throwing RIGHT (+X)!
      - Flip +48 deg (Blender Y) / -48 deg (Unity Z) => right edge kisses right drum collar,
        single flat slanted ramp rises cleanly up-and-left to sharp peak, throwing LEFT (-X)!"""
    y0, y1 = -0.44, 0.44
    t_plate = 0.032
    w_half = 1.00
    h_plate = 0.60

    # 1. Single Straight Flat Rectangular Outer Deflector Plate (unbroken flat plane from -w_half to +w_half!)
    G.box("paint_steel", -w_half, w_half, y0 - 0.02, y1 + 0.02, h_plate - t_plate, h_plate, bevel=0.004, grain="Y")
    # Dark steel inner wear-liner on the flat underside of the deflector plate
    G.box("dark_int", -(w_half - 0.03), w_half - 0.03, y0 + t_plate, y1 - t_plate, h_plate - t_plate - 0.012, h_plate - t_plate)

    # 2. Horizontal Bolted Angle-Iron Stiffening Ribs & Rivet Rows across the flat plate (exact museum photo detail!)
    for rx in (-0.96, -0.48, 0.0, 0.48, 0.96):
        rib_w = 0.026 if abs(rx) > 0.8 else 0.030
        rib_h = 0.032 if abs(rx) > 0.8 else 0.036
        G.box("paint_steel", rx - rib_w, rx + rib_w, y0 - 0.022, y1 + 0.022, h_plate, h_plate + rib_h, bevel=0.003, grain="Y")
        for ry in (-0.36, -0.18, 0.0, 0.18, 0.36):
            G.rivet("paint_steel", (rx, ry, h_plate + rib_h), (0, 0, 1), radius=0.011, height=0.008)

    # 3. Pure Flat Triangular Front & Rear Steel Cheek Plates connecting (-w_half, h_plate) .. (+w_half, h_plate) down to pivot (0, 0)!
    cheek_pts = [
        (-0.080, -0.040),
        (-w_half + 0.01, h_plate - 0.01),
        ( w_half - 0.01, h_plate - 0.01),
        ( 0.080, -0.040),
    ]
    for cy_a, cy_b, ny in ((y0, y0 + t_plate, -1), (y1 - t_plate, y1, 1)):
        G.quad_extrude("paint_steel", cheek_pts, "Y", cy_a, cy_b, bevel=0.004, grain="X")
        yf = cy_a if ny < 0 else cy_b
        # Clean edge angle bars & rivets along the two triangular sides from pivot pin up to plate corners
        for sx in (-1, 1):
            G.cylinder("paint_steel", (sx * 0.055, yf + ny * 0.012, -0.01),
                       (sx * (w_half - 0.02), yf + ny * 0.012, h_plate - 0.015), 0.016, 0.016, segs=8)
            for k in range(1, 5):
                t = k / 5.0
                G.rivet("paint_steel", (sx * (0.06 + (w_half - 0.10) * t), yf + ny * 0.004, (h_plate - 0.02) * t),
                        (0, ny, 0), radius=0.010, height=0.008)
        # Forged pivot hub collar right at the third vertex (0, 0) of the triangle!
        G.cylinder("paint_steel", (0, yf - ny * 0.015, 0), (0, yf + ny * 0.032, 0), 0.086, 0.080, segs=16)


# ==============================================================================
# 5. AUTHENTIC ALCO-COOKE 1922-23 LESLIE 10-SCOOP CUTTING WHEEL (CTS-02-611!)
# ==============================================================================
def build_rotor(G):
    """Centred at (0,0,0) to spin around +Y. Faithfully models the riveted 10-scoop
    conical buckets, twin hinged shutter-knives per scoop, forged S-shaped reversing
    toggle arms & clevis links, and protruding cast-steel conical nose hub (CTS-02-611!)."""
    n_scoops = 10
    y_back = -0.36
    y_rim_f = 0.26
    y_cone_tip = CONE_TIP_Y - ROTOR_PIVOT_Y  # projects exact 14.5" ahead of hood!

    # Heavy circular fan backplate + outer riveted shroud ring
    G.cylinder("rotor_steel", (0, y_back - 0.055, 0), (0, y_back, 0), ROTOR_R - 0.01, ROTOR_R - 0.01, segs=40, smooth=True)
    G.hollow_cylinder("rotor_steel", (0, y_back - 0.04, 0), (0, y_rim_f, 0), ROTOR_R - 0.052, ROTOR_R, segs=40, smooth=True)
    G.torus("rotor_steel", (0, y_rim_f, 0), (0, 1, 0), ROTOR_R - 0.026, 0.030, maj_segs=40, min_segs=8)

    # Smooth Cast-Steel Conical Nose Hub + Bolted Flange + Cylindrical Center Nose Tip (CTS-02-611!)
    G.cylinder("rotor_steel", (0, y_back, 0), (0, y_rim_f + 0.08, 0), 0.42, 0.33, segs=24, smooth=True)
    G.cylinder("rotor_steel", (0, y_rim_f + 0.08, 0), (0, y_cone_tip - 0.08, 0), 0.33, 0.075, segs=24, smooth=True)
    G.cylinder("rotor_steel", (0, y_cone_tip - 0.08, 0), (0, y_cone_tip, 0), 0.075, 0.028, segs=16, smooth=True)
    G.torus("rotor_steel", (0, y_rim_f + 0.08, 0), (0, 1, 0), 0.335, 0.024, maj_segs=24, min_segs=8)
    for k in range(10):
        a = 2.0 * math.pi * k / 10.0
        G.rivet("rotor_steel", (0.28 * math.cos(a), y_rim_f + 0.14, 0.28 * math.sin(a)),
                (0.35 * math.cos(a), 0.94, 0.35 * math.sin(a)), radius=0.016, height=0.012)
        # Ice-breaker spikes / snow-pack breaker rods projecting forward & outward from conical hub (Page 9!)
        # Two staggered rings of forged steel breaker pins ahead of the main blades
        a_sp = a + math.pi / 10.0
        G.cylinder("rotor_steel",
                   (0.24 * math.cos(a_sp), y_rim_f + 0.22, 0.24 * math.sin(a_sp)),
                   (0.37 * math.cos(a_sp), y_rim_f + 0.44, 0.37 * math.sin(a_sp)), 0.015, 0.008, segs=8)
        if k % 2 == 0:
            G.cylinder("rotor_steel",
                       (0.14 * math.cos(a), y_rim_f + 0.46, 0.14 * math.sin(a)),
                       (0.24 * math.cos(a), y_cone_tip - 0.02, 0.24 * math.sin(a)), 0.013, 0.007, segs=8)

    bm = G.bms["rotor_steel"]
    uv_l = G.uvs["rotor_steel"]
    r_in = 0.33
    r_out = ROTOR_R - 0.04

    for i in range(n_scoops):
        ang_c = 2.0 * math.pi * i / n_scoops
        half_sec = math.pi / n_scoops
        a_l = ang_c - half_sec * 0.84
        a_r = ang_c + half_sec * 0.84
        cc, sc = math.cos(ang_c), math.sin(ang_c)

        # Wide riveted front wedge plate between adjacent scoop mouths (signature CTS-02-611 look!)
        a_sp0 = ang_c + half_sec * 0.65
        a_sp1 = ang_c + half_sec * 1.35
        c0, s0 = math.cos(a_sp0), math.sin(a_sp0)
        c1, s1 = math.cos(a_sp1), math.sin(a_sp1)
        p_in0 = Vector((r_in * c0, y_rim_f - 0.04, r_in * s0))
        p_in1 = Vector((r_in * c1, y_rim_f - 0.04, r_in * s1))
        p_out1 = Vector((r_out * c1, y_rim_f - 0.08, r_out * s1))
        p_out0 = Vector((r_out * c0, y_rim_f - 0.08, r_out * s0))
        t_vec = Vector((0, -0.028, 0))
        vp0 = [bm.verts.new(p) for p in (p_in0, p_out0, p_out1, p_in1)]
        vp1 = [bm.verts.new(p + t_vec) for p in (p_in0, p_out0, p_out1, p_in1)]
        pf = [bm.faces.new(tuple(vp0)), bm.faces.new(tuple(reversed(vp1)))]
        for j in range(4):
            jn = (j + 1) % 4
            pf.append(bm.faces.new((vp0[j], vp0[jn], vp1[jn], vp1[j])))
        bmesh.ops.recalc_face_normals(bm, faces=pf)
        for f in pf:
            f.smooth = False
            for loop in f.loops:
                co = loop.vert.co
                loop[uv_l].uv = (math.hypot(co.x, co.z) * 0.9, co.y * 1.5)
        # Crisp double radial rivet rows along each wedge plate (CTS-02-611!)
        for rr in (0.50, 0.72, 0.94, 1.16, 1.38):
            yr = y_rim_f - 0.04 - 0.04 * ((rr - r_in) / (r_out - r_in))
            for ae in (a_sp0 + 0.04, a_sp1 - 0.04):
                G.rivet("rotor_steel", (rr * math.cos(ae), yr, rr * math.sin(ae)), (0, 1, 0), radius=0.013, height=0.010)

        # Deep conical scoop sidewalls + twin hinged shutter-knives + forged clevis linkages!
        for side_s, ang_edge in ((-1, a_l), (1, a_r)):
            ce, se = math.cos(ang_edge), math.sin(ang_edge)
            nx, nz = -se * 0.022 * side_s, ce * 0.022 * side_s
            p_b_in = Vector((r_in * cc, y_back + 0.01, r_in * sc))
            p_b_out = Vector((r_out * cc, y_back + 0.01, r_out * sc))
            p_f_out = Vector((r_out * ce, y_rim_f - 0.05, r_out * se))
            p_f_in = Vector((r_in * ce, y_rim_f + 0.02, r_in * se))
            nv = Vector((nx, 0.0, nz))
            va = [bm.verts.new(p) for p in (p_b_in, p_b_out, p_f_out, p_f_in)]
            vb = [bm.verts.new(p + nv) for p in (p_b_in, p_b_out, p_f_out, p_f_in)]
            sf = [bm.faces.new(tuple(va)), bm.faces.new(tuple(reversed(vb)))]
            for j in range(4):
                jn = (j + 1) % 4
                sf.append(bm.faces.new((va[j], va[jn], vb[jn], vb[j])))
            bmesh.ops.recalc_face_normals(bm, faces=sf)
            for f in sf:
                f.smooth = False
                for loop in f.loops:
                    co = loop.vert.co
                    loop[uv_l].uv = (math.hypot(co.x, co.z) * 0.8, co.y * 1.4)

            # Heavy forged radial hinge shaft along knife pivot
            G.cylinder("rotor_steel", (r_in * ce, y_rim_f + 0.03, r_in * se),
                       (r_out * ce, y_rim_f - 0.03, r_out * se), 0.024, 0.024, segs=8)
            # Hinged Reversible Cutting Knife Blade projecting forward into the snow
            knife_w = 0.165
            ang_k = ang_edge - side_s * 0.095
            ck, sk = math.cos(ang_k), math.sin(ang_k)
            k_in0 = Vector((r_in * ce, y_rim_f + 0.03, r_in * se))
            k_out0 = Vector((r_out * ce, y_rim_f - 0.03, r_out * se))
            k_out1 = Vector(((r_out + 0.01) * ck, y_rim_f + knife_w * 0.88, (r_out + 0.01) * sk))
            k_in1 = Vector(((r_in + 0.03) * ck, y_rim_f + knife_w * 0.96, (r_in + 0.03) * sk))
            kt = Vector((-sk * 0.016, 0.0, ck * 0.016))
            kv0 = [bm.verts.new(p) for p in (k_in0, k_out0, k_out1, k_in1)]
            kv1 = [bm.verts.new(p + kt) for p in (k_in0, k_out0, k_out1, k_in1)]
            kf = [bm.faces.new(tuple(kv0)), bm.faces.new(tuple(reversed(kv1)))]
            for j in range(4):
                jn = (j + 1) % 4
                kf.append(bm.faces.new((kv0[j], kv0[jn], kv1[jn], kv1[j])))
            bmesh.ops.recalc_face_normals(bm, faces=kf)
            for f in kf:
                f.smooth = False
                for loop in f.loops:
                    co = loop.vert.co
                    loop[uv_l].uv = (math.hypot(co.x, co.z) * 1.1, co.y * 2.0)

        # Forged C/S-Shaped Knife-Reversing Connecting Link Arms bridging across each scoop mouth (CTS-02-611!)
        for rr in (0.74, 1.24):
            pl = Vector((rr * math.cos(a_l), y_rim_f + 0.12, rr * math.sin(a_l)))
            pm = Vector((rr * math.cos(ang_c), y_rim_f + 0.18, rr * math.sin(ang_c)))
            pr = Vector((rr * math.cos(a_r), y_rim_f + 0.12, rr * math.sin(a_r)))
            G.tube("rotor_steel", [pl, pm, pr], radius=0.018, segs=8)
            # Pivot clevis bosses on both knife ends
            G.cylinder("rotor_steel", pl - Vector((0, 0.06, 0)), pl + Vector((0, 0.03, 0)), 0.026, 0.026, segs=8)
            G.cylinder("rotor_steel", pr - Vector((0, 0.06, 0)), pr + Vector((0, 0.03, 0)), 0.026, 0.026, segs=8)

    # Heavy Circular Knife-Reversing Backing Rings
    for rr in (0.74, 1.24):
        G.torus("rotor_steel", (0, y_rim_f + 0.02, 0), (0, 1, 0), rr, 0.016, maj_segs=30, min_segs=6)


# ==============================================================================
# 6. HEAVY 4-WHEEL LOCOMOTIVE-STYLE ROTARY TRUCKS & STANDARD-GAUGE RAILS (Preview)
# ==============================================================================
def build_trucks(G):
    wheel_r = 0.5 * 33.0 * IN
    gauge_half = 0.5 * (4.0 * FT + 8.5 * IN)
    sf_x = gauge_half + 0.255

    for ty_ft, wb_ft in ((REAR_TRUCK_FT, 4.0 + 8.0 / 12.0), (FRONT_TRUCK_FT, 4.0 + 6.0 / 12.0)):
        yc = Y(ty_ft)
        hwb = 0.5 * wb_ft * FT
        G.box("paint_steel", -sf_x - 0.06, sf_x + 0.06, yc - 0.22, yc + 0.22, wheel_r - 0.04, SILL_BOT_Z - 0.14, bevel=0.008, grain="X")
        for sy_w in (-1, 1):
            wy = yc + sy_w * hwb
            G.cylinder("rotor_steel", (-sf_x - 0.08, wy, wheel_r), (sf_x + 0.08, wy, wheel_r), 0.072, 0.072, segs=12)
            for sx in (-1, 1):
                wx_in = sx * (gauge_half - 0.015)
                wx_out = sx * (gauge_half + 0.115)
                G.cylinder("rotor_steel", (wx_in, wy, wheel_r), (wx_out, wy, wheel_r), wheel_r, wheel_r - 0.008, segs=24)
                G.cylinder("rotor_steel", (sx * (gauge_half - 0.035), wy, wheel_r), (wx_in, wy, wheel_r), wheel_r + 0.032, wheel_r + 0.028, segs=24)
                G.cylinder("paint_steel", (wx_out, wy, wheel_r), (wx_out + sx * 0.04, wy, wheel_r), 0.14, 0.12, segs=14)
                bs_y = wy - sy_w * (wheel_r + 0.02)
                G.box("paint_steel", sx * (gauge_half + 0.01), sx * (gauge_half + 0.10), bs_y - 0.03, bs_y + 0.03, wheel_r - 0.14, wheel_r + 0.14, bevel=0.005)
        for sx in (-1, 1):
            x0, x1 = sorted((sx * (sf_x - 0.065), sx * (sf_x + 0.065)))
            G.box("paint_steel", x0, x1, yc - hwb - 0.18, yc + hwb + 0.18, wheel_r + 0.14, wheel_r + 0.28, bevel=0.006, grain="Y")
            G.box("paint_steel", x0, x1, yc - hwb + 0.14, yc + hwb - 0.14, wheel_r - 0.24, wheel_r - 0.13, bevel=0.006, grain="Y")
            for sy_w in (-1, 1):
                wy = yc + sy_w * hwb
                G.box("paint_steel", sx * (sf_x - 0.09), sx * (sf_x + 0.12), wy - 0.14, wy + 0.14, wheel_r - 0.15, wheel_r + 0.18, bevel=0.008, grain="Z")
                G.box("paint_steel", sx * (sf_x + 0.115), sx * (sf_x + 0.145), wy - 0.09, wy + 0.09, wheel_r - 0.10, wheel_r + 0.09, bevel=0.006, grain="Z")
            for dy_s in (-0.11, 0.11):
                for dx_s in (-0.045, 0.045):
                    G.cylinder("paint_steel", (sx * sf_x + dx_s, yc + dy_s, wheel_r - 0.13),
                               (sx * sf_x + dx_s, yc + dy_s, wheel_r + 0.14), 0.046, 0.046, segs=10)


def build_tender(G):
    """Heavy 1922 ALCO / UP riveted steel coal & water tender paired with UP 900074.
    Centred at Y = 0, +Y forward (facing the rotary's rear coal gangway), -Y rear (facing pusher loco).
    Length over end sills: 28'-0" (half = 4.2672 m), truck separation 15'-6" (4.7244 m),
    width 9'-8" (matching rotary boiler house), deck height DECK_Z (1.417 m)."""
    half_l = 14.0 * FT       # 4.2672 m
    hw = HOUSE_HW            # 1.4732 m (9'-8" exact match!)
    sill_hw = hw + 0.032
    tank_top = Z(10.85)      # 3.307 m water cistern top
    coping_top = Z(12.15)    # 3.703 m flared coal bunker top
    bunk_y0 = Y(20.8125) - 1.35  # = -1.35 m (coal bunker spans -1.35 m .. +3.55 m)
    bunk_y1 = half_l - 0.65      # = +3.62 m (leaves front coal gangway deck +3.62 .. +4.27 m)
    tank_y0 = -half_l + 0.14
    tank_y1 = half_l - 0.10

    # --- 1. Heavy Steel Underframe, Bolsters, Air Tanks, Poling Pockets & Cut Levers ---
    for sx in (-1, 1):
        xo, xi = sx * sill_hw, sx * (sill_hw - 0.14)
        G.box("paint_steel", xo, xi, -half_l, half_l, DECK_Z - 0.055, DECK_Z, bevel=0.004, grain="Y")
        G.box("paint_steel", xo, xi, -half_l, half_l, SILL_BOT_Z, SILL_BOT_Z + 0.055, bevel=0.004, grain="Y")
        G.box("paint_steel", sx * (sill_hw - 0.015), sx * (sill_hw - 0.055), -half_l, half_l, SILL_BOT_Z + 0.05, DECK_Z - 0.05, grain="Y")
        yr = -half_l + 0.25
        while yr < half_l - 0.20:
            G.rivet("paint_steel", (xo, yr, DECK_Z - 0.12), (sx, 0, 0), radius=0.011, height=0.008)
            G.rivet("paint_steel", (xo, yr, SILL_BOT_Z + 0.12), (sx, 0, 0), radius=0.011, height=0.008)
            yr += 0.36
        # 4 Stirrup sill steps (front & rear corners)
        for sy_c in (-1, 1):
            st_y0 = sy_c * (half_l - 0.55)
            st_y1 = sy_c * (half_l - 0.18)
            st_y0, st_y1 = sorted((st_y0, st_y1))
            st_x = sx * (sill_hw - 0.01)
            G.box("paint_steel", st_x - 0.012, st_x + 0.012, st_y0, st_y0 + 0.025, 0.56, SILL_BOT_Z + 0.06, bevel=0.002)
            G.box("paint_steel", st_x - 0.012, st_x + 0.012, st_y1 - 0.025, st_y1, 0.56, SILL_BOT_Z + 0.06, bevel=0.002)
            G.box("paint_steel", st_x - 0.022, st_x + 0.022, st_y0, st_y1, 0.56, 0.585, bevel=0.002)

    # Center sill, deck, bolsters (at ±7'-9" = ±2.362 m), air reservoir & brake cylinder
    G.box("paint_steel", -sill_hw + 0.12, sill_hw - 0.12, -half_l + 0.08, half_l - 0.08, DECK_Z - 0.11, DECK_Z, bevel=0.004, grain="Y")
    G.box("paint_steel", -0.28, 0.28, -half_l, half_l, SILL_BOT_Z - 0.16, DECK_Z - 0.09, bevel=0.005, grain="Y")
    for sy_t in (-1, 1):
        ty = sy_t * (7.75 * FT)
        G.box("paint_steel", -sill_hw + 0.04, sill_hw - 0.04, ty - 0.24, ty + 0.24, SILL_BOT_Z - 0.12, DECK_Z - 0.09, bevel=0.004, grain="X")
        G.cylinder("paint_steel", (0, ty, SILL_BOT_Z - 0.12), (0, ty, SILL_BOT_Z - 0.22), 0.22, 0.20, segs=14)
    G.cylinder("paint_steel", (-0.68, -1.1, SILL_BOT_Z - 0.14), (-0.68, 1.1, SILL_BOT_Z - 0.14), 0.21, 0.21, segs=14)
    G.cylinder("paint_steel", (0.64, -0.75, SILL_BOT_Z - 0.14), (0.64, 0.75, SILL_BOT_Z - 0.14), 0.17, 0.17, segs=14)

    # Front & Rear End Sills, Strikers, Poling Pockets & Uncoupling Levers
    for sy in (-1, 1):
        yo = sy * half_l
        G.box("paint_steel", -sill_hw - 0.02, sill_hw + 0.02, yo - sy * 0.14, yo + sy * 0.04, SILL_BOT_Z - 0.06, DECK_Z + 0.015, bevel=0.005, grain="X")
        G.box("paint_steel", -0.36, 0.36, yo, yo + sy * 0.12, 0.72, 1.16, bevel=0.005, grain="X")
        for sx in (-1, 1):
            px = sx * (sill_hw - 0.14)
            G.cylinder("paint_steel", (px, yo + sy * 0.04, 1.04), (px, yo + sy * 0.11, 1.04), 0.056, 0.044, segs=12)
            G.torus("paint_steel", (px, yo + sy * 0.11, 1.04), (0, sy, 0), 0.036, 0.010, maj_segs=14, min_segs=6)
        G.tube("paint_steel", [
            (-sy * (sill_hw - 0.12), yo + sy * 0.09, 0.72),
            (-sy * (sill_hw - 0.12), yo + sy * 0.09, 0.98),
            (-sy * 0.22, yo + sy * 0.09, 0.98),
            (0.0, yo + sy * 0.16, 0.93),
        ], radius=0.012, segs=8)

    # --- 2. Heavy Riveted Rectangular Water Cistern Body ---
    # Rear water tank deck (-4.13 .. -1.35 m) and left/right water-legs flanking front coal pit
    G.box("paint_steel", -hw, hw, tank_y0, bunk_y0, DECK_Z, tank_top, bevel=0.008, grain="Y", uv_scale=0.55)
    # Left & Right tank side walls continuing forward alongside the coal bunker
    leg_w = 0.36
    for sx in (-1, 1):
        G.box("paint_steel", sx * (hw - leg_w), sx * hw, bunk_y0 - 0.02, bunk_y1, DECK_Z, tank_top, bevel=0.006, grain="Y", uv_scale=0.55)
        # Flared upper coal-bunker coping walls (from tank_top up to coping_top!)
        pts_cope = [
            (sx * (hw - 0.04), tank_top),
            (sx * hw, tank_top),
            (sx * (hw + 0.08), coping_top),
            (sx * (hw + 0.035), coping_top),
        ]
        G.quad_extrude("paint_steel", pts_cope, "Y", bunk_y0 - 0.06, bunk_y1 + 0.02, bevel=0.003)
        # Heavy vertical & horizontal riveted steel seam strips along full tank sides!
        for sy_r in (-3.25, -2.10, -0.95, 0.20, 1.35, 2.50, 3.40):
            zr = DECK_Z + 0.14
            while zr < tank_top - 0.10:
                G.rivet("paint_steel", (sx * hw, sy_r, zr), (sx, 0, 0), radius=0.011, height=0.008)
                zr += 0.20
        # Rolled top coping bead along water-tank rim
        G.cylinder("paint_steel", (sx * (hw + 0.015), tank_y0, tank_top), (sx * (hw + 0.015), bunk_y1, tank_top), 0.034, 0.034, segs=10)
        # Front gangway vertical grab irons & side steel tool-box step
        G.grab_iron("paint_steel", (sx * hw, bunk_y1 + 0.12, DECK_Z + 0.18), (sx * hw, bunk_y1 + 0.12, DECK_Z + 1.35), (sx, 0, 0), standoff=0.065)
        # Front vertical steel water-leg corner bulkhead & coal-gate frame
        G.box("paint_steel", sx * (hw - leg_w - 0.06), sx * hw, bunk_y1 - 0.06, bunk_y1 + 0.02, DECK_Z, coping_top, bevel=0.005, grain="Z")

    # Rear coal-bunker bulkhead wall (sloped inward at bottom, capped with flared coping!)
    G.box("paint_steel", -hw, hw, bunk_y0 - 0.06, bunk_y0 + 0.04, tank_top - 0.05, coping_top, bevel=0.005, grain="X")
    G.box("paint_steel", -hw + 0.05, hw - 0.05, bunk_y0, bunk_y1, DECK_Z, DECK_Z + 0.65, grain="Y")

    # Wooden Coal-Gate Boards across front of coal bunker (+Y facing rotary's coal doorway!)
    for k in range(5):
        gz = DECK_Z + 0.08 + k * 0.26
        G.box("wood_trim", -(hw - leg_w), hw - leg_w, bunk_y1 - 0.04, bunk_y1 + 0.015, gz, gz + 0.22, bevel=0.004, grain="X")

    # --- 3. Sculpted 3D Heaped Bituminous Coal Load inside Bunker ---
    bm_c = G.bms["dark_int"]
    uv_c = G.uvs["dark_int"]
    nx_c, ny_c = 12, 16
    x_span = hw - leg_w - 0.02
    grid_v = []
    rng_c = random.Random(3672)
    for iy in range(ny_c + 1):
        ty = iy / ny_c  # 0 at rear bunker wall -> 1 at front coal gate
        py = bunk_y0 + 0.04 + (bunk_y1 - bunk_y0 - 0.10) * ty
        row = []
        for ix in range(nx_c + 1):
            tx = -1.0 + 2.0 * (ix / nx_c)
            px = tx * x_span
            # Natural peaked coal pile higher in middle-rear, sloping down toward front coal gate
            edge_x = max(0.0, 1.0 - tx * tx)
            edge_y = math.sin(ty * math.pi) ** 0.7
            mound = (0.72 * edge_x * edge_y) + 0.35 * (1.0 - ty) * edge_x
            lump = rng_c.uniform(-0.075, 0.085) if (0 < ix < nx_c and 0 < iy < ny_c) else 0.0
            pz = tank_top - 0.18 + mound * 0.88 + lump
            row.append(bm_c.verts.new((px, py, pz)))
        grid_v.append(row)
    coal_f = []
    for iy in range(ny_c):
        for ix in range(nx_c):
            coal_f.append(bm_c.faces.new((grid_v[iy][ix], grid_v[iy][ix + 1], grid_v[iy + 1][ix + 1], grid_v[iy + 1][ix])))
    bmesh.ops.recalc_face_normals(bm_c, faces=coal_f)
    for f in coal_f:
        f.smooth = False  # crisp faceted chunks of coal!
        for loop in f.loops:
            loop[uv_c].uv = (loop.vert.co.x * 1.5, loop.vert.co.y * 1.5)

    # --- 4. Rear Tank Deck: Water-Fill Manhole Hatch, Rear Ladder, Backup Headlight & Markers ---
    # Oval/Rectangular Water-Fill Manhole Coaming + Hinged Lid
    mh_y = 0.5 * (tank_y0 + bunk_y0) - 0.18
    G.box("paint_steel", -0.68, 0.68, mh_y - 0.34, mh_y + 0.34, tank_top - 0.02, tank_top + 0.24, bevel=0.015, grain="X")
    G.box("paint_steel", -0.74, 0.74, mh_y - 0.38, mh_y + 0.38, tank_top + 0.22, tank_top + 0.28, bevel=0.008, grain="X")
    G.grab_iron("paint_steel", (-0.18, mh_y - 0.15, tank_top + 0.28), (0.18, mh_y - 0.15, tank_top + 0.28), (0, 0, 1), standoff=0.055)
    # Rear Coping Rail across back edge of cistern
    G.cylinder("paint_steel", (-hw, tank_y0, tank_top), (hw, tank_y0, tank_top), 0.034, 0.034, segs=10)
    # Rear Vertical Steel Ladder (right side when facing rear -> x = -0.82..-0.42)
    for lx in (-0.84, -0.40):
        G.box("paint_steel", lx - 0.016, lx + 0.016, tank_y0 - 0.09, tank_y0 - 0.06, SILL_BOT_Z + 0.08, tank_top + 0.14, bevel=0.003)
        for bz in (DECK_Z + 0.15, DECK_Z + 1.0, tank_top - 0.15):
            G.box("paint_steel", lx - 0.014, lx + 0.014, tank_y0 - 0.06, tank_y0 + 0.01, bz - 0.018, bz + 0.018)
        G.tube("paint_steel", [
            (lx, tank_y0 - 0.075, tank_top + 0.10),
            (lx, tank_y0 - 0.075, tank_top + 0.38),
            (lx, tank_y0 + 0.22, tank_top + 0.38),
            (lx, tank_y0 + 0.22, tank_top - 0.02),
        ], radius=0.012, segs=8)
    for k in range(7):
        rz = DECK_Z + 0.05 + (tank_top - DECK_Z - 0.12) * (k / 6.0)
        G.cylinder("paint_steel", (-0.84, tank_y0 - 0.075, rz), (-0.40, tank_y0 - 0.075, rz), 0.011, 0.011, segs=8)
    # Rear Backup Locomotive Headlight (Pyle-National style) + Rear Marker Lamps
    bhl_z = tank_top + 0.22
    G.cylinder("paint_steel", (0, tank_y0 + 0.26, bhl_z), (0, tank_y0 - 0.08, bhl_z), 0.19, 0.19, segs=20)
    G.torus("brass", (0, tank_y0 - 0.08, bhl_z), (0, -1, 0), 0.18, 0.020, maj_segs=20, min_segs=8)
    G.cylinder("glass_lit", (0, tank_y0 - 0.06, bhl_z), (0, tank_y0 - 0.09, bhl_z), 0.165, 0.150, segs=18)
    for sx in (-1, 1):
        G.grab_iron("paint_steel", (sx * 1.15, tank_y0, DECK_Z + 0.25), (sx * 1.15, tank_y0, DECK_Z + 1.15), (0, -1, 0), standoff=0.065)
        mx = sx * (hw - 0.12)
        G.cylinder("paint_steel", (mx, tank_y0 + 0.04, tank_top), (mx, tank_y0 + 0.04, tank_top + 0.22), 0.016, 0.016, segs=8)
        G.cylinder("paint_steel", (mx, tank_y0 + 0.04, tank_top + 0.20), (mx, tank_y0 + 0.04, tank_top + 0.34), 0.055, 0.055, segs=10)
        G.cylinder("glass_lit", (mx, tank_y0 - 0.01, tank_top + 0.27), (mx, tank_y0 - 0.025, tank_top + 0.27), 0.036, 0.032, segs=10)


def build_tender_trucks(G):
    """Preview trucks for the tender (4'-8" wheelbase, centred at ±7'-9")."""
    wheel_r = 0.5 * 33.0 * IN
    gauge_half = 0.5 * (4.0 * FT + 8.5 * IN)
    sf_x = gauge_half + 0.255
    hwb = 0.5 * (4.0 + 8.0 / 12.0) * FT
    for sy_t in (-1, 1):
        yc = sy_t * (7.75 * FT)
        G.box("paint_steel", -sf_x - 0.06, sf_x + 0.06, yc - 0.20, yc + 0.20, wheel_r - 0.04, SILL_BOT_Z - 0.12, bevel=0.006, grain="X")
        for sy_w in (-1, 1):
            wy = yc + sy_w * hwb
            G.cylinder("rotor_steel", (-sf_x - 0.08, wy, wheel_r), (sf_x + 0.08, wy, wheel_r), 0.070, 0.070, segs=12)
            for sx in (-1, 1):
                wx_in, wx_out = sx * (gauge_half - 0.015), sx * (gauge_half + 0.115)
                G.cylinder("rotor_steel", (wx_in, wy, wheel_r), (wx_out, wy, wheel_r), wheel_r, wheel_r - 0.008, segs=22)
                G.cylinder("rotor_steel", (sx * (gauge_half - 0.035), wy, wheel_r), (wx_in, wy, wheel_r), wheel_r + 0.032, wheel_r + 0.028, segs=22)
        for sx in (-1, 1):
            x0, x1 = sorted((sx * (sf_x - 0.06), sx * (sf_x + 0.06)))
            G.box("paint_steel", x0, x1, yc - hwb - 0.16, yc + hwb + 0.16, wheel_r + 0.14, wheel_r + 0.26, bevel=0.005, grain="Y")
            G.box("paint_steel", x0, x1, yc - hwb + 0.14, yc + hwb - 0.14, wheel_r - 0.22, wheel_r - 0.12, bevel=0.005, grain="Y")
            for sy_w in (-1, 1):
                wy = yc + sy_w * hwb
                G.box("paint_steel", sx * (sf_x - 0.08), sx * (sf_x + 0.11), wy - 0.13, wy + 0.13, wheel_r - 0.14, wheel_r + 0.17, bevel=0.007, grain="Z")


def build_showcase_track(mats):
    T = MeshGroup("track")
    gh = 0.5 * (4.0 * FT + 8.5 * IN)
    for sx in (-1, 1):
        rx = sx * gh
        T.box("rotor_steel", rx - 0.036, rx + 0.036, -24.0, 14.0, -0.042, 0.0, bevel=0.005, grain="Y")
        T.box("paint_steel", rx - 0.012, rx + 0.012, -24.0, 14.0, -0.12, -0.04, grain="Y")
        T.box("paint_steel", rx - 0.068, rx + 0.068, -24.0, 14.0, -0.145, -0.118, bevel=0.003, grain="Y")
    yt = -23.5
    while yt <= 13.5:
        T.box("wood_trim", -1.30, 1.30, yt - 0.105, yt + 0.105, -0.30, -0.145, bevel=0.005, grain="X")
        yt += 0.52
    return T.to_blender_object(mats)


# ==============================================================================
# 7. MATERIALS, EXPORT & FULL-FRAME CYCLES STUDIO PREVIEW RENDERS
# ==============================================================================
def make_materials():
    mats = {}
    specs = {
        "paint_body":  ((0.062, 0.062, 0.066), 0.74, 0.00, "wood_siding",   0.95),
        "wood_trim":   ((0.066, 0.066, 0.070), 0.70, 0.00, "wood_trim",     0.80),
        "paint_steel": ((0.048, 0.050, 0.055), 0.52, 0.28, "painted_steel", 0.85),
        "rotor_steel": ((0.720, 0.700, 0.680), 0.36, 0.78, "rotor_steel",   0.90),
        "roof":        ((0.044, 0.044, 0.046), 0.82, 0.04, "roof_canvas",   0.75),
        "brass":       ((0.950, 0.880, 0.720), 0.26, 0.90, "brass_hw",      0.55),
        "glass":       ((0.750, 0.860, 0.940), 0.04, 0.05, None,            0.00),
        "glass_lit":   ((1.000, 0.920, 0.720), 0.10, 0.00, None,            0.00),
        "dark_int":    ((0.010, 0.012, 0.015), 0.95, 0.00, None,            0.00),
        "cab_green":   ((0.180, 0.440, 0.260), 0.68, 0.00, "wood_siding",   0.85),
        "red_lever":   ((0.460, 0.065, 0.055), 0.48, 0.15, "painted_steel", 0.45),
        "fire_glow":   ((1.000, 0.360, 0.060), 0.20, 0.00, None,            0.00),
    }
    for name, (col, rough, metal, tex_pfx, n_str) in specs.items():
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
        if name == "glass":
            bsdf.inputs["Alpha"].default_value = 0.22
            if "IOR" in bsdf.inputs:
                bsdf.inputs["IOR"].default_value = 1.48
        elif name == "glass_lit":
            bsdf.inputs["Emission Color"].default_value = (1.0, 0.88, 0.62, 1.0)
            bsdf.inputs["Emission Strength"].default_value = 4.5
        elif name == "fire_glow":
            bsdf.inputs["Emission Color"].default_value = (1.0, 0.34, 0.05, 1.0)
            bsdf.inputs["Emission Strength"].default_value = 8.0
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        base_p = os.path.join(TEX_DIR, f"{tex_pfx}_base.png") if (TEX_DIR and tex_pfx) else None
        norm_p = os.path.join(TEX_DIR, f"{tex_pfx}_normal_rgb.png") if (TEX_DIR and tex_pfx) else None
        if base_p and os.path.exists(base_p):
            im_n = nt.nodes.new("ShaderNodeTexImage")
            im_n.image = bpy.data.images.load(base_p)
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs["Factor"].default_value = 1.0
            mix.inputs["B"].default_value = (*col, 1.0)
            nt.links.new(im_n.outputs["Color"], mix.inputs["A"])
            nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
        else:
            bsdf.inputs["Base Color"].default_value = (*col, 1.0)
        if norm_p and os.path.exists(norm_p):
            ni = nt.nodes.new("ShaderNodeTexImage")
            ni.image = bpy.data.images.load(norm_p)
            ni.image.colorspace_settings.name = "Non-Color"
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nm.inputs["Strength"].default_value = n_str
            nt.links.new(ni.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
        mats[name] = m
    return mats


def export_obj(obj, filename):
    saved_loc = obj.location.copy()
    obj.location = (0.0, 0.0, 0.0)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    path = os.path.join(OUT, filename)
    bpy.ops.wm.obj_export(
        filepath=path,
        export_selected_objects=True,
        export_materials=True,
        export_uv=True,
        export_normals=True,
        forward_axis="Y",
        up_axis="Z",
        export_triangulated_mesh=True,
        apply_transform=False,
    )
    obj.location = saved_loc
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"EXPORTED {filename}: verts={len(obj.data.vertices)} tris={tris} bytes={os.path.getsize(path)}")


def build_and_render():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = make_materials()

    g_body = MeshGroup("up900074_body")
    build_underframe(g_body)
    build_superstructure(g_body)
    build_hood_and_drum(g_body)
    obj_body = g_body.to_blender_object(mats, location=(0.0, 0.0, 0.0))

    g_rotor = MeshGroup("up900074_rotor")
    build_rotor(g_rotor)
    obj_rotor = g_rotor.to_blender_object(mats, location=(0.0, ROTOR_PIVOT_Y, HUB_Z))

    g_chute = MeshGroup("up900074_chute")
    build_chute(g_chute)
    obj_chute = g_chute.to_blender_object(mats, location=(0.0, CHUTE_PIVOT_Y, CHUTE_PIVOT_Z))

    g_trucks = MeshGroup("up900074_trucks")
    build_trucks(g_trucks)
    obj_trucks = g_trucks.to_blender_object(mats, location=(0.0, 0.0, 0.0))

    tender_y_coupled = HOUSE_REAR_Y - 14.0 * FT - 0.32  # coupled neatly right behind rotary rear gangway!
    g_tender = MeshGroup("up900074_tender")
    build_tender(g_tender)
    obj_tender = g_tender.to_blender_object(mats, location=(0.0, tender_y_coupled, 0.0))

    g_ttrucks = MeshGroup("up900074_tender_trucks")
    build_tender_trucks(g_ttrucks)
    g_ttrucks.to_blender_object(mats, location=(0.0, tender_y_coupled, 0.0))

    print(f"PIVOTS (Blender +Y fwd, +Z up):")
    print(f"  ROTOR hub   = (0.000, {ROTOR_PIVOT_Y:.4f}, {HUB_Z:.4f})  [Railroader Unity: (0, {HUB_Z:.4f}, {ROTOR_PIVOT_Y:.4f})]")
    print(f"  CHUTE pivot = (0.000, {CHUTE_PIVOT_Y:.4f}, {CHUTE_PIVOT_Z:.4f})  [Railroader Unity: (0, {CHUTE_PIVOT_Z:.4f}, {CHUTE_PIVOT_Y:.4f})]")
    print(f"  TRUCK sep   = {TRUCK_SEP_FT * FT:.4f} m ({TRUCK_SEP_FT} ft)")

    export_obj(obj_body, "up900074-body.obj")
    export_obj(obj_rotor, "up900074-rotor.obj")
    export_obj(obj_chute, "up900074-chute.obj")
    export_obj(obj_trucks, "up900074-trucks.obj")
    export_obj(obj_tender, "up900074-tender.obj")

    if SAVE_BLEND:
        os.makedirs(os.path.dirname(os.path.abspath(SAVE_BLEND)), exist_ok=True)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(SAVE_BLEND), compress=True)
        print(f"SAVED BLEND {SAVE_BLEND}: bytes={os.path.getsize(SAVE_BLEND)}")

    if not DO_PREVIEW:
        return

    build_showcase_track(mats)
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, -0.30))
    ground = bpy.context.active_object
    gm = bpy.data.materials.new("ground")
    gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.66, 0.69, 0.74, 1)
    gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.92
    ground.data.materials.append(gm)

    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.80, 0.86, 0.94, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.2

    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    bpy.context.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(44), math.radians(10), math.radians(42))
    sun.data.energy = 4.6
    sun.data.angle = math.radians(1.5)

    fill = bpy.data.objects.new("fill", bpy.data.lights.new("fill", "SUN"))
    bpy.context.collection.objects.link(fill)
    fill.rotation_euler = (math.radians(60), math.radians(0), math.radians(-135))
    fill.data.energy = 1.6
    fill.data.color = (0.85, 0.92, 1.0)

    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "GPU"
    s.cycles.samples = 56
    s.cycles.use_denoising = True
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dev_type in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = dev_type
                prefs.get_devices()
                if any(d.type == dev_type for d in prefs.devices):
                    for d in prefs.devices:
                        d.use = (d.type == dev_type)
                    break
            except Exception:
                continue
    except Exception:
        s.cycles.device = "CPU"

    s.render.resolution_x, s.render.resolution_y = 1800, 960
    # Add warm interior cab lamps so the seafoam-green interior, boiler, engine room & gear wheel shine in renders!
    for lname, lpos, lenergy in (
        ("cab_lamp", (0.0, Y(30.5), Z(14.5)), 240),
        ("eng_lamp", (0.0, Y(29.0), Z( 9.5)), 160),
        ("boil_lamp", (0.0, Y( 1.8), Z(11.0)), 220),
        ("dome_lamp", (-0.4, Y(14.0), Z(12.2)), 260),
    ):
        pt = bpy.data.objects.new(lname, bpy.data.lights.new(lname, "POINT"))
        bpy.context.collection.objects.link(pt)
        pt.location = lpos
        pt.data.energy = lenergy
        pt.data.color = (1.0, 0.92, 0.78)
        pt.data.shadow_soft_size = 0.25

    views = (
        ("chute_upper", ( 3.10, Y(43.5), Z(18.0)), (0.00, Y(35.0), Z(12.2)), 42,  48.0),
        ("chute_right", (-5.20, Y(45.5), Z(11.0)), (0.00, Y(36.0), Z(10.5)), 40, -48.0),
        ("chute_left",  (-5.20, Y(45.5), Z(11.0)), (0.00, Y(36.0), Z(10.5)), 40,  48.0),
        ("front34",     (10.50, Y(47.0), Z(11.5)), (0.00, Y(21.0), Z( 8.5)), 38, -48.0),
    )
    for name, loc, target, lens, chute_deg in views:
        obj_chute.rotation_euler = (0.0, math.radians(chute_deg), 0.0)
        cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
        cam.data.lens = lens
        bpy.context.collection.objects.link(cam)
        cam.location = loc
        cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        s.camera = cam
        s.render.filepath = os.path.join(OUT, f"up900074-{name}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    build_and_render()
