#!/usr/bin/env python3
"""
Parametric CAD generator for the Kinetic "Lifecycle of a Monarch Butterfly" Snowflake (Round 2: Real-Wing & Botanical Artistry).

Generates a 3-piece concentric white-PLA FDM ornament designed to print 100% flat on Z=0
with zero supports on a Prusa MK3S+ (0.4 mm nozzle / 0.15 mm layer height, ~197 x 196 mm span),
then spin independently on a single vertical monofilament fishing line threaded along the Y-axis (x=0, z=0.825 mm).

Key Round-2 Upgrades:
  - Piece 3 Monarch Butterfly wings are traced directly from a real Danaus plexippus wing reference
    (traced_monarch_wing.json) with >= 1.51 mm printable veins and 0.30 mm backlit marginal ovals,
    paired with Art Nouveau frost-scroll dendrites and star-lily crown finials.
  - Piece 2 Caterpillars crawl along an arched botanical milkweed stem with curved crescent body
    stripes and sinuous S-curved filaments; Chrysalises feature curved wing-fold tracery and
    1.20 mm golden crown beads.
  - Piece 1 features a sculpted vertically-fluted Monarch egg nestled in a lush S-veined milkweed leaf.

Outputs:
  - stl/piece_1_center_egg_milkweed.stl
  - stl/piece_2_middle_caterpillar_chrysalis.stl
  - stl/piece_3_outer_monarch_snowflake.stl
  - stl/optional_stopper_beads.stl
  - stl/monarch_snowflake_full_plate.stl
  - snowflake_preview_data.json
  - renders/preview_suncatcher.png
  - renders/preview_heightmap_and_bores.png
  - renders/preview_macro_details.png
"""

import json
import math
from pathlib import Path

import manifold3d as m3d
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch, Circle, Patch
from matplotlib.path import Path as MplPath
import numpy as np
import shapely
from shapely.geometry import LineString, MultiPolygon, Point, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union
from shapely import affinity
import trimesh


# ==============================================================================
# PARAMETRIC DESIGN CONSTANTS (All dimensions in millimeters)
# ==============================================================================
XY_SCALE = 1.48             # Scales ~133 mm base motif cleanly to ~197 x 196 mm for a Prusa MK3S+ bed (250 x 210 mm)
OUTER_RADIUS = 70.0 * XY_SCALE  # 103.6 mm nominal outer radius (~197 mm actual span)
LAYER_H = 0.15              # Target FDM layer height (Prusa MK3S+ 0.15mm QUALITY, 0.15 mm first layer)

# Discrete layer-aligned relief tiers (all flat bottomed on Z=0)
H_TRANS = 0.30              # 2 layers: ultra-translucent backlit membrane / flutes / spots
H_MAIN = 0.90               # 6 layers: main snowflake, real wings & motif filigree (stiff across ~197 mm span)
H_ACCENT = 1.20             # 8 layers: chrysalis gold dots, egg shoulder & thorax bevel
H_HUB = 1.65                # 11 layers: bore hubs & matching sculpted bodies
Z_OVERLAP = 0.02            # Vertical overlap before boolean union

# Base concentric ring radii (in unscaled 2D motif space, scaled by XY_SCALE before 3D extrusion)
BASE_P1_R_IN = 15.0
BASE_P1_R_OUT = 17.0
BASE_P2_R_IN = 20.5
BASE_P2_R_IN_WALL = 22.4
BASE_P2_R_OUT_WALL = 36.6
BASE_P2_R_OUT = 38.5
BASE_P3_R_IN = 42.0
BASE_P3_R_IN_WALL = 44.0

# Final scaled concentric ring radii (mm on build plate)
P1_R_IN = BASE_P1_R_IN * XY_SCALE
P1_R_OUT = BASE_P1_R_OUT * XY_SCALE          # 25.16 mm (Ø 50.3 mm)
P2_R_IN = BASE_P2_R_IN * XY_SCALE            # 30.34 mm (Ø 60.7 mm)
P2_R_IN_WALL = BASE_P2_R_IN_WALL * XY_SCALE
P2_R_OUT_WALL = BASE_P2_R_OUT_WALL * XY_SCALE
P2_R_OUT = BASE_P2_R_OUT * XY_SCALE          # 56.98 mm (Ø 114.0 mm)
P3_R_IN = BASE_P3_R_IN * XY_SCALE            # 62.16 mm (Ø 124.3 mm)
P3_R_IN_WALL = BASE_P3_R_IN_WALL * XY_SCALE
RING_GAP = P2_R_IN - P1_R_OUT                # 5.18 mm radial air gap

# Coaxial fishing-line bore & point-to-point pivot cone parameters (runs along Y-axis at x=0, z=0.825 mm)
PRINT_GAP = 0.50            # Exact print-in-place gap between opposing cone tips (mm)
BORE_W = 0.76               # Octagonal throat width in X (0.43 mm side cheek at r=0.81 mm cone apex)
BORE_Z0 = 0.45              # 3 solid floor layers beneath bore
BORE_Z1 = 1.20              # 5 open bore layers (0.75 mm tall), 3 solid roof layers above
BORE_Z_CTR = 0.5 * (BORE_Z0 + BORE_Z1)  # 0.825 mm (= H_HUB / 2)
BORE_OCT_DIAG = 0.54        # 45° corner chamfer bound (|x|+|dz|<=0.54): Ø 0.75 mm inscribed circle, 0.33 mm roof bridge, >= 0.40 mm tip corner wall
BORE_FLARE_W = 1.30         # Entry/exit X-chamfer width at flat open-window mouths (±0.65 mm)
BORE_FLARE_LEN = 0.60       # Lead-in chamfer length along Y at open-window mouths
BASE_HUB_HALF_W = 1.74      # Base 2D hub half-width before XY_SCALE
HUB_HALF_W = BASE_HUB_HALF_W * XY_SCALE  # 2.5752 mm final hub half-width (5.15 mm wide)
POINT_PROTRUSION = 0.5 * (RING_GAP - PRINT_GAP)  # 2.34 mm per cone across 5.18 mm gap -> exact 0.50 mm print gap

BASE_DIR = Path(__file__).resolve().parent
STL_DIR = BASE_DIR / "stl"
RENDER_DIR = BASE_DIR / "renders"
TRACED_WING_JSON = BASE_DIR / "traced_monarch_wing.json"


# ==============================================================================
# CURVE, SHAPELY & MANIFOLD3D HELPERS
# ==============================================================================
def cubic_bezier(p0, p1, p2, p3, n=28):
    """Evaluate a cubic Bezier curve from p0 to p3 with n samples."""
    t = np.linspace(0.0, 1.0, n)[:, None]
    p0, p1, p2, p3 = map(lambda p: np.asarray(p, dtype=float), (p0, p1, p2, p3))
    pts = (
        (1 - t) ** 3 * p0
        + 3 * (1 - t) ** 2 * t * p1
        + 3 * (1 - t) * t ** 2 * p2
        + t ** 3 * p3
    )
    return [tuple(pt) for pt in pts]


def curve_stroke(points, width, cap_style="round", join_style="round"):
    """Buffer a polyline into a clean Shapely Polygon with rounded caps/joins."""
    if len(points) < 2:
        return Polygon()
    ls = LineString(points)
    return ls.buffer(width / 2.0, cap_style=cap_style, join_style=join_style, quad_segs=12)


def tapered_stroke(points, w_start, w_end):
    """Build a smoothly tapered botanical stroke along a polyline."""
    if len(points) < 2:
        return Polygon()
    pts = [np.asarray(p, dtype=float) for p in points]
    dists = [0.0]
    for i in range(1, len(pts)):
        dists.append(dists[-1] + float(np.linalg.norm(pts[i] - pts[i - 1])))
    total = max(dists[-1], 1e-6)
    segs = []
    for i in range(len(pts) - 1):
        t0, t1 = dists[i] / total, dists[i + 1] / total
        r0 = 0.5 * (w_start + (w_end - w_start) * t0)
        r1 = 0.5 * (w_start + (w_end - w_start) * t1)
        c0 = Point(pts[i]).buffer(r0, quad_segs=10)
        c1 = Point(pts[i + 1]).buffer(r1, quad_segs=10)
        segs.append(unary_union([c0, c1]).convex_hull)
    return unary_union(segs).buffer(0)


def mirror_x(geom):
    """Mirror a Shapely geometry across the Y-axis (x -> -x) and union."""
    mir = affinity.scale(geom, xfact=-1.0, yfact=1.0, origin=(0.0, 0.0))
    return unary_union([geom, mir]).buffer(0)


def scale_xy(geom):
    """Scale a 2D Shapely geometry from base motif coordinates to build-plate mm."""
    if geom is None or geom.is_empty:
        return Polygon()
    return affinity.scale(geom, xfact=XY_SCALE, yfact=XY_SCALE, origin=(0.0, 0.0)).buffer(0)


def annulus(r_in, r_out, n=180):
    """Create a clean circular ring centered at (0, 0)."""
    outer = Point(0.0, 0.0).buffer(r_out, quad_segs=n // 4)
    inner = Point(0.0, 0.0).buffer(r_in, quad_segs=n // 4)
    return outer.difference(inner).buffer(0)


def clean_poly(geom, min_area=0.04):
    """Sanitize a Shapely geometry, dropping tiny numerical slivers."""
    if geom is None or geom.is_empty:
        return Polygon()
    g = geom.buffer(0)
    if isinstance(g, Polygon):
        return g if g.area >= min_area else Polygon()
    if isinstance(g, MultiPolygon):
        kept = [p for p in g.geoms if p.area >= min_area]
        if not kept:
            return Polygon()
        return unary_union(kept).buffer(0)
    kept = [p for p in getattr(g, "geoms", []) if isinstance(p, Polygon) and p.area >= min_area]
    return unary_union(kept).buffer(0) if kept else Polygon()


def remove_micro_holes(geom, min_hole_area=0.9):
    """Fill unintended micro-pinholes smaller than min_hole_area inside a Shapely Polygon/MultiPolygon."""
    g = clean_poly(geom, min_area=0.04)
    if g.is_empty:
        return g
    polys = [g] if isinstance(g, Polygon) else list(g.geoms)
    fixed = []
    for p in polys:
        kept_holes = [h for h in p.interiors if Polygon(h).area >= min_hole_area]
        fixed.append(Polygon(p.exterior, kept_holes))
    return unary_union(fixed).buffer(0)


def fillet_in_zone(geom, zone, r):
    """Return localized tangent circular fillet polygons of radius r filling concave corners of geom inside zone."""
    if r <= 0 or geom is None or geom.is_empty or zone is None or zone.is_empty:
        return Polygon()
    pad = zone.buffer(2.4 * r)
    local = geom.intersection(pad)
    if local.is_empty:
        return Polygon()
    closed = local.buffer(r, quad_segs=16).buffer(-r, quad_segs=16)
    return clean_poly(closed.difference(geom).intersection(zone), min_area=0.005)


def shapely_to_cross_section(geom):
    """Convert a Shapely Polygon/MultiPolygon into an oriented manifold3d CrossSection."""
    g = clean_poly(geom)
    if g.is_empty:
        return m3d.CrossSection()
    polys = [g] if isinstance(g, Polygon) else list(g.geoms)
    sections = []
    for p in polys:
        if p.area < 0.04:
            continue
        op = orient(p, sign=1.0)
        rings = [list(op.exterior.coords)[:-1]]
        for hole in op.interiors:
            if Polygon(hole).area >= 0.04:
                rings.append(list(hole.coords)[:-1])
        cs = m3d.CrossSection(rings)
        if not cs.is_empty():
            sections.append(cs)
    if not sections:
        return m3d.CrossSection()
    if len(sections) == 1:
        return sections[0]
    return m3d.CrossSection.batch_boolean(sections, m3d.OpType.Add)


def build_layered_manifold(poly_06, poly_12, poly_16, poly_20):
    """Build a single watertight Manifold from 4 relief height tiers on Z=0."""
    p20 = clean_poly(poly_20)
    p16 = clean_poly(unary_union([clean_poly(poly_16), p20]))
    p12 = clean_poly(unary_union([clean_poly(poly_12), p16]))
    p06 = clean_poly(unary_union([clean_poly(poly_06), p12]))

    parts = []
    if not p06.is_empty:
        cs06 = shapely_to_cross_section(p06)
        if not cs06.is_empty():
            parts.append(m3d.Manifold.extrude(cs06, H_TRANS))
    if not p12.is_empty:
        cs12 = shapely_to_cross_section(p12)
        if not cs12.is_empty():
            h = H_MAIN - (H_TRANS - Z_OVERLAP)
            parts.append(m3d.Manifold.extrude(cs12, h).translate([0.0, 0.0, H_TRANS - Z_OVERLAP]))
    if not p16.is_empty:
        cs16 = shapely_to_cross_section(p16)
        if not cs16.is_empty():
            h = H_ACCENT - (H_MAIN - Z_OVERLAP)
            parts.append(m3d.Manifold.extrude(cs16, h).translate([0.0, 0.0, H_MAIN - Z_OVERLAP]))
    if not p20.is_empty:
        cs20 = shapely_to_cross_section(p20)
        if not cs20.is_empty():
            h = H_HUB - (H_ACCENT - Z_OVERLAP)
            parts.append(m3d.Manifold.extrude(cs20, h).translate([0.0, 0.0, H_ACCENT - Z_OVERLAP]))

    if not parts:
        raise ValueError("Empty layered manifold")
    if len(parts) == 1:
        return parts[0]
    return m3d.Manifold.batch_boolean(parts, m3d.OpType.Add)


def make_chamfer_prism(y_mouth, inward_sign):
    """Create a flared X-lead-in wedge prism at a flat open-window bore mouth located at y_mouth."""
    y0 = y_mouth - inward_sign * 0.25
    y1 = y_mouth + inward_sign * BORE_FLARE_LEN
    hw_out = BORE_FLARE_W / 2.0 + 0.08
    hw_in = BORE_W / 2.0
    if y0 < y1:
        pts = [(-hw_out, y0), (hw_out, y0), (hw_in, y1), (-hw_in, y1)]
    else:
        pts = [(-hw_in, y1), (hw_in, y1), (hw_out, y0), (-hw_out, y0)]
    cs = shapely_to_cross_section(Polygon(pts))
    return m3d.Manifold.extrude(cs, BORE_Z1 - BORE_Z0).translate([0.0, 0.0, BORE_Z0])


def subtract_axis_bores(solid, open_mouth_flares):
    """
    Subtract coaxial Y-axis octagonal tunnel (0.76 x 0.75 mm, 45° corner chamfers -> Ø 0.75 mm
    inscribed circle, 0.33 mm roof bridge, >= 0.40 mm cone-tip corner wall) plus horizontal X-flare
    chamfers ONLY at flat open-window mouths (y_mouth, inward_sign) — never at pivot cone tips.
    """
    y_span = OUTER_RADIUS * 2.3
    hw = BORE_W / 2.0
    hh = (BORE_Z1 - BORE_Z0) / 2.0
    cx = BORE_OCT_DIAG - hh
    cz = BORE_OCT_DIAG - hw
    oct_cs = m3d.CrossSection([[
        (cx, -hh), (hw, -cz),
        (hw,  cz), (cx,  hh),
        (-cx,  hh), (-hw,  cz),
        (-hw, -cz), (-cx, -hh),
    ]])
    tunnel = (
        m3d.Manifold.extrude(oct_cs, y_span)
        .translate([0.0, 0.0, -y_span / 2.0])
        .rotate([90.0, 0.0, 0.0])
        .translate([0.0, 0.0, BORE_Z_CTR])
    )
    cutters = [tunnel]
    for y_mouth, inward_sign in open_mouth_flares:
        cutters.append(make_chamfer_prism(y_mouth, inward_sign=inward_sign))
    cutter_union = m3d.Manifold.batch_boolean(cutters, m3d.OpType.Add)
    return solid - cutter_union


def make_point_cone(y_rim, dir_sign):
    """
    Build an axisymmetric 3D convex point-to-point pivot cone protruding POINT_PROTRUSION mm from y_rim
    in direction dir_sign (+1 = +Y, -1 = -Y), centered on (x=0, z=0.825 mm) and clipped to Z in [0, 1.65].
    - 45° self-supporting tapered cone from r=HUB_HALF_W to r=0.83, crowned to r=0.81 mm (Ø 1.62 mm) at h=POINT_PROTRUSION.
    - Bed footprint (Z=0, r=0.825) stops ~0.10 mm behind apex so elephant's foot never drags.
    - Two opposing cones across the 5.18 mm ring gap leave a crisp 0.50 mm print-in-place gap and kiss apex-to-apex
      with zero wedging or binding.
    """
    r_shoulder = 0.83
    h_shoulder = POINT_PROTRUSION - 0.13   # 2.21 mm
    h_taper_start = h_shoulder - (HUB_HALF_W - r_shoulder)  # ~0.465 mm -> exact 45° slope
    cs = m3d.CrossSection([[
        (0.0, -0.75),
        (HUB_HALF_W, -0.75),
        (HUB_HALF_W, h_taper_start),
        (r_shoulder, h_shoulder),
        (0.82, POINT_PROTRUSION - 0.065),
        (0.81, POINT_PROTRUSION),
        (0.0, POINT_PROTRUSION),
    ]])
    rev = m3d.Manifold.revolve(cs, circular_segments=64)
    rot_x = -90.0 if dir_sign > 0 else 90.0
    positioned = rev.rotate([rot_x, 0.0, 0.0]).translate([0.0, y_rim, BORE_Z_CTR])
    bed_clip = m3d.Manifold.cube([12.0, 12.0, H_HUB], center=True).translate(
        [0.0, y_rim + dir_sign * 0.5 * POINT_PROTRUSION, BORE_Z_CTR]
    )
    return positioned ^ bed_clip


def cross_section_to_shapely(cs):
    """Convert a manifold3d.CrossSection into a clean Shapely Polygon/MultiPolygon via parity XOR."""
    polys = cs.to_polygons()
    if not polys:
        return Polygon()
    acc = Polygon()
    for ring in polys:
        if len(ring) < 3:
            continue
        p = Polygon(ring).buffer(0)
        if not p.is_empty:
            acc = acc.symmetric_difference(p)
    return clean_poly(acc, min_area=0.01)


def manifold_to_trimesh(m):
    """Convert a manifold3d.Manifold into a trimesh.Trimesh preserving exact manifold topology."""
    mesh_data = m.to_mesh64()
    verts = np.asarray(mesh_data.vert_properties[:, :3], dtype=np.float64)
    faces = np.asarray(mesh_data.tri_verts, dtype=np.int64)
    return trimesh.Trimesh(vertices=verts, faces=faces, process=False)


def rotate_deg(geom, angle_deg):
    """Rotate a Shapely geometry counter-clockwise about origin (0, 0)."""
    return affinity.rotate(geom, angle_deg, origin=(0.0, 0.0))


def rounded_bar_y(y_lo, y_hi, half_w, end_r=0.45):
    """Create a symmetric pill/rounded bar along Y from y_lo to y_hi with half-width half_w."""
    box = Polygon([(-half_w, y_lo), (half_w, y_lo), (half_w, y_hi), (-half_w, y_hi)])
    if end_r > 0:
        inset = box.buffer(-end_r, join_style="mitre").buffer(end_r, quad_segs=10)
        if not inset.is_empty:
            return inset
    return box


def tapered_hub_y(y_outer, y_taper_start, y_inner, hw_outer, hw_inner):
    """Create a bore hub along Y with full width across the ring and a smooth botanical taper at the inner end."""
    if y_outer > y_inner:
        half = (
            [(0.0, y_outer), (hw_outer, y_outer), (hw_outer, y_taper_start)]
            + cubic_bezier(
                (hw_outer, y_taper_start),
                (hw_outer, y_taper_start - 0.45 * (y_taper_start - y_inner)),
                (hw_inner + 0.14 * (hw_outer - hw_inner), y_inner + 0.25 * (y_taper_start - y_inner)),
                (hw_inner, y_inner),
                14,
            )
            + [(0.0, y_inner)]
        )
    else:
        half = (
            [(0.0, y_outer), (hw_outer, y_outer), (hw_outer, y_taper_start)]
            + cubic_bezier(
                (hw_outer, y_taper_start),
                (hw_outer, y_taper_start + 0.45 * (y_inner - y_taper_start)),
                (hw_inner + 0.14 * (hw_outer - hw_inner), y_inner - 0.25 * (y_inner - y_taper_start)),
                (hw_inner, y_inner),
                14,
            )
            + [(0.0, y_inner)]
        )
    return mirror_x(Polygon(half)).buffer(0)


# ==============================================================================
# PIECE 1: CENTER MEDALLION — STAGE 1: MONARCH EGG ON MILKWEED (R = 0 -> 17 mm)
# ==============================================================================
def build_piece_1():
    """Build Piece 1 (Center Medallion: Vertically-Fluted Monarch Egg on Botanical Milkweed Leaf)."""
    rim = annulus(BASE_P1_R_IN, BASE_P1_R_OUT)

    outer_disk = Point(0.0, 0.0).buffer(BASE_P1_R_OUT, quad_segs=64)
    hub_top = tapered_hub_y(17.2, 15.0, 14.0, BASE_HUB_HALF_W, 1.22).intersection(outer_disk)
    hub_bot = affinity.scale(hub_top, yfact=-1.0, origin=(0.0, 0.0))

    # --- Sculpted Monarch Egg (y = -6.95 to +7.80 base -> ~20.3 x 21.8 mm scaled) ---
    egg_half_pts = (
        [(0.0, -6.95)]
        + cubic_bezier((0.0, -6.95), (4.35, -6.95), (6.85, -5.45), (6.85, -2.05), 18)
        + cubic_bezier((6.85, -2.05), (6.85, 1.55), (4.45, 5.55), (2.40, 7.35), 22)
        + cubic_bezier((2.40, 7.35), (2.05, 7.70), (1.15, 7.80), (0.0, 7.80), 10)
    )
    egg_full = mirror_x(Polygon(egg_half_pts))

    # Slimmer central bore keel (1.65 mm) + delicate contoured ridge highlight (1.20 mm)
    egg_keel_hw = 1.28
    egg_20 = mirror_x(
        Polygon(
            [(0.0, -6.95), (egg_keel_hw, -6.95)]
            + cubic_bezier((egg_keel_hw, -6.95), (egg_keel_hw, -2.0), (egg_keel_hw, 3.5), (1.16, 7.55), 14)
            + [(0.0, 7.75)]
        )
    ).intersection(egg_full)

    egg_16 = mirror_x(
        Polygon(
            [(0.0, -6.95), (1.58, -6.85)]
            + cubic_bezier((1.58, -6.85), (1.74, -2.0), (1.68, 3.0), (1.36, 7.55), 14)
            + [(0.0, 7.75)]
        )
    ).intersection(egg_full)

    # Raised 0.90 mm Faceted Egg Flutes: outer rim + 2 longitudinal meridian ribs + 3 arched cross-ribs
    egg_rim = egg_full.difference(egg_full.buffer(-0.78))
    meridian_in = curve_stroke(
        cubic_bezier((2.65, -6.60), (3.75, -2.9), (3.70, 1.3), (1.80, 7.15), 22),
        width=0.62,
    )
    meridian_out = curve_stroke(
        cubic_bezier((4.55, -5.95), (5.85, -2.6), (5.65, 1.2), (2.90, 6.20), 22),
        width=0.62,
    )
    cross_lo = curve_stroke(
        cubic_bezier((1.20, -3.55), (3.60, -4.05), (5.30, -3.85), (6.80, -3.15), 16),
        width=0.58,
    )
    cross_mid = curve_stroke(
        cubic_bezier((1.20, -0.05), (3.60, -0.35), (5.30, -0.20), (6.75, 0.35), 16),
        width=0.58,
    )
    cross_hi = curve_stroke(
        cubic_bezier((1.20, 3.45), (3.10, 3.20), (4.50, 3.35), (5.55, 3.85), 16),
        width=0.58,
    )
    egg_ribs = mirror_x(unary_union([meridian_in, meridian_out, cross_lo, cross_mid, cross_hi])).intersection(egg_full)
    egg_12 = remove_micro_holes(unary_union([egg_rim, egg_ribs]), min_hole_area=0.22)

    # --- Gossamer Botanical Milkweed Leaf (Asclepias) with 5 Pinnate S-Veins & Floss Scrolls ---
    leaf_edge_pts = (
        cubic_bezier((1.35, -14.3), (4.6, -12.6), (10.0, -8.7), (10.0, -1.7), 26)
        + cubic_bezier((10.0, -1.7), (10.1, 4.6), (5.4, 10.4), (1.35, 14.3), 26)
    )
    leaf_edge = curve_stroke(leaf_edge_pts, width=0.96)

    # Curved open-axis corridor rails (leaving x ∈ [-0.92, +0.92] completely open air)
    upper_corridor_rail = curve_stroke(
        cubic_bezier((1.22, 6.4), (1.72, 9.2), (1.72, 11.8), (1.35, 14.3), 20),
        width=0.92,
    )
    lower_corridor_rail = curve_stroke(
        cubic_bezier((1.35, -14.3), (1.72, -11.4), (1.72, -8.8), (1.28, -6.0), 20),
        width=0.92,
    )

    # 5 pairs of graceful S-curved pinnate milkweed veins (anchored cleanly into egg_rim / rail & flush on leaf_edge)
    vein_1 = curve_stroke(cubic_bezier((1.60, -10.8), (3.80, -10.75), (5.80, -10.15), (7.52, -9.20), 18), width=0.72)
    vein_2 = curve_stroke(cubic_bezier((4.70, -5.75), (6.50, -5.65), (8.20, -5.25), (9.67, -4.60), 18), width=0.72)
    vein_3 = curve_stroke(cubic_bezier((6.30, -2.00), (7.65, -1.75), (8.90, -1.15), (9.94, -0.30), 18), width=0.72)
    vein_4 = curve_stroke(cubic_bezier((5.35,  2.20), (6.65,  2.65), (7.75,  3.45), (8.69,  4.40), 18), width=0.72)
    vein_5 = curve_stroke(cubic_bezier((2.75,  6.35), (4.05,  6.95), (5.20,  7.80), (6.17,  8.80), 18), width=0.72)

    # Curling Art Nouveau milkweed-floss tendrils & side curls anchoring leaf into inner rim (R=15.0)
    tie_upper = curve_stroke(cubic_bezier((6.17, 8.80), (8.20, 9.85), (10.50, 9.25), (12.80, 9.80), 18), width=0.88)
    floss_up_curl = curve_stroke(cubic_bezier((8.25, 9.40), (8.95, 11.20), (10.05, 12.15), (10.55, 11.45), 14), width=0.74)
    tie_lower = curve_stroke(cubic_bezier((9.67, -4.60), (11.10, -5.65), (12.25, -6.40), (13.60, -7.80), 18), width=0.88)
    floss_lo_curl = curve_stroke(cubic_bezier((10.90, -5.49), (10.75, -7.75), (11.65, -9.25), (12.75, -9.15), 14), width=0.74)

    leaf_frame = remove_micro_holes(
        mirror_x(
            unary_union([
                leaf_edge, upper_corridor_rail, lower_corridor_rail,
                vein_1, vein_2, vein_3, vein_4, vein_5,
                tie_upper, floss_up_curl, tie_lower, floss_lo_curl,
            ])
        ),
        min_hole_area=0.45,
    ).difference(egg_full.buffer(-0.75))

    poly_06 = egg_full
    poly_12 = unary_union([rim, leaf_frame, egg_12])
    tie_zones = unary_union([
        Point(x, y).buffer(1.4)
        for x, y in [(11.8, 9.4), (-11.8, 9.4), (13.0, -7.4), (-13.0, -7.4)]
    ])
    poly_12 = unary_union([poly_12, fillet_in_zone(poly_12, tie_zones, r=0.50)])
    poly_16 = unary_union([rim, egg_16])
    poly_20 = unary_union([hub_top, hub_bot, egg_20])

    corridor_top = Polygon([(-0.92, 7.80), (0.92, 7.80), (0.92, 14.0), (-0.92, 14.0)])
    corridor_bot = Polygon([(-0.92, -14.0), (0.92, -14.0), (0.92, -6.95), (-0.92, -6.95)])
    corridor_clear = unary_union([corridor_top, corridor_bot])
    poly_06 = poly_06.difference(corridor_clear)
    poly_12 = poly_12.difference(corridor_clear)
    poly_16 = poly_16.difference(corridor_clear)

    poly_06 = scale_xy(poly_06)
    poly_12 = scale_xy(poly_12)
    poly_16 = scale_xy(poly_16)
    poly_20 = scale_xy(poly_20)

    cone_top = make_point_cone(P1_R_OUT, +1.0)
    cone_bot = make_point_cone(-P1_R_OUT, -1.0)
    # Project point-to-point cone silhouettes onto top tier for fillets & 2D flat renders
    vis_pivots = unary_union([
        cross_section_to_shapely(cone_top.project()),
        cross_section_to_shapely(cone_bot.project()),
    ])
    rim_s = scale_xy(rim)
    cone_root_zones = unary_union([
        Point(sx * HUB_HALF_W, sy * P1_R_OUT).buffer(2.6)
        for sx in (-1.0, 1.0)
        for sy in (-1.0, 1.0)
    ])
    poly_16 = unary_union([
        poly_16,
        fillet_in_zone(unary_union([rim_s, vis_pivots]).buffer(0), cone_root_zones, r=1.50),
    ])

    solid = build_layered_manifold(poly_06, poly_12, poly_16, poly_20)
    solid = m3d.Manifold.batch_boolean([solid, cone_top, cone_bot], m3d.OpType.Add)

    open_mouth_flares = [
        (-14.0 * XY_SCALE, -1.0),
        (-6.95 * XY_SCALE, +1.0),
        (7.45 * XY_SCALE, -1.0),
        (14.0 * XY_SCALE, +1.0),
    ]
    solid = subtract_axis_bores(solid, open_mouth_flares)

    tiers = {
        "0.6": poly_06,
        "1.2": poly_12,
        "1.6": poly_16,
        "2.0": clean_poly(unary_union([poly_20, vis_pivots])),
    }
    bore_intervals = [
        (-P1_R_OUT, -14.0 * XY_SCALE),
        (-6.95 * XY_SCALE, 7.45 * XY_SCALE),
        (14.0 * XY_SCALE, P1_R_OUT),
    ]
    pivot_tips = [
        (-(P1_R_OUT + POINT_PROTRUSION), -1.0),
        (P1_R_OUT + POINT_PROTRUSION, +1.0),
    ]
    return solid, tiers, bore_intervals, pivot_tips


# ==============================================================================
# PIECE 2: MIDDLE SPINNING RING — STAGES 2 & 3: CATERPILLARS & CHRYSALISES
# ==============================================================================
def build_chrysalis_motif():
    """Build one hanging Art Nouveau Monarch chrysalis aligned along +Y (R=22.4 to 36.6 mm)."""
    # Delicate silk cremaster button & curved stem from outer rim (36.8) down to pupa top (34.55)
    stem = curve_stroke(cubic_bezier((0.0, 36.8), (0.35, 35.9), (-0.25, 35.2), (0.0, 34.55), 12), width=0.96)
    stem = unary_union([mirror_x(stem), Point(0.0, 34.80).buffer(0.66, quad_segs=10)])

    # Fuller faceted teardrop pupa silhouette (R=24.0 to R=34.95, max half_w=3.95 at crown R=31.9)
    half_shell = (
        [(0.0, 24.0)]
        + cubic_bezier((0.0, 24.0), (1.70, 24.1), (2.52, 26.0), (3.22, 29.0), 14)
        + cubic_bezier((3.22, 29.0), (3.76, 30.8), (3.95, 31.9), (3.44, 33.1), 12)
        + cubic_bezier((3.44, 33.1), (2.58, 34.4), (1.12, 34.95), (0.0, 34.95), 10)
    )
    shell_full = mirror_x(Polygon(half_shell))
    shell_border = shell_full.difference(shell_full.buffer(-0.84))

    # Gossamer crown band, developing-wing veins & wing-fold tracery inside translucent pupa (0.90 mm)
    crown_band = curve_stroke([(-3.65, 31.95), (0.0, 31.48), (3.65, 31.95)], width=0.84).intersection(shell_full)
    mid_vein = curve_stroke([(0.0, 24.2), (0.0, 31.7)], width=0.72).intersection(shell_full)
    wing_fold = mirror_x(
        curve_stroke(cubic_bezier((0.0, 25.9), (1.62, 27.6), (2.68, 29.7), (3.15, 31.75), 14), width=0.68)
    ).intersection(shell_full)
    wing_vein_a = mirror_x(
        curve_stroke(cubic_bezier((0.64, 25.3), (1.56, 27.1), (2.15, 29.3), (2.26, 31.55), 14), width=0.64)
    ).intersection(shell_full)
    wing_vein_b = mirror_x(
        curve_stroke(cubic_bezier((1.80, 27.9), (2.60, 29.0), (3.26, 30.3), (3.40, 31.45), 12), width=0.64)
    ).intersection(shell_full)

    # Iconic golden-dot crown ridge (5 beads) + 2 paired lower wing-sheath jewel dots (1.20 mm relief)
    dots = [
        Point(0.0, 31.48).buffer(0.60, quad_segs=10),
        Point(1.36, 31.60).buffer(0.55, quad_segs=10),
        Point(2.64, 31.86).buffer(0.50, quad_segs=10),
        Point(1.24, 27.05).buffer(0.46, quad_segs=10),
    ]
    crown_dots = mirror_x(unary_union(dots))

    # Forked Art Nouveau cradle tendrils anchoring smoothly to inner rim (R=22.4)
    cradle_main = curve_stroke(cubic_bezier((1.18, 24.4), (1.35, 23.4), (2.30, 22.8), (2.65, 21.8), 14), width=0.84)
    cradle_curl = curve_stroke(cubic_bezier((1.65, 23.2), (2.40, 23.7), (2.95, 23.3), (2.75, 22.6), 12), width=0.70)
    cradle = mirror_x(unary_union([cradle_main, cradle_curl]))

    p06 = shell_full
    p12 = remove_micro_holes(
        unary_union([stem, shell_border, crown_band, mid_vein, wing_fold, wing_vein_a, wing_vein_b, cradle]),
        min_hole_area=0.22,
    )
    p16 = crown_dots
    return {"0.6": p06, "1.2": p12, "1.6": p16}


def build_open_axis_chrysalis_frame():
    """Build the Open-Axis Chrysalis Lantern Frame at 90 deg (+Y), keeping x in [-1.22, +1.22] open air."""
    arm_pts = (
        cubic_bezier((1.32, 35.8), (2.15, 34.4), (3.25, 33.2), (3.32, 31.6), 14)
        + cubic_bezier((3.32, 31.6), (3.42, 29.8), (2.45, 26.8), (1.32, 23.2), 16)
    )
    frame_arm = curve_stroke(arm_pts, width=0.96)
    brace = curve_stroke(
        cubic_bezier((2.75, 31.5), (2.05, 30.0), (1.60, 28.1), (1.42, 26.2), 12),
        width=0.78,
    )
    inner_scroll = curve_stroke(
        cubic_bezier((2.60, 28.4), (2.05, 27.6), (1.75, 26.1), (2.15, 25.0), 12),
        width=0.74,
    )
    dots = unary_union([
        Point(2.20, 31.72).buffer(0.48, quad_segs=10),
        Point(3.12, 31.58).buffer(0.46, quad_segs=10),
        Point(2.55, 28.35).buffer(0.42, quad_segs=10),
    ])
    p12 = mirror_x(unary_union([frame_arm, brace, inner_scroll]))
    p16 = mirror_x(dots)
    corridor = Polygon([(-1.20, 23.4), (1.20, 23.4), (1.20, 35.6), (-1.20, 35.6)])
    return {"0.6": Polygon(), "1.2": p12.difference(corridor), "1.6": p16.difference(corridor)}


def build_caterpillar_motif_right(center_angle_deg):
    """
    Build one sinuous 3-tone Monarch caterpillar centered at `center_angle_deg` on the RIGHT half
    of Piece 2, with big sweeping twin front feelers, small perky twin rear feelers, tiny legs,
    and an arched nibbled milkweed leaf perch!
    """
    n_pts = 96
    ts = np.linspace(-1.0, 1.0, n_pts)  # -1 = tail, +1 = head (toward +Y)

    def spine_polar(t):
        ang = t * 12.4
        r = 28.4 + 2.8 * (max(0.0, math.cos(t * math.pi * 0.48)) ** 1.15)
        return ang, r

    def half_thickness(t):
        if t < -0.78:
            u = (t + 1.0) / 0.22
            return 1.25 + 0.94 * math.sin(u * math.pi / 2)
        if t > 0.72:
            u = (1.0 - t) / 0.28
            return 1.45 + 0.75 * math.sin(u * math.pi / 2)
        return 2.18 + 0.14 * math.cos(t * 1.4)

    def polar_to_xy(ang_deg, r):
        a = math.radians(center_angle_deg + ang_deg)
        return (r * math.cos(a), r * math.sin(a))

    dorsal_pts, ventral_pts = [], []
    for t in ts:
        ang, r = spine_polar(t)
        hw = half_thickness(t)
        dorsal_pts.append(polar_to_xy(ang, r + hw))
        ventral_pts.append(polar_to_xy(ang, r - hw))

    ang_h, r_h = spine_polar(1.0)
    hw_h = half_thickness(1.0)
    head_center = polar_to_xy(ang_h, r_h)
    ang_t, r_t = spine_polar(-1.0)
    hw_t = half_thickness(-1.0)
    tail_center = polar_to_xy(ang_t, r_t)

    body_poly = unary_union([
        Polygon(dorsal_pts + ventral_pts[::-1]).buffer(0),
        Point(head_center).buffer(hw_h, quad_segs=14),
        Point(tail_center).buffer(hw_t, quad_segs=14),
    ]).buffer(0)

    body_border = body_poly.difference(body_poly.buffer(-0.68))

    # True 3-tone backlit body striping:
    #   - 0.60 mm base: crisp open white slits between stripes & glowing head face spot
    #   - 1.20 mm medium bars (odd indices): soft pearl mid-tone ("yellow" Monarch bands)
    #   - 1.60 mm bold bars (even indices + head brow + tail cap): deepest contrast ("black" bands)
    stripe_ts = np.linspace(-0.78, 0.72, 11)
    black_bars = []
    yellow_bars = []
    for idx, st in enumerate(stripe_ts):
        ang, r = spine_polar(st)
        hw = half_thickness(st) + 0.35
        p_in = polar_to_xy(ang - 0.5, r - hw)
        p_mid = polar_to_xy(ang + 1.2, r)
        p_out = polar_to_xy(ang - 0.5, r + hw)
        is_black = (idx % 2 == 0)
        w = 0.66 if is_black else 0.56
        bar = curve_stroke(cubic_bezier(p_in, p_mid, p_mid, p_out, 10), width=w)
        if is_black:
            black_bars.append(bar)
        else:
            yellow_bars.append(bar)

    # Head brow stripe at neck/face boundary (encloses cute glowing 0.60 mm face oval in front!) + tail accent
    ang_hb, r_hb = spine_polar(0.87)
    hw_hb = half_thickness(0.87) + 0.30
    head_brow = curve_stroke(
        cubic_bezier(
            polar_to_xy(ang_hb - 0.4, r_hb - hw_hb),
            polar_to_xy(ang_hb + 1.1, r_hb),
            polar_to_xy(ang_hb + 1.1, r_hb),
            polar_to_xy(ang_hb - 0.4, r_hb + hw_hb),
            10,
        ),
        width=0.64,
    )
    ang_ta, r_ta = spine_polar(-0.92)
    hw_ta = half_thickness(-0.92) + 0.25
    tail_accent = curve_stroke(
        [polar_to_xy(ang_ta, r_ta - hw_ta), polar_to_xy(ang_ta, r_ta + hw_ta)],
        width=0.58,
    )

    black_all = unary_union(black_bars + [head_brow, tail_accent]).intersection(body_poly)
    stripes_16 = clean_poly(black_all)
    stripes_12 = unary_union([black_all] + yellow_bars).intersection(body_poly)

    # ADORABLE BIG SWEEPING TWIN FRONT FEELERS (free-standing, clear of neighboring chrysalises/rims)
    f_tip1 = polar_to_xy(19.2, 32.5)
    f_feeler1 = unary_union([
        tapered_stroke(
            cubic_bezier(
                polar_to_xy(12.0, 29.5),
                polar_to_xy(14.8, 32.9),
                polar_to_xy(17.6, 33.7),
                f_tip1,
                18,
            ),
            w_start=0.92,
            w_end=0.72,
        ),
        Point(f_tip1).buffer(0.36, quad_segs=10),
    ])
    f_tip2 = polar_to_xy(18.8, 28.6)
    f_feeler2 = unary_union([
        tapered_stroke(
            cubic_bezier(
                polar_to_xy(12.2, 28.1),
                polar_to_xy(15.2, 30.3),
                polar_to_xy(17.7, 30.0),
                f_tip2,
                18,
            ),
            w_start=0.88,
            w_end=0.70,
        ),
        Point(f_tip2).buffer(0.35, quad_segs=10),
    ])

    # CUTE SMALL PERKY TWIN REAR FEELERS (~half front length, cleanly separated)
    r_tip1 = polar_to_xy(-15.7, 31.4)
    r_feeler1 = tapered_stroke(
        cubic_bezier(
            polar_to_xy(-12.0, 29.3),
            polar_to_xy(-14.0, 31.6),
            polar_to_xy(-15.0, 32.0),
            r_tip1,
            14,
        ),
        w_start=0.80,
        w_end=0.66,
    )
    r_tip2 = polar_to_xy(-15.4, 27.9)
    r_feeler2 = tapered_stroke(
        cubic_bezier(
            polar_to_xy(-12.2, 28.0),
            polar_to_xy(-14.0, 29.0),
            polar_to_xy(-14.9, 28.8),
            r_tip2,
            14,
        ),
        w_start=0.78,
        w_end=0.64,
    )

    # Graceful arched nibbled milkweed leaf-stem perch beneath caterpillar + tiny true legs & prolegs!
    def r_stem_fn(ang_deg):
        return 22.1 + 2.5 * (max(0.0, math.cos(ang_deg / 12.8 * math.pi / 2)) ** 1.1)

    stem_arc_pts = [polar_to_xy(a, r_stem_fn(a)) for a in np.linspace(-11.8, 11.8, 22)]
    leaf_stem_arc = curve_stroke(stem_arc_pts, width=0.92)
    stem_root_l = curve_stroke([polar_to_xy(-10.5, r_stem_fn(-10.5)), polar_to_xy(-11.8, 21.8)], width=0.90)
    stem_root_r = curve_stroke([polar_to_xy(10.5, r_stem_fn(10.5)), polar_to_xy(11.8, 21.8)], width=0.90)

    # Delicate leaf blade rim hugging the stem with a cute nibbled bay near head
    leaf_blade = curve_stroke(
        cubic_bezier(polar_to_xy(-9.2, 23.0), polar_to_xy(-4.5, 25.5), polar_to_xy(1.5, 25.8), polar_to_xy(5.2, 24.4), 16)
        + cubic_bezier(polar_to_xy(5.2, 24.4), polar_to_xy(6.4, 23.3), polar_to_xy(8.2, 23.0), polar_to_xy(9.6, 23.2), 10),
        width=0.74,
    )
    leaf_vein_l = curve_stroke([polar_to_xy(-4.8, 24.1), polar_to_xy(-2.4, 25.3)], width=0.62)
    leaf_vein_r = curve_stroke([polar_to_xy(0.5, 24.6), polar_to_xy(2.5, 25.4)], width=0.62)

    legs = []
    # 3 tiny forward-tucked front thoracic true legs
    for lt in (0.62, 0.75, 0.88):
        ang_l, r_l = spine_polar(lt)
        hw_l = half_thickness(lt)
        legs.append(
            curve_stroke(
                [polar_to_xy(ang_l, r_l - hw_l + 0.3), polar_to_xy(ang_l + 0.8, r_stem_fn(ang_l + 0.6))],
                width=0.58,
            )
        )
    # 4 plump prolegs + 1 rear anal clasper gripping the arched stem
    for pt_t, w_leg in ((-0.82, 0.76), (-0.40, 0.74), (-0.14, 0.74), (0.12, 0.74), (0.38, 0.74)):
        ang_p, r_p = spine_polar(pt_t)
        hw_p = half_thickness(pt_t)
        legs.append(
            curve_stroke(
                [polar_to_xy(ang_p, r_p - hw_p + 0.35), polar_to_xy(ang_p * 0.94, r_stem_fn(ang_p * 0.94))],
                width=w_leg,
            )
        )

    # Graceful curved dorsal milkweed-vine anchor to outer rim (36.8), clear of feelers
    dorsal_anchor = curve_stroke(
        cubic_bezier(polar_to_xy(-0.5, 32.8), polar_to_xy(-2.2, 34.4), polar_to_xy(1.4, 35.6), polar_to_xy(0.0, 37.0), 14),
        width=0.90,
    )
    vine_curl_l = curve_stroke(
        cubic_bezier(polar_to_xy(-0.4, 34.6), polar_to_xy(-3.0, 35.4), polar_to_xy(-5.0, 34.8), polar_to_xy(-4.5, 33.8), 12),
        width=0.72,
    )
    vine_curl_r = curve_stroke(
        cubic_bezier(polar_to_xy(0.3, 34.8), polar_to_xy(3.0, 35.6), polar_to_xy(4.8, 35.0), polar_to_xy(4.2, 34.0), 12),
        width=0.72,
    )

    feeler_crotch_zone = Point(polar_to_xy(13.0, 29.0)).buffer(2.0)
    feeler_fillet = fillet_in_zone(
        unary_union([body_poly, f_feeler1, f_feeler2]).buffer(0),
        feeler_crotch_zone,
        r=0.45,
    )

    p06 = body_poly
    p12 = remove_micro_holes(
        unary_union(
            [
                body_border,
                stripes_12,
                f_feeler1,
                f_feeler2,
                feeler_fillet,
                r_feeler1,
                r_feeler2,
                leaf_stem_arc,
                stem_root_l,
                stem_root_r,
                leaf_blade,
                leaf_vein_l,
                leaf_vein_r,
                dorsal_anchor,
                vine_curl_l,
                vine_curl_r,
            ]
            + legs
        ),
        min_hole_area=0.30,
    )
    return {"0.6": p06, "1.2": p12, "1.6": stripes_16}


def build_piece_2():
    """Build Piece 2 (Middle Spinning Ring: 4 Chrysalises, 2 Open-Axis Frames, 6 Caterpillars)."""
    inner_rim = annulus(BASE_P2_R_IN, BASE_P2_R_IN_WALL)
    outer_rim = annulus(BASE_P2_R_OUT_WALL, BASE_P2_R_OUT)

    hub_out_top = tapered_hub_y(38.7, BASE_P2_R_OUT_WALL, 35.6, BASE_HUB_HALF_W, 1.22).intersection(
        Point(0.0, 0.0).buffer(BASE_P2_R_OUT, quad_segs=96)
    )
    hub_out_bot = affinity.scale(hub_out_top, yfact=-1.0, origin=(0.0, 0.0))
    hub_in_top = tapered_hub_y(20.3, BASE_P2_R_IN_WALL, 23.4, BASE_HUB_HALF_W, 1.22).difference(
        Point(0.0, 0.0).buffer(BASE_P2_R_IN, quad_segs=96)
    )
    hub_in_bot = affinity.scale(hub_in_top, yfact=-1.0, origin=(0.0, 0.0))

    p06_list = []
    p12_list = [inner_rim, outer_rim]
    p16_list = [inner_rim, outer_rim]
    p20_list = [hub_out_top, hub_out_bot, hub_in_top, hub_in_bot]

    chrys = build_chrysalis_motif()
    for ang in (30.0, 150.0, 210.0, 330.0):
        delta = ang - 90.0
        p06_list.append(rotate_deg(chrys["0.6"], delta))
        p12_list.append(rotate_deg(chrys["1.2"], delta))
        p16_list.append(rotate_deg(chrys["1.6"], delta))

    axis_frame = build_open_axis_chrysalis_frame()
    for delta in (0.0, 180.0):
        p12_list.append(rotate_deg(axis_frame["1.2"], delta))
        p16_list.append(rotate_deg(axis_frame["1.6"], delta))

    for ang in (-60.0, 0.0, 60.0):
        cat_r = build_caterpillar_motif_right(ang)
        p06_list.append(mirror_x(cat_r["0.6"]))
        p12_list.append(mirror_x(cat_r["1.2"]))
        p16_list.append(mirror_x(cat_r["1.6"]))

    poly_06 = clean_poly(unary_union(p06_list))
    poly_12 = clean_poly(unary_union(p12_list))
    cat_vine_zones = unary_union([
        Point(36.6 * math.cos(math.radians(a)), 36.6 * math.sin(math.radians(a))).buffer(2.0)
        for a in (0.0, 60.0, 120.0, 180.0, 240.0, 300.0)
    ])
    chrys_stem_zones = unary_union([
        Point(36.6 * math.cos(math.radians(a)), 36.6 * math.sin(math.radians(a))).buffer(2.2)
        for a in (30.0, 150.0, 210.0, 330.0)
    ])
    poly_12 = clean_poly(unary_union([
        poly_12,
        fillet_in_zone(poly_12, cat_vine_zones, r=0.60),
        fillet_in_zone(poly_12, chrys_stem_zones, r=0.70),
    ]))
    poly_16 = clean_poly(unary_union(p16_list))
    poly_20 = clean_poly(unary_union(p20_list))

    c_top = Polygon([(-1.20, 23.4), (1.20, 23.4), (1.20, 35.6), (-1.20, 35.6)])
    c_bot = Polygon([(-1.20, -35.6), (1.20, -35.6), (1.20, -23.4), (-1.20, -23.4)])
    c_clear = unary_union([c_top, c_bot])
    poly_06 = poly_06.difference(c_clear)
    poly_12 = poly_12.difference(c_clear)
    poly_16 = poly_16.difference(c_clear)

    poly_06 = scale_xy(poly_06)
    poly_12 = scale_xy(poly_12)
    poly_16 = scale_xy(poly_16)
    poly_20 = scale_xy(poly_20)

    cone_in_top = make_point_cone(P2_R_IN, -1.0)
    cone_in_bot = make_point_cone(-P2_R_IN, +1.0)
    cone_out_top = make_point_cone(P2_R_OUT, +1.0)
    cone_out_bot = make_point_cone(-P2_R_OUT, -1.0)
    # Visual projection for fillets & 2D renders (shows all 4 opposing point-to-point cones cleanly)
    cones_vis = unary_union([
        cross_section_to_shapely(cone_in_top.project()),
        cross_section_to_shapely(cone_in_bot.project()),
        cross_section_to_shapely(cone_out_top.project()),
        cross_section_to_shapely(cone_out_bot.project()),
    ])
    rims2_s = scale_xy(unary_union([inner_rim, outer_rim]))
    cone_root_zones = unary_union([
        Point(sx * HUB_HALF_W, sy * r_rim).buffer(2.6)
        for sx in (-1.0, 1.0)
        for sy in (-1.0, 1.0)
        for r_rim in (P2_R_IN, P2_R_OUT)
    ])
    poly_16 = unary_union([
        poly_16,
        fillet_in_zone(unary_union([rims2_s, cones_vis]).buffer(0), cone_root_zones, r=1.50),
    ])

    solid = build_layered_manifold(poly_06, poly_12, poly_16, poly_20)

    solid = m3d.Manifold.batch_boolean(
        [solid, cone_in_top, cone_in_bot, cone_out_top, cone_out_bot],
        m3d.OpType.Add,
    )

    open_mouth_flares = [
        (-35.6 * XY_SCALE, -1.0),
        (-23.4 * XY_SCALE, +1.0),
        (23.4 * XY_SCALE, -1.0),
        (35.6 * XY_SCALE, +1.0),
    ]
    solid = subtract_axis_bores(solid, open_mouth_flares)

    tiers = {
        "0.6": poly_06,
        "1.2": poly_12,
        "1.6": poly_16,
        "2.0": clean_poly(unary_union([poly_20, cones_vis])),
    }
    bore_intervals = [
        (-P2_R_OUT, -35.6 * XY_SCALE),
        (-23.4 * XY_SCALE, -P2_R_IN),
        (P2_R_IN, 23.4 * XY_SCALE),
        (35.6 * XY_SCALE, P2_R_OUT),
    ]
    pivot_tips = [
        (-(P2_R_OUT + POINT_PROTRUSION), -1.0),
        (-(P2_R_IN - POINT_PROTRUSION), +1.0),
        (P2_R_IN - POINT_PROTRUSION, -1.0),
        (P2_R_OUT + POINT_PROTRUSION, +1.0),
    ]
    return solid, tiers, bore_intervals, pivot_tips


# ==============================================================================
# PIECE 3: OUTER 6-POINT REAL-WING MONARCH SNOWFLAKE (R = 42 -> 70 mm)
# ==============================================================================
def build_single_monarch_butterfly():
    """
    Build one symmetrical adult Monarch butterfly aligned along +Y (v = 42.0 to 70.0 mm),
    using the real Danaus plexippus wings traced in traced_monarch_wing.json.
    """
    wing_data = json.loads(TRACED_WING_JSON.read_text())
    wing_half = Polygon(wing_data["exterior"], wing_data["holes"]).buffer(0)
    spots_half = unary_union([Polygon(s).buffer(0) for s in wing_data.get("spots", [])])

    # Clip cleanly so hindwing base rests squarely on inner rim without crossing inside R=42.02
    rim_clip = Point(0.0, 0.0).buffer(42.05, quad_segs=96)
    wing_half = wing_half.difference(rim_clip)

    # Subtract translucent 0.60 mm marginal spots from the 1.20 mm wing layer while keeping them in 0.60 mm!
    if not spots_half.is_empty:
        wing_half_12 = wing_half.difference(spots_half)
        wing_half_06 = spots_half
    else:
        wing_half_12 = wing_half
        wing_half_06 = Polygon()

    wings_12 = mirror_x(wing_half_12)
    wings_06 = mirror_x(wing_half_06) if not wing_half_06.is_empty else Polygon()

    # --- Sculpted Sleek Hourglass Insect Body (1.65 mm bore core + 1.20 mm contoured bevel) ---
    # Mates full HUB_HALF_W at inner rim -> slender tapered abdomen -> oval thorax -> slender neck -> rounded head (v=60.80)
    ab_pts = (
        [(0.0, 42.0), (1.74, 42.0), (1.74, 43.0)]
        + cubic_bezier((1.74, 43.0), (1.36, 44.6), (1.18, 48.0), (1.22, 51.8), 14)
        + cubic_bezier((1.22, 51.8), (1.82, 53.6), (1.84, 57.1), (1.26, 58.9), 14)
        + cubic_bezier((1.26, 58.9), (1.46, 59.65), (1.34, 60.45), (1.02, 60.80), 10)
        + [(0.0, 60.80)]
    )
    body_20 = mirror_x(Polygon(ab_pts))

    ab_segs = [
        Point(1.30, vy).buffer(0.28, quad_segs=10)
        for vy in (45.6, 47.6, 49.6)
    ]
    thorax_ab_16 = mirror_x(
        unary_union([
            Polygon(
                [(0.0, 51.8)]
                + cubic_bezier((0.0, 51.8), (2.06, 52.8), (2.12, 56.4), (1.50, 58.9), 14)
                + [(0.0, 58.9)]
            ),
            Polygon(
                [(0.0, 44.0)]
                + cubic_bezier((0.0, 44.0), (1.44, 45.6), (1.42, 49.4), (1.34, 51.8), 12)
                + [(0.0, 51.8)]
            ),
        ] + ab_segs)
    )

    # Graceful open club-tipped Monarch antennae sweeping upward & outward (pure open air between)
    ant_pts = cubic_bezier((0.96, 60.05), (1.96, 61.75), (3.12, 63.40), (4.12, 64.45), 22)
    ant_shaft = tapered_stroke(ant_pts, w_start=1.06, w_end=0.88)
    ant_club = Point(4.19, 64.52).buffer(0.64, quad_segs=14)
    antennae_12 = mirror_x(unary_union([ant_shaft, ant_club]))
    head_ant_all = unary_union([wings_12, antennae_12, thorax_ab_16, body_20]).buffer(0)
    outer_cheek_zone = Point(2.0, 59.8).buffer(1.9).difference(
        Polygon([(-5.0, 58.0), (1.00, 58.0), (1.00, 68.0), (-5.0, 68.0)])
    )
    ant_cheek_fillet = mirror_x(fillet_in_zone(head_ant_all, outer_cheek_zone, r=0.72))

    p06 = wings_06
    p12 = unary_union([wings_12, antennae_12, ant_cheek_fillet])
    p16 = thorax_ab_16
    p20 = body_20
    return {"0.6": p06, "1.2": p12, "1.6": p16, "2.0": p20}


def build_inter_butterfly_dendrite():
    """
    Build one Art Nouveau botanical frost-scroll dendrite aligned along +Y (at 0°, 60°, ...).
    Locks adjacent gossamer-wing butterflies together with S-curved tendrils, delicate
    double-layered frost lotus buds, fern barbs, and 1.20 mm lotus/calyx jewels!
    """
    # Tapered central frost stem (R=43.6 to R=64.4) with a subtle concave botanical root flare at the rim
    spear = tapered_stroke([(0.0, 43.6), (0.0, 56.5), (0.0, 64.4)], w_start=1.68, w_end=0.94)
    stem_root = Polygon(
        [(0.0, 43.5), (1.32, 43.5)]
        + cubic_bezier((1.32, 43.5), (1.02, 44.4), (0.86, 45.6), (0.82, 47.4), 14)
        + [(0.0, 47.4)]
    )

    # Double-layered snowflake lotus-star bud (R=59.2 -> 64.8)
    bud_outer = curve_stroke(
        cubic_bezier((0.0, 59.2), (2.40, 60.6), (2.10, 62.7), (0.0, 64.7), 16),
        width=0.78,
    )
    bud_inner = curve_stroke(
        cubic_bezier((0.0, 60.4), (1.15, 61.3), (1.05, 62.7), (0.0, 63.8), 12),
        width=0.70,
    )
    # Mid curved frost calyx leaves (R=53.4 -> 56.8)
    calyx = curve_stroke(
        cubic_bezier((0.0, 53.5), (2.10, 54.4), (2.05, 55.8), (0.0, 56.9), 14),
        width=0.76,
    )
    # Paired frost-fern barbs branching gracefully at R=50.8 and R=57.5
    fern_lo = curve_stroke(cubic_bezier((0.0, 50.8), (1.55, 51.4), (2.55, 52.2), (3.15, 53.0), 12), width=0.86)
    fern_hi = curve_stroke(cubic_bezier((0.0, 57.5), (1.55, 58.1), (2.50, 58.8), (3.05, 59.5), 12), width=0.86)

    # Flowing S-curved Wing-Lock Tendril bridging deeply into adjacent butterfly tornus margin
    wing_bridge = curve_stroke(
        cubic_bezier((0.0, 47.4), (5.8, 48.2), (10.4, 51.8), (15.4, 53.3), 20),
        width=1.12,
    )
    # Secondary graceful lower frost tendril curl
    lower_curl = curve_stroke(
        cubic_bezier((3.00, 48.0), (4.60, 48.8), (5.10, 50.4), (4.10, 51.1), 12),
        width=0.84,
    )

    # Upper Art Nouveau curling frost C-scrolls framing the space between adjacent butterflies
    upper_scroll = curve_stroke(
        cubic_bezier((0.0, 55.2), (2.8, 56.2), (5.0, 57.8), (4.4, 59.6), 18),
        width=0.98,
    )
    scroll_curl = curve_stroke(
        cubic_bezier((4.4, 59.6), (3.8, 60.5), (2.8, 60.0), (3.1, 59.0), 12),
        width=0.86,
    )

    dendrite = mirror_x(
        unary_union([
            spear, stem_root, bud_outer, bud_inner, calyx,
            fern_lo, fern_hi, wing_bridge, lower_curl,
            upper_scroll, scroll_curl,
        ])
    )
    branch_fillet = fillet_in_zone(dendrite, Point(0.0, 47.4).buffer(2.3), r=0.80)
    dendrite = unary_union([dendrite, branch_fillet]).buffer(0)

    # Raised 1.20 mm lotus-bud teardrop jewel & calyx bead echoing chrysalis gold dots
    bud_jewel = mirror_x(
        Polygon(
            [(0.0, 61.0)]
            + cubic_bezier((0.0, 61.0), (0.66, 61.4), (0.64, 62.4), (0.0, 63.2), 12)
        )
    )
    calyx_jewel = Point(0.0, 55.2).buffer(0.56, quad_segs=14)
    dend_16 = unary_union([bud_jewel, calyx_jewel]).buffer(0)
    return {"1.2": dendrite, "1.6": dend_16}


def build_piece_3():
    """Build Piece 3 (Outer 6-Point Real-Wing Monarch Butterfly Snowflake)."""
    inner_rim = annulus(BASE_P3_R_IN, BASE_P3_R_IN_WALL)

    bf = build_single_monarch_butterfly()
    dend = build_inter_butterfly_dendrite()

    p06_list = []
    p12_list = [inner_rim]
    p16_list = [inner_rim]
    p20_list = []

    for ang in (30.0, 90.0, 150.0, 210.0, 270.0, 330.0):
        delta = ang - 90.0
        if not bf["0.6"].is_empty:
            p06_list.append(rotate_deg(bf["0.6"], delta))
        p12_list.append(rotate_deg(bf["1.2"], delta))
        p16_list.append(rotate_deg(bf["1.6"], delta))
        p20_list.append(rotate_deg(bf["2.0"], delta))

    for ang in (0.0, 60.0, 120.0, 180.0, 240.0, 300.0):
        delta = ang - 90.0
        p12_list.append(rotate_deg(dend["1.2"], delta))
        p16_list.append(rotate_deg(dend["1.6"], delta))

    poly_06 = clean_poly(unary_union(p06_list)) if p06_list else Polygon()
    poly_12 = clean_poly(unary_union(p12_list))
    poly_16 = clean_poly(unary_union(p16_list))
    poly_20 = clean_poly(unary_union(p20_list))

    # Fillet wing-bridge welds into adjacent butterfly hindwing borders without encroaching on wing holes
    bf_union_1 = unary_union([bf["1.2"], bf["1.6"], bf["2.0"]]).buffer(0)
    bf_filled_1 = unary_union([
        Polygon(p.exterior)
        for p in (bf_union_1.geoms if hasattr(bf_union_1, "geoms") else [bf_union_1])
    ])
    bf_holes_1 = bf_filled_1.difference(bf_union_1)
    bf_holes_all = unary_union([
        rotate_deg(bf_holes_1, ang - 90.0)
        for ang in (30.0, 90.0, 150.0, 210.0, 270.0, 330.0)
    ]).buffer(0)
    wb_weld_zones = unary_union([
        rotate_deg(Point(sx * 15.4, 53.3).buffer(2.6), ang - 90.0)
        for ang in (0.0, 60.0, 120.0, 180.0, 240.0, 300.0)
        for sx in (-1.0, 1.0)
    ])
    wb_fillets = fillet_in_zone(
        unary_union([poly_12, poly_16, poly_20]).buffer(0),
        wb_weld_zones,
        r=0.90,
    ).difference(bf_holes_all)
    poly_12 = clean_poly(unary_union([poly_12, wb_fillets]))

    # Keep central axis cleanly open between top & bottom Monarch antennae
    win_top = Polygon([(-0.85, 60.80), (0.85, 60.80), (0.85, 68.00), (-0.85, 68.00)])
    win_bot = Polygon([(-0.85, -68.00), (0.85, -68.00), (0.85, -60.80), (-0.85, -60.80)])
    win_clear = unary_union([win_top, win_bot])
    poly_12 = poly_12.difference(win_clear)

    poly_06 = scale_xy(poly_06)
    poly_12 = scale_xy(poly_12)
    poly_16 = scale_xy(poly_16)
    poly_20 = scale_xy(poly_20)

    cone_in_top = make_point_cone(P3_R_IN, -1.0)
    cone_in_bot = make_point_cone(-P3_R_IN, +1.0)
    cones_vis = unary_union([
        cross_section_to_shapely(cone_in_top.project()),
        cross_section_to_shapely(cone_in_bot.project()),
    ])
    rim3_s = scale_xy(inner_rim)
    cone_root_zones = unary_union([
        Point(sx * HUB_HALF_W, sy * P3_R_IN).buffer(2.6)
        for sx in (-1.0, 1.0)
        for sy in (-1.0, 1.0)
    ])
    poly_16 = unary_union([
        poly_16,
        fillet_in_zone(unary_union([rim3_s, cones_vis]).buffer(0), cone_root_zones, r=1.50),
    ])

    solid = build_layered_manifold(poly_06, poly_12, poly_16, poly_20)
    solid = m3d.Manifold.batch_boolean([solid, cone_in_top, cone_in_bot], m3d.OpType.Add)

    open_mouth_flares = []
    solid = subtract_axis_bores(solid, open_mouth_flares)

    tiers = {
        "0.6": poly_06,
        "1.2": poly_12,
        "1.6": poly_16,
        "2.0": clean_poly(unary_union([poly_20, cones_vis])),
    }
    bore_intervals = [
        (-60.80 * XY_SCALE, -P3_R_IN),
        (P3_R_IN, 60.80 * XY_SCALE),
    ]
    pivot_tips = [
        (-(P3_R_IN - POINT_PROTRUSION), +1.0),
        (P3_R_IN - POINT_PROTRUSION, -1.0),
    ]
    return solid, tiers, bore_intervals, pivot_tips


# ==============================================================================
# OPTIONAL PRINTABLE MICRO THRUST-WASHER BEADS
# ==============================================================================
def build_stopper_beads():
    """Build 6 tiny flat-printed PLA thrust-washer beads (OD=3.2 mm, ID=0.95 mm, H=0.90 mm)."""
    beads = []
    for i in range(6):
        cx = (i - 2.5) * 6.0
        outer = Point(cx, 0.0).buffer(1.60, quad_segs=24)
        inner = Point(cx, 0.0).buffer(0.475, quad_segs=18)
        beads.append(outer.difference(inner))
    cs = shapely_to_cross_section(unary_union(beads))
    return m3d.Manifold.extrude(cs, H_MAIN)


# ==============================================================================
# ENGINEERING AUDIT SUITE
# ==============================================================================
def audit_piece(name, solid, mesh, tiers, bore_intervals, pivot_tips=()):
    """Run strict mechanical, printability, balance, and bore/pivot integrity audits."""
    print(f"\n--- Auditing {name} ---")
    assert solid.status() == m3d.Error.NoError, f"{name}: manifold error {solid.status()}"
    assert mesh.is_watertight, f"{name}: mesh is NOT watertight"
    assert mesh.is_volume, f"{name}: mesh is NOT a valid volume"

    comps = mesh.split(only_watertight=False)
    print(f"  Watertight: {mesh.is_watertight} | Volume: {mesh.volume:.2f} mm^3 | Components: {len(comps)}")
    assert len(comps) == 1, f"{name}: expected 1 connected component, found {len(comps)}"

    zmin, zmax = mesh.bounds[0][2], mesh.bounds[1][2]
    xmin, xmax = mesh.bounds[0][0], mesh.bounds[1][0]
    ymin, ymax = mesh.bounds[0][1], mesh.bounds[1][1]
    print(f"  Bounds X:[{xmin:.2f}, {xmax:.2f}] Y:[{ymin:.2f}, {ymax:.2f}] Z:[{zmin:.3f}, {zmax:.3f}]")
    assert abs(zmin) < 1e-4, f"{name}: z_min={zmin} != 0"
    assert abs(zmax - H_HUB) < 1e-3, f"{name}: z_max={zmax} != {H_HUB}"

    com_x = mesh.center_mass[0]
    print(f"  Center of mass X: {com_x:+.5f} mm (target |COM_x| < 0.02 mm)")
    assert abs(com_x) < 0.02, f"{name}: asymmetric COM_x = {com_x}"

    # 1. Bore openness check across full Ø 0.60 mm fishing-line cylinder
    ys_all = np.linspace(-OUTER_RADIUS, OUTER_RADIUS, 1001)
    bore_offsets = [(0.0, 0.0)] + [
        (0.30 * math.cos(a), 0.30 * math.sin(a))
        for a in np.linspace(0.0, 2.0 * math.pi, 8, endpoint=False)
    ]
    test_pts = np.array([
        (dx, y, BORE_Z_CTR + dz)
        for y in ys_all
        for dx, dz in bore_offsets
    ])
    inside = mesh.contains(test_pts)
    if np.any(inside):
        bad = test_pts[inside][0]
        raise AssertionError(f"{name}: bore obstruction detected at {bad}!")
    print(f"  Bore clearance check: 100% open across all {len(test_pts)} sample points!")

    # 2. Bore wall, floor, and roof solidity check inside cylindrical hub spans
    wall_pts = []
    for y_lo, y_hi in bore_intervals:
        if y_hi - y_lo < 1.5:
            continue
        ys_hub = np.linspace(y_lo + 0.85, y_hi - 0.85, 9)
        for y in ys_hub:
            wall_pts.append((0.0, y, BORE_Z0 / 2.0))              # solid 0.45 mm floor
            wall_pts.append((0.0, y, (BORE_Z1 + H_HUB) / 2.0))    # solid 0.45 mm roof
            wall_pts.append((-1.12, y, BORE_Z_CTR))               # left inner wall
            wall_pts.append((+1.12, y, BORE_Z_CTR))               # right inner wall
            wall_pts.append((-1.60, y, BORE_Z_CTR))               # outer cheek
            wall_pts.append((+1.60, y, BORE_Z_CTR))
    # Also verify point-to-point cone collar 0.15 mm behind each tip is solid around the octagonal bore (incl. 45° corners)
    for y_tip, d_sign in pivot_tips:
        y_col = y_tip - d_sign * 0.15
        wall_pts.extend([
            (-0.64, y_col, BORE_Z_CTR),
            (+0.64, y_col, BORE_Z_CTR),
            (0.0, y_col, BORE_Z0 / 2.0),
            (0.0, y_col, (BORE_Z1 + H_HUB) / 2.0),
            (-0.44, y_col, BORE_Z_CTR - 0.44),
            (+0.44, y_col, BORE_Z_CTR - 0.44),
            (-0.44, y_col, BORE_Z_CTR + 0.44),
            (+0.44, y_col, BORE_Z_CTR + 0.44),
        ])
    wall_pts = np.array(wall_pts)
    solid_hit = mesh.contains(wall_pts)
    if not np.all(solid_hit):
        bad = wall_pts[~solid_hit][0]
        raise AssertionError(f"{name}: bore/pivot wall breach at {bad}!")
    print(f"  Bore & pivot wall integrity: 100% solid at all {len(wall_pts)} check points!")

    # 3. Structural skeleton retention check on main structural tier
    struct_union = unary_union([tiers["1.2"], tiers["1.6"], tiers["2.0"]]).buffer(0)
    core_skeleton = struct_union.buffer(-0.42)
    assert not core_skeleton.is_empty, f"{name}: structural skeleton vanishes under 0.42 mm erosion!"
    print(f"  Structural skeleton retention (-0.42 mm erosion): {core_skeleton.area / struct_union.area * 100:.1f}% area retained")


def audit_pivot_joints_and_clearances(m1, m2, m3, tm1, tm2, tm3):
    """
    Verify:
      1. Build-plate print-in-place clearance at the point-to-point cone joints (~0.50 mm in [0.44, 0.60 mm]).
      2. Seated spin clearance when inner pieces drop -0.46 mm toward apex-to-apex contact
         and spin 0°, 45°, and 90° around the fishing-line axis (x=0, z=BORE_Z_CTR).
      3. Generous radial ring gap (>= 2.90 mm) outside the pivot hubs even when seated.
      4. Full-plate footprint fits comfortably inside the Prusa MK3S+ bed (250 x 210 mm).
    """
    print("\n--- Auditing Coaxial Point-to-Point Pivot Cones & Seated Spin ---")
    span_x = float(tm3.bounds[1][0] - tm3.bounds[0][0])
    span_y = float(tm3.bounds[1][1] - tm3.bounds[0][1])
    print(f"  Full-plate footprint: {span_x:.2f} x {span_y:.2f} x {H_HUB:.2f} mm (Prusa MK3S+ bed: 250 x 210 mm)")
    assert span_x <= 240.0 and span_y <= 202.0, f"Exceeds MK3S+ safe bed area: {span_x:.2f} x {span_y:.2f} mm"

    g12 = m1.min_gap(m2, 5.0)
    g23 = m2.min_gap(m3, 5.0)
    print(f"  Build-plate print-in-place gap: P1<->P2 = {g12:.4f} mm | P2<->P3 = {g23:.4f} mm (target 0.44..0.60 mm)")
    assert 0.44 <= g12 <= 0.60, f"Print-in-place gap P1-P2 out of range: {g12:.4f} mm"
    assert 0.44 <= g23 <= 0.60, f"Print-in-place gap P2-P3 out of range: {g23:.4f} mm"

    # Simulate seated position (-0.46 mm drop, just 0.04 mm shy of apex contact) + spin around (x=0, z=BORE_Z_CTR)
    for ang in (0.0, 45.0, 90.0):
        m1_seated = m1.translate([0.0, 0.0, -BORE_Z_CTR]).rotate([0.0, ang, 0.0]).translate([0.0, -0.46, BORE_Z_CTR])
        g_spin12 = m1_seated.min_gap(m2, 2.0)
        m2_seated = m2.translate([0.0, 0.0, -BORE_Z_CTR]).rotate([0.0, ang, 0.0]).translate([0.0, -0.46, BORE_Z_CTR])
        g_spin23 = m2_seated.min_gap(m3, 2.0)
        print(f"  Seated (-0.46 mm) & rotated {ang:4.0f}°: apex clearance P1->P2 = {g_spin12:.4f} mm | P2->P3 = {g_spin23:.4f} mm")
        assert g_spin12 > 0.02, f"Collision when P1 seated & rotated {ang}°: {g_spin12:.4f}"
        assert g_spin23 > 0.02, f"Collision when P2 seated & rotated {ang}°: {g_spin23:.4f}"

    # Verify outer ring body clearance (excluding |x| <= hub_excl pivot hubs) remains >= 2.90 mm when dropped -0.50 mm
    hub_excl = HUB_HALF_W + 0.5
    outer_mask1 = np.abs(tm1.vertices[:, 0]) > hub_excl
    outer_mask2 = np.abs(tm2.vertices[:, 0]) > hub_excl
    r1_ring_max = float(np.max(np.sqrt(tm1.vertices[outer_mask1, 0] ** 2 + (tm1.vertices[outer_mask1, 1] - 0.50) ** 2 + tm1.vertices[outer_mask1, 2] ** 2)))
    r2_ring_min = float(np.min(np.linalg.norm(tm2.vertices[outer_mask2, :2], axis=1)))
    r2_ring_max = float(np.max(np.sqrt(tm2.vertices[outer_mask2, 0] ** 2 + (tm2.vertices[outer_mask2, 1] - 0.50) ** 2 + tm2.vertices[outer_mask2, 2] ** 2)))
    r3_ring_min = float(np.min(np.linalg.norm(tm3.vertices[np.abs(tm3.vertices[:, 0]) > hub_excl, :2], axis=1)))
    gap_ring12 = r2_ring_min - r1_ring_max
    gap_ring23 = r3_ring_min - r2_ring_max
    print(f"  Seated Ring-to-Ring Radial Clearance (-0.50 mm): P1->P2 = {gap_ring12:.2f} mm | P2->P3 = {gap_ring23:.2f} mm (target >= 2.90 mm)")
    assert gap_ring12 >= 2.90 and gap_ring23 >= 2.90


# ==============================================================================
# MATPLOTLIB VECTOR PATCH RENDERING & VERIFICATION IMAGES
# ==============================================================================
def shapely_to_mpl_patch(geom, **kwargs):
    g = clean_poly(geom, min_area=0.01)
    if g.is_empty:
        return None
    polys = [g] if isinstance(g, Polygon) else list(g.geoms)
    verts, codes = [], []
    for p in polys:
        op = orient(p, sign=1.0)
        ext = np.asarray(op.exterior.coords)
        verts.extend(ext)
        codes.extend([MplPath.MOVETO] + [MplPath.LINETO] * (len(ext) - 2) + [MplPath.CLOSEPOLY])
        for hole in op.interiors:
            if Polygon(hole).area < 0.01:
                continue
            hc = np.asarray(hole.coords)
            verts.extend(hc)
            codes.extend([MplPath.MOVETO] + [MplPath.LINETO] * (len(hc) - 2) + [MplPath.CLOSEPOLY])
    if not verts:
        return None
    return PathPatch(MplPath(verts, codes), **kwargs)


def section_yz_to_shapely(tm, x_plane):
    """Slice a Trimesh along plane X = x_plane and convert closed YZ loops into Shapely Polygons."""
    sec = tm.section(plane_origin=[x_plane, 0.0, 0.0], plane_normal=[1.0, 0.0, 0.0])
    if sec is None:
        return Polygon()
    acc = Polygon()
    for ent in sec.entities:
        pts = sec.vertices[ent.points]
        if len(pts) < 3:
            continue
        p = Polygon(pts[:, [1, 2]]).buffer(0)
        if not p.is_empty:
            acc = acc.symmetric_difference(p)
    return clean_poly(acc, min_area=0.005)


def draw_piece_tiers(ax, tiers, palette, shift_xy=(0.0, 0.0), edge_lw=0.25, edge_color=None):
    for key in ("0.6", "1.2", "1.6", "2.0"):
        geom = tiers.get(key)
        if geom is None or geom.is_empty:
            continue
        if shift_xy != (0.0, 0.0):
            geom = affinity.translate(geom, xoff=shift_xy[0], yoff=shift_xy[1])
        patch = shapely_to_mpl_patch(
            geom,
            facecolor=palette[key],
            edgecolor=edge_color if edge_color else palette[key],
            linewidth=edge_lw,
            antialiased=True,
        )
        if patch is not None:
            ax.add_patch(patch)


def render_suncatcher_preview(t1, t2, t3):
    fig, ax = plt.subplots(figsize=(10, 10), dpi=240)
    fig.patch.set_facecolor("#0f1e36")
    ax.set_facecolor("#0f1e36")

    for r, alpha in [(85 * XY_SCALE, 0.05), (72 * XY_SCALE, 0.07), (52 * XY_SCALE, 0.09), (32 * XY_SCALE, 0.09)]:
        ax.add_patch(Circle((0, 0), r, facecolor="#38649c", edgecolor="none", alpha=alpha))

    shadow_pal = {"0.6": "#07101f", "1.2": "#07101f", "1.6": "#07101f", "2.0": "#07101f"}
    for t in (t1, t2, t3):
        draw_piece_tiers(ax, t, shadow_pal, shift_xy=(1.2 * XY_SCALE, -1.4 * XY_SCALE), edge_lw=0.0)

    pla_pal = {
        "0.6": "#7aa6d4",
        "1.2": "#d7e5f4",
        "1.6": "#ffffff",
        "2.0": "#ffffff",
    }
    for t in (t1, t2, t3):
        draw_piece_tiers(ax, t, pla_pal, edge_lw=0.35, edge_color="#c6d6e8")

    # Show fishing line exiting top & bottom heads and inside open windows + 0.50 mm pivot gaps
    head_y = 60.6 * XY_SCALE
    lim_y = 76.0 * XY_SCALE
    ax.plot([0, 0], [-lim_y, -head_y], color="#a8d8ff", lw=1.1, alpha=0.85)
    ax.plot([0, 0], [head_y, lim_y], color="#a8d8ff", lw=1.1, alpha=0.85)
    for y0, y1 in [
        (-(P3_R_IN - POINT_PROTRUSION), -(P2_R_OUT + POINT_PROTRUSION)),
        (-35.6 * XY_SCALE, -23.4 * XY_SCALE),
        (-(P2_R_IN - POINT_PROTRUSION), -(P1_R_OUT + POINT_PROTRUSION)),
        (-14.0 * XY_SCALE, -6.95 * XY_SCALE),
        (7.80 * XY_SCALE, 14.0 * XY_SCALE),
        (P1_R_OUT + POINT_PROTRUSION, P2_R_IN - POINT_PROTRUSION),
        (23.4 * XY_SCALE, 35.6 * XY_SCALE),
        (P2_R_OUT + POINT_PROTRUSION, P3_R_IN - POINT_PROTRUSION),
    ]:
        ax.plot([0, 0], [y0, y1], color="#8cc8ff", lw=0.9, alpha=0.8)

    lim = 78.0 * XY_SCALE
    ax.set_xlim(-lim, lim)
    ax.set_ylim(-lim, lim)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title(
        f"Lifecycle of a Monarch Butterfly — Point-to-Point Coaxial White PLA Snowflake (~197 mm Ø × {H_HUB:.2f} mm)",
        color="#eef4fb",
        fontsize=11.4,
        fontweight="bold",
        pad=14,
    )
    ax.text(
        0, -75.5 * XY_SCALE,
        "Backlit White PLA • 0.15 mm Layers • Prusa MK3S+ Full-Bed • Point-to-Point Micro-Cone Pivots • Stage 1 Egg → Stages 2–3 Caterpillars & Chrysalises → Stage 4 Real Monarchs",
        color="#9dbce0", fontsize=7.0, ha="center",
    )
    out = RENDER_DIR / "preview_suncatcher.png"
    fig.savefig(out, dpi=240, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)


def render_heightmap_and_bores(t1, t2, t3):
    fig, ax = plt.subplots(figsize=(10.5, 10), dpi=240)
    fig.patch.set_facecolor("#f8fafc")
    ax.set_facecolor("#f8fafc")

    elev_pal = {
        "0.6": "#bae6fd",
        "1.2": "#38bdf8",
        "1.6": "#f59e0b",
        "2.0": "#1e3a8a",
    }
    for t in (t1, t2, t3):
        draw_piece_tiers(ax, t, elev_pal, edge_lw=0.25, edge_color="#0f172a")

    ref_circles = [
        (P1_R_OUT, f"Ø{2 * P1_R_OUT:.0f}"),
        (P2_R_IN, f"Ø{2 * P2_R_IN:.0f}"),
        (P2_R_OUT, f"Ø{2 * P2_R_OUT:.0f}"),
        (P3_R_IN, f"Ø{2 * P3_R_IN:.0f}"),
        (66.7 * XY_SCALE, f"Ø{2 * 66.7 * XY_SCALE:.0f} mm"),
    ]
    for r, lbl in ref_circles:
        c = Circle((0, 0), r, fill=False, edgecolor="#94a3b8", lw=0.6, ls=":")
        ax.add_patch(c)
        ax.text(r * 0.71, -r * 0.71, lbl, fontsize=7.5, color="#475569",
                bbox=dict(boxstyle="round,pad=0.15", fc="#f8fafc", ec="none", alpha=0.85))

    ax.plot([0, 0], [-76.0 * XY_SCALE, 76.0 * XY_SCALE], color="#dc2626", lw=1.2, ls="--", alpha=0.85)

    legend_items = [
        Patch(facecolor="#bae6fd", edgecolor="#0f172a", label=f"{H_TRANS:.2f} mm ({round(H_TRANS / LAYER_H)} layers): Translucent egg flutes, stripes & wing dots"),
        Patch(facecolor="#38bdf8", edgecolor="#0f172a", label=f"{H_MAIN:.2f} mm ({round(H_MAIN / LAYER_H)} layers): Gossamer lacy Monarch wings & botanical scrolls"),
        Patch(facecolor="#f59e0b", edgecolor="#0f172a", label=f"{H_ACCENT:.2f} mm ({round(H_ACCENT / LAYER_H)} layers): Reinforced rings, caterpillar stripes, chrysalis & lotus jewels"),
        Patch(facecolor="#1e3a8a", edgecolor="#0f172a", label=f"{H_HUB:.2f} mm ({round(H_HUB / LAYER_H)} layers): Point-to-point pivot cones, bore hubs & bodies"),
    ]
    ax.legend(handles=legend_items, loc="upper left", fontsize=7.8, frameon=True, facecolor="#ffffff", edgecolor="#cbd5e1")

    lim = 78.0 * XY_SCALE
    ax.set_xlim(-lim, lim)
    ax.set_ylim(-lim, lim)
    ax.set_aspect("equal")
    ax.set_xlabel("X (mm)", fontsize=9, color="#334155")
    ax.set_ylabel("Y (mm) — Vertical Hanging / Fishing-Line Axis", fontsize=9, color="#334155")
    ax.set_title("Engineering Heightmap & Point-to-Point Pivot Cones (0.50 mm Print Gap)", fontsize=12, fontweight="bold", color="#0f172a")
    out = RENDER_DIR / "preview_heightmap_and_bores.png"
    fig.savefig(out, dpi=240, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)


def render_macro_details(t1, t2, t3, m1, m2, tm1, tm2):
    fig = plt.figure(figsize=(12.5, 11.2), dpi=220)
    fig.patch.set_facecolor("#ffffff")
    gs = fig.add_gridspec(2, 2, height_ratios=[1.0, 1.05])
    elev_pal = {
        "0.6": "#bae6fd",
        "1.2": "#38bdf8",
        "1.6": "#f59e0b",
        "2.0": "#1e3a8a",
    }

    # Panel A: Piece 1 Egg on Milkweed + Point Pivot Cones
    ax = fig.add_subplot(gs[0, 0])
    ax.set_facecolor("#f8fafc")
    draw_piece_tiers(ax, t1, elev_pal, edge_lw=0.35, edge_color="#0f172a")
    lim_a = 20.0 * XY_SCALE
    ax.plot([0, 0], [-lim_a, lim_a], color="#dc2626", lw=1.0, ls="--", alpha=0.8)
    ax.set_xlim(-lim_a, lim_a)
    ax.set_ylim(-lim_a, lim_a)
    ax.set_aspect("equal")
    ax.set_title("A. Piece 1: Egg on Milkweed & Point Pivot Cones", fontsize=10.5, fontweight="bold")
    ax.grid(True, lw=0.3, alpha=0.4)

    # Panel B: Piece 2 Caterpillars & Chrysalises + Point Cones
    ax = fig.add_subplot(gs[0, 1])
    ax.set_facecolor("#f8fafc")
    draw_piece_tiers(ax, t2, elev_pal, edge_lw=0.35, edge_color="#0f172a")
    ax.set_xlim(4.0 * XY_SCALE, 41.0 * XY_SCALE)
    ax.set_ylim(-2.0 * XY_SCALE, 35.0 * XY_SCALE)
    ax.set_aspect("equal")
    ax.set_title("B. Piece 2: Sinuous Caterpillars & Beaded Chrysalis", fontsize=10.5, fontweight="bold")
    ax.grid(True, lw=0.3, alpha=0.4)

    # Panel C: Piece 3 Gossamer Lacy Monarch Wing & Point Cone
    ax = fig.add_subplot(gs[1, 0])
    ax.set_facecolor("#f8fafc")
    draw_piece_tiers(ax, t3, elev_pal, edge_lw=0.35, edge_color="#0f172a")
    ax.plot([0, 0], [39.0 * XY_SCALE, 69.0 * XY_SCALE], color="#dc2626", lw=1.0, ls="--", alpha=0.8)
    ax.set_xlim(-23.0 * XY_SCALE, 23.0 * XY_SCALE)
    ax.set_ylim(39.0 * XY_SCALE, 69.0 * XY_SCALE)
    ax.set_aspect("equal")
    ax.set_title("C. Piece 3: Gossamer Lacy Monarch Wing & Point Cone", fontsize=10.5, fontweight="bold")
    ax.grid(True, lw=0.3, alpha=0.4)

    # Panel D: Two stacked cross-section views of the ACTUAL Gap 1->2 point-to-point joint!
    sub_gs = gs[1, 1].subgridspec(2, 1, hspace=0.44)
    y_mid = -0.5 * (P1_R_OUT + P2_R_IN)

    # D1 (Top): XY Horizontal slice at Z = BORE_Z_CTR (swap (x,y)->(y,x) so Y is horizontal & X is vertical)
    ax_xy = fig.add_subplot(sub_gs[0, 0])
    ax_xy.set_facecolor("#f8fafc")
    xy_p1 = shapely.transform(cross_section_to_shapely(m1.slice(BORE_Z_CTR)), lambda coords: coords[:, ::-1])
    xy_p2 = shapely.transform(cross_section_to_shapely(m2.slice(BORE_Z_CTR)), lambda coords: coords[:, ::-1])
    p1_patch = shapely_to_mpl_patch(xy_p1, facecolor="#38bdf8", edgecolor="#0f172a", lw=1.0, alpha=0.92)
    p2_patch = shapely_to_mpl_patch(xy_p2, facecolor="#1e3a8a", edgecolor="#0f172a", lw=1.0, alpha=0.92)
    if p1_patch:
        ax_xy.add_patch(p1_patch)
    if p2_patch:
        ax_xy.add_patch(p2_patch)
    ax_xy.axhline(0.0, color="#dc2626", lw=0.9, ls="--", alpha=0.85)
    ax_xy.set_xlim(y_mid - 3.4, y_mid + 3.4)
    ax_xy.set_ylim(-3.1, 3.1)
    ax_xy.set_aspect("equal")
    ax_xy.text(y_mid + 1.9, 2.55, "Piece 1 Point Cone", fontsize=7.5, color="#0369a1", fontweight="bold", ha="center",
               bbox=dict(boxstyle="round,pad=0.15", fc="#ffffff", ec="none", alpha=0.88))
    ax_xy.text(y_mid - 1.9, 2.55, "Piece 2 Point Cone", fontsize=7.5, color="#1e3a8a", fontweight="bold", ha="center",
               bbox=dict(boxstyle="round,pad=0.15", fc="#ffffff", ec="none", alpha=0.88))
    ax_xy.text(y_mid, -2.55, "0.50 mm print gap • Ø 1.62 mm tip", fontsize=7.1, color="#b91c1c", fontweight="bold", ha="center",
               bbox=dict(boxstyle="round,pad=0.15", fc="#ffffff", ec="#fca5a5", alpha=0.92))
    ax_xy.set_xlabel("Y (mm)", fontsize=8)
    ax_xy.set_ylabel("X (mm)", fontsize=8)
    ax_xy.set_title(f"D1. Point-to-Point Joint Slice at Z = {BORE_Z_CTR:.3f} mm (XY Plan View)", fontsize=9.8, fontweight="bold")
    ax_xy.grid(True, lw=0.3, alpha=0.4)

    # D2 (Bottom): YZ Vertical slices — translucent X=0.65 side wall behind, crisp X=0.00 center bore slice in front
    ax_yz = fig.add_subplot(sub_gs[1, 0])
    ax_yz.set_facecolor("#f8fafc")
    yz1_wall = section_yz_to_shapely(tm1, 0.65)
    yz2_wall = section_yz_to_shapely(tm2, 0.65)
    for g_w, fc, ec in [(yz1_wall, "#bae6fd", "#0284c7"), (yz2_wall, "#93c5fd", "#1e3a8a")]:
        pw = shapely_to_mpl_patch(g_w, facecolor=fc, edgecolor=ec, lw=0.9, ls=":", alpha=0.55)
        if pw:
            ax_yz.add_patch(pw)
    yz1_ctr = section_yz_to_shapely(tm1, 0.00)
    yz2_ctr = section_yz_to_shapely(tm2, 0.00)
    for g_c, fc, ec in [(yz1_ctr, "#38bdf8", "#0f172a"), (yz2_ctr, "#1e3a8a", "#0f172a")]:
        pc = shapely_to_mpl_patch(g_c, facecolor=fc, edgecolor=ec, lw=1.1, alpha=0.90)
        if pc:
            ax_yz.add_patch(pc)
    for z_line in np.arange(0.0, H_HUB + LAYER_H * 0.5, LAYER_H):
        ax_yz.axhline(z_line, color="#94a3b8", lw=0.5, ls=":")
    ax_yz.axhline(BORE_Z_CTR, color="#dc2626", lw=0.9, ls="--", alpha=0.9)
    ax_yz.set_xlim(y_mid - 3.4, y_mid + 3.4)
    ax_yz.set_ylim(-0.2, 2.05)
    ax_yz.set_aspect("equal")
    ax_yz.text(y_mid, 1.78, "Flat Z=0 recessed 0.10 mm + 45° cones", fontsize=7.2, color="#1e3a8a", fontweight="bold", ha="center")
    ax_yz.set_xlabel("Y (mm)", fontsize=8)
    ax_yz.set_ylabel("Z (mm)", fontsize=8)
    ax_yz.set_title("D2. Vertical YZ Slices (X=0.0 bore cutaway + X=0.65 dotted wall)", fontsize=9.8, fontweight="bold")

    fig.suptitle("Point-to-Point Monarch Snowflake — Macro Geometry & Joint Cross-Sections", fontsize=13, fontweight="bold", y=0.98)
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    out = RENDER_DIR / "preview_macro_details.png"
    fig.savefig(out, dpi=220, bbox_inches="tight", facecolor="#ffffff")
    plt.close(fig)


# ==============================================================================
# MAIN PIPELINE
# ==============================================================================
def main():
    STL_DIR.mkdir(parents=True, exist_ok=True)
    RENDER_DIR.mkdir(parents=True, exist_ok=True)

    print("Building Piece 1 (Center Egg on Milkweed + Point Pivot Cones)...")
    m1, t1, b1, tips1 = build_piece_1()
    tm1 = manifold_to_trimesh(m1)
    audit_piece("Piece 1 (Egg on Milkweed)", m1, tm1, t1, b1, tips1)

    print("Building Piece 2 (Middle Caterpillars & Chrysalises + 4 Point Cones)...")
    m2, t2, b2, tips2 = build_piece_2()
    tm2 = manifold_to_trimesh(m2)
    audit_piece("Piece 2 (Caterpillars & Chrysalises)", m2, tm2, t2, b2, tips2)

    print("Building Piece 3 (Outer Gossamer Lacy Monarch Snowflake + Point Cones)...")
    m3, t3, b3, tips3 = build_piece_3()
    tm3 = manifold_to_trimesh(m3)
    audit_piece("Piece 3 (Real-Wing Monarch Snowflake)", m3, tm3, t3, b3, tips3)

    audit_pivot_joints_and_clearances(m1, m2, m3, tm1, tm2, tm3)

    print("\nBuilding Optional Bottom Keeper Bead...")
    m_beads = build_stopper_beads()
    tm_beads = manifold_to_trimesh(m_beads)
    assert tm_beads.is_watertight and tm_beads.is_volume
    assert len(tm_beads.split(only_watertight=False)) == 6
    assert abs(tm_beads.bounds[0][2]) < 1e-4 and abs(tm_beads.bounds[1][2] - H_MAIN) < 1e-3
    print(f"  Keeper beads: watertight={tm_beads.is_watertight}, count=6, Z=[{tm_beads.bounds[0][2]:.2f}, {tm_beads.bounds[1][2]:.2f}]")

    tm1.export(STL_DIR / "piece_1_center_egg_milkweed.stl")
    tm2.export(STL_DIR / "piece_2_middle_caterpillar_chrysalis.stl")
    tm3.export(STL_DIR / "piece_3_outer_monarch_snowflake.stl")
    tm_beads.export(STL_DIR / "optional_stopper_beads.stl")

    full_plate = trimesh.util.concatenate([tm1, tm2, tm3])
    assert full_plate.is_watertight
    plate_comps = full_plate.split(only_watertight=False)
    assert len(plate_comps) == 3, f"Full plate expected 3 components, got {len(plate_comps)}"
    full_plate.export(STL_DIR / "monarch_snowflake_full_plate.stl")
    print(f"\nExported 5 watertight STLs to {STL_DIR}/ (full plate components: {len(plate_comps)})")

    print("Rendering flat verification PNGs...")
    render_suncatcher_preview(t1, t2, t3)
    render_heightmap_and_bores(t1, t2, t3)
    render_macro_details(t1, t2, t3, m1, m2, tm1, tm2)

    print("\nALL AUDITS PASSED!")


if __name__ == "__main__":
    main()
